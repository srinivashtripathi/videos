#!/usr/bin/env python3
"""
Rico Animations 2.5D Soundboard & -14 LUFS Mastering Engine (100% CPU-Only).

Synthesizes meme/slapstick SFX, diegetic room/outdoor ambience, constant-power
stereo panning driven by physics x_norm, and crisp -60 dB dead-silence drops on
punchline holds. Optional CC0 overrides are loaded automatically from assets/sfx/<name>.wav.
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parent.parent
SFX_OVERRIDE_DIR = REPO_ROOT / "assets" / "sfx"


def _load_override_wav(sfx_name: str, sr: int) -> np.ndarray | None:
    """Priority: assets/sfx/custom/<name>.wav -> assets/sfx/<name>.wav -> None."""
    candidates = [
        SFX_OVERRIDE_DIR / "custom" / f"{sfx_name}.wav",
        SFX_OVERRIDE_DIR / f"{sfx_name}.wav",
    ]
    for p in candidates:
        if not p.is_file():
            continue
        try:
            data, in_sr = sf.read(str(p), dtype="float32", always_2d=False)
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            if in_sr != sr and len(data) > 8:
                from scipy import signal as sp_signal

                g = math.gcd(int(in_sr), int(sr))
                data = sp_signal.resample_poly(data, sr // g, int(in_sr) // g).astype(np.float32)
            return np.asarray(data, dtype=np.float32)
        except Exception:
            continue
    return None


def synth_gasp_shock(sr: int = 48000, rng: np.random.Generator | None = None) -> np.ndarray:
    """Sharp inhaled formant noise burst for sudden Rico shock beats."""
    r = rng if rng is not None else np.random.default_rng(19)
    dur = 0.32
    n = int(dur * sr)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    noise = r.normal(0.0, 0.45, n).astype(np.float32)
    # Rising inhaled breath envelope with tight cutoff
    env = np.minimum(1.0, t / 0.03) * ((1.0 - t / dur) ** 0.75) * (0.65 + 0.35 * np.sin(math.pi * t / dur))
    try:
        from scipy import signal as sp_signal

        sos = sp_signal.butter(4, [750, 2900], btype="bandpass", fs=sr, output="sos")
        breath = sp_signal.sosfilt(sos, noise).astype(np.float32)
    except Exception:
        breath = noise * 0.65
    # Subtle vocal-cord catch tone rising quickly
    tone = 0.14 * np.sin(2.0 * math.pi * np.cumsum(380.0 + 420.0 * (t / dur)) / sr)
    return np.clip((breath * 1.4 + tone) * env, -1.0, 1.0).astype(np.float32)


def synth_awkward_cough(sr: int = 48000, rng: np.random.Generator | None = None) -> np.ndarray:
    """Short dual-burst dry throat clear for awkward silent reaction holds."""
    r = rng if rng is not None else np.random.default_rng(23)
    dur = 0.38
    n = int(dur * sr)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    noise = r.normal(0.0, 0.55, n).astype(np.float32)
    b1 = np.exp(-((t - 0.075) / 0.038) ** 2)
    b2 = 0.82 * np.exp(-((t - 0.215) / 0.044) ** 2)
    env = (b1 + b2).astype(np.float32)
    try:
        from scipy import signal as sp_signal

        sos = sp_signal.butter(3, [420, 2100], btype="bandpass", fs=sr, output="sos")
        filtered = sp_signal.sosfilt(sos, noise).astype(np.float32)
    except Exception:
        filtered = noise * 0.7
    chest = 0.18 * np.sin(2.0 * math.pi * 175.0 * t) * env
    return np.clip(filtered * env * 1.25 + chest, -1.0, 1.0).astype(np.float32)


def synth_rico_sfx(
    sfx_name: str,
    sr: int = 48000,
    rng: np.random.Generator | None = None,
    use_disk_cache: bool = True,
) -> np.ndarray:
    """Load custom/CC0 WAV from assets/sfx/ or synthesize punchy cartoon/meme SFX cleanly on CPU."""
    key = str(sfx_name or "pop_blink").strip().lower()
    alias = {
        "bonk": "heavy_slam",
        "clang": "heavy_slam",
        "boing": "deflate_squeak",
        "squeak": "deflate_squeak",
        "plastic_snap": "snap_crack",
        "orange_bounce": "heavy_slam",
        "bass_sting": "vine_boom",
        "snap_pop": "pop_blink",
        "pop": "pop_blink",
        "whoosh": "whoosh_smear",
        "splash": "cartoon_brawl",
        "alarm": "dread_horn",
        "gasp": "gasp_shock",
        "cough": "awkward_cough",
    }
    key = alias.get(key, key)

    if use_disk_cache:
        override = _load_override_wav(key, sr)
        if override is not None:
            return override

    r = rng if rng is not None else np.random.default_rng(7)

    if key == "gasp_shock":
        return synth_gasp_shock(sr=sr, rng=r)

    if key == "awkward_cough":
        return synth_awkward_cough(sr=sr, rng=r)

    if key == "vine_boom":
        dur = 0.72
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 135.0 * np.exp(-t * 5.2) + 38.0
        sig = 0.92 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t * 3.8)
        hit = 0.45 * np.tanh(sig * 2.2)
        return (sig * 0.65 + hit * 0.35).astype(np.float32)

    if key == "dread_horn":
        dur = 0.95
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 72.0 - 12.0 * (t / dur)
        saw = (
            0.50 * np.sin(2.0 * math.pi * f * t)
            + 0.28 * np.sin(2.0 * math.pi * f * 1.498 * t)
            + 0.16 * np.sin(2.0 * math.pi * f * 2.0 * t)
        )
        env = np.minimum(1.0, t / 0.04) * np.exp(-t * 2.1)
        return np.tanh(saw * env * 1.6).astype(np.float32) * 0.72

    if key == "deflate_squeak":
        dur = 0.42
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 860.0 * np.exp(-t * 3.8) + 180.0 + 90.0 * np.sin(2.0 * math.pi * 16.0 * t)
        env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 0.7
        return (0.52 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * env).astype(np.float32)

    if key == "cartoon_brawl":
        dur = 0.78
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        noise = r.normal(0.0, 0.28, n).astype(np.float32) * np.exp(-t * 2.2)
        pops = np.zeros(n, dtype=np.float32)
        for off in (0.04, 0.16, 0.29, 0.44, 0.58):
            m = t >= off
            tl = np.maximum(0.0, t - off)
            fp = 320.0 * np.exp(-tl * 20.0) + 95.0
            pops += np.where(m, 0.65 * np.sin(2.0 * math.pi * fp * tl) * np.exp(-tl * 24.0), 0.0)
        return np.clip(noise + pops, -1.0, 1.0).astype(np.float32)

    if key == "heavy_slam":
        dur = 0.36
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 240.0 * np.exp(-t * 16.0) + 52.0
        thud = 0.85 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t * 12.0)
        crack = r.normal(0.0, 0.42, n).astype(np.float32) * np.exp(-t * 42.0)
        return np.clip(thud + crack, -1.0, 1.0).astype(np.float32)

    if key == "whoosh_smear":
        dur = 0.28
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.4
        return (r.normal(0.0, 0.38, n).astype(np.float32) * env).astype(np.float32)

    if key == "snap_crack":
        dur = 0.20
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        crack = r.normal(0.0, 0.80, n).astype(np.float32) * np.exp(-t * 68.0)
        twang = 0.48 * np.sin(2.0 * math.pi * (460.0 * np.exp(-t * 12.0) + 140.0) * t) * np.exp(-t * 22.0)
        return np.clip(crack + twang, -1.0, 1.0).astype(np.float32)

    if key == "record_scratch":
        dur = 0.30
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 1600.0 * np.exp(-t * 7.5) + 120.0 + 360.0 * np.sin(2.0 * math.pi * 24.0 * t)
        sig = 0.48 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t * 5.0)
        return (sig + r.normal(0.0, 0.22, n).astype(np.float32) * np.exp(-t * 10.0)).astype(np.float32)

    if key == "cricket_chirp":
        dur = 0.55
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        gate = ((t % 0.18) < 0.09).astype(np.float32)
        pulse = (0.5 + 0.5 * np.sin(2.0 * math.pi * 28.0 * t)) * gate
        return (0.24 * np.sin(2.0 * math.pi * 4120.0 * t) * pulse).astype(np.float32)

    if key == "keyboard_clacks":
        dur = 0.85
        n = int(dur * sr)
        out = np.zeros(n, dtype=np.float32)
        for off in (0.04, 0.13, 0.21, 0.30, 0.38, 0.49, 0.57, 0.67, 0.76):
            i0 = int(off * sr)
            seg_n = min(n - i0, int(0.032 * sr))
            if seg_n <= 8:
                continue
            tl = np.linspace(0.0, seg_n / sr, seg_n, endpoint=False, dtype=np.float32)
            click = r.normal(0.0, 0.65, seg_n).astype(np.float32) * np.exp(-tl * 165.0)
            body = 0.35 * np.sin(2.0 * math.pi * (950.0 + r.uniform(-180.0, 260.0)) * tl) * np.exp(-tl * 110.0)
            out[i0 : i0 + seg_n] += click + body
        return np.clip(out * 0.85, -1.0, 1.0).astype(np.float32)

    if key == "alarm_beep_red":
        dur = 0.72
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        gate = ((t % 0.18) < 0.09).astype(np.float32)
        beep = (0.48 * np.sin(2.0 * math.pi * 1180.0 * t) + 0.18 * np.sin(2.0 * math.pi * 2360.0 * t)) * gate
        return np.clip(beep, -1.0, 1.0).astype(np.float32)

    if key == "kettle_whistle":
        dur = 0.90
        n = int(dur * sr)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = 1650.0 + 780.0 * (t / dur) + 32.0 * np.sin(2.0 * math.pi * 14.0 * t)
        env = np.minimum(1.0, t / 0.12) * ((1.0 - t / dur) ** 0.55)
        steam = r.normal(0.0, 0.14, n).astype(np.float32) * env
        return np.clip(0.36 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * env + steam, -1.0, 1.0).astype(np.float32)

    # pop_blink default
    dur = 0.14
    n = int(dur * sr)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    f = 340.0 + 760.0 * np.exp(-t * 36.0)
    return (0.56 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-t * 28.0)).astype(np.float32)


def synth_ambience_bed(ambience_type: str, total_dur: float, sr: int = 48000, use_disk_cache: bool = False) -> np.ndarray:
    """Synthesize subtle diegetic background ambience (NO continuous drum/music loop!)."""
    n = max(sr // 2, int(round(total_dur * sr)))
    amb = str(ambience_type or "room_tone").strip().lower()
    if use_disk_cache:
        custom_bed = _load_override_wav(amb, sr)
        if custom_bed is not None and len(custom_bed) >= sr // 2:
            reps = int(math.ceil(n / len(custom_bed)))
            return np.tile(custom_bed, reps)[:n].astype(np.float32) * 0.25

    t = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(101)

    if amb == "morning_birds":
        bed = rng.normal(0.0, 0.008, n).astype(np.float32)
        for ct in np.arange(0.6, total_dur - 0.3, 1.9):
            i0 = int(ct * sr)
            seg_n = min(n - i0, int(0.18 * sr))
            if seg_n <= 32:
                continue
            lt = np.linspace(0.0, seg_n / sr, seg_n, endpoint=False, dtype=np.float32)
            freq = 2150.0 + 680.0 * np.sin(2.0 * math.pi * 12.0 * lt)
            chirp = 0.018 * np.sin(2.0 * math.pi * np.cumsum(freq) / sr) * np.sin(math.pi * lt / (seg_n / sr))
            bed[i0 : i0 + seg_n] += chirp
        return bed

    if amb == "night_crickets":
        gate = ((t % 1.4) < 0.35).astype(np.float32)
        pulse = (0.5 + 0.5 * np.sin(2.0 * math.pi * 26.0 * t)) * gate
        return (0.012 * np.sin(2.0 * math.pi * 3950.0 * t) * pulse + rng.normal(0.0, 0.005, n)).astype(np.float32)

    if amb == "distant_crowd":
        raw = rng.normal(0.0, 0.022, n).astype(np.float32)
        mod = 0.72 + 0.28 * np.sin(2.0 * math.pi * 0.45 * t)
        return (raw * mod).astype(np.float32)

    # room_tone
    return (rng.normal(0.0, 0.007, n).astype(np.float32) + 0.004 * np.sin(2.0 * math.pi * 60.0 * t)).astype(np.float32)


def collect_events_from_pipeline(
    shots_json: Path | dict[str, Any],
    physics_events_json: Path | list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[tuple[float, float]], str]:
    """Collect normalized SFX events, dead-silence windows, and ambience_type from pipeline JSONs."""
    shots_doc = json.loads(shots_json.read_text(encoding="utf-8")) if isinstance(shots_json, Path) else (shots_json or {})
    pe_list: list[dict[str, Any]] = []
    if isinstance(physics_events_json, Path) and physics_events_json.is_file():
        loaded = json.loads(physics_events_json.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            pe_list = loaded
    elif isinstance(physics_events_json, list):
        pe_list = physics_events_json

    sfx_events: list[dict[str, Any]] = []
    silence_windows: list[tuple[float, float]] = []
    ambience_type = str(shots_doc.get("ambience_type") or "room_tone")

    cum_t = 0.0
    for shot in shots_doc.get("shots") or []:
        dur = float(shot.get("duration_sec") or 4.0)
        cb = shot.get("comedy_blueprint") if isinstance(shot.get("comedy_blueprint"), dict) else {}
        if cb.get("ambience_type") and ambience_type == "room_tone":
            ambience_type = str(cb["ambience_type"])
        for b in cb.get("beats") or []:
            sf_v = float(b.get("start_frac") or 0.0)
            ef_v = float(b.get("end_frac") or 1.0)
            b_start = cum_t + sf_v * dur
            line_low = str(b.get("line_text") or "").lower()
            is_tech_line = any(k in line_low for k in ("css", "laptop", "deploy", "main", "server", "rack", "kettle", "blinking", "red"))
            sfx_hint = str(b.get("sfx") or "").strip().lower()
            if is_tech_line and sfx_hint in ("boing", "pop", "pop_blink", "deflate_squeak"):
                sfx_hint = ""
            if "css" in line_low or "pushing straight" in line_low:
                sfx_events.append({"time_s": round(b_start + 0.12, 3), "sfx": "keyboard_clacks", "intensity": 0.76, "x_norm": 0.45})
            if "blinking" in line_low or "bright red" in line_low or "server rack" in line_low:
                sfx_events.append({"time_s": round(b_start + 0.08, 3), "sfx": "alarm_beep_red", "intensity": 0.74, "x_norm": 0.70})
            if "kettle" in line_low or "screaming" in line_low:
                sfx_events.append({"time_s": round(b_start + min(1.8, (ef_v - sf_v) * dur * 0.52), 3), "sfx": "kettle_whistle", "intensity": 0.68, "x_norm": 0.72})
            if sfx_hint and sfx_hint != "none":
                sfx_off = 0.02 if str(b.get("rico_phase") or "") == "staring_cu_punchline" else (0.08 * max(0.2, (ef_v - sf_v) * dur))
                sfx_events.append({
                    "time_s": round(b_start + sfx_off, 3),
                    "sfx": sfx_hint,
                    "intensity": 0.92 if sfx_hint == "vine_boom" else 0.78,
                    "x_norm": 0.5 if str(b.get("rico_phase") or "") == "staring_cu_punchline" else (0.35 if b.get("speaker") == "left" else 0.65),
                })
            dead_sil = float(b.get("dead_silence_s") or 0.0)
            if dead_sil >= 0.15:
                silence_windows.append((round(b_start, 3), round(b_start + min(2.5, dead_sil), 3)))
        cum_t += dur

    # Merge exact Rapier2D physics impact events (higher precision timing & stereo panning!)
    for pe in pe_list:
        sfx_hint = str(pe.get("sfx_hint") or "").strip().lower()
        if not sfx_hint:
            continue
        sfx_events.append({
            "time_s": round(float(pe.get("time_s") or 0.0), 3),
            "sfx": sfx_hint,
            "intensity": float(pe.get("intensity") or 0.65),
            "x_norm": float(pe.get("x_norm") or 0.5),
        })

    return sfx_events, silence_windows, ambience_type


def mix_rico_soundtrack(
    dialogue_wav: Path | None,
    sfx_events: list[dict[str, Any]],
    out_wav: Path,
    total_duration_s: float,
    ambience_type: str = "room_tone",
    silence_windows: list[tuple[float, float]] | None = None,
    target_lufs: float = -14.0,
    sr: int = 48000,
) -> Path:
    """Mix dialogue (never looped!), diegetic ambience, constant-power panned SFX, dead-silence drops, and -14 LUFS master."""
    n = max(sr // 2, int(round(total_duration_s * sr)))
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    # 1. Diegetic ambience bed with crisp -60 dB dead-silence drops on punchline beats
    amb = synth_ambience_bed(ambience_type, total_duration_s, sr=sr, use_disk_cache=True)[:n]
    if silence_windows:
        env = np.ones(n, dtype=np.float32)
        ramp = max(16, int(0.02 * sr))
        for ws, we in silence_windows:
            i0 = max(0, min(n, int(round(ws * sr))))
            i1 = max(i0, min(n, int(round(we * sr))))
            if i1 <= i0:
                continue
            env[i0:i1] = 0.001
            r0 = max(0, i0 - ramp)
            if i0 > r0:
                env[r0:i0] = np.minimum(env[r0:i0], np.linspace(1.0, 0.001, i0 - r0, dtype=np.float32))
            r1 = min(n, i1 + ramp)
            if r1 > i1:
                env[i1:r1] = np.minimum(env[i1:r1], np.linspace(0.001, 1.0, r1 - i1, dtype=np.float32))
        amb *= env
    left += amb
    right += amb

    # 2. Constant-power stereo-panned Rico SFX (hard 0.8s dedup for vine_boom & dread_horn to guarantee zero double-thumps!)
    rng = np.random.default_rng(42)
    last_fired_by_sfx: dict[str, float] = {}
    ordered_events = sorted(sfx_events, key=lambda e: float(e.get("time_s") or 0.0))
    for ev in ordered_events:
        ts = float(ev.get("time_s") or 0.0)
        if ts < 0.0 or ts >= total_duration_s - 0.05:
            continue
        sfx_key = str(ev.get("sfx") or "pop_blink").strip().lower()
        intensity = float(ev.get("intensity") or 0.72)
        # Suppress stray low-intensity knocking/pop clicks
        if sfx_key in ("heavy_slam", "pop_blink", "bonk", "clang", "pop") and intensity < 0.42:
            continue
        dedup_window = 0.80 if sfx_key in ("vine_boom", "dread_horn", "bass_sting", "alarm") else 0.45
        prev_t = last_fired_by_sfx.get(sfx_key, -999.0)
        if (ts - prev_t) < dedup_window:
            continue
        last_fired_by_sfx[sfx_key] = ts
        mono = synth_rico_sfx(sfx_key, sr=sr, rng=rng)
        gain = max(0.15, min(1.0, intensity)) * 0.52
        x_norm = max(0.0, min(1.0, float(ev.get("x_norm") or 0.5)))
        pan_ang = x_norm * (math.pi * 0.5)
        gl = math.cos(pan_ang) * gain
        gr = math.sin(pan_ang) * gain
        i0 = int(round(ts * sr))
        seg_n = min(len(mono), n - i0)
        if seg_n > 0:
            left[i0 : i0 + seg_n] += mono[:seg_n] * gl
            right[i0 : i0 + seg_n] += mono[:seg_n] * gr

    # 3. Dialogue track (NEVER looped — zero-padded if shorter, trimmed if longer)
    if dialogue_wav and dialogue_wav.is_file():
        d_arr, d_sr = sf.read(str(dialogue_wav), dtype="float32", always_2d=True)
        if d_arr.shape[1] == 1:
            d_arr = np.repeat(d_arr, 2, axis=1)
        if d_sr != sr and d_arr.shape[0] > 8:
            from scipy import signal as sp_signal

            g = math.gcd(int(d_sr), int(sr))
            d_arr = np.stack(
                [sp_signal.resample_poly(d_arr[:, c], sr // g, d_sr // g) for c in range(2)],
                axis=1,
            ).astype(np.float32)
        copy_n = min(n, d_arr.shape[0])
        left[:copy_n] += d_arr[:copy_n, 0] * 1.12
        right[:copy_n] += d_arr[:copy_n, 1] * 1.12

    stereo = np.stack([np.clip(left, -1.0, 1.0), np.clip(right, -1.0, 1.0)], axis=1)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        raw_tmp = Path(tf.name)
    try:
        sf.write(str(raw_tmp), stereo, sr, subtype="PCM_16")
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_tmp),
                "-af", f"loudnorm=I={target_lufs:.1f}:TP=-1.0:LRA=11",
                "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            # Safe fallback copy if loudnorm fails on ultra-short silence clip
            sf.write(str(out_wav), stereo, sr, subtype="PCM_16")
    finally:
        raw_tmp.unlink(missing_ok=True)
    return out_wav
