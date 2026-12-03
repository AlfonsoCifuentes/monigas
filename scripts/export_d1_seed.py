#!/usr/bin/env python3
"""Export operational data from SQLite (read-only) into Cloudflare D1 SQL seed files.

STRICT RULES:
- Reads database/monigas.sqlite and database/monigas_analytics.sqlite in read-only mode.
- NEVER reads or exports data/ground-truth/.
- Uses multi-row INSERT statements for fast D1 local/remote loading.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DB = ROOT / "database" / "monigas.sqlite"
ANALYTICS_DB = ROOT / "database" / "monigas_analytics.sqlite"
SEED_DIR = ROOT / "cloudflare" / "seed"
WINDOW_START = "2026-06-06"  # 180 days through 2026-12-02
WINDOW_END = "2026-12-02"
MOVEMENTS_START = "2026-11-03"  # 30 days of full movements + all alert/review days


def _sql_val(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).replace("'", "''")
    return f"'{s}'"


def _write_inserts(f, table: str, cols: list[str], rows: list[tuple], batch_size: int = 80) -> None:
    if not rows:
        return
    col_str = ",".join(cols)
    for i in range(0, len(rows), batch_size):
        chunk = rows[i : i + batch_size]
        vals = ",\n".join("(" + ",".join(_sql_val(v) for v in r) + ")" for r in chunk)
        f.write(f"INSERT OR REPLACE INTO {table} ({col_str}) VALUES\n{vals};\n")


def export_seed(
    raw_db: Path = RAW_DB,
    analytics_db: Path = ANALYTICS_DB,
    window_start: str = WINDOW_START,
    dataset_version: str = "1.0.0",
) -> dict:
    SEED_DIR.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(f"file:{raw_db.as_posix()}?mode=ro", uri=True)
    ana = sqlite3.connect(f"file:{analytics_db.as_posix()}?mode=ro", uri=True)

    counts = {}
    try:
        total_td = ana.execute("SELECT COUNT(*) FROM daily_reconciliation").fetchone()[0]
        total_st = raw.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
        total_tk = raw.execute("SELECT COUNT(*) FROM tanks").fetchone()[0]
        # 1. Master + equipment + work_orders + incidents + comms (01_masters.sql)
        f1_path = SEED_DIR / "01_masters.sql"
        with f1_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("-- Monigas D1 Seed Part 1: Metadata, Masters, Equipment, Work Orders, Initial Incidents\n")
            f.write("-- Synthetic operational data only. ZERO ground-truth.\n\n")

            meta_rows = [
                ("dataset_version", dataset_version),
                ("engine_version", "1.0.0"),
                ("timezone", "UTC"),
                ("cutoff_date_utc", WINDOW_END),
                ("window_start_utc", window_start),
                ("window_end_utc", WINDOW_END),
                ("synthetic", "true"),
                ("stations_count", str(total_st)),
                ("tanks_count", str(total_tk)),
                ("total_network_tank_days", str(total_td)),
                ("notice", "Dataset 100 % sintetico. No es un sistema certificado de deteccion de fugas ni sustituye obligaciones MI-IP 04 / OCA."),
            ]
            _write_inserts(f, "meta_info", ["key", "value"], meta_rows)

            for tbl, cols in [
                ("customers", ["customer_id", "name", "segment"]),
                ("providers", ["provider_id", "name", "specialty"]),
                ("products", ["product_id", "name"]),
                ("stations", ["station_id", "customer_id", "provider_id", "name", "region", "station_type"]),
                ("tanks", ["tank_id", "station_id", "product_id", "capacity_l", "nominal_sales_l_day"]),
            ]:
                rows = raw.execute(f"SELECT {','.join(cols)} FROM {tbl}").fetchall()
                _write_inserts(f, tbl, cols, rows)
                counts[tbl] = len(rows)

            eq_rows = raw.execute(
                """
                WITH latest AS (
                    SELECT equipment_id, operational_date, status, latency_ms, battery_pct
                    FROM equipment_status
                    WHERE operational_date = ?
                ),
                agg90 AS (
                    SELECT equipment_id,
                           SUM(CASE WHEN status = 'offline' THEN 1 ELSE 0 END) AS offline_days_90d,
                           SUM(CASE WHEN status = 'stale' THEN 1 ELSE 0 END) AS stale_days_90d
                    FROM equipment_status
                    WHERE operational_date BETWEEN '2026-09-04' AND ?
                    GROUP BY equipment_id
                )
                SELECT e.equipment_id, e.station_id, e.tank_id, e.equipment_type,
                       COALESCE(l.operational_date, ?),
                       COALESCE(l.status, 'unknown'),
                       l.latency_ms, l.battery_pct,
                       COALESCE(a.offline_days_90d, 0),
                       COALESCE(a.stale_days_90d, 0)
                FROM equipment e
                LEFT JOIN latest l ON l.equipment_id = e.equipment_id
                LEFT JOIN agg90 a ON a.equipment_id = e.equipment_id
                ORDER BY e.equipment_id
                """,
                (WINDOW_END, WINDOW_END, WINDOW_END),
            ).fetchall()
            _write_inserts(
                f,
                "equipment",
                [
                    "equipment_id", "station_id", "tank_id", "equipment_type",
                    "latest_date", "latest_status", "latest_latency_ms", "latest_battery_pct",
                    "offline_days_90d", "stale_days_90d",
                ],
                eq_rows,
            )
            counts["equipment"] = len(eq_rows)

            wo_rows = raw.execute(
                """
                SELECT w.order_id, w.equipment_id, e.station_id, w.opened_at, w.closed_at, w.description, w.status
                FROM work_orders w
                JOIN equipment e ON e.equipment_id = w.equipment_id
                ORDER BY w.opened_at DESC
                """
            ).fetchall()
            _write_inserts(
                f,
                "work_orders",
                ["order_id", "equipment_id", "station_id", "opened_at", "closed_at", "description", "status"],
                wo_rows,
            )
            counts["work_orders"] = len(wo_rows)

            # Seed 8 realistic operational incidents from recent ALERT rows
            top_alerts = ana.execute(
                """
                SELECT station_id, tank_id, operational_date, alert_type, deviation_l, hypothesis
                FROM daily_reconciliation
                WHERE operational_date BETWEEN '2026-09-01' AND ?
                  AND alert_level = 'ALERT'
                ORDER BY ABS(COALESCE(deviation_l, 0)) DESC, operational_date DESC
                LIMIT 8
                """,
                (WINDOW_END,),
            ).fetchall()

            now_utc = "2026-12-02T20:00:00Z"
            inc_rows = []
            hist_rows = []
            comm_rows = []
            comment_rows = []
            statuses = ["Abierta", "En investigacion", "En investigacion", "En seguimiento", "Abierta", "En investigacion", "Abierta", "En seguimiento"]
            assignees = ["Analista Turno A", "Alfonso Cifuentes (Demo)", "Analista Turno B", "Coordinacion Mant.", "Analista Turno A", "Alfonso Cifuentes (Demo)", "Sin asignar", "Analista Turno B"]
            for idx, (st_id, tk_id, op_date, a_type, dev_l, hyp) in enumerate(top_alerts, start=1):
                inc_id = f"INC-2026-{idx:04d}"
                key = f"{op_date}|{tk_id}|{a_type}"
                prio = "Alta" if (dev_l is not None and abs(dev_l) >= 500) or a_type in ("SUSTAINED_DEFICIT", "FROZEN_SENSOR") else "Media"
                st = statuses[idx - 1]
                asg = assignees[idx - 1]
                inc_rows.append((inc_id, key, st_id, tk_id, op_date, a_type, dev_l, hyp, prio, st, asg, now_utc, now_utc))
                hist_rows.append((f"HIS-{idx:04d}-1", inc_id, "status", None, st, "Sistema P1 (demo)", now_utc))
                if idx <= 3:
                    comment_rows.append((
                        f"COM-{idx:04d}-1", inc_id, asg,
                        f"Revision inicial de movimientos y lecturas ATG en {tk_id} para {op_date}. Pendiente contraste de albaran de descarga y calibracion.",
                        now_utc,
                    ))
                    rec_type = "mantenimiento" if idx % 2 == 1 else "cliente"
                    rec_name = raw.execute(
                        "SELECT p.name FROM stations s JOIN providers p ON p.provider_id=s.provider_id WHERE s.station_id=?"
                        if rec_type == "mantenimiento"
                        else "SELECT c.name FROM stations s JOIN customers c ON c.customer_id=s.customer_id WHERE s.station_id=?",
                        (st_id,),
                    ).fetchone()[0]
                    comm_rows.append((
                        f"MSG-{idx:04d}", inc_id, st_id, rec_type, rec_name, "Correo simulado",
                        f"[SIMULADO] Solicitud de verificacion en {st_id} / {tk_id} ({op_date})",
                        f"Comunicacion simulada (sin envio real). Se solicita revisar registros de {tk_id} en fecha {op_date} por alerta {a_type}. No constituye diagnostico de fuga.",
                        now_utc, 1,
                    ))

            _write_inserts(
                f,
                "incidents",
                ["incident_id", "idempotency_key", "station_id", "tank_id", "operational_date", "alert_type", "deviation_l", "hypothesis", "priority", "status", "assignee", "created_at_utc", "updated_at_utc"],
                inc_rows,
            )
            _write_inserts(
                f,
                "incident_history",
                ["history_id", "incident_id", "field_changed", "old_value", "new_value", "changed_by", "changed_at_utc"],
                hist_rows,
            )
            _write_inserts(
                f,
                "incident_comments",
                ["comment_id", "incident_id", "author", "body", "created_at_utc"],
                comment_rows,
            )
            _write_inserts(
                f,
                "simulated_comms",
                ["comm_id", "incident_id", "station_id", "recipient_type", "recipient_name", "channel", "subject", "body", "created_at_utc", "is_simulated"],
                comm_rows,
            )
            counts["incidents"] = len(inc_rows)

        # 2. Daily reconciliation 180-day window (02_reconciliation.sql)
        dr_cols = [
            "operational_date", "station_id", "tank_id", "product_id", "capacity_l",
            "opening_l", "deliveries_l", "sales_l", "adjustments_l", "measured_l", "prev_closing_l", "temperature_c",
            "opening_count", "closing_count", "sales_count", "sales_unique", "delivery_count", "delivery_unique",
            "date_errors", "late_sales_count", "late_deliveries_count", "equipment_status",
            "continuity_gap_l", "frozen_sensor_flag", "quality_status", "quality_reasons",
            "theoretical_l", "deviation_l", "abs_deviation_l", "deviation_pct",
            "cum_theoretical_l", "cum_deviation_l", "cum_window_30d_dev_l", "asof_deviation_l", "late_impact_l",
            "rolling_median_21d", "rolling_mad_21d", "robust_z", "ewma_dev", "cusum_neg", "cusum_pos", "temp_z",
            "alert_level", "alert_type", "hypothesis",
        ]
        dr_rows = ana.execute(
            f"SELECT {','.join(dr_cols)} FROM daily_reconciliation WHERE operational_date BETWEEN ? AND ? ORDER BY operational_date, tank_id",
            (window_start, WINDOW_END),
        ).fetchall()

        f2_path = SEED_DIR / "02_reconciliation.sql"
        with f2_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("-- Monigas D1 Seed Part 2: Daily Reconciliation Window\n\n")
            _write_inserts(f, "daily_reconciliation", dr_cols, dr_rows, batch_size=80)
        counts["daily_reconciliation"] = len(dr_rows)

        # 3. Raw movements sample (deliveries + adjustments + open/close readings for last 30d + alert/review days)
        alert_pairs = set(
            ana.execute(
                "SELECT tank_id, operational_date FROM daily_reconciliation WHERE operational_date BETWEEN ? AND ? AND alert_level IN ('ALERT', 'REVIEW_DATA')",
                (window_start, WINDOW_END),
            ).fetchall()
        )
        tank_to_station = dict(raw.execute("SELECT tank_id, station_id FROM tanks").fetchall())

        rm_rows = []
        # Deliveries in window
        for r in raw.execute(
            "SELECT record_id, source_ref, tank_id, operational_date, event_at, received_at, volume_l FROM deliveries WHERE operational_date BETWEEN ? AND ?",
            (window_start, WINDOW_END),
        ):
            rec_id, sref, tk, opd, ev_at, rec_at, vol = r
            if opd >= MOVEMENTS_START or (tk, opd) in alert_pairs:
                rm_rows.append((rec_id, "delivery", sref, tk, tank_to_station[tk], opd, ev_at, rec_at, vol, "Descarga cisterna"))

        # Adjustments in window
        for r in raw.execute(
            "SELECT record_id, tank_id, operational_date, event_at, volume_l, reason FROM adjustments WHERE operational_date BETWEEN ? AND ?",
            (window_start, WINDOW_END),
        ):
            rec_id, tk, opd, ev_at, vol, reason = r
            if opd >= MOVEMENTS_START or (tk, opd) in alert_pairs:
                rm_rows.append((rec_id, "adjustment", None, tk, tank_to_station[tk], opd, ev_at, ev_at, vol, reason))

        # Open & close readings for alert/review days and last 7 days (to keep seed compact & fast)
        for r in raw.execute(
            "SELECT record_id, source_ref, tank_id, operational_date, measured_at, received_at, reading_kind, volume_l, temperature_c FROM readings WHERE operational_date BETWEEN ? AND ? AND reading_kind IN ('open', 'close')",
            (window_start, WINDOW_END),
        ):
            rec_id, sref, tk, opd, m_at, rec_at, rkind, vol, temp = r
            if opd >= "2026-11-26" or (tk, opd) in alert_pairs:
                rm_rows.append((rec_id, f"reading_{rkind}", sref, tk, tank_to_station[tk], opd, m_at, rec_at, vol, f"Temp: {round(temp, 2)} C"))

        f3_path = SEED_DIR / "03_movements.sql"
        with f3_path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("-- Monigas D1 Seed Part 3: Traceable Raw Movements & Readings (source_ref preserved)\n\n")
            _write_inserts(
                f,
                "raw_movements",
                ["record_id", "movement_kind", "source_ref", "tank_id", "station_id", "operational_date", "event_at", "received_at", "volume_l", "extra_info"],
                rm_rows,
                batch_size=80,
            )
        counts["raw_movements"] = len(rm_rows)
    finally:
        raw.close()
        ana.close()

    return counts


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--raw-db", type=Path, default=RAW_DB)
    p.add_argument("--analytics-db", type=Path, default=ANALYTICS_DB)
    p.add_argument("--window-start", type=str, default=WINDOW_START)
    p.add_argument("--version", type=str, default="1.0.0")
    a = p.parse_args()
    c = export_seed(a.raw_db, a.analytics_db, a.window_start, a.version)
    print("D1 Seed Export Counts:", c)
