#!/usr/bin/env python3
"""Capture 4 crisp 1280x720 screenshots of the live Monigas Cloudflare app for README.md."""
from __future__ import annotations

from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "screenshots"
BASE = "https://monigas.alfonsocifuentes83.workers.dev/"


def capture() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="es-ES")
        page = context.new_page()

        # 1. Overview (KPIs + Priority Stations + Episodes)
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".kpi-strip")
        page.evaluate("window.scrollTo(0, 560)")
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT_DIR / "01_resumen_excepciones.png"))

        # 2. Tank E001-T1 (+8.400 L chart + source_ref movements)
        page.evaluate("window.scrollTo(0, 0)")
        page.get_by_role("button", name="Ver caso investigado (E001-T1)").click()
        page.wait_for_selector("svg[role='img']")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "02_caso_E001_T1.png"))

        # 3. Incidents + audit history + simulated comms
        page.get_by_role("button", name="Incidencias", exact=True).click()
        page.wait_for_selector("table.data-table tbody tr")
        page.evaluate("window.scrollTo(0, 390)")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "03_incidencias_d1.png"))

        # 4. Consolidated Report (13 regions)
        page.evaluate("window.scrollTo(0, 0)")
        page.get_by_role("button", name="Informes").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_DIR / "04_informe_13_regiones.png"))

        context.close()
        browser.close()

    for f in sorted(OUT_DIR.glob("*.png")):
        print(f"Captured {f.name} ({f.stat().st_size} bytes)")


if __name__ == "__main__":
    capture()
