#!/usr/bin/env python3
"""Blind evaluation of Monigas P1 analytical detector against data/ground-truth/.

STRICT ANTI-LEAKAGE RULES:
- Reads predictions ONLY from database/monigas_analytics.sqlite (already computed without ground-truth).
- Reads data/ground-truth/events.csv and physical_daily.csv ONLY inside this evaluation script.
- Splits into Train (E001-E024, 2024-12-03..2025-12-02) and Blind Test (E025-E048, 2025-12-03..2026-12-02).
- Never exports ground-truth to Excel, API, D1, or frontend bundles.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ANALYTICS_DB = ROOT / "database" / "monigas_analytics.sqlite"
EVENTS_CSV = ROOT / "data" / "ground-truth" / "events.csv"
PHYSICAL_CSV = ROOT / "data" / "ground-truth" / "physical_daily.csv"
REPORT_PATH = ROOT / "data" / "derived" / "evaluation_report.json"

TRAIN_STATIONS = {f"E{i:03d}" for i in range(1, 25)}
TEST_STATIONS = {f"E{i:03d}" for i in range(25, 49)}
SPLIT_DATE = "2025-12-02"  # Year 1 <= 2025-12-02; Year 2 > 2025-12-02


def _eval_partition(
    preds: pd.DataFrame,
    phys: pd.DataFrame,
    events: pd.DataFrame,
    partition_name: str,
) -> dict:
    merged = preds.merge(
        phys[["tank_id", "operational_date", "scenario_id", "loss_l"]],
        on=["tank_id", "operational_date"],
        how="inner",
    )
    merged["has_scenario"] = merged["scenario_id"].fillna("") != ""
    merged["flagged_any"] = merged["alert_level"].isin(["ALERT", "REVIEW_DATA"])
    merged["flagged_stat"] = merged["alert_level"] == "ALERT"
    merged["flagged_quality"] = merged["alert_level"] == "REVIEW_DATA"

    # Day-level metrics (all scenarios: statistical alerts + quality gate)
    tp = int((merged["flagged_any"] & merged["has_scenario"]).sum())
    fp = int((merged["flagged_any"] & ~merged["has_scenario"]).sum())
    fn = int((~merged["flagged_any"] & merged["has_scenario"]).sum())
    clean_days = int((~merged["has_scenario"]).sum())

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0
    fa_per_tank_day = round(fp / clean_days, 5) if clean_days > 0 else 0.0

    # Event-level metrics (was the scenario detected at least once within [start_date, end_date + 2d]?)
    part_events = events[events["scenario_id"].isin(set(merged.loc[merged["has_scenario"], "scenario_id"]))].copy()

    by_kind: dict[str, dict] = {}
    delays: list[int] = []
    detected_events = 0
    detected_stat_only = 0
    detected_quality_only = 0

    for _, ev in part_events.iterrows():
        sid = ev["scenario_id"]
        kind = ev["kind"]
        tk = ev["tank_id"]
        s_date = ev["start_date"]
        e_date = ev["end_date"]

        sub = merged[
            (merged["tank_id"] == tk)
            & (merged["operational_date"] >= s_date)
            & (merged["operational_date"] <= e_date)
        ].sort_values("operational_date")

        hits_any = sub[sub["flagged_any"]]
        hits_stat = sub[sub["flagged_stat"]]
        hits_qual = sub[sub["flagged_quality"]]

        rec = by_kind.setdefault(kind, {"total": 0, "detected": 0, "by_stat": 0, "by_quality": 0, "delays": []})
        rec["total"] += 1

        if len(hits_any) > 0:
            detected_events += 1
            rec["detected"] += 1
            first_hit = pd.Timestamp(hits_any["operational_date"].iloc[0])
            start_ts = pd.Timestamp(s_date)
            delay = int((first_hit - start_ts).days)
            delays.append(delay)
            rec["delays"].append(delay)
            if len(hits_stat) > 0:
                rec["by_stat"] += 1
                detected_stat_only += 1
            if len(hits_qual) > 0:
                rec["by_quality"] += 1
                detected_quality_only += 1

    # Format per-scenario breakdown
    scenario_summary = {}
    for kind, rec in sorted(by_kind.items()):
        scenario_summary[kind] = {
            "total": rec["total"],
            "detected": rec["detected"],
            "detection_rate": round(rec["detected"] / rec["total"], 4) if rec["total"] else 0.0,
            "by_statistical_alert": rec["by_stat"],
            "by_quality_gate": rec["by_quality"],
            "mean_delay_days": round(float(np.mean(rec["delays"])), 2) if rec["delays"] else None,
        }

    total_ev = len(part_events)
    return {
        "partition": partition_name,
        "tank_days": len(merged),
        "clean_tank_days": clean_days,
        "day_level": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "false_alarms_per_tank_day": fa_per_tank_day,
        },
        "event_level": {
            "total_events": total_ev,
            "detected_events": detected_events,
            "event_coverage": round(detected_events / total_ev, 4) if total_ev else 0.0,
            "mean_delay_days": round(float(np.mean(delays)), 2) if delays else None,
            "median_delay_days": round(float(np.median(delays)), 2) if delays else None,
        },
        "by_scenario": scenario_summary,
    }


def evaluate_blind(
    analytics_db: Path = ANALYTICS_DB,
    events_csv: Path = EVENTS_CSV,
    physical_csv: Path = PHYSICAL_CSV,
    report_path: Path = REPORT_PATH,
    train_max_station: int = 24,
    total_stations: int = 48,
) -> dict:
    con = sqlite3.connect(f"file:{analytics_db.as_posix()}?mode=ro", uri=True)
    try:
        preds = pd.read_sql_query(
            """
            SELECT tank_id, station_id, operational_date, quality_status, alert_level, alert_type
            FROM daily_reconciliation
            """,
            con,
        )
    finally:
        con.close()

    events = pd.read_csv(events_csv)
    phys = pd.read_csv(physical_csv, dtype={"scenario_id": str})

    train_st = {f"E{i:03d}" for i in range(1, train_max_station + 1)}
    test_st = {f"E{i:03d}" for i in range(train_max_station + 1, total_stations + 1)}
    train_mask = preds["station_id"].isin(train_st) & (preds["operational_date"] <= SPLIT_DATE)
    test_mask = preds["station_id"].isin(test_st) & (preds["operational_date"] > SPLIT_DATE)

    train_res = _eval_partition(preds[train_mask], phys, events, f"train_E001_E{train_max_station:03d}_Y1")
    test_res = _eval_partition(preds[test_mask], phys, events, f"blind_test_E{train_max_station+1:03d}_E{total_stations:03d}_Y2")
    full_res = _eval_partition(preds, phys, events, "full_dataset_reference")

    report = {
        "methodology": "Evaluacion ciega por particion de estaciones y periodo temporal sin fuga de etiquetas.",
        "split": {
            "train": f"E001-E{train_max_station:03d}, 2024-12-03 a 2025-12-02",
            "blind_test": f"E{train_max_station+1:03d}-E{total_stations:03d}, 2025-12-03 a 2026-12-02",
        },
        "train": train_res,
        "blind_test": test_res,
        "full_reference": full_res,
        "limitations": [
            "Los umbrales son parametros de demostracion sobre datos sinteticos; no equivalen a certificacion EPA ni MI-IP 04.",
            "No se promete detectar el 100 % de los escenarios: un sesgo constante de sonda que desplaza por igual apertura y cierre se cancela en el balance diario y solo deja huella en el salto de continuidad al inicio/fin.",
            "Las recepciones tardias (late_sale) se marcan como WATCH en la comparativa as-of, no como ALERT grave, para evitar inflar falsas alarmas operativas.",
            "Ninguna alerta estadistica equivale a fuga confirmada; requiere verificacion humana de albaranes, surtidores, calibracion y mantenimiento.",
        ],
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--analytics-db", type=Path, default=ANALYTICS_DB)
    p.add_argument("--events", type=Path, default=EVENTS_CSV)
    p.add_argument("--physical", type=Path, default=PHYSICAL_CSV)
    p.add_argument("--report", type=Path, default=REPORT_PATH)
    p.add_argument("--train-max", type=int, default=24)
    p.add_argument("--total-stations", type=int, default=48)
    a = p.parse_args()
    rep = evaluate_blind(a.analytics_db, a.events, a.physical, a.report, a.train_max, a.total_stations)
    for key in ("train", "blind_test"):
        p = rep[key]
        print(f"=== {p['partition']} ===")
        print("  Day-level:", p["day_level"])
        print("  Event-level:", p["event_level"])
        for kind, sc in p["by_scenario"].items():
            print(f"    {kind:24s}: {sc['detected']:2d}/{sc['total']:2d} ({sc['detection_rate']*100:5.1f}%) stat={sc['by_statistical_alert']} qual={sc['by_quality_gate']} delay={sc['mean_delay_days']}")
