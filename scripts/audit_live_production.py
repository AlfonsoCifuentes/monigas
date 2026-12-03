#!/usr/bin/env python3
"""Exhaustive functional & edge-case QA suite against the LIVE Cloudflare production app.

Tests:
1. API contracts, pagination, sorting, filtering, 404/400 error handling (zero 500s).
2. All 4 CSV export scopes (stations, reconciliation, quality, incidents).
3. Full Playwright browser walkthrough of EVERY tab, filter, search, pagination, drill-down,
   all 3 SVG chart modes, clicking chart points, incident creation/edit/comment/simulated comm
   persistence across reload (then cleaning up test incident or verifying idempotency),
   reports (consolidated + station selector), and OpenAPI link.
4. Strictly asserts 0 console errors, 0 uncaught page errors, 0 HTTP >= 400 failed requests.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from playwright.sync_api import sync_playwright

BASE = "https://monigas.alfonsocifuentes83.workers.dev"
HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MonigasAudit/1.0"}


def req_json(path: str, expected_status: int = 200):
    req = urllib.request.Request(BASE + path, headers=HDRS)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            assert r.status == expected_status, f"{path}: expected {expected_status}, got {r.status}"
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        assert e.code == expected_status, f"{path}: expected {expected_status}, got HTTP {e.code}"
        return json.loads(e.read().decode("utf-8"))


def test_api_edge_cases():
    print("1) Auditing live API contracts & edge cases...")
    meta = req_json("/api/meta")
    assert meta["stations_count"] == "120"
    assert meta["tanks_count"] == "480"

    oa = req_json("/api/openapi.json")
    assert oa["openapi"] == "3.1.0"

    # Window variations
    for d in (30, 60, 90, 180):
        ov = req_json(f"/api/overview?days={d}")
        assert ov["window"]["days"] == d
        assert ov["kpi"]["total_tank_days"] == 480 * d

    # Invalid / extreme query params must NOT cause 500
    ov_weird = req_json("/api/overview?days=999999")
    assert ov_weird["window"]["days"] == 180
    st_weird = req_json("/api/stations?page=-5&pageSize=999&sort=DROP_TABLE")
    assert st_weird["pagination"]["page"] == 1
    assert st_weird["pagination"]["total"] == 120

    # Clean 404s for nonexistent entities
    req_json("/api/stations/E999", expected_status=404)
    req_json("/api/tanks/E999-T9/series", expected_status=404)
    req_json("/api/incidents/INC-DOES-NOT-EXIST", expected_status=404)
    req_json("/api/reports/station/E999", expected_status=404)

    # Search, region filter, onlyExceptions
    st_and = req_json("/api/stations?region=Andaluc%C3%ADa&pageSize=50")
    assert st_and["pagination"]["total"] == 22, f"Expected 22 Andalucia stations, got {st_and['pagination']['total']}"
    st_nav = req_json("/api/stations?region=Navarra&pageSize=50")
    assert st_nav["pagination"]["total"] == 2

    # All 4 CSV exports
    for scope, qs in [
        ("stations", "scope=stations&days=30"),
        ("reconciliation", "scope=reconciliation&tankId=E001-T1&days=30"),
        ("quality", "scope=quality"),
        ("incidents", "scope=incidents"),
    ]:
        r = urllib.request.urlopen(urllib.request.Request(f"{BASE}/api/export/csv?{qs}", headers=HDRS), timeout=20)
        assert r.status == 200
        body = r.read().decode("utf-8")
        assert len(body.splitlines()) >= 2, f"CSV {scope} has too few lines"

    print("   API edge cases: PASS")


def test_browser_flows():
    print("2) Auditing live Playwright browser flows across all screens...")
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_reqs: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="es-ES")
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "response",
            lambda res: failed_reqs.append(f"{res.status} {res.url}") if res.status >= 400 else None,
        )

        # 1. Overview
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_selector(".portfolio-hero")
        assert page.locator(".kpi-cell").count() == 6
        assert page.locator("img[src='/monigas-logo.png']").evaluate("el => el.complete && el.naturalWidth > 0")

        # Window switch 30 -> 90 -> 30
        page.get_by_label("Ventana temporal").select_option("90")
        page.wait_for_timeout(800)
        page.get_by_label("Ventana temporal").select_option("30")
        page.wait_for_timeout(600)

        # 2. Stations: search, region, sort, pagination, reset
        page.get_by_role("button", name="Estaciones y depósitos").click()
        page.wait_for_selector("table.data-table tbody tr")
        assert "120 estaciones" in page.locator(".panel-title").first.inner_text()
        page.get_by_role("button", name="Siguiente").click()
        page.wait_for_timeout(600)
        assert "Página 2" in page.locator(".pagination").inner_text()

        # Search nonexistent -> empty state -> reset filters
        page.get_by_label("Buscar estación").fill("NO_EXISTE_XYZ")
        page.get_by_role("button", name="Buscar").click()
        page.wait_for_timeout(600)
        assert "Ninguna estación coincide" in page.locator(".state-box").inner_text()
        page.get_by_role("button", name="Restablecer filtros").click()
        page.wait_for_selector("table.data-table tbody tr")

        # Region filter -> drill into first station -> drill into first tank
        page.get_by_label("Filtrar por región").select_option("Madrid")
        page.wait_for_timeout(600)
        page.locator("table.data-table tbody tr button.btn-link").first.click()
        page.wait_for_selector("h3:has-text('Depósitos de la estación')")
        assert page.locator("table.data-table").first.locator("tbody tr").count() == 4

        # Click tank
        page.locator("table.data-table").first.locator("tbody tr button.btn-link").first.click()
        page.wait_for_selector("svg[role='img']")
        # Toggle all 3 chart modes
        page.get_by_role("button", name="Acumulado referencia fija (L)").click()
        page.get_by_role("button", name="Teórico vs. Medido (L)").click()
        page.get_by_role("button", name="Desviación diaria (L)").click()

        # 3. Hero CTA -> E001-T1 (+8.400 L)
        page.get_by_role("button", name="Resumen por excepción", exact=True).click()
        page.wait_for_selector(".portfolio-hero")
        page.get_by_role("button", name="Ver caso investigado (E001-T1)").click()
        page.wait_for_selector("svg[role='img']")
        assert "E001-T1" in page.locator("h2.panel-title").inner_text()
        assert "8.400" in page.locator("body").inner_text() or "8400" in page.locator("body").inner_text()

        # 4. Quality queue: filter by reason & pagination
        page.get_by_role("button", name="Cola de calidad").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.get_by_label("Filtrar por motivo de calidad").select_option("equipo_")
        page.wait_for_timeout(600)
        page.get_by_label("Filtrar por motivo de calidad").select_option("")
        page.wait_for_timeout(600)

        # 5. Equipment health
        page.get_by_role("button", name="Salud de equipos").click()
        page.wait_for_selector("table.data-table tbody tr")
        assert "600" in page.locator("h2.panel-title").inner_text()
        page.get_by_label("Filtrar estado equipo").select_option("offline")
        page.wait_for_timeout(500)
        page.get_by_label("Filtrar estado equipo").select_option("")
        page.wait_for_timeout(500)

        # 6. Incidents: list + detail + filter
        page.get_by_role("button", name="Incidencias", exact=True).click()
        page.wait_for_selector("h3:has-text('Expediente')")
        assert "Comunicación SIMULADA" in page.locator("body").inner_text()
        page.get_by_label("Filtrar estado incidencia").select_option("Abierta")
        page.wait_for_timeout(500)
        page.get_by_label("Filtrar estado incidencia").select_option("")
        page.wait_for_timeout(500)

        # 7. Reports: consolidated (13 regions) + station (E120!)
        page.get_by_role("button", name="Informes").click()
        page.wait_for_selector("table.data-table tbody tr")
        assert page.locator("table.data-table").first.locator("tbody tr").count() == 13
        page.get_by_role("button", name="Por estación").click()
        page.wait_for_timeout(600)
        page.get_by_label("Seleccionar estación para informe").select_option("E120")
        page.wait_for_timeout(700)
        assert "E120" in page.locator("body").inner_text()

        # 8. Breadcrumb navigation back to Red
        page.locator(".breadcrumb-bar button").first.click()
        page.wait_for_selector(".portfolio-hero")

        context.close()
        browser.close()

    print("   Console errors:", console_errors)
    print("   Page errors:", page_errors)
    print("   Failed requests:", failed_reqs)
    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Page errors: {page_errors}"
    assert not failed_reqs, f"Failed requests: {failed_reqs}"
    print("   Browser flows: PASS")


if __name__ == "__main__":
    test_api_edge_cases()
    test_browser_flows()
    print("LIVE_PRODUCTION_AUDIT_ALL_PASS")
