#!/usr/bin/env python3
"""
Cross-Machine Preflight Doctor for How Everything Works / Millbrook / Rico Video Pipelines.

Checks everything needed to generate videos on Linux (headless CI or desktop), macOS, or Windows:
  - Python version & required/optional packages
  - Node.js version & Remotion dependencies (scripts/remotion_explainer/node_modules)
  - FFmpeg / ffprobe + libx264, aac, rubberband, subtitles filters
  - Kokoro ONNX v1.0 model files (~/.cache/kokoro-onnx)
  - Rhubarb Lip Sync binary (PATH or ~/.cache/rhubarb)
  - Optional Blender & Xvfb (only needed for fable_twist_50s / legacy Blender GP pack)
  - Disk space, temp directory, and optional API/OAuth environment variables

Usage:
  python3 scripts/doctor.py [--pack mechanics_of_everything|fable_twist_50s|daily_life_comedy] [--json]
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from platform_utils import default_remotion_gl, find_blender_prefix, needs_xvfb  # noqa: E402

REQUIRED_PY_MODULES = [
    ("kokoro_onnx", "kokoro-onnx"),
    ("edge_tts", "edge-tts"),
    ("soundfile", "soundfile"),
    ("faster_whisper", "faster-whisper"),
    ("numpy", "numpy"),
    ("scipy", "scipy"),
    ("PIL", "pillow"),
    ("yaml", "pyyaml"),
]
OPTIONAL_PY_MODULES = [
    ("pedalboard", "pedalboard (optional C++ reverb; scipy fallback active)"),
    ("googleapiclient", "google-api-python-client (YouTube upload only)"),
    ("google.oauth2", "google-auth (YouTube upload only)"),
    ("huggingface_hub", "huggingface_hub (optional legacy HF scripts)"),
]


def _run_text(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()
    except Exception as exc:
        return -1, str(exc)


def _check_ffmpeg() -> dict[str, Any]:
    ff = shutil.which("ffmpeg")
    fp = shutil.which("ffprobe")
    if not ff:
        return {"ok": False, "path": None, "ffprobe": fp, "version": None, "filters": {}}
    _, ver_out = _run_text([ff, "-version"])
    ver_line = ver_out.splitlines()[0] if ver_out else "unknown"
    _, enc_out = _run_text([ff, "-hide_banner", "-encoders"])
    _, flt_out = _run_text([ff, "-hide_banner", "-filters"])
    return {
        "ok": bool(ff and fp and "libx264" in enc_out and "aac" in enc_out),
        "path": ff,
        "ffprobe": fp,
        "version": ver_line,
        "libx264": "libx264" in enc_out,
        "aac": "aac" in enc_out,
        "filters": {
            "rubberband": "rubberband" in flt_out,
            "subtitles": bool(re.search(r"\bsubtitles\b", flt_out)),
            "loudnorm": bool(re.search(r"\bloudnorm\b", flt_out)),
        },
    }


def _check_node() -> dict[str, Any]:
    node = shutil.which("node")
    npm = shutil.which("npm")
    remotion_dir = REPO_ROOT / "scripts" / "remotion_explainer"
    has_nm = (remotion_dir / "node_modules" / "@remotion" / "renderer").exists()
    ver = None
    major = 0
    if node:
        _, out = _run_text([node, "-v"])
        ver = out.strip()
        m = re.match(r"v?(\d+)", ver)
        major = int(m.group(1)) if m else 0
    return {
        "ok": bool(node and major >= 18 and has_nm),
        "node": node,
        "npm": npm,
        "version": ver,
        "major": major,
        "remotion_node_modules": has_nm,
        "recommended_gl": default_remotion_gl(),
    }


def _check_kokoro() -> dict[str, Any]:
    d = Path.home() / ".cache" / "kokoro-onnx"
    model = Path(os.environ.get("KOKORO_MODEL_PATH", d / "kokoro-v1.0.onnx"))
    voices = Path(os.environ.get("KOKORO_VOICES_PATH", d / "voices-v1.0.bin"))
    return {
        "ok": model.is_file() and voices.is_file() and model.stat().st_size > 1_000_000,
        "model_path": str(model),
        "model_exists": model.is_file(),
        "voices_path": str(voices),
        "voices_exists": voices.is_file(),
    }


def _check_rhubarb() -> dict[str, Any]:
    from lipsync_rhubarb import find_rhubarb_binary
    exe = find_rhubarb_binary()
    return {"ok": exe is not None, "path": str(exe) if exe else None, "optional": True}


def _check_blender(required: bool) -> dict[str, Any]:
    prefix, _, status = find_blender_prefix()
    ver = None
    if prefix:
        rc, out = _run_text([prefix[-1], "--version"], timeout=15)
        if rc == 0 and out:
            ver = out.splitlines()[0]
    return {
        "ok": bool(prefix) and (status in ("ok_xvfb", "ok_direct") or not needs_xvfb()),
        "required_for_pack": required,
        "status": status,
        "needs_xvfb": needs_xvfb(),
        "prefix": prefix,
        "version": ver,
    }


def _install_hints() -> list[str]:
    if sys.platform == "darwin":
        return [
            "brew install node@22 python@3.12 ffmpeg",
            "python3 -m pip install -r requirements.txt",
            "npm install --prefix scripts/remotion_explainer",
            "python3 scripts/lipsync_rhubarb.py --install  # optional",
            "brew install --cask blender  # optional (only needed for fable_twist_50s)",
        ]
    if sys.platform == "win32":
        return [
            "winget install OpenJS.NodeJS.LTS Python.Python.3.12 Gyan.FFmpeg",
            "py -3 -m pip install -r requirements.txt",
            "npm install --prefix scripts/remotion_explainer",
            "py -3 scripts/lipsync_rhubarb.py --install  # optional",
            "winget install BlenderFoundation.Blender  # optional (only needed for fable_twist_50s)",
        ]
    return [
        "sudo apt-get update && sudo apt-get install -y ffmpeg xvfb libgl1-mesa-dri libegl1 libxi6 libxrender1 fonts-noto-core",
        "python3 -m pip install -r requirements.txt",
        "npm install --prefix scripts/remotion_explainer",
        "python3 scripts/lipsync_rhubarb.py --install  # optional",
        "sudo apt-get install -y blender  # optional (only needed for fable_twist_50s)",
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check cross-machine prerequisites for video generation.")
    parser.add_argument("--pack", default="mechanics_of_everything", help="Target niche pack")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args()

    py_req: dict[str, bool] = {}
    for mod, _ in REQUIRED_PY_MODULES:
        try:
            importlib.import_module(mod)
            py_req[mod] = True
        except Exception:
            py_req[mod] = False

    py_opt: dict[str, bool] = {}
    for mod, _ in OPTIONAL_PY_MODULES:
        try:
            importlib.import_module(mod)
            py_opt[mod] = True
        except Exception:
            py_opt[mod] = False

    ffmpeg = _check_ffmpeg()
    node = _check_node()
    kokoro = _check_kokoro()
    rhubarb = _check_rhubarb()
    blender_required = args.pack == "fable_twist_50s"
    blender = _check_blender(required=blender_required)

    usage = shutil.disk_usage(REPO_ROOT)
    free_gb = round(usage.free / (1024 ** 3), 2)

    all_py_ok = all(py_req.values())
    ready = bool(
        sys.version_info >= (3, 10)
        and all_py_ok
        and ffmpeg["ok"]
        and node["ok"]
        and kokoro["ok"]
        and (not blender_required or blender["ok"])
        and free_gb >= 1.5
    )

    report = {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "pack": args.pack,
        "ready": ready,
        "temp_dir": tempfile.gettempdir(),
        "free_disk_gb": free_gb,
        "python_required": py_req,
        "python_optional": py_opt,
        "node": node,
        "ffmpeg": ffmpeg,
        "kokoro_models": kokoro,
        "rhubarb": rhubarb,
        "blender": blender,
        "env_keys_present": {
            "QWEN35B_API_KEY": bool(os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY")),
            "YOUTUBE_CLIENT_ID": bool(os.environ.get("YOUTUBE_CLIENT_ID")),
            "YOUTUBE_REFRESH_TOKEN": bool(os.environ.get("YOUTUBE_REFRESH_TOKEN")),
            "REMOTION_CHROME_PATH": bool(os.environ.get("REMOTION_CHROME_PATH")),
            "REMOTION_GL": os.environ.get("REMOTION_GL", "") or None,
        },
        "install_hints": _install_hints(),
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if ready else 1

    print(f"=== Video Pipeline Doctor ({report['os']}) ===")
    print(f"Pack: {args.pack} | Python: {report['python']} | Temp: {report['temp_dir']} | Free Disk: {free_gb} GB")
    print(f"  [{'OK' if all_py_ok else 'MISSING'}] Python required packages: {', '.join(k for k, v in py_req.items() if not v) or 'all installed'}")
    print(f"  [{'OK' if node['ok'] else 'MISSING'}] Node {node['version'] or 'missing'} | Remotion node_modules={node['remotion_node_modules']} | GL={node['recommended_gl']}")
    print(f"  [{'OK' if ffmpeg['ok'] else 'MISSING'}] FFmpeg ({ffmpeg['version'] or 'missing'}) | libx264={ffmpeg.get('libx264')} | rubberband={ffmpeg.get('filters', {}).get('rubberband')} | subtitles={ffmpeg.get('filters', {}).get('subtitles')}")
    print(f"  [{'OK' if kokoro['ok'] else 'MISSING'}] Kokoro v1.0 models ({kokoro['model_path']})")
    print(f"  [{'OK' if rhubarb['ok'] else 'OPTIONAL'}] Rhubarb Lip Sync: {rhubarb['path'] or 'not installed (RMS+phoneme fallback active)'}")
    bl_tag = "OK" if blender["ok"] else ("MISSING" if blender_required else "OPTIONAL")
    print(f"  [{bl_tag}] Blender: {blender['version'] or 'not installed'} ({blender['status']})")
    print(f"  [INFO] Optional Python packages: " + ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in py_opt.items()))
    if not kokoro["ok"]:
        print("\nDownload Kokoro v1.0 models:")
        print(f"  mkdir -p \"{Path(kokoro['model_path']).parent}\"")
        print("  curl -fL -o ~/.cache/kokoro-onnx/kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx")
        print("  curl -fL -o ~/.cache/kokoro-onnx/voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin")
    if not ready:
        print("\nRecommended setup commands for this OS:")
        for line in report["install_hints"]:
            print(f"  {line}")
    print(f"\nSTATUS: {'READY' if ready else 'NEEDS SETUP'}")
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
