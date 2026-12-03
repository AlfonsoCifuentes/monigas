#!/usr/bin/env python3
"""End-to-end API verification & 3-way Excel/Python/Cloudflare cross-check.

Requires local `npx wrangler dev --port 8787 --local` running.
"""
from __future__ import annotations

import json
import sqlite3
import urllib.request
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8787"
ANALYTICS_DB = ROOT / "database" / "monigas_analytics.sqlite"
EXCEL_XLSX = ROOT / "excel" / "Monigas_operativo.xlsx"
DIST_DIR = ROOT / "cloudflare" / "dist"


def get_json(path: str):
    with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=15) as r:
        assert r.status == 200, f"{path} returned {r.status}"
        return json.loads(r.read().decode("utf-8"))


def send_json(path: str, method: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def run_e2e():
    # 1. Meta & OpenAPI
    meta = get_json("/api/meta")
    assert meta["cutoff_date_utc"] == "2026-12-02"
    assert meta["synthetic"] == "true"
    openapi = get_json("/api/openapi.json")
    assert openapi["openapi"] == "3.1.0"
    assert "/overview" in openapi["paths"]

    # 2. Overview, stations, quality, equipment, reports
    ov = get_json("/api/overview?days=30")
    assert ov["kpi"]["total_tank_days"] == 5760  # 192 tanks * 30 days
    assert ov["equipment"]["total_equipment"] == 240

    st = get_json("/api/stations?days=30&page=1&pageSize=10")
    assert st["pagination"]["total"] == 48
    assert len(st["items"]) == 10

    st_det = get_json("/api/stations/E001?days=60")
    assert len(st_det["tanks"]) == 4

    q = get_json("/api/quality?page=1&pageSize=10")
    assert q["pagination"]["total"] > 0

    eq = get_json("/api/equipment")
    assert len(eq["equipment"]) == 240

    rep_c = get_json("/api/reports/consolidated?days=30")
    assert rep_c["summary"]["stations_count"] == 48
    rep_s = get_json("/api/reports/station/E001?days=30")
    assert len(rep_s["tanks"]) == 4

    # 3. CSV export
    with urllib.request.urlopen(f"{BASE_URL}/api/export/csv?scope=stations&days=30", timeout=15) as r:
        assert r.status == 200
        csv_text = r.read().decode("utf-8")
        assert "station_id,name,region" in csv_text
        assert len(csv_text.strip().splitlines()) == 49  # header + 48 stations

    # 4. 3-WAY EXACT CROSS-CHECK: Excel == Python SQLite == Cloudflare D1 API (E001-T1, 60 days)
    api_series = get_json("/api/tanks/E001-T1/series?days=60")["series"]
    api_by_date = {row["operational_date"]: row for row in api_series}

    con = sqlite3.connect(f"file:{ANALYTICS_DB.as_posix()}?mode=ro", uri=True)
    py_by_date = {
        r[0]: (r[1], r[2], r[3])
        for r in con.execute(
            "SELECT operational_date, quality_status, theoretical_l, deviation_l FROM daily_reconciliation WHERE tank_id='E001-T1' AND operational_date BETWEEN '2026-10-04' AND '2026-12-02'"
        ).fetchall()
    }
    con.close()

    wb = openpyxl.load_workbook(EXCEL_XLSX, data_only=True)
    ws = wb["Conciliacion"]
    matched = 0
    for r_i in range(2, ws.max_row + 1):
        tk = str(ws.cell(r_i, 3).value)
        if tk != "E001-T1":
            continue
        f_date = str(ws.cell(r_i, 1).value)[:10]
        xls_theo = ws.cell(r_i, 14).value
        xls_dev = ws.cell(r_i, 15).value
        py_q, py_theo, py_dev = py_by_date[f_date]
        api_row = api_by_date[f_date]
        assert api_row["quality_status"] == py_q
        if py_q == "VALID_INPUT":
            assert int(round(xls_theo)) == int(py_theo) == int(api_row["theoretical_l"])
            assert int(round(xls_dev)) == int(py_dev) == int(api_row["deviation_l"])
        else:
            assert api_row["deviation_l"] is None
        matched += 1
    assert matched == 60, f"Expected 60 matched days for E001-T1, got {matched}"

    # 5. Idempotent incident creation + PATCH audit history + comment + simulated comm
    payload = {
        "station_id": "E001",
        "tank_id": "E001-T1",
        "operational_date": "2026-11-15",
        "alert_type": "QA_E2E_TEST",
        "deviation_l": -150,
        "hypothesis": "Prueba E2E automatizada (no diagnostico de fuga).",
        "priority": "Media",
        "assignee": "QA Bot",
    }
    st1, r1 = send_json("/api/incidents", "POST", payload)
    assert st1 in (200, 201)
    inc_id = r1["incident"]["incident_id"]
    st2, r2 = send_json("/api/incidents", "POST", payload)
    assert st2 == 200 and r2["created"] is False and r2["incident"]["incident_id"] == inc_id

    st_p, r_p = send_json(f"/api/incidents/{inc_id}", "PATCH", {"status": "En investigacion", "priority": "Alta", "changedBy": "QA E2E"})
    assert st_p == 200 and r_p["incident"]["status"] == "En investigacion"

    st_c, _ = send_json(f"/api/incidents/{inc_id}/comments", "POST", {"author": "QA E2E", "body": "Nota de prueba E2E."})
    assert st_c == 201

    st_m, r_m = send_json(
        f"/api/incidents/{inc_id}/comms",
        "POST",
        {
            "recipient_type": "mantenimiento",
            "recipient_name": "Mant. Ficticio QA",
            "subject": "Verificacion QA",
            "body": "Mensaje simulado QA.",
        },
    )
    assert st_m == 201 and r_m["is_simulated"] == 1

    det = get_json(f"/api/incidents/{inc_id}")
    assert len(det["history"]) >= 2
    assert len(det["comments"]) >= 1
    assert len(det["simulatedComms"]) >= 1

    # 6. Anti-leakage check on built frontend dist bundle
    for fpath in DIST_DIR.rglob("*"):
        if fpath.is_file():
            txt = fpath.read_text(encoding="utf-8", errors="ignore").lower()
            assert "physical_daily" not in txt, f"Ground-truth reference found in {fpath}"
            assert "physical_loss_gradual" not in txt, f"Ground-truth label found in {fpath}"

    print(f"E2E_PASS: 3-way cross-check matched={matched}/60 days; all API, CSV, idempotency, persistence, and anti-leakage checks passed.")


if __name__ == "__main__":
    run_e2e()
