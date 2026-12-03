#!/usr/bin/env python3
"""Generate synced Spanish SRT subtitles, burn them cleanly into portfolio/monigas_demo_subtitulado.mp4,
and extract two high-res PNG frames:
- portfolio/captura_intro_monigas.png (t=2.40s: Monigas logo + 'por Alfonso Cifuentes')
- portfolio/captura_seg_15.png (t=15.00s: live overview + subtitle)
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO_DIR = ROOT / "portfolio"
SRC_MP4 = PORTFOLIO_DIR / "monigas_demo_master.mp4"
OUT_SRT = PORTFOLIO_DIR / "monigas_subtitulos.srt"
OUT_MP4 = PORTFOLIO_DIR / "monigas_demo_subtitulado.mp4"
FRAME_INTRO = PORTFOLIO_DIR / "captura_intro_monigas.png"
FRAME_15S = PORTFOLIO_DIR / "captura_seg_15.png"

GAP_S = 0.35


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            text=True,
        ).strip()
    )


def fmt_srt_time(sec: float) -> str:
    ms_total = int(round(max(0.0, sec) * 1000))
    h = ms_total // 3600000
    m = (ms_total % 3600000) // 60000
    s = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


# 9 clips split into concise, readable 2-line Spanish captions weighted proportionally by character length
CLIPS_TEXT: list[list[str]] = [
    [
        "Hola, soy Alfonso Cifuentes. Esto es Monigas,",
        "un proyecto propio de portfolio sobre datos sintéticos",
        "para controlar inventarios de combustible en estaciones de servicio.",
    ],
    [
        "La pantalla principal funciona por excepción:",
        "resume el volumen de ventas y las alertas activas,",
        "y agrupa los problemas por episodio sin repetir el mismo depósito.",
    ],
    [
        "Trabaja sobre ciento veinte estaciones repartidas en trece comunidades autónomas",
        "y más de cinco millones de registros,",
        "con filtros por región, ordenación y acceso rápido a las excepciones.",
    ],
    [
        "Si entramos en un caso concreto como E001-T1,",
        "vemos el pico de ocho mil cuatrocientos litros en la desviación diaria,",
        "el balance acumulado de referencia fija y la curva de teórico frente a medido.",
    ],
    [
        "Más abajo se consulta el movimiento original con su referencia de origen",
        "y la tabla diaria, conservando siempre los nulos sin convertirlos en cero.",
    ],
    [
        "Cuando falla una sonda o faltan lotes de venta, el día no inventa una desviación:",
        "se retiene en la cola de calidad,",
        "cruzado con el estado de los seiscientos equipos ATG y gateways.",
    ],
    [
        "Desde cualquier anomalía abrimos una incidencia con hipótesis,",
        "nunca diagnóstico de fuga confirmada,",
        "con historial de cambios, comentarios y avisos simulados a cliente o mantenimiento.",
    ],
    [
        "En Informes generamos el resumen consolidado por regiones",
        "o el detalle de una estación concreta, listos para exportar a CSV o imprimir en PDF.",
    ],
    [
        "Todo se apoya en Excel con macros VBA,",
        "un motor estadístico en Python evaluado a ciegas",
        "y esta web desplegada íntegramente en Cloudflare Workers y D1.",
    ],
]


def build_srt() -> None:
    durs = [probe_duration(PORTFOLIO_DIR / f"MONIGAS_{i:02d}.wav") for i in range(1, 10)]
    entries: list[tuple[float, float, str]] = []
    cursor = 0.0

    for idx, dur in enumerate(durs):
        lines = CLIPS_TEXT[idx]
        weights = [max(10, len(line)) for line in lines]
        total_w = sum(weights)
        sub_t = cursor
        for j, (line, w) in enumerate(zip(lines, weights)):
            seg_d = dur * (w / total_w)
            t_start = sub_t
            t_end = (cursor + dur - 0.06) if j == len(lines) - 1 else (sub_t + seg_d - 0.04)
            entries.append((t_start, t_end, line))
            sub_t += seg_d
        cursor += dur + (1.0 if idx == 8 else GAP_S)

    srt_blocks = []
    for n, (ts, te, text) in enumerate(entries, start=1):
        srt_blocks.append(f"{n}\n{fmt_srt_time(ts)} --> {fmt_srt_time(te)}\n{text}\n")
    OUT_SRT.write_text("\n".join(srt_blocks), encoding="utf-8")
    print(f"SRT created: {OUT_SRT} ({len(entries)} captions)")


def burn_and_capture() -> None:
    # Escape Windows drive colon for FFmpeg subtitles filter
    srt_escaped = OUT_SRT.resolve().as_posix().replace(":", "\\:")
    style = (
        "FontName=Segoe UI,FontSize=20,Bold=0,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H99081422,BackColour=&HAA081422,"
        "BorderStyle=4,Outline=0,Shadow=0,Alignment=2,MarginV=24,MarginL=48,MarginR=48"
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(SRC_MP4),
            "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Extract 2 frames from the subtitled video
    # 1) Intro logo + 'por Alfonso Cifuentes' (t=2.40s, clean full opacity)
    subprocess.run(
        ["ffmpeg", "-y", "-ss", "2.40", "-i", str(SRC_MP4), "-frames:v", "1", str(FRAME_INTRO)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # 2) Second 15 (t=15.00s, from the subtitled video so user sees both app and subtitles!)
    subprocess.run(
        ["ffmpeg", "-y", "-ss", "15.00", "-i", str(OUT_MP4), "-frames:v", "1", str(FRAME_15S)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    size_mb = round(OUT_MP4.stat().st_size / (1024 * 1024), 2)
    print(f"SUBTITLED_VIDEO: {OUT_MP4} ({size_mb} MB)")
    print(f"FRAME_INTRO: {FRAME_INTRO} ({FRAME_INTRO.stat().st_size} bytes)")
    print(f"FRAME_15S: {FRAME_15S} ({FRAME_15S.stat().st_size} bytes)")


if __name__ == "__main__":
    build_srt()
    burn_and_capture()
