#!/usr/bin/env python3
"""Build frame-accurate voiced demo video (portfolio/monigas_demo_final.mp4).

Synchronizes portfolio/MONIGAS_01.wav .. MONIGAS_09.wav with 9 corresponding live
browser scenes (from https://monigas.alfonsocifuentes83.workers.dev/) + outro card.
Normalizes voice loudness (-16 LUFS, AAC 192 kbps, 48 kHz) and encodes 1280x720 30fps H.264.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.record_demo_video import APP_URL, build_outro_card, smooth_scroll

ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO_DIR = ROOT / "portfolio"
TMP_DIR = ROOT / "data" / "derived" / "video_tmp" / "voiced"
OUT_MP4 = PORTFOLIO_DIR / "monigas_demo_final.mp4"
GAP_S = 0.35


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def wait_until(t_start: float, target_sec: float, page) -> None:
    rem = target_sec - (time.perf_counter() - t_start)
    if rem > 0.05:
        page.wait_for_timeout(int(rem * 1000))


def record_synced_app(audio_durs: list[float]) -> tuple[Path, list[tuple[float, float]]]:
    """Record scenes 1..8 continuously in Playwright, returning exact (start, end) marks."""
    rec_dir = TMP_DIR / "rec"
    rec_dir.mkdir(parents=True, exist_ok=True)
    spans: list[tuple[float, float]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(rec_dir),
            record_video_size={"width": 1280, "height": 720},
            locale="es-ES",
        )
        page = context.new_page()
        page.goto(APP_URL, wait_until="networkidle")
        page.wait_for_selector(".portfolio-hero")
        page.wait_for_timeout(400)

        t_zero = time.perf_counter()

        def run_scene(idx: int, action) -> None:
            s_start = time.perf_counter() - t_zero
            t_s = time.perf_counter()
            target = audio_durs[idx] + GAP_S
            action(t_s, target)
            wait_until(t_s, target, page)
            s_end = time.perf_counter() - t_zero
            spans.append((s_start, s_end))

        # Scene 1 (MONIGAS_01): Hero & portada
        def sc1(ts, target):
            page.wait_for_timeout(int(min(4500, target * 500)))
            smooth_scroll(page, 120, steps=16, delay_ms=40)

        run_scene(0, sc1)

        # Scene 2 (MONIGAS_02): KPIs, estaciones prioritarias y episodios agrupados
        def sc2(ts, target):
            smooth_scroll(page, 640, steps=24, delay_ms=35)
            page.wait_for_timeout(3200)
            smooth_scroll(page, 1220, steps=24, delay_ms=35)

        run_scene(1, sc2)

        # Scene 3 (MONIGAS_03): Red de 120 estaciones en 13 regiones
        def sc3(ts, target):
            smooth_scroll(page, 0, steps=8, delay_ms=20)
            page.get_by_role("button", name="Estaciones y depósitos").click()
            page.wait_for_selector("table.data-table tbody tr")
            page.wait_for_timeout(2800)
            page.get_by_label("Filtrar por región").select_option("Andalucía")
            page.wait_for_timeout(2600)
            page.get_by_label("Filtrar por región").select_option("")
            page.get_by_label("Solo con excepciones").check()

        run_scene(2, sc3)

        # Scene 4 (MONIGAS_04): Caso investigado E001-T1 (+8.400 L) y gráficos técnicos
        def sc4(ts, target):
            page.get_by_role("button", name="Resumen por excepción", exact=True).click()
            page.wait_for_selector(".portfolio-hero")
            page.wait_for_timeout(600)
            page.get_by_role("button", name="Ver caso investigado (E001-T1)").click()
            page.wait_for_selector("svg[role='img']")
            page.wait_for_timeout(3800)
            page.get_by_role("button", name="Acumulado referencia fija (L)").click()
            page.wait_for_timeout(3000)
            page.get_by_role("button", name="Teórico vs. Medido (L)").click()
            page.wait_for_timeout(2600)
            page.get_by_role("button", name="Desviación diaria (L)").click()

        run_scene(3, sc4)

        # Scene 5 (MONIGAS_05): Movimientos source_ref y tabla de conciliación diaria
        def sc5(ts, target):
            smooth_scroll(page, 470, steps=20, delay_ms=35)
            page.wait_for_timeout(3500)
            smooth_scroll(page, 930, steps=20, delay_ms=35)

        run_scene(4, sc5)

        # Scene 6 (MONIGAS_06): Cola de calidad y Salud de equipos
        def sc6(ts, target):
            smooth_scroll(page, 0, steps=8, delay_ms=20)
            page.get_by_role("button", name="Cola de calidad").click()
            page.wait_for_selector("table.data-table tbody tr")
            page.wait_for_timeout(4800)
            page.get_by_role("button", name="Salud de equipos").click()
            page.wait_for_selector("table.data-table tbody tr")

        run_scene(5, sc6)

        # Scene 7 (MONIGAS_07): Incidencias persistentes y comunicaciones simuladas
        def sc7(ts, target):
            page.get_by_role("button", name="Incidencias", exact=True).click()
            page.wait_for_selector("table.data-table tbody tr")
            page.wait_for_timeout(2400)
            smooth_scroll(page, 470, steps=22, delay_ms=35)
            page.wait_for_timeout(3500)
            smooth_scroll(page, 840, steps=18, delay_ms=35)

        run_scene(6, sc7)

        # Scene 8 (MONIGAS_08): Informes consolidados (13 regiones) y por estación
        def sc8(ts, target):
            smooth_scroll(page, 0, steps=8, delay_ms=20)
            page.get_by_role("button", name="Informes").click()
            page.wait_for_selector("table.data-table tbody tr")
            page.wait_for_timeout(3000)
            smooth_scroll(page, 410, steps=18, delay_ms=35)
            page.wait_for_timeout(2500)
            smooth_scroll(page, 0, steps=8, delay_ms=20)
            page.get_by_role("button", name="Por estación").click()

        run_scene(7, sc8)

        video_path = Path(page.video.path())
        context.close()
        browser.close()

    return video_path, spans


def build_final() -> None:
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    wavs = [PORTFOLIO_DIR / f"MONIGAS_{i:02d}.wav" for i in range(1, 10)]
    for w in wavs:
        assert w.exists(), f"Missing audio clip: {w}"
    durs = [probe_duration(w) for w in wavs]
    print("Audio clip durations:", [round(d, 2) for d in durs], "Total voice:", round(sum(durs), 2), "s")

    # 1. Record live scenes 1..8
    raw_webm, spans = record_synced_app(durs)
    print("Recorded spans:", [(round(a, 2), round(b, 2)) for a, b in spans])

    # 2. Build outro card for scene 9
    outro_png = TMP_DIR / "outro.png"
    build_outro_card(outro_png)

    # 3. Assemble each segment (video trimmed/padded to exact audio + gap, audio loudnorm + pad)
    seg_files: list[Path] = []
    for idx in range(9):
        seg_mp4 = TMP_DIR / f"seg_{idx + 1:02d}.mp4"
        wav = wavs[idx]
        target_dur = durs[idx] + (1.0 if idx == 8 else GAP_S)

        if idx < 8:
            ss, ee = spans[idx]
            clip_len = max(0.5, ee - ss)
            pad_extra = max(0.0, target_dur - clip_len)
            vf = f"scale=1280:720:flags=lanczos,fps=30,tpad=stop_mode=clone:stop_duration={pad_extra + 0.5:.3f}"
            cmd = [
                "ffmpeg", "-y",
                "-ss", f"{ss:.3f}", "-t", f"{clip_len:.3f}", "-i", str(raw_webm),
                "-i", str(wav),
                "-vf", vf,
                "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,apad=pad_dur={GAP_S + 1.0:.2f}",
                "-t", f"{target_dur:.3f}",
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(seg_mp4),
            ]
        else:
            fade_out_start = max(1.0, target_dur - 0.8)
            vf = f"fps=30,fade=t=in:st=0:d=0.45,fade=t=out:st={fade_out_start:.3f}:d=0.8"
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(outro_png),
                "-i", str(wav),
                "-vf", vf,
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,apad=pad_dur=1.5",
                "-t", f"{target_dur:.3f}",
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(seg_mp4),
            ]

        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        seg_files.append(seg_mp4)

    # 4. Concatenate all 9 synced segments cleanly
    concat_txt = TMP_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.as_posix()}'" for s in seg_files) + "\n", encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    final_dur = probe_duration(OUT_MP4)
    size_mb = round(OUT_MP4.stat().st_size / (1024 * 1024), 2)
    print(f"FINAL_VOICED_VIDEO: {OUT_MP4} ({size_mb} MB, {final_dur:.1f}s)")


if __name__ == "__main__":
    build_final()
