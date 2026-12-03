"""Comprehensive unit & integration tests for Monigas P0/P1 engine and cross-layer consistency."""
from __future__ import annotations

import csv
import math
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import openpyxl
import pandas as pd
import pytest

from analytics.engine import (
    ANALYTICS_DB,
    DetectorParams,
    _eval_quality_and_balances,
    _run_per_tank_detector,
)
from analytics.reconcile import reconcile

FIXTURES_CSV = ROOT / "data" / "fixtures" / "reconciliation_cases.csv"
EXCEL_XLSX = ROOT / "excel" / "Monigas_operativo.xlsx"


def _make_row(**overrides) -> dict:
    base = {
        "operational_date": "2026-01-01",
        "station_id": "E001",
        "tank_id": "E001-T1",
        "product_id": "G95",
        "capacity_l": 30000,
        "nominal_sales_l_day": 2000,
        "equipment_status": "online",
        "opening_l": 15000.0,
        "measured_l": 13000.0,
        "opening_count": 1,
        "closing_count": 1,
        "temperature_c": 15.0,
        "sales_l": 2000.0,
        "sales_count": 6,
        "sales_unique": 6,
        "date_errors": 0,
        "late_sales_count": 0,
        "asof_sales_l": 2000.0,
        "deliveries_l": 0,
        "delivery_count": 0,
        "delivery_unique": 0,
        "late_deliveries_count": 0,
        "asof_deliveries_l": 0,
        "adjustments_l": 0,
    }
    base.update(overrides)
    return base


def test_fixtures_exact_match():
    with FIXTURES_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            num = lambda k: float(r[k]) if r[k] else None
            actual = reconcile(
                *(num(k) for k in ["opening_l", "deliveries_l", "sales_l", "adjustments_l", "measured_l"]),
                quality=r["quality_status"],
            )
            expected = [num(k) for k in ["expected_theoretical_l", "expected_deviation_l", "expected_deviation_pct"]]
            for a, e in zip(actual, expected):
                if e is None:
                    assert a is None, f"Case {r['case_id']} expected None, got {a}"
                else:
                    assert math.isclose(a, e, abs_tol=1e-10), f"Case {r['case_id']} mismatch: {a} vs {e}"


def test_null_never_converted_to_zero():
    df = pd.DataFrame([_make_row(measured_l=float("nan"), closing_count=0)])
    out = _eval_quality_and_balances(df)
    assert out.loc[0, "quality_status"] == "REVIEW_DATA"
    assert pd.isna(out.loc[0, "theoretical_l"])
    assert pd.isna(out.loc[0, "deviation_l"])
    assert pd.isna(out.loc[0, "deviation_pct"])


def test_zero_theoretical_no_div_zero():
    df = pd.DataFrame([_make_row(opening_l=1000.0, sales_l=1000.0, measured_l=0.0, asof_sales_l=1000.0)])
    out = _eval_quality_and_balances(df)
    assert out.loc[0, "quality_status"] == "VALID_INPUT"
    assert out.loc[0, "theoretical_l"] == 0.0
    assert out.loc[0, "deviation_l"] == 0.0
    assert pd.isna(out.loc[0, "deviation_pct"])


def test_duplicate_source_ref_and_date_error_blocked():
    rows = [
        _make_row(operational_date="2026-01-01", sales_count=7, sales_unique=6),
        _make_row(operational_date="2026-01-02", delivery_count=2, delivery_unique=1),
        _make_row(operational_date="2026-01-03", date_errors=1),
        _make_row(operational_date="2026-01-04", measured_l=45000.0),  # > capacity 30000
        _make_row(operational_date="2026-01-05", equipment_status="offline"),
    ]
    out = _eval_quality_and_balances(pd.DataFrame(rows))
    assert list(out["quality_status"]) == ["REVIEW_DATA"] * 5
    assert out["deviation_l"].isna().all()
    assert "ventas_duplicadas" in out.loc[0, "quality_reasons"]
    assert "recepciones_duplicadas" in out.loc[1, "quality_reasons"]
    assert "fecha_operativa_incoherente" in out.loc[2, "quality_reasons"]
    assert "lectura_fuera_de_rango" in out.loc[3, "quality_reasons"]
    assert "equipo_offline" in out.loc[4, "quality_reasons"]


def test_late_arrival_asof_difference():
    # Final sales=2000 -> dev=0; as-of sales=1600 -> asof_theo=13400 -> asof_dev=-400 -> late_impact=+400
    df = pd.DataFrame([_make_row(late_sales_count=1, asof_sales_l=1600.0)])
    out = _eval_quality_and_balances(df)
    out = _run_per_tank_detector(out, DetectorParams())
    assert out.loc[0, "deviation_l"] == 0.0
    assert out.loc[0, "asof_deviation_l"] == -400.0
    assert out.loc[0, "late_impact_l"] == 400.0
    assert out.loc[0, "alert_type"] == "LATE_DATA_ARRIVAL"


def test_frozen_sensor_and_continuity_shift_detected():
    rows = []
    stock = 26000.0
    for day in range(1, 15):
        d_str = f"2026-01-{day:02d}"
        op = stock
        if day == 10:
            # Frozen sensor: measured == opening despite 1000 L sales
            meas = op
        elif day == 12:
            # Continuity shift: opening jumps by +250 L vs previous closing, then normal daily balance
            op = stock + 250.0
            meas = op - 1000.0
        else:
            meas = op - 1000.0
        rows.append(_make_row(operational_date=d_str, opening_l=op, measured_l=meas, sales_l=1000.0, asof_sales_l=1000.0))
        stock = meas
    out = _run_per_tank_detector(_eval_quality_and_balances(pd.DataFrame(rows)), DetectorParams())
    assert out.loc[9, "alert_type"] == "FROZEN_SENSOR"
    assert out.loc[11, "alert_type"] == "CONTINUITY_SHIFT"


def test_sustained_gradual_loss_caught_by_cusum_without_leak_diagnosis():
    rows = []
    stock = 25000.0
    for day in range(1, 35):
        d_str = f"2026-01-{day:02d}" if day <= 31 else f"2026-02-{day - 31:02d}"
        loss = 45.0 if day >= 16 else 0.0
        op = stock
        meas = op - 1000.0 - loss
        rows.append(_make_row(operational_date=d_str, opening_l=op, measured_l=meas, sales_l=1000.0, asof_sales_l=1000.0))
        stock = meas
    out = _run_per_tank_detector(_eval_quality_and_balances(pd.DataFrame(rows)), DetectorParams())
    post = out.iloc[15:]
    assert (post["alert_level"] == "ALERT").any(), "Expected CUSUM/EWMA to flag sustained gradual deficit"
    # Verify NO hypothesis ever diagnoses confirmed leak
    for h in out["hypothesis"]:
        assert "fuga confirmada" not in h.lower()


@pytest.mark.skipif(not ANALYTICS_DB.exists(), reason="monigas_analytics.sqlite not built yet")
def test_analytics_db_integrity_and_no_ground_truth():
    con = sqlite3.connect(f"file:{ANALYTICS_DB.as_posix()}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "daily_reconciliation" in tables
        assert "events" not in tables
        assert "physical_daily" not in tables
        total = con.execute("SELECT COUNT(*) FROM daily_reconciliation").fetchone()[0]
        assert total == 140160
        bad = con.execute(
            "SELECT COUNT(*) FROM daily_reconciliation WHERE quality_status='REVIEW_DATA' AND deviation_l IS NOT NULL"
        ).fetchone()[0]
        assert bad == 0
    finally:
        con.close()


@pytest.mark.skipif(
    not (ANALYTICS_DB.exists() and EXCEL_XLSX.exists()),
    reason="Both monigas_analytics.sqlite and Monigas_operativo.xlsx required",
)
def test_cross_check_excel_matches_python_engine():
    wb = openpyxl.load_workbook(EXCEL_XLSX, data_only=True)
    ws = wb["Conciliacion"]
    con = sqlite3.connect(f"file:{ANALYTICS_DB.as_posix()}?mode=ro", uri=True)
    try:
        checked = 0
        for r in range(2, min(122, ws.max_row + 1)):
            f_date = str(ws.cell(r, 1).value)[:10]
            tk = str(ws.cell(r, 3).value)
            xls_theo = ws.cell(r, 14).value
            xls_dev = ws.cell(r, 15).value
            row = con.execute(
                "SELECT quality_status, theoretical_l, deviation_l FROM daily_reconciliation WHERE tank_id=? AND operational_date=?",
                (tk, f_date),
            ).fetchone()
            assert row is not None, f"Missing {tk} {f_date} in analytics DB"
            q_st, py_theo, py_dev = row
            if q_st == "REVIEW_DATA":
                assert xls_theo in (None, "")
                assert xls_dev in (None, "")
            else:
                assert int(round(xls_theo)) == int(py_theo)
                assert int(round(xls_dev)) == int(py_dev)
            checked += 1
        assert checked == 120
    finally:
        con.close()
