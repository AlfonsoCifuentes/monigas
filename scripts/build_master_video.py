#!/usr/bin/env python3
"""Create portfolio/monigas_demo_master.mp4 without overwriting monigas_demo_final.mp4.

Enhancements:
1. Replaces the initial 0.00s..3.75s white loading frames with a smooth animated intro:
   - Large Monigas logo fading in (0.0s -> 0.9s) on crisp white background.
   - "por Alfonso Cifuentes" + teal accent rule fading in underneath (0.9s -> 1.7s).
   - Smooth 0.5s crossfade into the live Monigas hero at t=3.75s (preserving exact voice sync!).
2. Synthesizes an original, 100% royalty-free (CC0) warm ambient corporate underscore (48 kHz stereo)
   and mixes it with FFmpeg sidechaincompress auto-ducking so music ducks cleanly under speech
   and swells smoothly during pauses and the ending.
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO_DIR = ROOT / "portfolio"
TMP_DIR = ROOT / "data" / "derived" / "video_tmp" / "master"
SRC_MP4 = PORTFOLIO_DIR / "monigas_demo_final.mp4"
OUT_MP4 = PORTFOLIO_DIR / "monigas_demo_master.mp4"
LOGO_PNG = PORTFOLIO_DIR / "monigas_logo.png"

INTRO_END_S = 3.75
XFADE_S = 0.50
FPS = 30
SR = 48000


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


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


def build_animated_intro(out_mp4: Path, duration_s: float) -> None:
    """Render crisp 1280x720 30fps animated intro on white background."""
    frames_dir = TMP_DIR / "intro_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    w, h = 1280, 720
    logo_raw = Image.open(LOGO_PNG).convert("RGBA")
    # Large, commanding logo (~620px wide)
    target_w = 620
    target_h = int(logo_raw.height * (target_w / logo_raw.width))
    logo = logo_raw.resize((target_w, target_h), Image.Resampling.LANCZOS)
    logo_x = (w - target_w) // 2
    logo_y = (h - target_h) // 2 - 44

    # Pre-render subtitle + teal accent rule on transparent RGBA layer
    sub_layer = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    draw = ImageDraw.Draw(sub_layer)
    line_w = 96
    line_y = logo_y + target_h + 26
    draw.rectangle([(w // 2 - line_w // 2, line_y), (w // 2 + line_w // 2, line_y + 3)], fill=(13, 116, 137, 255))

    f_by = load_font(30, bold=False)
    text = "por Alfonso Cifuentes"
    tb = draw.textbbox((0, 0), text, font=f_by)
    tx = (w - (tb[2] - tb[0])) // 2
    ty = line_y + 22
    draw.text((tx, ty), text, fill=(11, 37, 64, 255), font=f_by)

    total_frames = int(round(duration_s * FPS))
    logo_alpha_orig = np.array(logo.getchannel("A"), dtype=np.float32)
    sub_alpha_orig = np.array(sub_layer.getchannel("A"), dtype=np.float32)

    for f in range(total_frames):
        t = f / FPS
        # Smooth ease-out fade-in for logo (0.0s -> 0.90s)
        a_logo = min(1.0, max(0.0, t / 0.90))
        a_logo = 1.0 - (1.0 - a_logo) ** 2

        # Smooth ease-out fade-in for "por Alfonso Cifuentes" (0.85s -> 1.65s)
        a_sub = min(1.0, max(0.0, (t - 0.85) / 0.80))
        a_sub = 1.0 - (1.0 - a_sub) ** 2

        canvas = Image.new("RGBA", (w, h), (255, 255, 255, 255))

        if a_logo > 0.001:
            l_cur = logo.copy()
            l_cur.putalpha(Image.fromarray(np.clip(logo_alpha_orig * a_logo, 0, 255).astype(np.uint8)))
            canvas.alpha_composite(l_cur, (logo_x, logo_y))

        if a_sub > 0.001:
            s_cur = sub_layer.copy()
            s_cur.putalpha(Image.fromarray(np.clip(sub_alpha_orig * a_sub, 0, 255).astype(np.uint8)))
            canvas.alpha_composite(s_cur, (0, 0))

        canvas.convert("RGB").save(frames_dir / f"frame_{f:04d}.png")

    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(FPS),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-an", str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def synthesize_ambient_music(out_wav: Path, duration_s: float) -> None:
    """Generate an original CC0 warm ambient corporate/tech underscore (48 kHz stereo)."""
    n_samples = int(math.ceil(duration_s * SR))
    t = np.arange(n_samples, dtype=np.float64) / SR

    # Calm 90 BPM progression (4 bars = 10.667s loop): Cmaj9 -> Am9 -> Fmaj7 -> G6
    beat_s = 60.0 / 90.0
    bar_s = beat_s * 4.0  # 2.6667s per chord
    chords = [
        # (bass, [pad notes in Hz]) — warm mid-low voicing avoiding harsh 2-4kHz speech band
        (130.81, [261.63, 329.63, 392.00, 493.88, 587.33]),  # Cmaj9
        (110.00, [220.00, 261.63, 329.63, 392.00, 493.88]),  # Am9
        (87.31,  [220.00, 261.63, 329.63, 349.23, 440.00]),  # Fmaj7
        (98.00,  [246.94, 293.66, 329.63, 392.00, 440.00]),  # G6
    ]

    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    n_bars = int(math.ceil(duration_s / bar_s))
    for b in range(n_bars):
        t0 = b * bar_s
        i0 = int(t0 * SR)
        i1 = min(n_samples, int((t0 + bar_s) * SR))
        if i1 <= i0:
            break
        seg_t = (np.arange(i1 - i0, dtype=np.float64) / SR)
        seg_len = (i1 - i0) / SR

        # Smooth pad envelope per bar (soft attack & release)
        env = np.minimum(1.0, seg_t / 0.35) * np.minimum(1.0, (seg_len - seg_t) / 0.35)
        env = np.clip(env, 0.0, 1.0)

        bass_f, notes = chords[b % len(chords)]

        # Warm sub/bass sine + subtle 2nd harmonic
        bass = (0.30 * np.sin(2 * np.pi * bass_f * seg_t) + 0.08 * np.sin(2 * np.pi * (bass_f * 2) * seg_t)) * env
        left[i0:i1] += bass
        right[i0:i1] += bass

        # Warm Rhodes-like electric piano pad with gentle stereo spread
        for k, freq in enumerate(notes):
            detune = 1.0 + (k - 2) * 0.0007
            wave_l = np.sin(2 * np.pi * freq * detune * seg_t) + 0.14 * np.sin(2 * np.pi * freq * 2 * seg_t)
            wave_r = np.sin(2 * np.pi * freq * (2.0 - detune) * seg_t) + 0.14 * np.sin(2 * np.pi * freq * 2 * seg_t)
            pan_l = 0.55 if k % 2 == 0 else 0.45
            pan_r = 1.0 - pan_l
            left[i0:i1] += 0.11 * pan_l * wave_l * env
            right[i0:i1] += 0.11 * pan_r * wave_r * env

        # Gentle muted arpeggio pluck on eighth-notes (very soft, warm)
        for step in range(8):
            st_t0 = step * (beat_s / 2.0)
            s0 = i0 + int(st_t0 * SR)
            s1 = min(i1, s0 + int(0.45 * SR))
            if s1 <= s0:
                continue
            pt = np.arange(s1 - s0, dtype=np.float64) / SR
            penv = np.exp(-pt * 7.5) * np.minimum(1.0, pt / 0.015)
            p_freq = notes[step % len(notes)]
            pluck = 0.045 * np.sin(2 * np.pi * p_freq * pt) * penv
            if step % 2 == 0:
                left[s0:s1] += pluck * 0.65
                right[s0:s1] += pluck * 0.35
            else:
                left[s0:s1] += pluck * 0.35
                right[s0:s1] += pluck * 0.65

    # Gentle overall fade-in (1.0s) and fade-out (2.5s)
    fade_in = np.minimum(1.0, t / 1.0)
    fade_out = np.minimum(1.0, np.maximum(0.0, (duration_s - t) / 2.5))
    master_env = fade_in * fade_out
    left *= master_env
    right *= master_env

    # Normalize peak to -3 dBFS
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)), 1e-6)
    scale = 0.70 / peak
    stereo = np.stack([left * scale, right * scale], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def build_master() -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    total_dur = probe_duration(SRC_MP4)
    print(f"Source video: {SRC_MP4.name} ({total_dur:.2f}s)")

    # 1. Animated intro (length = INTRO_END_S + XFADE_S so xfade lands exactly at INTRO_END_S!)
    intro_mp4 = TMP_DIR / "intro.mp4"
    build_animated_intro(intro_mp4, INTRO_END_S + XFADE_S)

    # 2. Original CC0 ambient underscore
    music_wav = TMP_DIR / "ambient_music.wav"
    synthesize_ambient_music(music_wav, total_dur + 0.5)

    # 3. Combine:
    #    - Video: [intro] xfade=0.5s into [src trimmed from INTRO_END_S] -> total length unchanged!
    #    - Audio: [src voice] drives sidechaincompress on [music] (auto-ducking!), then amix cleanly.
    filter_complex = (
        f"[0:v]fps=30,settb=AVTB,format=yuv420p[introv];"
        f"[1:v]trim=start={INTRO_END_S:.3f},setpts=PTS-STARTPTS,fps=30,settb=AVTB,format=yuv420p[mainv];"
        f"[introv][mainv]xfade=transition=fade:duration={XFADE_S:.3f}:offset={INTRO_END_S:.3f},format=yuv420p[vout];"
        f"[1:a]asplit=2[voice_mix][voice_sc];"
        f"[2:a]lowpass=f=2200,volume=0.26[music_base];"
        f"[music_base][voice_sc]sidechaincompress=threshold=0.018:ratio=8:attack=50:release=500:makeup=1[music_ducked];"
        f"[voice_mix][music_ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
    )

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(intro_mp4),
            "-i", str(SRC_MP4),
            "-i", str(music_wav),
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    out_dur = probe_duration(OUT_MP4)
    size_mb = round(OUT_MP4.stat().st_size / (1024 * 1024), 2)
    print(f"MASTER_VIDEO_CREATED: {OUT_MP4} ({size_mb} MB, {out_dur:.1f}s)")


if __name__ == "__main__":
    build_master()
