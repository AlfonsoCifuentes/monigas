#!/usr/bin/env python3
"""Monigas P1 Analytical Engine.

Reads database/monigas.sqlite in read-only mode (mode=ro), never touches ground-truth,
and builds database/monigas_analytics.sqlite with:
1. Data quality contract (keys, nulls, 6 sales batches, source_ref duplicates, date errors,
   late arrivals, capacity range, equipment status, frozen sensor, continuity gap).
2. Daily balance (reconcile) and fixed-reference cumulative balance + 30-day rolling cumulative.
3. As-of reconciliation (comparing end-of-day received records vs final records).
4. Causal, per-tank robust statistical detector (21-day rolling median/MAD, EWMA, bilateral CUSUM,
   continuity shift, thermal anomaly, frozen sensor) with non-diagnostic operational hypotheses.
"""
from __future__ import annotations

import datetime as dt
import math
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from analytics.reconcile import reconcile

ROOT = Path(__file__).resolve().parents[1]
RAW_DB = ROOT / "database" / "monigas.sqlite"
ANALYTICS_DB = ROOT / "database" / "monigas_analytics.sqlite"
SCHEMA_SQL = ROOT / "database" / "schema_analytics.sql"
ENGINE_VERSION = "1.0.0"


@dataclass(frozen=True)
class DetectorParams:
    """Parameterized demo thresholds (calibrated only on train split E001-E024, year 1).
    Not regulatory thresholds.
    """
    rolling_window: int = 21
    min_history: int = 7
    mad_floor_l: float = 14.0
    mad_sales_ratio: float = 0.0025
    z_watch: float = 3.2
    z_alert: float = 4.2
    ewma_lambda: float = 0.20
    ewma_alert_z: float = 2.8
    cusum_k: float = 0.55
    cusum_h: float = 5.2
    cusum_watch_h: float = 3.8
    cusum_z_cap: float = 3.0
    continuity_gap_alert_l: int = 80
    temp_z_alert: float = 4.5


def load_aggregated_inputs(raw_db: Path = RAW_DB) -> pd.DataFrame:
    """Aggregate each fact table separately before joining (zero row-for-row fact joins)."""
    con = sqlite3.connect(f"file:{raw_db.as_posix()}?mode=ro", uri=True)
    try:
        # 1. Master grid: equipment_status joined to tank ATG equipment & tanks
        grid = pd.read_sql_query(
            """
            SELECT
                e.operational_date,
                t.station_id,
                t.tank_id,
                t.product_id,
                t.capacity_l,
                t.nominal_sales_l_day,
                e.status AS equipment_status
            FROM equipment_status e
            JOIN equipment q ON q.equipment_id = e.equipment_id
            JOIN tanks t ON t.tank_id = q.tank_id
            ORDER BY t.tank_id, e.operational_date
            """,
            con,
        )

        # 2. Readings aggregated by (tank_id, operational_date)
        readings = pd.read_sql_query(
            """
            SELECT
                tank_id,
                operational_date,
                MAX(CASE WHEN reading_kind = 'open' THEN volume_l END) AS opening_l,
                MAX(CASE WHEN reading_kind = 'close' THEN volume_l END) AS measured_l,
                SUM(CASE WHEN reading_kind = 'open' THEN 1 ELSE 0 END) AS opening_count,
                SUM(CASE WHEN reading_kind = 'close' THEN 1 ELSE 0 END) AS closing_count,
                MAX(CASE WHEN reading_kind = 'close' THEN temperature_c END) AS temperature_c,
                COUNT(DISTINCT CASE WHEN reading_kind = 'close' THEN source_ref END) AS closing_unique,
                SUM(CASE WHEN reading_kind = 'close' AND substr(measured_at,1,10) <> operational_date THEN 1 ELSE 0 END) AS reading_date_errors
            FROM readings
            GROUP BY tank_id, operational_date
            """,
            con,
        )

        # 3. Sales aggregated separately (final + as-of end of operational_date UTC)
        sales = pd.read_sql_query(
            """
            SELECT
                tank_id,
                operational_date,
                SUM(volume_l) AS sales_l,
                COUNT(*) AS sales_count,
                COUNT(DISTINCT source_ref) AS sales_unique,
                SUM(CASE WHEN substr(event_at, 1, 10) <> operational_date THEN 1 ELSE 0 END) AS date_errors,
                SUM(CASE WHEN substr(received_at, 1, 10) > operational_date THEN 1 ELSE 0 END) AS late_sales_count,
                SUM(CASE WHEN substr(received_at, 1, 10) <= operational_date THEN volume_l ELSE 0 END) AS asof_sales_l
            FROM sales
            GROUP BY tank_id, operational_date
            """,
            con,
        )

        # 4. Deliveries aggregated separately (final + as-of)
        deliveries = pd.read_sql_query(
            """
            SELECT
                tank_id,
                operational_date,
                SUM(volume_l) AS deliveries_l,
                COUNT(*) AS delivery_count,
                COUNT(DISTINCT source_ref) AS delivery_unique,
                SUM(CASE WHEN substr(received_at, 1, 10) > operational_date THEN 1 ELSE 0 END) AS late_deliveries_count,
                SUM(CASE WHEN substr(received_at, 1, 10) <= operational_date THEN volume_l ELSE 0 END) AS asof_deliveries_l
            FROM deliveries
            GROUP BY tank_id, operational_date
            """,
            con,
        )

        # 5. Adjustments aggregated separately
        adjustments = pd.read_sql_query(
            """
            SELECT
                tank_id,
                operational_date,
                SUM(volume_l) AS adjustments_l
            FROM adjustments
            GROUP BY tank_id, operational_date
            """,
            con,
        )
    finally:
        con.close()

    df = (
        grid.merge(readings, on=["tank_id", "operational_date"], how="left")
        .merge(sales, on=["tank_id", "operational_date"], how="left")
        .merge(deliveries, on=["tank_id", "operational_date"], how="left")
        .merge(adjustments, on=["tank_id", "operational_date"], how="left")
    )

    # Zero-fill ONLY legitimate count columns and absent deliveries/adjustments (never opening/sales/measured!)
    int_zero_cols = [
        "deliveries_l",
        "adjustments_l",
        "opening_count",
        "closing_count",
        "sales_count",
        "sales_unique",
        "delivery_count",
        "delivery_unique",
        "date_errors",
        "late_sales_count",
        "late_deliveries_count",
        "asof_deliveries_l",
    ]
    for col in int_zero_cols:
        df[col] = df[col].fillna(0).astype("int64")

    df = df.sort_values(["tank_id", "operational_date"]).reset_index(drop=True)
    return df


def _eval_quality_and_balances(df: pd.DataFrame) -> pd.DataFrame:
    """Apply quality gate, daily reconciliation, as-of deviation, continuity gap, and frozen sensor."""
    df["prev_closing_l"] = df.groupby("tank_id")["measured_l"].shift(1)
    df["continuity_gap_l"] = df["opening_l"] - df["prev_closing_l"]

    # Frozen sensor: measured_l == opening_l and sales_l > 200 and deliveries_l == 0
    # OR measured_l == prev_closing_l while sales_l > 200 and deliveries_l == 0
    frozen_same_day = (
        df["measured_l"].notna()
        & df["opening_l"].notna()
        & df["sales_l"].notna()
        & (df["measured_l"] == df["opening_l"])
        & (df["sales_l"] > 200)
        & (df["deliveries_l"] == 0)
        & (df["adjustments_l"] == 0)
    )
    frozen_prev_day = (
        df["measured_l"].notna()
        & df["prev_closing_l"].notna()
        & df["sales_l"].notna()
        & (df["measured_l"] == df["prev_closing_l"])
        & (df["sales_l"] > 200)
        & (df["deliveries_l"] == 0)
        & (df["adjustments_l"] == 0)
    )
    df["frozen_sensor_flag"] = (frozen_same_day | frozen_prev_day).astype("int64")

    out_open = df["opening_l"].notna() & ((df["opening_l"] < 0) | (df["opening_l"] > df["capacity_l"]))
    out_close = df["measured_l"].notna() & ((df["measured_l"] < 0) | (df["measured_l"] > df["capacity_l"]))
    df["out_of_range_flag"] = (out_open | out_close).astype("int64")

    # Build explicit quality reasons & quality_status
    reasons_list: list[str] = []
    status_list: list[str] = []

    oc = df["opening_count"].to_numpy()
    cc = df["closing_count"].to_numpy()
    sc = df["sales_count"].to_numpy()
    su = df["sales_unique"].to_numpy()
    dc = df["delivery_count"].to_numpy()
    du = df["delivery_unique"].to_numpy()
    de = df["date_errors"].to_numpy()
    eq = df["equipment_status"].to_numpy()
    oor = df["out_of_range_flag"].to_numpy()
    op_na = df["opening_l"].isna().to_numpy()
    ms_na = df["measured_l"].isna().to_numpy()
    sl_na = df["sales_l"].isna().to_numpy()

    for i in range(len(df)):
        r = []
        if oc[i] != 1 or op_na[i]:
            r.append("apertura_invalida")
        if cc[i] != 1 or ms_na[i]:
            r.append("cierre_invalido")
        if sc[i] != 6 or sl_na[i]:
            r.append("lotes_ventas_distinto_6")
        if sc[i] != su[i]:
            r.append("ventas_duplicadas")
        if dc[i] != du[i]:
            r.append("recepciones_duplicadas")
        if de[i] > 0:
            r.append("fecha_operativa_incoherente")
        if eq[i] != "online":
            r.append(f"equipo_{eq[i]}")
        if oor[i] == 1:
            r.append("lectura_fuera_de_rango")

        if r:
            status_list.append("REVIEW_DATA")
            reasons_list.append("; ".join(r))
        else:
            status_list.append("VALID_INPUT")
            reasons_list.append("OK")

    df["quality_status"] = status_list
    df["quality_reasons"] = reasons_list

    # Daily reconciliation using the pure reference contract (vectorized equivalent, verified against reconcile())
    valid_mask = (df["quality_status"] == "VALID_INPUT") & df["opening_l"].notna() & df["sales_l"].notna() & df["measured_l"].notna()
    df["theoretical_l"] = np.where(
        valid_mask,
        df["opening_l"] + df["deliveries_l"] - df["sales_l"] + df["adjustments_l"],
        np.nan,
    )
    df["deviation_l"] = np.where(valid_mask, df["measured_l"] - df["theoretical_l"], np.nan)
    df["abs_deviation_l"] = np.where(valid_mask, np.abs(df["deviation_l"]), np.nan)
    df["deviation_pct"] = np.where(
        valid_mask & (df["theoretical_l"] > 0),
        100.0 * df["deviation_l"] / df["theoretical_l"],
        np.nan,
    )

    # As-of reconciliation (using only records received on or before operational_date)
    asof_theo = np.where(
        valid_mask,
        df["opening_l"] + df["asof_deliveries_l"] - df["asof_sales_l"] + df["adjustments_l"],
        np.nan,
    )
    df["asof_deviation_l"] = np.where(valid_mask, df["measured_l"] - asof_theo, np.nan)
    df["late_impact_l"] = np.where(valid_mask, df["deviation_l"] - df["asof_deviation_l"], np.nan)

    return df


def _run_per_tank_detector(df: pd.DataFrame, params: DetectorParams) -> pd.DataFrame:
    """Causal per-tank cumulative balance + robust statistical detection (MAD, EWMA, CUSUM)."""
    n = len(df)
    cum_theo = np.full(n, np.nan)
    cum_dev = np.full(n, np.nan)
    cum_30d = np.full(n, np.nan)
    r_med = np.full(n, np.nan)
    r_mad = np.full(n, np.nan)
    r_z = np.full(n, np.nan)
    ewma_arr = np.full(n, np.nan)
    c_neg_arr = np.full(n, np.nan)
    c_pos_arr = np.full(n, np.nan)
    t_z_arr = np.full(n, np.nan)
    alert_level = np.empty(n, dtype=object)
    alert_type = np.empty(n, dtype=object)
    hypothesis = np.empty(n, dtype=object)

    for _tank_id, grp in df.groupby("tank_id", sort=False):
        idxs = grp.index.to_numpy()
        qual = grp["quality_status"].to_numpy()
        op_l = grp["opening_l"].to_numpy()
        del_l = grp["deliveries_l"].to_numpy()
        sal_l = grp["sales_l"].to_numpy()
        adj_l = grp["adjustments_l"].to_numpy()
        ms_l = grp["measured_l"].to_numpy()
        dev_l = grp["deviation_l"].to_numpy()
        gap_l = grp["continuity_gap_l"].to_numpy()
        temp_c = grp["temperature_c"].to_numpy()
        frozen = grp["frozen_sensor_flag"].to_numpy()
        late_s = grp["late_sales_count"].to_numpy()
        late_d = grp["late_deliveries_count"].to_numpy()
        nom_sales = float(grp["nominal_sales_l_day"].iloc[0])

        scale_floor = max(params.mad_floor_l, params.mad_sales_ratio * nom_sales)

        # State variables (strictly causal: updated with past/current observations only)
        valid_dev_history: list[float] = []
        valid_temp_history: list[float] = []
        recent_30_devs: list[float] = []
        ewma_val = 0.0
        cusum_n = 0.0
        cusum_p = 0.0
        anchor_theo = None

        for pos, idx in enumerate(idxs):
            if qual[pos] != "VALID_INPUT" or math.isnan(dev_l[pos]):
                alert_level[idx] = "REVIEW_DATA"
                alert_type[idx] = "QUALITY_GATE"
                hypothesis[idx] = (
                    "Entrada retenida por control de calidad ("
                    + str(grp["quality_reasons"].iloc[pos])
                    + "): resolver dato antes de interpretar balance."
                )
                # Reset cumulative anchor on missing/invalid days to avoid propagating unverified stock
                anchor_theo = None
                continue

            # Fixed-reference cumulative balance (reset if no anchor or major continuity jump)
            if anchor_theo is None or (not math.isnan(gap_l[pos]) and abs(gap_l[pos]) >= params.continuity_gap_alert_l):
                anchor_theo = float(op_l[pos]) + float(del_l[pos]) - float(sal_l[pos]) + float(adj_l[pos])
            else:
                anchor_theo = anchor_theo + float(del_l[pos]) - float(sal_l[pos]) + float(adj_l[pos])

            cum_theo[idx] = round(anchor_theo)
            cum_dev[idx] = round(float(ms_l[pos]) - anchor_theo)

            d = float(dev_l[pos])
            recent_30_devs.append(d)
            if len(recent_30_devs) > 30:
                recent_30_devs.pop(0)
            cum_30d[idx] = round(sum(recent_30_devs))

            # Causal baseline from PRIOR observations (so today's anomaly doesn't contaminate its own baseline!)
            if len(valid_dev_history) >= params.min_history:
                win = valid_dev_history[-params.rolling_window:]
                med = float(np.median(win))
                mad = float(np.median(np.abs(np.array(win) - med)))
                scale = max(scale_floor, 1.4826 * mad)
            else:
                med = 0.0
                mad = scale_floor / 1.4826
                scale = scale_floor

            z = (d - med) / scale
            r_med[idx] = round(med, 2)
            r_mad[idx] = round(mad, 2)
            r_z[idx] = round(z, 3)

            # Update EWMA and bilateral CUSUM with winsorized z to prevent single-day step windup
            z_win = max(-params.cusum_z_cap, min(params.cusum_z_cap, z))
            if abs(z) < params.z_alert and frozen[pos] == 0:
                ewma_val = params.ewma_lambda * (med + z_win * scale) + (1.0 - params.ewma_lambda) * ewma_val
                cusum_n = min(params.cusum_h * 1.5, max(0.0, cusum_n + (-z_win - params.cusum_k)))
                cusum_p = min(params.cusum_h * 1.5, max(0.0, cusum_p + (z_win - params.cusum_k)))
            ewma_arr[idx] = round(ewma_val, 2)
            ewma_z = (ewma_val - med) / scale
            c_neg_arr[idx] = round(cusum_n, 3)
            c_pos_arr[idx] = round(cusum_p, 3)

            # Temperature robust z-score (causal)
            tz = 0.0
            if not math.isnan(temp_c[pos]):
                tc = float(temp_c[pos])
                if len(valid_temp_history) >= params.min_history:
                    twin = valid_temp_history[-params.rolling_window:]
                    tmed = float(np.median(twin))
                    tmad = float(np.median(np.abs(np.array(twin) - tmed)))
                    tscale = max(0.8, 1.4826 * tmad)
                    tz = (tc - tmed) / tscale
                t_z_arr[idx] = round(tz, 3)
                if abs(tz) < 3.5:
                    valid_temp_history.append(tc)

            # Classify alert & non-diagnostic hypothesis
            cont_gap = 0.0 if math.isnan(gap_l[pos]) else float(gap_l[pos])
            if frozen[pos] == 1:
                alert_level[idx] = "ALERT"
                alert_type[idx] = "FROZEN_SENSOR"
                hypothesis[idx] = "Posible sonda congelada: lectura de cierre sin variacion pese a ventas registradas. Revisar ATG."
            elif abs(z) >= params.z_alert:
                alert_level[idx] = "ALERT"
                if d < 0:
                    alert_type[idx] = "STEP_DEFICIT"
                    hypothesis[idx] = (
                        "Deficit diario atipico (no diagnostico de fuga): comprobar recepcion no registrada, "
                        "ajuste pendiente, ventas o calibracion de sonda."
                    )
                else:
                    alert_type[idx] = "STEP_SURPLUS"
                    hypothesis[idx] = (
                        "Superavit diario atipico: comprobar descarga duplicada/mayor al albaran, "
                        "venta faltante o ajuste pendiente."
                    )
            elif cusum_n >= params.cusum_h or ewma_z <= -params.ewma_alert_z:
                alert_level[idx] = "ALERT"
                alert_type[idx] = "SUSTAINED_DEFICIT"
                hypothesis[idx] = (
                    "Tendencia sostenida de deficit (CUSUM/EWMA; no diagnostico de fuga): "
                    "revisar calibracion de surtidor/sonda, sesgo termico o posible perdida fisica."
                )
            elif cusum_p >= params.cusum_h or ewma_z >= params.ewma_alert_z:
                alert_level[idx] = "ALERT"
                alert_type[idx] = "SUSTAINED_SURPLUS"
                hypothesis[idx] = (
                    "Tendencia sostenida de superavit (CUSUM/EWMA): revisar calibracion de sonda, "
                    "sesgo termico o registros de ventas/descargas."
                )
            elif abs(cont_gap) >= params.continuity_gap_alert_l:
                alert_level[idx] = "ALERT"
                alert_type[idx] = "CONTINUITY_SHIFT"
                hypothesis[idx] = (
                    f"Salto de continuidad entre cierre previo y apertura ({int(cont_gap):+d} L): "
                    "posible cambio de sesgo de sonda o recalibracion no documentada."
                )
            elif abs(tz) >= params.temp_z_alert:
                alert_level[idx] = "WATCH"
                alert_type[idx] = "THERMAL_ANOMALY"
                hypothesis[idx] = (
                    "Desviacion atipica de temperatura de sonda: posible sesgo termico en volumen nominal."
                )
            elif abs(z) >= params.z_watch or cusum_n >= params.cusum_watch_h or cusum_p >= params.cusum_watch_h:
                alert_level[idx] = "WATCH"
                alert_type[idx] = "MODERATE_DEVIATION"
                hypothesis[idx] = (
                    "Desviacion moderada bajo seguimiento estadistico; vigilar continuidad en proximos dias."
                )
            elif late_s[pos] > 0 or late_d[pos] > 0:
                alert_level[idx] = "WATCH"
                alert_type[idx] = "LATE_DATA_ARRIVAL"
                hypothesis[idx] = (
                    "Recepcion tardia de movimientos respecto a la fecha operativa UTC: verificar cierre as-of."
                )
            else:
                alert_level[idx] = "NONE"
                alert_type[idx] = "NONE"
                hypothesis[idx] = "Sin alerta estadistica."

            # Update baseline history ONLY with non-extreme points so anomalies don't mask subsequent days
            if abs(z) < params.z_watch:
                valid_dev_history.append(d)

    df["cum_theoretical_l"] = cum_theo
    df["cum_deviation_l"] = cum_dev
    df["cum_window_30d_dev_l"] = cum_30d
    df["rolling_median_21d"] = r_med
    df["rolling_mad_21d"] = r_mad
    df["robust_z"] = r_z
    df["ewma_dev"] = ewma_arr
    df["cusum_neg"] = c_neg_arr
    df["cusum_pos"] = c_pos_arr
    df["temp_z"] = t_z_arr
    df["alert_level"] = alert_level
    df["alert_type"] = alert_type
    df["hypothesis"] = hypothesis
    return df


def run_pipeline(
    raw_db: Path = RAW_DB,
    analytics_db: Path = ANALYTICS_DB,
    params: DetectorParams | None = None,
) -> dict:
    """Execute full P1 pipeline and persist results to database/monigas_analytics.sqlite."""
    params = params or DetectorParams()
    t0 = time.perf_counter()
    started = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    df = load_aggregated_inputs(raw_db)
    df = _eval_quality_and_balances(df)
    df = _run_per_tank_detector(df, params)

    # Sanity verification against pure reconcile() on a sample of valid & invalid rows
    sample_check = df.iloc[::500]
    for _, row in sample_check.iterrows():
        op = None if pd.isna(row["opening_l"]) else int(row["opening_l"])
        sl = None if pd.isna(row["sales_l"]) else int(row["sales_l"])
        ms = None if pd.isna(row["measured_l"]) else int(row["measured_l"])
        t_ref, d_ref, p_ref = reconcile(
            op, int(row["deliveries_l"]), sl, int(row["adjustments_l"]), ms, quality=row["quality_status"]
        )
        if t_ref is None:
            assert pd.isna(row["theoretical_l"]) and pd.isna(row["deviation_l"])
        else:
            assert int(row["theoretical_l"]) == t_ref
            assert int(row["deviation_l"]) == d_ref
            if p_ref is None:
                assert pd.isna(row["deviation_pct"])
            else:
                assert math.isclose(float(row["deviation_pct"]), p_ref, abs_tol=1e-9)

    analytics_db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(analytics_db)
    try:
        con.executescript(SCHEMA_SQL.read_text(encoding="utf-8"))
        cols = [
            "operational_date", "station_id", "tank_id", "product_id", "capacity_l", "nominal_sales_l_day",
            "opening_l", "deliveries_l", "sales_l", "adjustments_l", "measured_l", "prev_closing_l", "temperature_c",
            "opening_count", "closing_count", "sales_count", "sales_unique", "delivery_count", "delivery_unique",
            "date_errors", "late_sales_count", "late_deliveries_count", "equipment_status",
            "continuity_gap_l", "frozen_sensor_flag", "out_of_range_flag", "quality_status", "quality_reasons",
            "theoretical_l", "deviation_l", "abs_deviation_l", "deviation_pct",
            "cum_theoretical_l", "cum_deviation_l", "cum_window_30d_dev_l",
            "asof_sales_l", "asof_deliveries_l", "asof_deviation_l", "late_impact_l",
            "rolling_median_21d", "rolling_mad_21d", "robust_z", "ewma_dev", "cusum_neg", "cusum_pos", "temp_z",
            "alert_level", "alert_type", "hypothesis",
        ]
        # Convert NaN -> None for SQLite NULL preservation
        out_df = df[cols].copy()
        records = [
            tuple(None if (isinstance(v, float) and math.isnan(v)) else v for v in row)
            for row in out_df.itertuples(index=False, name=None)
        ]
        placeholders = ",".join(["?"] * len(cols))
        con.executemany(
            f"INSERT INTO daily_reconciliation ({','.join(cols)}) VALUES ({placeholders})",
            records,
        )

        duration = round(time.perf_counter() - t0, 3)
        finished = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        valid_rows = int((df["quality_status"] == "VALID_INPUT").sum())
        review_rows = int((df["quality_status"] == "REVIEW_DATA").sum())
        alert_rows = int((df["alert_level"] == "ALERT").sum())
        watch_rows = int((df["alert_level"] == "WATCH").sum())

        con.execute(
            """
            INSERT INTO pipeline_runs (
                run_id, started_at_utc, finished_at_utc, source_db,
                rows_processed, valid_rows, review_rows, alert_rows, watch_rows,
                duration_s, engine_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                started,
                finished,
                str(raw_db.name),
                len(df),
                valid_rows,
                review_rows,
                alert_rows,
                watch_rows,
                duration,
                ENGINE_VERSION,
            ),
        )
        con.commit()
    finally:
        con.close()

    return {
        "rows_processed": len(df),
        "valid_rows": valid_rows,
        "review_rows": review_rows,
        "alert_rows": alert_rows,
        "watch_rows": watch_rows,
        "duration_s": duration,
        "alert_types": df["alert_type"].value_counts().to_dict(),
    }


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--raw-db", type=Path, default=RAW_DB)
    p.add_argument("--analytics-db", type=Path, default=ANALYTICS_DB)
    args = p.parse_args()
    summary = run_pipeline(raw_db=args.raw_db, analytics_db=args.analytics_db)
    print("P1 Pipeline Summary:", summary)
