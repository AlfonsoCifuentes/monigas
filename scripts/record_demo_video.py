#!/usr/bin/env python3
"""Record a crisp 1280x720 silent product demo video of Monigas for voiceover narration.

Outputs:
- portfolio/monigas_demo.mp4 (H.264, 1280x720, 30fps, yuv420p, ready for LinkedIn/portfolio)
- Prints exact scene timestamps so portfolio/GUION_VIDEO_90S.md matches second-by-second.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TMP_DIR = ROOT / "data" / "derived" / "video_tmp"
OUT_MP4 = ROOT / "portfolio" / "monigas_demo.mp4"
LOGO_PNG = ROOT / "portfolio" / "monigas_logo.png"
APP_URL = "https://monigas.alfonsocifuentes83.workers.dev/"


def smooth_scroll(page, target_y: int, steps: int = 24, delay_ms: int = 35) -> None:
    cur_y = page.evaluate("() => window.scrollY")
    for i in range(1, steps + 1):
        y = int(cur_y + (target_y - cur_y) * (i / steps))
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(delay_ms)


def build_outro_card(out_png: Path) -> None:
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (10, 24, 40))
    draw = ImageDraw.Draw(img)

    # Subtle top accent bar (logo teal)
    draw.rectangle([(0, 0), (w, 6)], fill=(13, 116, 137))

    # White rounded-like pill container for logo so navy wordmark is razor sharp
    logo = Image.open(LOGO_PNG).convert("RGBA")
    logo_h = 68
    logo_w = int(logo.width * (logo_h / logo.height))
    logo = logo.resize((logo_w, logo_h), Image.Resampling.LANCZOS)
    pad_x, pad_y = 28, 16
    box_w, box_h = logo_w + pad_x * 2, logo_h + pad_y * 2
    box_x, box_y = (w - box_w) // 2, 72
    draw.rounded_rectangle([(box_x, box_y), (box_x + box_w, box_y + box_h)], radius=8, fill=(255, 255, 255))
    img.paste(logo, (box_x + pad_x, box_y + pad_y), logo)

    def load_font(size: int, bold: bool = False):
        candidates = (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
        )
        for p in candidates:
            if Path(p).exists():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()

    f_title = load_font(34, bold=True)
    f_sub = load_font(22, bold=False)
    f_card_h = load_font(20, bold=True)
    f_card_b = load_font(17, bold=False)
    f_url = load_font(22, bold=True)
    f_small = load_font(15, bold=False)

    title = "Monitorización y conciliación de inventarios de combustible"
    tb = draw.textbbox((0, 0), title, font=f_title)
    draw.text(((w - (tb[2] - tb[0])) // 2, 200), title, fill=(255, 255, 255), font=f_title)

    sub = "Proyecto de portfolio técnico · Alfonso Cifuentes Alonso"
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((w - (sb[2] - sb[0])) // 2, 248), sub, fill=(148, 163, 184), font=f_sub)

    # 3 pillar boxes (clean, flat, zero gradients)
    pillars = [
        ("P0 · Excel y VBA", "Libro operativo en Excel COM\n7 hojas · 0 errores de fórmula\n5 módulos VBA + PDF real"),
        ("P1 · Python y SQLite", "120 estaciones · 5,04 M registros\nMAD / EWMA / CUSUM ciego\n83,6 % precisión · 0,0013 FA/d"),
        ("P2 · Cloudflare Native", "Workers + D1 (SQLite WEUR)\nOpenAPI 3.1 + React / Vite\nIncidencias e informes PDF/CSV"),
    ]
    card_w, card_h = 350, 148
    gap = 32
    start_x = (w - (card_w * 3 + gap * 2)) // 2
    card_y = 315
    for idx, (head, body) in enumerate(pillars):
        cx = start_x + idx * (card_w + gap)
        draw.rounded_rectangle(
            [(cx, card_y), (cx + card_w, card_y + card_h)],
            radius=6,
            fill=(17, 36, 58),
            outline=(38, 69, 102),
            width=1,
        )
        draw.text((cx + 20, card_y + 18), head, fill=(94, 234, 212), font=f_card_h)
        draw.multiline_text((cx + 20, card_y + 54), body, fill=(226, 232, 240), font=f_card_b, spacing=6)

    urls = [
        "Demo en vivo:  https://monigas.alfonsocifuentes83.workers.dev",
        "Código fuente: https://github.com/AlfonsoCifuentes/monigas",
    ]
    for idx, u in enumerate(urls):
        ub = draw.textbbox((0, 0), u, font=f_url)
        draw.text(((w - (ub[2] - ub[0])) // 2, 515 + idx * 38), u, fill=(255, 255, 255), font=f_url)

    foot = "Dataset 100 % sintético (UTC) · Sin relación comercial · Ninguna desviación equivale a fuga confirmada"
    fb = draw.textbbox((0, 0), foot, font=f_small)
    draw.text(((w - (fb[2] - fb[0])) // 2, 650), foot, fill=(148, 163, 184), font=f_small)

    img.save(out_png)


def record_tour() -> tuple[Path, list[tuple[float, str]]]:
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    marks: list[tuple[float, str]] = []
    t0 = time.perf_counter()

    def mark(label: str) -> None:
        marks.append((round(time.perf_counter() - t0, 1), label))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(TMP_DIR),
            record_video_size={"width": 1280, "height": 720},
            locale="es-ES",
        )
        page = context.new_page()

        # Scene 1: Hero & Overview
        page.goto(APP_URL, wait_until="networkidle")
        page.wait_for_selector(".portfolio-hero")
        t0 = time.perf_counter()
        mark("01_hero_portada")
        page.wait_for_timeout(4500)

        mark("02_kpis_y_episodios")
        smooth_scroll(page, 640, steps=26, delay_ms=35)
        page.wait_for_timeout(4000)
        smooth_scroll(page, 1180, steps=22, delay_ms=35)
        page.wait_for_timeout(3500)

        # Scene 2: 120 Stations & Regional Filter
        smooth_scroll(page, 0, steps=10, delay_ms=20)
        mark("03_red_120_estaciones")
        page.get_by_role("button", name="Estaciones y depósitos").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(3000)
        page.get_by_label("Filtrar por región").select_option("Andalucía")
        page.wait_for_timeout(2500)
        page.get_by_label("Filtrar por región").select_option("")
        page.get_by_label("Solo con excepciones").check()
        page.wait_for_timeout(3000)

        # Scene 3: Investigated case E001-T1 (+8.400 L on 2026-11-06)
        mark("04_caso_E001_T1_grafico")
        page.get_by_role("button", name="Resumen por excepción", exact=True).click()
        page.wait_for_selector(".portfolio-hero")
        page.wait_for_timeout(700)
        page.get_by_role("button", name="Ver caso investigado (E001-T1)").click()
        page.wait_for_selector("svg[role='img']")
        page.wait_for_timeout(3500)

        page.get_by_role("button", name="Acumulado referencia fija (L)").click()
        page.wait_for_timeout(2500)
        page.get_by_role("button", name="Teórico vs. Medido (L)").click()
        page.wait_for_timeout(2500)
        page.get_by_role("button", name="Desviación diaria (L)").click()
        page.wait_for_timeout(1200)

        mark("05_movimientos_source_ref_y_tabla")
        smooth_scroll(page, 470, steps=20, delay_ms=35)
        page.wait_for_timeout(3500)
        smooth_scroll(page, 920, steps=20, delay_ms=35)
        page.wait_for_timeout(3000)

        # Scene 4: Quality Gate & Equipment Health
        smooth_scroll(page, 0, steps=10, delay_ms=20)
        mark("06_cola_calidad_y_equipos")
        page.get_by_role("button", name="Cola de calidad").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(4000)

        page.get_by_role("button", name="Salud de equipos").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(3500)

        # Scene 5: Incidents, Audit History & Simulated Comms
        mark("07_incidencias_y_avisos_simulados")
        page.get_by_role("button", name="Incidencias", exact=True).click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(2500)
        smooth_scroll(page, 460, steps=22, delay_ms=35)
        page.wait_for_timeout(4000)
        smooth_scroll(page, 820, steps=18, delay_ms=35)
        page.wait_for_timeout(3500)

        # Scene 6: Reports (13 Regions Consolidated + Station)
        smooth_scroll(page, 0, steps=10, delay_ms=20)
        mark("08_informes_13_regiones")
        page.get_by_role("button", name="Informes").click()
        page.wait_for_selector("table.data-table tbody tr")
        page.wait_for_timeout(3500)
        smooth_scroll(page, 420, steps=18, delay_ms=35)
        page.wait_for_timeout(3500)
        smooth_scroll(page, 0, steps=10, delay_ms=20)
        page.get_by_role("button", name="Por estación").click()
        page.wait_for_timeout(3500)

        mark("09_fin_grabacion_app")
        video_path = Path(page.video.path())
        context.close()
        browser.close()

    return video_path, marks


def assemble_mp4(raw_webm: Path, marks: list[tuple[float, str]]) -> float:
    outro_png = TMP_DIR / "outro.png"
    build_outro_card(outro_png)

    # Convert recorded webm to clean 30fps mp4 and append 7s outro card with crossfade/concat
    app_mp4 = TMP_DIR / "app.mp4"
    outro_mp4 = TMP_DIR / "outro.mp4"

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_webm),
            "-vf", "scale=1280:720:flags=lanczos,fps=30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", str(app_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-loop", "1", "-t", "7", "-i", str(outro_png),
            "-vf", "fps=30,fade=t=in:st=0:d=0.5,fade=t=out:st=6.3:d=0.7",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", str(outro_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    concat_list = TMP_DIR / "concat.txt"
    concat_list.write_text(f"file '{app_mp4.as_posix()}'\nfile '{outro_mp4.as_posix()}'\n", encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Probe final duration
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(OUT_MP4)],
        capture_output=True,
        text=True,
        check=True,
    )
    return round(float(probe.stdout.strip()), 1)


if __name__ == "__main__":
    raw_webm, marks = record_tour()
    dur = assemble_mp4(raw_webm, marks)
    print(f"VIDEO_CREATED: {OUT_MP4} ({round(OUT_MP4.stat().st_size / (1024*1024), 2)} MB, {dur}s)")
    print("SCENE_TIMESTAMPS:")
    for ts, lbl in marks:
        print(f"  {ts:5.1f}s -> {lbl}")
