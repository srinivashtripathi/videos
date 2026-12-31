#!/usr/bin/env python3
"""
Warm Storybook Audio Mixer & -14 LUFS Masterer for Millbrook Physics Fables.

Blends:
  - Narrator dialogue WAV (exact duration locked, zero looping)
  - Subtle district-appropriate ambience bed (market breeze, harbor waves, forge hum, birds)
  - Gentle pizzicato/marimba transition chimes & story foley (coin clink, wool rustle, water splash, sign thud)
  - Loudness normalized via FFmpeg loudnorm to -14 LUFS / -1.5 dBTP
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal as sp_signal

SR = 48000


def _ensure_stereo_48k(wav_path: Path) -> np.ndarray:
    data, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    if sr != SR:
        g = math.gcd(sr, SR)
        data = np.stack(
            [sp_signal.resample_poly(data[:, c], SR // g, sr // g) for c in range(2)],
            axis=1,
        ).astype(np.float32)
    return data


def _gen_ambience(n_samples: int, district: str) -> np.ndarray:
    rng = np.random.default_rng(42)
    t = np.arange(n_samples, dtype=np.float32) / float(SR)
    noise = rng.normal(0.0, 1.0, size=n_samples).astype(np.float32)

    if district == "harbor_lighthouse":
        b, a = sp_signal.butter(2, 420.0 / (SR / 2), btype="low")
        bed = sp_signal.lfilter(b, a, noise)
        swell = 0.55 + 0.45 * np.sin(2.0 * math.pi * 0.14 * t)
        mono = bed * swell * 0.032
    elif district == "foundry_workshop":
        b, a = sp_signal.butter(2, 320.0 / (SR / 2), btype="low")
        bed = sp_signal.lfilter(b, a, noise)
        hum = 0.012 * np.sin(2.0 * math.pi * 88.0 * t)
        mono = bed * 0.025 + hum
    else:
        b, a = sp_signal.butter(2, [280.0 / (SR / 2), 1400.0 / (SR / 2)], btype="band")
        bed = sp_signal.lfilter(b, a, noise)
        breeze = 0.65 + 0.35 * np.sin(2.0 * math.pi * 0.11 * t)
        mono = bed * breeze * 0.018

    # Subtle gentle plucked marimba note every ~3.2s for storybook warmth (very low under voice)
    notes = (261.63, 329.63, 392.00, 329.63, 293.66, 392.00, 440.00, 392.00)
    music = np.zeros(n_samples, dtype=np.float32)
    step = int(1.6 * SR)
    for idx, pos in enumerate(range(int(0.25 * SR), n_samples - int(0.5 * SR), step)):
        freq = notes[idx % len(notes)]
        dur = min(int(0.65 * SR), n_samples - pos)
        lt = np.arange(dur, dtype=np.float32) / float(SR)
        env = np.exp(-lt * 6.5) * np.minimum(1.0, lt / 0.012)
        music[pos : pos + dur] += np.sin(2.0 * math.pi * freq * lt) * env * 0.014

    out = mono + music
    stereo = np.stack([out, np.roll(out, 11) * 0.96], axis=1).astype(np.float32)
    return stereo


def _synth_foley(kind: str) -> np.ndarray:
    rng = np.random.default_rng(1337)
    if kind == "chime":
        dur = int(0.45 * SR)
        t = np.arange(dur, dtype=np.float32) / float(SR)
        w = (np.sin(2.0 * math.pi * 587.33 * t) + 0.5 * np.sin(2.0 * math.pi * 880.0 * t)) * np.exp(-t * 7.5)
        return (w * 0.14).astype(np.float32)
    if kind == "whoosh":
        dur = int(0.32 * SR)
        t = np.arange(dur, dtype=np.float32) / float(SR)
        noise = rng.normal(0.0, 1.0, size=dur).astype(np.float32)
        b, a = sp_signal.butter(2, [350.0 / (SR / 2), 2200.0 / (SR / 2)], btype="band")
        env = np.sin(math.pi * t / (dur / float(SR))) ** 1.6
        return (sp_signal.lfilter(b, a, noise) * env * 0.11).astype(np.float32)
    if kind == "coin":
        dur = int(0.28 * SR)
        t = np.arange(dur, dtype=np.float32) / float(SR)
        w = (np.sin(2.0 * math.pi * 1760.0 * t) + 0.6 * np.sin(2.0 * math.pi * 2637.0 * t)) * np.exp(-t * 14.0)
        return (w * 0.12).astype(np.float32)
    if kind == "thud":
        dur = int(0.22 * SR)
        t = np.arange(dur, dtype=np.float32) / float(SR)
        w = np.sin(2.0 * math.pi * (115.0 - 55.0 * (t / 0.22)) * t) * np.exp(-t * 18.0)
        return (w * 0.20).astype(np.float32)
    return np.zeros(int(0.1 * SR), dtype=np.float32)


def mix_fable_soundtrack(
    *,
    dialogue_wav: Path | None,
    out_wav: Path,
    total_duration_s: float,
    district: str = "market_square",
    scene_cuts_s: list[float] | None = None,
    target_lufs: float = -14.0,
) -> Path:
    """Mix dialogue + warm Millbrook ambience + transition chimes + loudnorm to -14 LUFS."""
    n_samples = max(SR // 2, int(round(total_duration_s * SR)))
    mix = _gen_ambience(n_samples, district)

    if dialogue_wav and dialogue_wav.is_file():
        vo = _ensure_stereo_48k(dialogue_wav)
        take = min(n_samples, vo.shape[0])
        # Gentle ducking where voice is active
        env = np.abs(vo[:take, 0])
        duck = np.where(env > 0.02, 0.35, 1.0).astype(np.float32)
        mix[:take, 0] *= duck
        mix[:take, 1] *= duck
        mix[:take] += vo[:take] * 1.05

    cuts = scene_cuts_s or []
    for idx, ct in enumerate(cuts):
        pos = int(max(0.0, ct) * SR)
        if pos >= n_samples - 2000:
            continue
        fx = _synth_foley("whoosh" if idx == 1 else ("chime" if idx == 3 else "thud"))
        take = min(len(fx), n_samples - pos)
        mix[pos : pos + take, 0] += fx[:take]
        mix[pos : pos + take, 1] += fx[:take]

    # Soft peak safety limit before loudnorm
    peak = float(np.max(np.abs(mix))) if mix.size else 1.0
    if peak > 0.96:
        mix *= 0.96 / peak

    pre_wav = out_wav.with_suffix(".pre.wav")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(pre_wav), mix, SR, subtype="PCM_16")

    cmd = [
        "ffmpeg", "-y", "-i", str(pre_wav),
        "-af", f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11",
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        pre_wav.replace(out_wav)
    else:
        pre_wav.unlink(missing_ok=True)
    return out_wav
