#!/usr/bin/env python3
"""
Rhubarb Lip Sync Frame-Accurate Viseme Generator (100% CPU-Only Linux/CI Safe).

Downloads & caches official DanielSWolf/rhubarb-lip-sync v1.14.0 Linux binary
into ~/.cache/rhubarb/ if not already on PATH, runs Rhubarb on each individual
speaker line WAV before stitching, offsets cues with a -0.042s (1-frame) visual
lead, enforces single-active-speaker mouth closure ("X" for non-speakers), and
provides a deterministic high-resolution RMS + phoneme fallback if offline.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

import sys

RHUBARB_VERSION = "1.14.0"


def _rhubarb_archive_name() -> str:
    if sys.platform == "darwin":
        return f"Rhubarb-Lip-Sync-{RHUBARB_VERSION}-macOS.zip"
    if sys.platform == "win32":
        return f"Rhubarb-Lip-Sync-{RHUBARB_VERSION}-Windows.zip"
    return f"Rhubarb-Lip-Sync-{RHUBARB_VERSION}-Linux.zip"


def _rhubarb_exe_name() -> str:
    return "rhubarb.exe" if sys.platform == "win32" else "rhubarb"


RHUBARB_ZIP_URL = (
    f"https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/"
    f"v{RHUBARB_VERSION}/{_rhubarb_archive_name()}"
)
RHUBARB_CACHE_DIR = Path.home() / ".cache" / "rhubarb"
VIDEO_FPS = 24
VISUAL_LEAD_S = 0.042  # 1-frame anticipation lead at 24fps

VALID_SHAPES = ("A", "B", "C", "D", "E", "F", "G", "H", "X")
SHAPE_OPENNESS: dict[str, float] = {
    "X": 0.0,
    "A": 0.05,
    "B": 0.35,
    "C": 0.62,
    "D": 0.96,
    "E": 0.72,
    "F": 0.48,
    "G": 0.38,
    "H": 0.66,
}

# Phoneme/grapheme -> Rhubarb Preston-Blair shape fallback mapping
CHAR_TO_SHAPE: dict[str, str] = {
    "m": "A", "b": "A", "p": "A",
    "a": "D", "á": "D", "à": "D", "ä": "D",
    "e": "C", "é": "C", "i": "C", "y": "C",
    "o": "E", "ó": "E",
    "u": "F", "w": "F", "q": "F",
    "f": "G", "v": "G",
    "l": "H", "r": "H",
}


def find_rhubarb_binary() -> Path | None:
    """Locate rhubarb executable in PATH or ~/.cache/rhubarb/ on Linux, macOS, or Windows."""
    exe_name = _rhubarb_exe_name()
    in_path = shutil.which("rhubarb") or shutil.which(exe_name)
    if in_path:
        return Path(in_path)
    if RHUBARB_CACHE_DIR.exists():
        for cand in sorted(RHUBARB_CACHE_DIR.rglob(exe_name)):
            if cand.is_file() and "res" not in cand.parts:
                return cand
    return None


def ensure_rhubarb_binary(auto_download: bool = True) -> Path | None:
    """Return cached Rhubarb binary, downloading the OS-matching v1.14.0 zip if allowed and missing."""
    existing = find_rhubarb_binary()
    if existing is not None:
        return existing
    if not auto_download:
        return None
    try:
        RHUBARB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = RHUBARB_CACHE_DIR / _rhubarb_archive_name()
        if not zip_path.exists() or zip_path.stat().st_size < 1_000_000:
            req = urllib.request.Request(RHUBARB_ZIP_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                zip_path.write_bytes(resp.read())
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(RHUBARB_CACHE_DIR)
        binary = find_rhubarb_binary()
        if binary is not None:
            if sys.platform != "win32":
                mode = binary.stat().st_mode
                binary.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            return binary
    except Exception:
        pass
    return None


def _ensure_16k_mono_pcm(wav_path: Path, out_wav: Path) -> bool:
    """Convert any WAV cleanly to 16kHz mono PCM16 (optimal for Rhubarb)."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                "-i", str(wav_path),
                "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            capture_output=True, text=True, timeout=30,
        )
        return proc.returncode == 0 and out_wav.is_file() and out_wav.stat().st_size > 100
    except Exception:
        return False


def _rms_phoneme_fallback_cues(
    wav_path: Path,
    dialog_text: str,
    duration_s: float,
    fps: int = VIDEO_FPS,
) -> list[dict[str, Any]]:
    """Deterministic high-resolution RMS + phoneme mouth-cue fallback when Rhubarb is unavailable."""
    try:
        samples, sr = sf.read(str(wav_path), dtype="float32")
        samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    except Exception:
        samples = np.zeros(max(1, int(duration_s * 24000)), dtype=np.float32)
        sr = 24000

    n_frames = max(1, int(math.ceil(duration_s * fps)))
    frame_len = max(1, int(round(sr / float(fps))))
    rms_vals: list[float] = []
    for fi in range(n_frames):
        s0 = fi * frame_len
        s1 = min(len(samples), s0 + frame_len)
        seg = samples[s0:s1]
        r = float(np.sqrt(np.mean(seg * seg))) if len(seg) > 0 else 0.0
        rms_vals.append(r)

    max_rms = max(rms_vals) if rms_vals else 0.0
    if max_rms < 1e-4:
        return [{"start": 0.0, "end": round(duration_s, 4), "value": "X"}]

    clean_chars = re.sub(r"[^a-zA-Z\u0900-\u097F]", "", (dialog_text or "").lower()) or "aehiobmpuf"
    active_frames = [i for i, r in enumerate(rms_vals) if r / max_rms >= 0.14]
    char_idx = 0
    cues: list[dict[str, Any]] = []
    prev_shape = "X"
    seg_start = 0.0

    for fi, r in enumerate(rms_vals):
        norm_r = r / max_rms
        t_s = fi / float(fps)
        if norm_r < 0.12:
            sh = "X"
        else:
            ch = clean_chars[char_idx % len(clean_chars)]
            base_sh = CHAR_TO_SHAPE.get(ch, "B")
            if norm_r > 0.72:
                sh = "D" if base_sh in ("D", "C", "E", "B") else base_sh
            elif norm_r > 0.45:
                sh = base_sh if base_sh in ("C", "D", "E", "H") else "C"
            elif norm_r > 0.25:
                sh = base_sh if base_sh in ("A", "B", "F", "G", "E") else "B"
            else:
                sh = "A" if base_sh in ("A", "B") else "G"
            if fi % 2 == 0 and active_frames:
                char_idx += 1

        if sh != prev_shape:
            if t_s > seg_start + 1e-4:
                cues.append({"start": round(seg_start, 4), "end": round(t_s, 4), "value": prev_shape})
            seg_start = t_s
            prev_shape = sh

    cues.append({"start": round(seg_start, 4), "end": round(max(seg_start + 0.01, duration_s), 4), "value": prev_shape})
    return cues


def analyze_line_lipsync(
    wav_path: Path,
    dialog_text: str,
    lang: str = "en",
    auto_download: bool = True,
) -> tuple[list[dict[str, Any]], str]:
    """Run Rhubarb Lip Sync CLI on a single speaker line WAV; fall back deterministically if unavailable."""
    duration_s = float(sf.info(str(wav_path)).duration) if wav_path.is_file() else 0.0
    clean_text = re.sub(r"\[[^\]]+\]", " ", dialog_text or "").strip()
    if duration_s <= 0.02 or not clean_text:
        return [{"start": 0.0, "end": round(max(0.04, duration_s), 4), "value": "X"}], "silence"

    rhubarb_bin = ensure_rhubarb_binary(auto_download=auto_download)
    if rhubarb_bin is not None:
        with tempfile.TemporaryDirectory(prefix="rhubarb_") as td:
            pcm_wav = Path(td) / "line_16k.wav"
            dlg_txt = Path(td) / "dialog.txt"
            out_json = Path(td) / "cues.json"
            if _ensure_16k_mono_pcm(wav_path, pcm_wav):
                norm_lang = str(lang or "en").strip().lower()
                cmd = [
                    str(rhubarb_bin),
                    "-f", "json",
                    "--extendedShapes", "GHX",
                    "-o", str(out_json),
                ]
                if norm_lang in ("hi", "hinglish"):
                    cmd.extend(["-r", "phonetic"])
                else:
                    dlg_txt.write_text(clean_text, encoding="utf-8")
                    cmd.extend(["-r", "pocketSphinx", "-d", str(dlg_txt)])
                cmd.append(str(pcm_wav))
                try:
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    if proc.returncode == 0 and out_json.is_file():
                        data = json.loads(out_json.read_text(encoding="utf-8"))
                        cues = [
                            {
                                "start": round(float(c.get("start", 0.0)), 4),
                                "end": round(float(c.get("end", duration_s)), 4),
                                "value": str(c.get("value", "X")) if str(c.get("value", "X")) in VALID_SHAPES else "X",
                            }
                            for c in (data.get("mouthCues") or [])
                        ]
                        if cues:
                            return cues, f"rhubarb:{RHUBARB_VERSION}"
                except Exception:
                    pass
                # Retry phonetic recognizer if pocketSphinx fails on unusual slang/punctuation
                if str(lang or "en").strip().lower() == "en":
                    try:
                        cmd_ph = [
                            str(rhubarb_bin),
                            "-f", "json",
                            "--extendedShapes", "GHX",
                            "-r", "phonetic",
                            "-o", str(out_json),
                            str(pcm_wav),
                        ]
                        proc = subprocess.run(cmd_ph, capture_output=True, text=True, timeout=60)
                        if proc.returncode == 0 and out_json.is_file():
                            data = json.loads(out_json.read_text(encoding="utf-8"))
                            cues = [
                                {
                                    "start": round(float(c.get("start", 0.0)), 4),
                                    "end": round(float(c.get("end", duration_s)), 4),
                                    "value": str(c.get("value", "X")) if str(c.get("value", "X")) in VALID_SHAPES else "X",
                                }
                                for c in (data.get("mouthCues") or [])
                            ]
                            if cues:
                                return cues, f"rhubarb:{RHUBARB_VERSION}:phonetic"
                    except Exception:
                        pass

    fallback = _rms_phoneme_fallback_cues(wav_path, clean_text, duration_s, fps=VIDEO_FPS)
    return fallback, "rms_phoneme_fallback"


def build_episode_lipsync_tracks(
    scene_records: list[dict[str, Any]],
    total_duration_s: float,
    fps: int = VIDEO_FPS,
    visual_lead_s: float = VISUAL_LEAD_S,
    known_characters: list[str] | None = None,
) -> dict[str, Any]:
    """
    Assemble per-character 24fps lipsync_tracks.json from per-scene Rhubarb cues.

    Guarantees:
      - Exact -0.042s (1-frame) anticipation lead relative to global stitched start time
      - Single-active-speaker exclusivity: non-speaking characters are ALWAYS "X"
    """
    total_frames = max(1, int(math.ceil(total_duration_s * fps)))
    char_ids: set[str] = set(known_characters or [])
    for sr in scene_records:
        sp = str(sr.get("speaker_id") or sr.get("speaker") or "").strip().lower()
        if sp:
            char_ids.add(sp)
        ls = str(sr.get("listener_id") or "").strip().lower()
        if ls:
            char_ids.add(ls)

    # Initialize every frame to X (closed rest) for every character
    grid: dict[str, list[str]] = {cid: ["X"] * total_frames for cid in sorted(char_ids)}
    active_engines: set[str] = set()

    for sr in scene_records:
        eng = str(sr.get("lipsync_engine") or "silence")
        if eng != "silence":
            active_engines.add(eng)
        speaker_id = str(sr.get("speaker_id") or sr.get("speaker") or "").strip().lower()
        if not speaker_id or sr.get("tts_backend") == "silence" or not str(sr.get("narration") or "").strip():
            continue
        cues = sr.get("rhubarb_cues") or []
        sc_start = float(sr.get("start_sec") or 0.0)
        sc_end = float(sr.get("end_sec") or sc_start)
        f_min = max(0, int(math.floor((sc_start - visual_lead_s) * fps)))
        f_max = min(total_frames, int(math.ceil(sc_end * fps)))

        # Strictly force all other characters closed ("X") during this scene window
        for other_cid, arr in grid.items():
            if other_cid != speaker_id:
                for fi in range(max(0, int(math.floor(sc_start * fps))), f_max):
                    arr[fi] = "X"

        # Paint speaker's Rhubarb cues shifted by sc_start - visual_lead_s
        sp_arr = grid.setdefault(speaker_id, ["X"] * total_frames)
        for cue in cues:
            sh = str(cue.get("value") or "X").upper()
            if sh not in VALID_SHAPES:
                sh = "X"
            gs = max(0.0, sc_start + float(cue.get("start", 0.0)) - visual_lead_s)
            ge = max(gs, sc_start + float(cue.get("end", 0.0)) - visual_lead_s)
            i0 = max(f_min, int(math.floor(gs * fps)))
            i1 = min(total_frames, max(i0 + 1, int(math.ceil(ge * fps))))
            for fi in range(i0, i1):
                sp_arr[fi] = sh

    # Hard single-active-speaker safety pass (never 2 characters non-X on same frame!)
    ordered_chars = sorted(grid.keys())
    for fi in range(total_frames):
        open_chars = [cid for cid in ordered_chars if grid[cid][fi] != "X"]
        if len(open_chars) > 1:
            # Keep whichever character is attributed to the scene covering this frame
            t_cur = fi / float(fps)
            keeper = open_chars[0]
            for sr in scene_records:
                if float(sr.get("start_sec") or 0.0) <= t_cur < float(sr.get("end_sec") or 0.0):
                    cand = str(sr.get("speaker_id") or sr.get("speaker") or "").strip().lower()
                    if cand in open_chars:
                        keeper = cand
                    break
            for cid in open_chars:
                if cid != keeper:
                    grid[cid][fi] = "X"

    # Compress to sparse change keyframes + keep compact readability
    characters_out: dict[str, list[dict[str, Any]]] = {}
    unique_shapes: set[str] = set()
    for cid, arr in grid.items():
        rows: list[dict[str, Any]] = []
        prev = None
        for fi, sh in enumerate(arr):
            unique_shapes.add(sh)
            if sh != prev:
                rows.append({
                    "frame": fi,
                    "shape": sh,
                    "open": round(SHAPE_OPENNESS.get(sh, 0.0), 3),
                })
                prev = sh
        characters_out[cid] = rows

    return {
        "fps": fps,
        "total_frames": total_frames,
        "visual_lead_s": visual_lead_s,
        "engines_used": sorted(active_engines) or ["silence"],
        "unique_shapes": sorted(unique_shapes),
        "characters": characters_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Install/test Rhubarb Lip Sync CLI (Linux CPU-only).")
    parser.add_argument("--install", action="store_true", help="Download and cache Rhubarb v1.14.0 into ~/.cache/rhubarb/")
    parser.add_argument("--wav", default="", help="Optional WAV file to analyze")
    parser.add_argument("--text", default="", help="Optional transcript text for dialog hint")
    parser.add_argument("--lang", default="en", help="Language (en, hi, hinglish)")
    parser.add_argument("--check", action="store_true", help="Print detected Rhubarb binary path")
    args = parser.parse_args()

    if args.install:
        b = ensure_rhubarb_binary(auto_download=True)
        if b is None:
            print(json.dumps({"installed": False, "path": None, "fallback": "rms_phoneme_fallback"}))
            return 0
        print(json.dumps({"installed": True, "path": str(b), "version": RHUBARB_VERSION}))
        return 0

    if args.check:
        b = find_rhubarb_binary()
        print(json.dumps({"found": b is not None, "path": str(b) if b else None, "version": RHUBARB_VERSION}))
        return 0

    if args.wav:
        cues, eng = analyze_line_lipsync(Path(args.wav), args.text, lang=args.lang, auto_download=True)
        print(json.dumps({"engine": eng, "cues_count": len(cues), "mouthCues": cues[:20]}, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
