#!/usr/bin/env python3
"""
CC0 Soundboard Asset Loader & HQ Pack Builder (100% CPU-Only & Offline-Safe).

CLI:
  python3 scripts/fetch_cc0_sfx.py --build-hq-pack [--online]

Priority per slot in assets/sfx/manifest.json:
  1. assets/sfx/custom/<slot>.wav (user-supplied CC0 override, normalized to 48kHz mono PCM16)
  2. Optional cc0_url download (only when --online is passed and URL is non-empty)
  3. High-quality procedural NumPy/SciPy synthesis written to assets/sfx/<slot>.wav
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = REPO_ROOT / "assets" / "sfx"
CUSTOM_DIR = SFX_DIR / "custom"
MANIFEST_PATH = SFX_DIR / "manifest.json"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from rico_soundboard import synth_ambience_bed, synth_rico_sfx


def _normalize_mono_48k(src: Path, dst: Path, sr: int = 48000) -> None:
    data, in_sr = sf.read(str(src), dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if int(in_sr) != sr and len(data) > 8:
        from scipy import signal as sp_signal

        g = math.gcd(int(in_sr), sr)
        data = sp_signal.resample_poly(data, sr // g, int(in_sr) // g).astype(np.float32)
    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    if peak > 1e-4:
        data = (data / peak * 0.89).astype(np.float32)
    dst.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(dst), data, sr, subtype="PCM_16")


def build_hq_pack(online: bool = False) -> dict[str, object]:
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    sr = int(manifest.get("sample_rate") or 48000)
    slots = manifest.get("slots") or {}

    imported_custom: list[str] = []
    downloaded_cc0: list[str] = []
    synthesized: list[str] = []

    for idx, (slot, meta) in enumerate(slots.items()):
        out_wav = SFX_DIR / f"{slot}.wav"
        custom_wav = CUSTOM_DIR / f"{slot}.wav"

        if custom_wav.is_file():
            _normalize_mono_48k(custom_wav, out_wav, sr=sr)
            imported_custom.append(slot)
            continue

        cc0_url = str((meta or {}).get("cc0_url") or "").strip()
        if online and cc0_url.startswith("http"):
            tmp_dl = SFX_DIR / f".{slot}.dl.wav"
            try:
                urllib.request.urlretrieve(cc0_url, str(tmp_dl))
                _normalize_mono_48k(tmp_dl, out_wav, sr=sr)
                tmp_dl.unlink(missing_ok=True)
                downloaded_cc0.append(slot)
                continue
            except Exception:
                tmp_dl.unlink(missing_ok=True)

        slot_type = str((meta or {}).get("type") or "sfx")
        dur_s = float((meta or {}).get("duration_s") or (6.0 if slot_type == "ambience" else 0.5))
        if slot_type == "ambience":
            arr = synth_ambience_bed(slot, dur_s, sr=sr)
        else:
            arr = synth_rico_sfx(slot, sr=sr, rng=np.random.default_rng(1000 + idx), use_disk_cache=False)
        arr = np.asarray(arr, dtype=np.float32)
        if slot_type == "sfx":
            peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
            if peak > 1e-4:
                arr = (arr / peak * 0.89).astype(np.float32)
        sf.write(str(out_wav), np.clip(arr, -1.0, 1.0), sr, subtype="PCM_16")
        synthesized.append(slot)

    return {
        "manifest": str(MANIFEST_PATH),
        "sample_rate": sr,
        "total_slots": len(slots),
        "imported_custom": imported_custom,
        "downloaded_cc0": downloaded_cc0,
        "synthesized": synthesized,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build/validate Rico HQ 48kHz CC0 WAV soundboard pack.")
    parser.add_argument("--build-hq-pack", action="store_true", help="Build all WAV slots in assets/sfx/")
    parser.add_argument("--online", action="store_true", help="Allow optional cc0_url downloads")
    args = parser.parse_args()

    res = build_hq_pack(online=bool(args.online))
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
