#!/usr/bin/env python3
"""
Cross-platform utilities for Linux (headless CI & desktop), macOS, and Windows.

Centralizes:
- Headless Blender command construction (uses xvfb-run ONLY on headless Linux)
- Portable FFmpeg concat list escaping (POSIX slashes + escaped single quotes)
- Portable FFmpeg subtitles filter path escaping (handles Windows drive colons)
- Default Remotion OpenGL backend selection by OS
- Shared FFmpeg / ffprobe / Node / Blender discovery
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_windows() -> bool:
    return sys.platform == "win32"


def needs_xvfb() -> bool:
    """Return True only when running on Linux without an active display server."""
    return is_linux() and not os.environ.get("DISPLAY")


def find_blender_prefix() -> tuple[list[str], dict[str, str], str]:
    """
    Return (command_prefix, env_copy, status_reason) to launch Blender headless on any OS.

    - Linux without $DISPLAY: wraps with `xvfb-run -a` if available + LIBGL_ALWAYS_SOFTWARE=1.
    - Linux with $DISPLAY, macOS, Windows: runs `blender` directly without Xvfb.
    """
    blender_bin = shutil.which("blender")
    env = os.environ.copy()
    if not blender_bin:
        return [], env, "missing_blender"

    if needs_xvfb():
        xvfb_bin = shutil.which("xvfb-run")
        env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
        if xvfb_bin:
            return [xvfb_bin, "-a", blender_bin], env, "ok_xvfb"
        # Blender 4+/5+ Workbench may still run with EGL/headless; warn via status
        return [blender_bin], env, "ok_no_xvfb"

    return [blender_bin], env, "ok_direct"


def has_usable_blender() -> bool:
    """True when Blender is available on the current OS (and xvfb-run exists on headless Linux)."""
    if not shutil.which("blender"):
        return False
    if needs_xvfb():
        return bool(shutil.which("xvfb-run"))
    return True


def default_remotion_gl() -> str:
    """Select an appropriate Chromium OpenGL renderer when REMOTION_GL is unset."""
    explicit = os.environ.get("REMOTION_GL", "").strip()
    if explicit:
        return explicit
    if is_linux():
        return "swangle"
    return "angle"


def ffmpeg_concat_line(p: str | Path) -> str:
    """Format one FFmpeg concat demuxer entry portably across Linux, macOS, and Windows."""
    posix_path = Path(p).resolve().as_posix()
    escaped = posix_path.replace("'", "'\\''")
    return f"file '{escaped}'"


def write_ffmpeg_concat_file(out_path: str | Path, paths: list[Path], durations: list[float] | None = None) -> None:
    """Write an FFmpeg concat list safely on any OS (optionally including per-entry duration lines)."""
    lines: list[str] = []
    for idx, p in enumerate(paths):
        lines.append(ffmpeg_concat_line(p))
        if durations is not None and idx < len(durations):
            lines.append(f"duration {float(durations[idx]):.6f}")
    if durations is not None and paths:
        lines.append(ffmpeg_concat_line(paths[-1]))
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def escape_ffmpeg_filter_path(p: str | Path) -> str:
    """Escape a filesystem path for FFmpeg filter arguments like subtitles='...' on Windows/macOS/Linux."""
    posix = Path(p).resolve().as_posix()
    return posix.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
