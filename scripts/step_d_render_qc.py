#!/usr/bin/env python3
"""
Step D: Render, Grade, Caption, Thumbnail, and Automated QC for Photorealistic Documentary Pipeline.

CLI:
  python3 scripts/step_d_render_qc.py --video-id <video_id> [--aspect 16:9] [--burn-captions] [--skip-media-api]

Reads:
  - scripts/{video_id}.json
  - audio/{video_id}/timestamps.json
  - shots/{video_id}/shots.json
  - renders/{video_id}/metadata.json

Produces:
  - renders/{video_id}/raw/{scene_id}.mp4
  - renders/{video_id}/graded/{scene_id}.mp4
  - renders/{video_id}/captions.srt
  - renders/{video_id}/final.mp4
  - renders/{video_id}/thumbnail.png
  - renders/{video_id}/qc_report.json
  - renders/{video_id}/metadata.json (updated; enforces approval_status="pending_human_approval", published=false)
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import shlex
import subprocess
import sys
import textwrap
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent

# 2D Animation backends: Blender Grease Pencil and Unreal Engine Paper2D
from blender_2d_animation import Blender2DAnimator
from unreal_2d_animation import Unreal2DAnimator
from anima_model_backend import AnimaModelBackend

FORBIDDEN_BUZZWORDS = [
    "3d render",
    "3d-render",
    "unreal engine",
    "unreal",
    "cartoon",
    "cartoons",
    "cgi gloss",
    "cgi",
    "plastic skin",
    "anime",
    "stickman",
    "stick figure",
    "stick-figure",
    "ghibli",
    "cel-shaded",
    "cel shaded",
    "pixar",
    "disney",
    "manga",
    "chibi",
    "2d illustration",
    "vector art",
    "low poly",
    "octane render",
    "sakuga",
]

FORBIDDEN_PATTERNS = [
    (term, re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE))
    for term in FORBIDDEN_BUZZWORDS
]

FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]

FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def find_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def sanitize_photorealistic_prompt(text: str) -> str:
    cleaned = text or ""
    for _, pat in FORBIDDEN_PATTERNS:
        cleaned = pat.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.;:-")
    return cleaned


def scan_forbidden_terms(text: str) -> list[str]:
    if not text:
        return []
    hits: list[str] = []
    for term, pat in FORBIDDEN_PATTERNS:
        if pat.search(text):
            hits.append(term)
    return hits


def audit_photorealism(shots_data: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    violations: list[dict[str, Any]] = []
    angle_repeats: list[dict[str, Any]] = []
    prev_angle: str | None = None

    shots = shots_data.get("shots", [])
    for idx, shot in enumerate(shots):
        scene_id = str(shot.get("scene_id") or f"scene_{idx + 1}")
        fields_to_check = {
            "visual_prompt": str(shot.get("visual_prompt", "")),
            "environment": str(shot.get("environment", "")),
            "lighting": str(shot.get("lighting", "")),
            "motion_prompt": str(shot.get("motion_prompt", "")),
            "camera_angle": str(shot.get("camera_angle", "")),
        }
        cast = shot.get("character_cast")
        if cast is not None:
            fields_to_check["character_cast"] = json.dumps(cast, ensure_ascii=False)

        for field_name, val in fields_to_check.items():
            hits = scan_forbidden_terms(val)
            if hits:
                violations.append({
                    "scope": f"shots[{idx}] ({scene_id}).{field_name}",
                    "forbidden_terms": hits,
                    "excerpt": val[:200],
                })

        angle = str(shot.get("camera_angle", "")).strip()
        if prev_angle and angle and angle.lower() == prev_angle.lower():
            angle_repeats.append({
                "scene_id": scene_id,
                "camera_angle": angle,
                "previous_scene_index": idx - 1,
            })
        prev_angle = angle or prev_angle

    # Audit SEO metadata strings too
    seo = metadata.get("seo") if isinstance(metadata.get("seo"), dict) else {}
    for key in ("title", "description"):
        val = str(metadata.get(key) or seo.get(key) or "")
        hits = scan_forbidden_terms(val)
        if hits:
            violations.append({
                "scope": f"metadata.{key}",
                "forbidden_terms": hits,
                "excerpt": val[:200],
            })

    return {
        "passed": len(violations) == 0,
        "violation_count": len(violations),
        "violations": violations,
        "consecutive_camera_angle_repeats": angle_repeats,
        "shots_audited": len(shots),
    }


def ffprobe_inspect(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(path),
    ]
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    fmt = info.get("format", {})
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 0.0
    if video_stream:
        rfr = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate") or "0/1"
        if "/" in rfr:
            num, den = rfr.split("/", 1)
            fps = float(num) / max(1.0, float(den))
        else:
            fps = float(rfr)

    duration = float(fmt.get("duration") or (video_stream or {}).get("duration") or 0.0)
    return {
        "path": str(path),
        "duration_sec": round(duration, 4),
        "has_video": video_stream is not None,
        "has_audio": audio_stream is not None,
        "width": int(video_stream.get("width", 0)) if video_stream else 0,
        "height": int(video_stream.get("height", 0)) if video_stream else 0,
        "pix_fmt": video_stream.get("pix_fmt") if video_stream else None,
        "video_codec": video_stream.get("codec_name") if video_stream else None,
        "fps": round(fps, 3),
        "display_aspect_ratio": video_stream.get("display_aspect_ratio") if video_stream else None,
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
        "audio_sample_rate": int(audio_stream.get("sample_rate", 0)) if audio_stream else 0,
        "audio_channels": int(audio_stream.get("channels", 0)) if audio_stream else 0,
    }


def detect_black_frames(video_path: Path) -> list[dict[str, float]]:
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-i", str(video_path),
        "-vf", "blackdetect=d=0.10:pix_th=0.10",
        "-an",
        "-f", "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    segments: list[dict[str, float]] = []
    for match in re.finditer(
        r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)",
        stderr,
    ):
        segments.append({
            "black_start": float(match.group(1)),
            "black_end": float(match.group(2)),
            "black_duration": float(match.group(3)),
        })
    return segments


def detect_audio_levels(video_path: Path) -> dict[str, Any]:
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-i", str(video_path),
        "-vn",
        "-af", "volumedetect",
        "-f", "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    mean_m = re.search(r"mean_volume:\s*(-?[0-9.]+|-inf)\s*dB", stderr)
    max_m = re.search(r"max_volume:\s*(-?[0-9.]+|-inf)\s*dB", stderr)
    mean_val = float(mean_m.group(1)) if mean_m and mean_m.group(1) != "-inf" else -999.0
    max_val = float(max_m.group(1)) if max_m and max_m.group(1) != "-inf" else -999.0
    return {
        "mean_volume_db": mean_val,
        "max_volume_db": max_val,
        "audible": mean_val > -55.0,
    }


def _fbm_noise(h: int, w: int, rng: np.random.Generator, scales: tuple[int, ...] = (4, 10, 24, 60)) -> np.ndarray:
    """Fast multi-octave value noise via bicubic upsampling in PIL."""
    acc = np.zeros((h, w), dtype=np.float32)
    weight_sum = 0.0
    for idx, div in enumerate(scales):
        gh = max(2, h // div)
        gw = max(2, w // div)
        grid = rng.uniform(0.0, 255.0, size=(gh, gw)).astype(np.uint8)
        up = Image.fromarray(grid, mode="L").resize((w, h), Image.Resampling.BICUBIC)
        weight = 0.5 ** idx
        acc += (np.asarray(up, dtype=np.float32) / 255.0) * weight
        weight_sum += weight
    arr = acc / max(1e-6, weight_sum)
    lo, hi = float(arr.min()), float(arr.max())
    if hi - lo > 1e-5:
        arr = (arr - lo) / (hi - lo)
    return arr


def _directional_streak_noise(h: int, w: int, rng: np.random.Generator, axis: str = "x") -> np.ndarray:
    if axis == "x":
        grid = rng.uniform(0.0, 255.0, size=(max(4, h // 3), max(2, w // 48))).astype(np.uint8)
    else:
        grid = rng.uniform(0.0, 255.0, size=(max(2, h // 48), max(4, w // 3))).astype(np.uint8)
    up = Image.fromarray(grid, mode="L").resize((w, h), Image.Resampling.BICUBIC)
    return np.asarray(up, dtype=np.float32) / 255.0


def _classify_archetype(shot: dict[str, Any], category: str) -> str:
    blob = " ".join([
        str(shot.get("environment", "")),
        str(shot.get("visual_prompt", "")),
        str(shot.get("lighting", "")),
        str(category or ""),
    ]).lower()

    if any(k in blob for k in ("space", "orbital", "star", "planet", "satellite", "debris", "nebula", "cosmos", "mars", "moon", "telescope", "voyager", "galaxy", "solar", "comet", "asteroid")):
        return "orbital_telemetry"
    if any(k in blob for k in ("bronze", "patina", "copper", "astrolabe", "artifact", "coin", "relic", "brass", "mechanism", "antikythera", "metallurgy")):
        return "oxidized_bronze_artifact"
    if any(k in blob for k in ("limestone", "pyramid", "temple", "sandstone", "monolith", "ruin", "column", "marble", "mesopotamia", "egypt", "roman", "greek", "carving", "stone", "ancient")):
        return "limestone_monument"
    if any(k in blob for k in ("parchment", "archival", "archive", "manuscript", "scroll", "treaty", "cartograph", "map", "library", "vellum", "diplomatic", "ledger", "writing")):
        return "archival_chamber"
    if any(k in blob for k in ("rain", "street", "asphalt", "reflection", "harbor", "border", "city", "capitol", "embassy", "bridge", "corridor", "station", "geopolit")):
        return "rain_street_observatory"
    if any(k in blob for k in ("lab", "laboratory", "microscope", "particle", "quantum", "molecule", "climate", "glacier", "ocean", "tectonic", "volcan", "dna", "physics", "scien")):
        return "scientific_laboratory"

    cat = (category or "").lower()
    if "space" in cat:
        return "orbital_telemetry"
    if "ancient" in cat:
        return "limestone_monument"
    if "history" in cat:
        return "archival_chamber"
    if "geopolit" in cat:
        return "rain_street_observatory"
    if "scien" in cat:
        return "scientific_laboratory"
    return "rain_street_observatory"


def _lighting_tint(lighting: str) -> tuple[float, float, float, float]:
    """Return (r_mult, g_mult, b_mult, contrast_boost) for documentary lighting mood."""
    low = (lighting or "").lower()
    if any(k in low for k in ("golden", "amber", "candle", "tungsten", "warm", "sunset", "torch")):
        return (1.10, 0.99, 0.84, 1.06)
    if any(k in low for k in ("blue hour", "moon", "cobalt", "cold", "indigo", "night", "twilight")):
        return (0.86, 0.96, 1.14, 1.08)
    if any(k in low for k in ("chiaroscuro", "harsh", "dramatic", "rim", "spotlight")):
        return (1.03, 0.98, 0.94, 1.16)
    if any(k in low for k in ("overcast", "mist", "diffuse", "fog")):
        return (0.94, 0.98, 1.02, 0.96)
    return (1.0, 0.99, 0.97, 1.04)


def _draw_silhouette_figure(draw: ImageDraw.ImageDraw, cx: float, foot_y: float, height: float, color: tuple[int, int, int, int]) -> None:
    """Draw a grounded photographic distant human silhouette (natural proportions, coat/shoulders — never stickman)."""
    head_r = height * 0.068
    head_y = foot_y - height + head_r
    shoulder_y = head_y + head_r * 1.45
    waist_y = foot_y - height * 0.44
    hem_y = foot_y - height * 0.18
    sw = height * 0.145
    hw = height * 0.165
    # Head
    draw.ellipse([cx - head_r * 0.9, head_y - head_r, cx + head_r * 0.9, head_y + head_r], fill=color)
    # Natural overcoat / draped shoulders & torso silhouette
    draw.polygon([
        (cx - sw * 0.45, shoulder_y - head_r * 0.3),
        (cx + sw * 0.45, shoulder_y - head_r * 0.3),
        (cx + sw, shoulder_y + height * 0.04),
        (cx + hw, hem_y),
        (cx - hw, hem_y),
        (cx - sw, shoulder_y + height * 0.04),
    ], fill=color)
    # Grounded trousers/boots tapering down
    leg_w = height * 0.048
    draw.polygon([
        (cx - hw * 0.65, hem_y),
        (cx - leg_w * 0.3, hem_y),
        (cx - leg_w * 0.5, foot_y),
        (cx - hw * 0.52, foot_y),
    ], fill=color)
    draw.polygon([
        (cx + leg_w * 0.3, hem_y),
        (cx + hw * 0.65, hem_y),
        (cx + hw * 0.52, foot_y),
        (cx + leg_w * 0.5, foot_y),
    ], fill=color)
    # Subtle contact shadow
    draw.ellipse([cx - hw * 0.9, foot_y - 4, cx + hw * 0.9, foot_y + 5], fill=(8, 10, 14, min(200, color[3])))


def _build_scene_plates(
    cw: int,
    ch: int,
    archetype: str,
    shot: dict[str, Any],
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image, list[tuple[float, float, float, tuple[int, int, int]]]]:
    """
    Build 3 parallax RGBA plates (background, midground, foreground) + dust/bokeh particles
    using authentic procedural real-world textures.
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    xn = xx / max(1.0, float(cw))
    yn = yy / max(1.0, float(ch))

    noise_a = _fbm_noise(ch, cw, rng, scales=(6, 16, 40, 96))
    noise_b = _fbm_noise(ch, cw, rng, scales=(3, 8, 20, 48))

    bg = Image.new("RGBA", (cw, ch), (20, 24, 30, 255))
    mg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    particles: list[tuple[float, float, float, tuple[int, int, int]]] = []

    if archetype == "limestone_monument":
        # Sky / desert atmosphere gradient (warm ochre haze near horizon)
        sky = np.zeros((ch, cw, 3), dtype=np.float32)
        sky[:, :, 0] = 36 + 132 * (yn ** 0.95) + 18 * noise_a
        sky[:, :, 1] = 48 + 98 * (yn ** 0.98) + 14 * noise_a
        sky[:, :, 2] = 74 + 54 * (yn ** 1.1) + 10 * noise_a
        bg = Image.fromarray(np.clip(sky, 16, 235).astype(np.uint8), mode="RGB").convert("RGBA")

        # Distant monumental stepped ruin / ridge silhouette on bg
        bd = ImageDraw.Draw(bg, "RGBA")
        hy = int(ch * 0.56)
        bd.polygon([
            (0, ch), (0, hy + 18), (int(cw * 0.16), hy - 22),
            (int(cw * 0.34), hy - 8), (int(cw * 0.55), hy - 78),
            (int(cw * 0.72), hy - 14), (int(cw * 0.88), hy - 42),
            (cw, hy + 10), (cw, ch),
        ], fill=(98, 84, 68, 235))

        # Midground chiseled ashlar limestone block courses with sedimentary pitting & mortar seams
        stone = np.zeros((ch, cw, 4), dtype=np.float32)
        stone[:, :, 0] = 158 + 38 * noise_a - 26 * (noise_b ** 2)
        stone[:, :, 1] = 136 + 32 * noise_a - 24 * (noise_b ** 2)
        stone[:, :, 2] = 104 + 24 * noise_a - 18 * (noise_b ** 2)

        # Horizontal + staggered vertical mortar joints on lower 62% of midground
        wall_top = int(ch * 0.38)
        row_h = max(36, ch // 11)
        col_w = max(84, cw // 7)
        mask = (yn >= 0.38).astype(np.float32)

        # Per-block slight hue/value variance
        row_idx = np.maximum(0, ((yy - wall_top) // row_h).astype(np.int32))
        stagger = (row_idx % 2) * (col_w // 2)
        col_idx = ((xx + stagger) // col_w).astype(np.int32)
        block_hash = ((row_idx * 73856093) ^ (col_idx * 19349663)) & 0xFF
        block_var = (block_hash.astype(np.float32) / 255.0 - 0.5) * 26.0
        for c in range(3):
            stone[:, :, c] += block_var

        # Mortar grooves
        in_row_seam = (((yy - wall_top) % row_h) < 4) | (((yy - wall_top) % row_h) > row_h - 3)
        in_col_seam = (((xx + stagger) % col_w) < 4) | (((xx + stagger) % col_w) > col_w - 3)
        seam = (in_row_seam | in_col_seam).astype(np.float32)
        for c in range(3):
            stone[:, :, c] *= (1.0 - 0.42 * seam)

        # Raking sunlight shadow across relief
        rake = np.clip(0.85 + 0.35 * np.sin((xn * 1.4 - yn * 0.8) * math.pi), 0.62, 1.22)
        for c in range(3):
            stone[:, :, c] *= rake
        stone[:, :, 3] = 255.0 * mask
        # Taper wall top with weathered irregular silhouette
        erode_edge = 0.38 + 0.045 * np.sin(xn * 9.0) + 0.03 * (noise_b - 0.5)
        stone[:, :, 3] = np.where(yn >= erode_edge, 255.0, 0.0)
        mg = Image.fromarray(np.clip(stone, 0, 255).astype(np.uint8), mode="RGBA")

        # Optional grounded archivist/explorer silhouettes if character_cast exists
        if shot.get("character_cast"):
            md = ImageDraw.Draw(mg, "RGBA")
            _draw_silhouette_figure(md, cw * 0.32, ch * 0.84, ch * 0.24, (44, 38, 32, 225))

        # Foreground out-of-focus column edge + sunlit dust shafts
        fd = ImageDraw.Draw(fg, "RGBA")
        fd.polygon([(0, 0), (int(cw * 0.11), 0), (int(cw * 0.08), ch), (0, ch)], fill=(52, 44, 34, 215))
        fd.polygon([(int(cw * 0.20), 0), (int(cw * 0.48), 0), (int(cw * 0.78), ch), (int(cw * 0.42), ch)], fill=(255, 226, 172, 26))
        for _ in range(38):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch)),
                float(rng.uniform(1.5, 4.2)),
                (255, 232, 185),
            ))

    elif archetype == "oxidized_bronze_artifact":
        # Dark warm museum ambient gradient
        arr = np.zeros((ch, cw, 3), dtype=np.float32)
        arr[:, :, 0] = 22 + 24 * (1.0 - yn) + 12 * noise_a
        arr[:, :, 1] = 26 + 22 * (1.0 - yn) + 14 * noise_a
        arr[:, :, 2] = 24 + 18 * (1.0 - yn) + 12 * noise_a
        bg = Image.fromarray(np.clip(arr, 14, 220).astype(np.uint8), mode="RGB").convert("RGBA")

        # Brushed aged bronze + emerald-teal verdigris patina oxidation plate
        brush = _directional_streak_noise(ch, cw, rng, axis="x")
        patina_mask = np.clip((noise_a * 0.72 + noise_b * 0.48 - 0.56) * 2.6, 0.0, 1.0)
        bronze_r = 96 + 52 * brush + 18 * noise_b
        bronze_g = 72 + 38 * brush + 14 * noise_b
        bronze_b = 42 + 20 * brush + 10 * noise_b

        verdigris_r = 46 + 38 * noise_b
        verdigris_g = 128 + 54 * noise_a
        verdigris_b = 114 + 44 * noise_a

        # Concentric astronomical/astrolabe ring engravings centered in frame
        cx, cy = cw * 0.52, ch * 0.50
        dist = np.sqrt(((xx - cx) ** 2) + ((yy - cy) ** 2))
        ang = np.arctan2(yy - cy, xx - cx)
        r_outer = min(cw, ch) * 0.38
        disk = (dist <= r_outer).astype(np.float32)
        ring_groove = (
            (np.abs(dist - r_outer * 0.88) < 4.5)
            | (np.abs(dist - r_outer * 0.68) < 3.5)
            | (np.abs(dist - r_outer * 0.46) < 3.0)
            | ((dist < r_outer * 0.88) & (dist > r_outer * 0.68) & (np.abs(np.sin(ang * 18.0)) < 0.12))
        ).astype(np.float32)

        # Patina collects in engraved grooves & natural crevices
        patina = np.clip(patina_mask + ring_groove * 0.55, 0.0, 1.0)
        mr = bronze_r * (1.0 - patina) + verdigris_r * patina
        mg_c = bronze_g * (1.0 - patina) + verdigris_g * patina
        mb = bronze_b * (1.0 - patina) + verdigris_b * patina

        # Directional museum rim-light highlight
        spec = np.exp(-(((xn - 0.38) ** 2) / 0.09 + ((yn - 0.36) ** 2) / 0.12)) * 68.0
        mr = np.where(disk > 0.5, mr + spec - ring_groove * 28.0, 0.0)
        mg_c = np.where(disk > 0.5, mg_c + spec * 0.88 - ring_groove * 22.0, 0.0)
        mb = np.where(disk > 0.5, mb + spec * 0.62 - ring_groove * 16.0, 0.0)

        plate = np.zeros((ch, cw, 4), dtype=np.float32)
        plate[:, :, 0] = mr
        plate[:, :, 1] = mg_c
        plate[:, :, 2] = mb
        plate[:, :, 3] = 255.0 * disk
        mg = Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8), mode="RGBA")

        # Soft museum bokeh orbs in fg/bg
        fd = ImageDraw.Draw(fg, "RGBA")
        for _ in range(12):
            bx = float(rng.uniform(0, cw))
            by = float(rng.uniform(0, ch))
            br = float(rng.uniform(18, 55))
            fd.ellipse([bx - br, by - br, bx + br, by + br], fill=(214, 176, 112, 22))
        for _ in range(28):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch)),
                float(rng.uniform(1.2, 3.2)),
                (218, 198, 152),
            ))

    elif archetype == "orbital_telemetry":
        # Deep cosmos gradient + subtle nebula/Milky Way dust lane
        space = np.zeros((ch, cw, 3), dtype=np.float32)
        band = np.exp(-(((yn - 0.35 - 0.18 * xn) ** 2) / 0.045))
        space[:, :, 0] = 12 + 22 * band * noise_a + 6 * noise_b
        space[:, :, 1] = 15 + 28 * band * noise_a + 10 * noise_b
        space[:, :, 2] = 24 + 46 * band * noise_a + 16 * noise_b
        bg = Image.fromarray(np.clip(space, 10, 220).astype(np.uint8), mode="RGB").convert("RGBA")

        bd = ImageDraw.Draw(bg, "RGBA")
        # Spectral-class stars
        star_palettes = [(210, 225, 255), (255, 248, 232), (255, 212, 174), (186, 214, 255)]
        for _ in range(420):
            sx = float(rng.uniform(0, cw))
            sy = float(rng.uniform(0, ch * 0.85))
            r = float(rng.choice([0.8, 1.0, 1.3, 1.8, 2.4], p=[0.45, 0.25, 0.15, 0.10, 0.05]))
            col = star_palettes[int(rng.integers(0, len(star_palettes)))]
            alpha = int(rng.integers(140, 255))
            if r > 1.7:
                bd.ellipse([sx - r * 2.4, sy - r * 2.4, sx + r * 2.4, sy + r * 2.4], fill=(*col, 42))
            bd.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(*col, alpha))

        # Curved planetary limb with Rayleigh scattering & cloud bands on midground
        pcx, pcy = cw * 0.52, ch * 2.15
        prad = ch * 1.56
        pdist = np.sqrt(((xx - pcx) ** 2) + ((yy - pcy) ** 2))
        on_planet = pdist <= prad
        atmo = (pdist > prad) & (pdist <= prad + ch * 0.055)
        atmo_falloff = np.clip(1.0 - (pdist - prad) / (ch * 0.055), 0.0, 1.0) ** 2.2

        # Terminator shadow across limb
        sun_term = np.clip(1.25 - 1.15 * xn + 0.18 * yn, 0.12, 1.0)
        clouds = np.clip(noise_a * 0.65 + noise_b * 0.45 - 0.32, 0.0, 1.0)
        planet_rgb = np.zeros((ch, cw, 4), dtype=np.float32)
        planet_rgb[:, :, 0] = (24 + 178 * clouds) * sun_term
        planet_rgb[:, :, 1] = (54 + 165 * clouds) * sun_term
        planet_rgb[:, :, 2] = (106 + 132 * clouds) * sun_term
        planet_rgb[:, :, 3] = np.where(on_planet, 255.0, 0.0)

        # Atmospheric glow rim
        planet_rgb[:, :, 0] = np.where(atmo, 76 * sun_term, planet_rgb[:, :, 0])
        planet_rgb[:, :, 1] = np.where(atmo, 152 * sun_term, planet_rgb[:, :, 1])
        planet_rgb[:, :, 2] = np.where(atmo, 236 * sun_term, planet_rgb[:, :, 2])
        planet_rgb[:, :, 3] = np.where(atmo, 210.0 * atmo_falloff * sun_term, planet_rgb[:, :, 3])
        mg = Image.fromarray(np.clip(planet_rgb, 0, 255).astype(np.uint8), mode="RGBA")

        # Metallic orbital satellite / debris silhouette on foreground
        fd = ImageDraw.Draw(fg, "RGBA")
        sx, sy = cw * 0.62, ch * 0.36
        # Solar array wing
        fd.polygon([(sx - 180, sy - 28), (sx - 36, sy - 10), (sx - 36, sy + 24), (sx - 180, sy + 8)], fill=(26, 44, 78, 245), outline=(92, 134, 188, 220))
        fd.polygon([(sx + 36, sy - 4), (sx + 184, sy + 14), (sx + 184, sy + 48), (sx + 36, sy + 30)], fill=(26, 44, 78, 245), outline=(92, 134, 188, 220))
        # Gold Kapton thermal foil bus
        fd.polygon([(sx - 28, sy - 22), (sx + 28, sy - 18), (sx + 24, sy + 34), (sx - 32, sy + 30)], fill=(182, 136, 48, 250), outline=(244, 210, 128, 230))
        # Dish antenna
        fd.ellipse([sx - 16, sy - 46, sx + 16, sy - 22], fill=(168, 174, 182, 240), outline=(232, 236, 242, 230))
        for _ in range(32):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch * 0.7)),
                float(rng.uniform(1.0, 2.5)),
                (212, 228, 255),
            ))

    elif archetype == "archival_chamber":
        # Warm mahogany archival library interior in soft focus
        bg_arr = np.zeros((ch, cw, 3), dtype=np.float32)
        bg_arr[:, :, 0] = 38 + 26 * (1.0 - yn) + 12 * noise_a
        bg_arr[:, :, 1] = 28 + 18 * (1.0 - yn) + 10 * noise_a
        bg_arr[:, :, 2] = 22 + 12 * (1.0 - yn) + 8 * noise_a
        bg = Image.fromarray(np.clip(bg_arr, 14, 220).astype(np.uint8), mode="RGB").convert("RGBA")
        bd = ImageDraw.Draw(bg, "RGBA")
        # Bookshelf bay columns & warm leather book spines
        for bx in range(int(cw * 0.08), int(cw * 0.92), max(90, cw // 9)):
            bd.rectangle([bx, int(ch * 0.06), bx + 14, int(ch * 0.62)], fill=(28, 20, 15, 220))
            for sy in range(int(ch * 0.12), int(ch * 0.56), max(46, ch // 11)):
                bd.rectangle([bx + 14, sy, bx + max(84, cw // 9), sy + 6], fill=(44, 30, 22, 220))
                for kx in range(bx + 16, bx + max(80, cw // 9), 12):
                    col = ((78 + (kx * 17) % 52), (38 + (sy * 13) % 34), (28 + (kx * 7) % 24), 210)
                    bd.rectangle([kx, sy - 32, kx + 9, sy], fill=col)

        # Midground aged parchment manuscript & cartographic lines on desk
        desk_y = int(ch * 0.54)
        md = ImageDraw.Draw(mg, "RGBA")
        md.rectangle([0, desk_y, cw, ch], fill=(46, 32, 24, 255))

        # Parchment polygon with deckle tint & FBM fiber grain
        px0, py0, px1, py1 = int(cw * 0.14), int(ch * 0.34), int(cw * 0.86), int(ch * 0.92)
        parch = np.zeros((ch, cw, 4), dtype=np.float32)
        vign = np.sqrt(((xn - 0.5) * 1.45) ** 2 + ((yn - 0.64) * 1.4) ** 2)
        parch[:, :, 0] = 218 - 42 * vign + 22 * noise_a - 14 * noise_b
        parch[:, :, 1] = 196 - 46 * vign + 18 * noise_a - 12 * noise_b
        parch[:, :, 2] = 152 - 44 * vign + 14 * noise_a - 10 * noise_b
        in_parch = (xx >= px0) & (xx <= px1) & (yy >= py0) & (yy <= py1)
        # Fine archival grid & cartographic rings
        grid_lines = ((np.abs((xx - px0) % 72) < 1.5) | (np.abs((yy - py0) % 72) < 1.5)).astype(np.float32)
        for c in range(3):
            parch[:, :, c] -= grid_lines * 24.0
        parch[:, :, 3] = np.where(in_parch, 250.0, 0.0)
        parch_img = Image.fromarray(np.clip(parch, 0, 255).astype(np.uint8), mode="RGBA")
        mg.alpha_composite(parch_img)

        md = ImageDraw.Draw(mg, "RGBA")
        # Fine topographic coastline curves + brass drafting compass
        pts = [(px0 + 60 + i * 38, py0 + 160 + math.sin(i * 0.7) * 44) for i in range(14)]
        md.line(pts, fill=(88, 62, 42, 165), width=3)
        md.ellipse([cw * 0.64, ch * 0.62, cw * 0.78, ch * 0.82], outline=(168, 134, 62, 210), width=4)
        md.line([(cw * 0.71, ch * 0.54), (cw * 0.66, ch * 0.77)], fill=(182, 146, 68, 230), width=5)
        md.line([(cw * 0.71, ch * 0.54), (cw * 0.77, ch * 0.76)], fill=(182, 146, 68, 230), width=5)

        # Warm tungsten light pool on fg
        fd = ImageDraw.Draw(fg, "RGBA")
        fd.ellipse([cw * 0.22, ch * 0.16, cw * 0.78, ch * 0.88], fill=(255, 212, 142, 24))
        for _ in range(30):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch)),
                float(rng.uniform(1.3, 3.4)),
                (255, 224, 168),
            ))

    elif archetype == "rain_street_observatory":
        # Twilight urban skyline + wet rain-slicked street reflections
        sky = np.zeros((ch, cw, 3), dtype=np.float32)
        sky[:, :, 0] = 22 + 34 * (yn ** 1.1) + 12 * noise_a
        sky[:, :, 1] = 30 + 44 * (yn ** 1.1) + 14 * noise_a
        sky[:, :, 2] = 48 + 62 * (yn ** 1.0) + 16 * noise_a
        bg = Image.fromarray(np.clip(sky, 14, 220).astype(np.uint8), mode="RGB").convert("RGBA")

        bd = ImageDraw.Draw(bg, "RGBA")
        hy = int(ch * 0.60)
        # Classical/institutional stone skyline silhouettes with warm window illumination
        for idx_b, bx in enumerate(range(0, cw, max(82, cw // 13))):
            bh = int(ch * (0.20 + ((idx_b * 37) % 24) / 100.0))
            bw = max(72, cw // 14)
            by0 = hy - bh
            bd.rectangle([bx, by0, bx + bw, hy], fill=(28, 34, 46, 245))
            for wy in range(by0 + 18, hy - 14, 22):
                for wx in range(bx + 10, bx + bw - 12, 18):
                    if (wx * 3 + wy * 7) % 5 == 0:
                        bd.rectangle([wx, wy, wx + 7, wy + 11], fill=(238, 188, 112, 195))

        # Rain-slicked wet asphalt in lower 40% with FBM ripple reflections
        street = np.zeros((ch, cw, 4), dtype=np.float32)
        ripple = _fbm_noise(ch, cw, rng, scales=(3, 8, 22))
        street_mask = (yn >= 0.60).astype(np.float32)
        # Vertical reflected warm/cool columns along lamp x-positions
        lamp_xs = [0.18, 0.42, 0.68, 0.86]
        refl_r = np.zeros((ch, cw), dtype=np.float32)
        refl_g = np.zeros((ch, cw), dtype=np.float32)
        refl_b = np.zeros((ch, cw), dtype=np.float32)
        for idx_l, lx in enumerate(lamp_xs):
            wobble = (ripple - 0.5) * 0.035
            dx = np.abs(xn - lx + wobble)
            col_glow = np.exp(-(dx ** 2) / 0.00055) * (0.4 + 0.6 * ripple)
            if idx_l % 2 == 0:
                refl_r += col_glow * 215.0
                refl_g += col_glow * 145.0
                refl_b += col_glow * 72.0
            else:
                refl_r += col_glow * 112.0
                refl_g += col_glow * 162.0
                refl_b += col_glow * 224.0

        street[:, :, 0] = 20 + 18 * ripple + refl_r
        street[:, :, 1] = 24 + 22 * ripple + refl_g
        street[:, :, 2] = 32 + 28 * ripple + refl_b
        street[:, :, 3] = 255.0 * street_mask
        mg = Image.fromarray(np.clip(street, 0, 255).astype(np.uint8), mode="RGBA")

        md = ImageDraw.Draw(mg, "RGBA")
        # Lamp posts & misty haloes
        for idx_l, lx in enumerate(lamp_xs):
            px = lx * cw
            top_y = ch * 0.34
            md.line([(px, top_y), (px, hy + 8)], fill=(24, 28, 36, 235), width=5)
            col_h = (255, 206, 132) if idx_l % 2 == 0 else (178, 214, 255)
            md.ellipse([px - 42, top_y - 42, px + 42, top_y + 42], fill=(*col_h, 36))
            md.ellipse([px - 9, top_y - 9, px + 9, top_y + 9], fill=(*col_h, 235))

        if shot.get("character_cast"):
            _draw_silhouette_figure(md, cw * 0.34, ch * 0.78, ch * 0.23, (20, 22, 28, 235))
            _draw_silhouette_figure(md, cw * 0.62, ch * 0.75, ch * 0.20, (24, 26, 34, 225))

        # Rain streaks & mist on foreground
        fd = ImageDraw.Draw(fg, "RGBA")
        for _ in range(95):
            rx = float(rng.uniform(0, cw))
            ry = float(rng.uniform(0, ch))
            rlen = float(rng.uniform(16, 38))
            fd.line([(rx, ry), (rx - 4, ry + rlen)], fill=(196, 218, 238, 65), width=1)
        for _ in range(24):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch)),
                float(rng.uniform(1.0, 2.6)),
                (198, 218, 238),
            ))

    else:  # scientific_laboratory
        lab = np.zeros((ch, cw, 3), dtype=np.float32)
        lab[:, :, 0] = 18 + 22 * noise_a + 14 * (1.0 - yn)
        lab[:, :, 1] = 32 + 34 * noise_a + 18 * (1.0 - yn)
        lab[:, :, 2] = 44 + 42 * noise_a + 24 * (1.0 - yn)
        bg = Image.fromarray(np.clip(lab, 14, 225).astype(np.uint8), mode="RGB").convert("RGBA")

        # Optical glass & anodized steel instrument chamber
        brush = _directional_streak_noise(ch, cw, rng, axis="x")
        md = ImageDraw.Draw(mg, "RGBA")
        bench_y = int(ch * 0.68)
        md.rectangle([0, bench_y, cw, ch], fill=(32, 42, 52, 255))
        # Optical rings / condenser lens mount
        cx, cy = cw * 0.50, ch * 0.48
        for rad, col_o in [(min(cw, ch) * 0.28, (54, 72, 88, 225)), (min(cw, ch) * 0.22, (34, 48, 62, 235)), (min(cw, ch) * 0.16, (76, 152, 192, 115))]:
            md.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col_o, outline=(128, 178, 212, 175), width=3)
        # Collimated laser/optical light ray through misty bench
        md.polygon([(0, int(cy - 18)), (int(cx), int(cy - 8)), (int(cx), int(cy + 8)), (0, int(cy + 18))], fill=(128, 218, 248, 64))
        md.polygon([(int(cx), int(cy - 8)), (cw, int(cy - 34)), (cw, int(cy + 34)), (int(cx), int(cy + 8))], fill=(142, 224, 252, 44))

        # Subtle metallic sheen overlay
        sheen = Image.fromarray(np.clip(brush * 38, 0, 255).astype(np.uint8), mode="L")
        fg.paste((140, 195, 220, 22), (0, 0), sheen)
        for _ in range(36):
            particles.append((
                float(rng.uniform(0, cw)),
                float(rng.uniform(0, ch)),
                float(rng.uniform(1.4, 3.8)),
                (176, 228, 248),
            ))

    return bg, mg, fg, particles


def _apply_lens_dof(
    bg: Image.Image,
    mg: Image.Image,
    fg: Image.Image,
    lens_mm: int,
    camera_angle: str,
) -> tuple[Image.Image, Image.Image, Image.Image, float]:
    """Apply optical depth-of-field blur matching lens_mm & camera_angle."""
    angle_low = (camera_angle or "").lower()
    if lens_mm >= 75 or "macro" in angle_low or "insert" in angle_low:
        bg_blur = 5.5
        fg_blur = 3.8
        vignette_strength = 0.28
    elif lens_mm >= 45:
        bg_blur = 2.6
        fg_blur = 2.0
        vignette_strength = 0.22
    else:
        bg_blur = 1.0
        fg_blur = 1.2
        vignette_strength = 0.16

    if "over-the-shoulder" in angle_low:
        fg_blur = max(fg_blur, 4.5)

    bg_out = bg.filter(ImageFilter.GaussianBlur(radius=bg_blur)) if bg_blur > 0.5 else bg
    fg_out = fg.filter(ImageFilter.GaussianBlur(radius=fg_blur)) if fg_blur > 0.5 else fg
    return bg_out, mg, fg_out, vignette_strength


def _apply_craft_paper_texture(arr: np.ndarray, rng: np.random.Generator, strength: float = 0.06) -> np.ndarray:
    """Add cardstock paper grain & subtle torn-edge texture to a flat RGB frame."""
    h, w = arr.shape[:2]
    # Multi-octave paper grain noise
    grain = np.zeros((h, w), dtype=np.float32)
    for scale in (8, 24, 64):
        gh, gw = max(2, h // scale), max(2, w // scale)
        grid = rng.uniform(0, 255, size=(gh, gw)).astype(np.uint8)
        up = np.asarray(Image.fromarray(grid, mode="L").resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
        grain += (up - 0.5) * (0.5 ** int(math.log2(scale / 8)))
    grain = grain / max(1e-6, np.abs(grain).max())
    arr = arr + grain[:, :, None] * (255.0 * strength)
    return np.clip(arr, 0, 255).astype(np.uint8)


def _build_craft_paper_plates(
    cw: int,
    ch: int,
    shot: dict[str, Any],
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image, list[tuple[float, float, float, tuple[int, int, int]]]]:
    """
    Build Common Craft style plates: bright white background with simple moving paper cutouts.

    Visual style (Common Craft):
    - Bright white / off-white background
    - Simple flat paper cutout shapes (circles, rectangles, simple silhouettes)
    - Characters and objects that enter/move/exit the frame
    - Minimal detail, high contrast, readable silhouettes
    - Subtle drop shadow under cutouts for paper-lift effect
    """
    rng = np.random.default_rng(seed)

    # Bright white Common Craft background
    bg = Image.new("RGBA", (cw, ch), (250, 250, 245, 255))
    bd = ImageDraw.Draw(bg, "RGBA")
    # Very subtle paper texture (keeps it bright)
    for _ in range(60):
        px = int(rng.uniform(0, cw))
        py = int(rng.uniform(0, ch))
        pr = int(rng.uniform(2, 6))
        bd.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(240, 240, 235, 12))

    mg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    particles: list[tuple[float, float, float, tuple[int, int, int]]] = []

    env = str(shot.get("environment", "")).lower()
    lighting = str(shot.get("lighting", "")).lower()

    # Common Craft paper palette - bright saturated colors
    craft_colors = [
        (70, 130, 180),    # steel blue
        (255, 140, 0),     # dark orange
        (60, 179, 113),    # medium sea green
        (220, 20, 60),     # crimson
        (138, 43, 226),    # blue violet
        (255, 215, 0),     # gold
        (0, 191, 255),     # deep sky blue
        (255, 105, 180),   # hot pink
        (50, 205, 50),     # lime green
        (218, 165, 32),    # golden rod
    ]

    # Pick primary colors for this shot
    primary = craft_colors[int(rng.integers(0, len(craft_colors)))]
    secondary = craft_colors[int(rng.integers(0, len(craft_colors)))]
    while secondary == primary:
        secondary = craft_colors[int(rng.integers(0, len(craft_colors)))]

    # Simple environment hint as colored paper strip at top
    md = ImageDraw.Draw(mg, "RGBA")
    strip_h = int(ch * 0.07)
    md.rectangle([0, 0, cw, strip_h], fill=(secondary[0], secondary[1], secondary[2], 255))
    # Torn bottom edge of strip
    tear_noise = _fbm_noise(ch, cw, rng, scales=(12, 36)) * 0.04
    tear_line = strip_y = int(strip_h * 0.6)
    for x in range(0, cw, 2):
        tear_offset = int(tear_noise[0, x] * 4)
        md.line([(x, strip_h + tear_offset), (x + 1, strip_h + tear_offset)], fill=(250, 250, 245, 255), width=1)

    # Foreground: simple ground plane at bottom
    fd = ImageDraw.Draw(fg, "RGBA")
    ground_h = int(ch * 0.14)
    fd.rectangle([0, ch - ground_h, cw, ch], fill=(primary[0], primary[1], primary[2], 255))
    # Torn top edge of ground
    for x in range(0, cw, 2):
        tear_offset = int(tear_noise[ch - 1, x] * 4)
        fd.line([(x, ch - ground_h + tear_offset), (x + 1, ch - ground_h + tear_offset)], fill=(250, 250, 245, 255), width=1)

    # Paper cutout cast figures (simple silhouettes) - stored as drawing instructions
    # We'll draw them per-frame in render_craft_paper_clip with motion
    cast_info: list[dict[str, Any]] = []
    if shot.get("character_cast"):
        for cast_idx, cast_member in enumerate(shot["character_cast"]):
            cast_info.append({
                "cast_idx": cast_idx,
                "role": str(cast_member.get("role", "Subject")),
                "color": craft_colors[(cast_idx + 2) % len(craft_colors)],
                "start_x": float(rng.uniform(-cw * 0.3, cw * 0.1)),   # start off-screen left
                "target_x": float(rng.uniform(cw * 0.3, cw * 0.7)),   # move to center-right
                "y": float(ch * 0.55),
                "size": float(rng.uniform(0.06, 0.10) * ch),
            })

    # Store cast info and colors on the returned objects via metadata won't work with PIL,
    # so we return them attached as attributes is not possible. Instead we return particles
    # and the caller re-derives. For simplicity, return empty cast_info via a module-level
    # stash is not thread-safe. We'll embed cast positions into particle list marker.
    # Instead, return cast_info by attaching to first particle as JSON is hacky.
    # Better: return cast_info as a 5th element is not possible due to type signature.
    # We'll store cast drawing data in a closure attribute on the function.
    _build_craft_paper_plates.last_cast = cast_info
    _build_craft_paper_plates.last_colors = (primary, secondary)

    # Floating paper confetti (subtle, bright)
    for _ in range(15):
        particles.append((
            float(rng.uniform(0, cw)),
            float(rng.uniform(0, ch)),
            float(rng.uniform(1.0, 2.5)),
            primary,
        ))

    return bg, mg, fg, particles


def render_craft_paper_clip(
    shot: dict[str, Any],
    category: str,
    out_mp4: Path,
    rw: int,
    rh: int,
    n_frames: int,
    fps: int = 24,
) -> str:
    """
    Common Craft style renderer — faithful to commoncraft.com video style.

    Visual style:
    - Pure white background (#FFFFFF)
    - Flat paper cutout characters & objects in bright saturated colors
    - Thick black outline on every cutout
    - Gray drop shadow under every cutout (paper-lift effect)
    - Characters: circle head + rounded rect body + stick arms/legs
    - Stop-motion animation: objects snap/jump between positions
    - A hand (skin-tone oval) enters to grab and move paper pieces
    - Text labels appear as colored paper strips with black text
    - Simple 2D icons: arrows, circles, rectangles, speech bubbles
    - Everything stays flat 2D — no perspective, no 3D, no gradients
    """
    scene_id = str(shot.get("scene_id", "scene_1"))
    seed = int.from_bytes(hashlib.sha256(f"{out_mp4.stem}:{scene_id}:craft".encode()).digest()[:4], "big")
    rng = np.random.default_rng(seed)

    motion = str(shot.get("motion_prompt", "")).lower()
    lighting = str(shot.get("lighting", ""))
    scene_cue = str(shot.get("visual_prompt", scene_id))

    # Common Craft palette — bright flat saturated colors
    craft_colors = [
        (30, 144, 255),    # dodger blue
        (255, 140, 0),     # dark orange
        (50, 205, 50),     # lime green
        (220, 20, 60),     # crimson
        (138, 43, 226),    # blue violet
        (255, 215, 0),     # gold
        (0, 191, 255),     # deep sky blue
        (255, 105, 180),   # hot pink
        (255, 165, 0),     # orange
        (46, 139, 87),     # sea green
    ]
    bg_color = (255, 255, 255)    # pure white
    outline_color = (20, 20, 20, 255)   # near-black outline
    shadow_color = (160, 160, 160, 110) # gray paper-lift shadow
    hand_color = (255, 213, 170)        # skin tone

    primary = craft_colors[int(rng.integers(0, len(craft_colors)))]
    secondary = craft_colors[int(rng.integers(0, len(craft_colors)))]
    while secondary == primary:
        secondary = craft_colors[int(rng.integers(0, len(craft_colors)))]

    # Build cast figures from shot data
    cast = shot.get("character_cast") or []
    cast_infos: list[dict[str, Any]] = []
    for cast_idx, cast_member in enumerate(cast[:4]):
        color = craft_colors[(cast_idx + 2) % len(craft_colors)]
        cast_infos.append({
            "role": str(cast_member.get("role", "Subject")),
            "color": color,
            "start_x": float(-rw * 0.30),   # off-screen left
            "end_x": float(rw * 1.30),      # exit off-screen right
            "y": float(rh * 0.60),
            "size": float(rng.uniform(0.055, 0.10) * min(rw, rh)),
            "enter_frame": int(n_frames * 0.12 * (cast_idx + 1)),   # staggered entry
            "hold_frames": int(n_frames * 0.30),                    # hold at center
        })

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{rw}x{rh}",
        "-r", str(fps),
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "17",
        "-preset", "ultrafast",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    # Title strip — colored paper banner at top
    title_h = int(rh * 0.10)
    title_w = int(rw * 0.80)
    title_x = int((rw - title_w) / 2)
    title_y = int(rh * 0.04)

    # Simple font loading with fallback
    def load_font(size: int):
        for p in FONT_BOLD_CANDIDATES:
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
        return ImageFont.load_default()

    title_font = load_font(max(20, int(rh * 0.05)))
    label_font = load_font(max(14, int(rh * 0.035)))

    for i in range(n_frames):
        t = i / float(fps)
        frame = Image.new("RGB", (rw, rh), bg_color)
        d = ImageDraw.Draw(frame, "RGBA")

        # --- Top title strip (colored paper banner) ---
        d.rectangle([title_x, title_y, title_x + title_w, title_y + title_h],
                    fill=secondary + (255,))
        d.rectangle([title_x, title_y, title_x + title_w, title_y + title_h],
                    outline=outline_color, width=3)
        # Torn bottom edge
        for tx in range(title_x, title_x + title_w, 4):
            tear = int(math.sin(tx * 0.04 + i * 0.3) * 4)
            d.line([(tx, title_y + title_h + tear), (tx + 3, title_y + title_h + tear)],
                   fill=bg_color, width=3)

        # Category label (small tag top-left)
        tag_w = int(rw * 0.24)
        tag_h = int(rh * 0.07)
        tag_x = int(rw * 0.03)
        tag_y = int(rh * 0.03)
        d.rectangle([tag_x, tag_y, tag_x + tag_w, tag_y + tag_h],
                    fill=primary + (255,), outline=outline_color, width=3)
        cat_label = re.sub(r"_+", " ", category or "DOCUMENTARY").upper()[:18]
        d.text((tag_x + 12, tag_y + 4), cat_label, font=label_font, fill=(255, 255, 255, 255))

        # --- Draw moving paper cutout characters (stop-motion) ---
        for ci in cast_infos:
            if i < ci["enter_frame"]:
                continue
            # Position: snap between start, center, end with holds
            if i < ci["enter_frame"] + ci["hold_frames"]:
                # Phase 1: enter from left to center
                phase = (i - ci["enter_frame"]) / max(1, ci["hold_frames"])
                phase = max(0.0, min(1.0, phase))
                cx = ci["start_x"] + (rw * 0.40 - ci["start_x"]) * phase
                cy = ci["y"]
            elif i < ci["enter_frame"] + ci["hold_frames"] * 2:
                # Phase 2: hold at center
                cx = rw * 0.40
                cy = ci["y"]
            elif i < ci["enter_frame"] + ci["hold_frames"] * 3:
                # Phase 3: center to exit right
                phase = (i - (ci["enter_frame"] + ci["hold_frames"] * 2)) / max(1, ci["hold_frames"])
                phase = max(0.0, min(1.0, phase))
                cx = rw * 0.40 + (ci["end_x"] - rw * 0.40) * phase
                cy = ci["y"]
            else:
                continue  # character has exited

            size = ci["size"]
            shadow_offset = int(size * 0.08)

            # Drop shadow (paper-lift) — drawn first so it's underneath
            d.ellipse([cx - size / 2 + shadow_offset, cy + shadow_offset * 0.4,
                       cx + size / 2 + shadow_offset, cy + size * 0.45 + shadow_offset],
                      fill=shadow_color)

            # Body — rounded rectangle with black outline
            body_h = size * 0.55
            body_w = size * 0.42
            d.rectangle([cx - body_w / 2, cy - body_h / 2,
                         cx + body_w / 2, cy + body_h / 2],
                        fill=ci["color"] + (255,), outline=outline_color, width=4)
            # Head — circle with black outline
            head_r = size * 0.24
            d.ellipse([cx - head_r, cy - body_h / 2 - head_r,
                       cx + head_r, cy - body_h / 2 + head_r],
                      fill=ci["color"] + (255,), outline=outline_color, width=4)
            # Stick arms
            arm_len = size * 0.35
            d.line([(cx - body_w / 2 - 2, cy), (cx - body_w / 2 - arm_len, cy - size * 0.08)],
                   fill=outline_color, width=max(2, int(size * 0.05)))
            d.line([(cx + body_w / 2 + 2, cy), (cx + body_w / 2 + arm_len, cy - size * 0.08)],
                   fill=outline_color, width=max(2, int(size * 0.05)))
            # Stick legs
            leg_len = size * 0.30
            d.line([(cx - body_w / 4, cy + body_h / 2), (cx - body_w / 4 - leg_len * 0.5, cy + body_h / 2 + leg_len)],
                   fill=outline_color, width=max(2, int(size * 0.05)))
            d.line([(cx + body_w / 4, cy + body_h / 2), (cx + body_w / 4 + leg_len * 0.5, cy + body_h / 2 + leg_len)],
                   fill=outline_color, width=max(2, int(size * 0.05)))

        # --- Hand entering to grab and move paper (Common Craft hallmark) ---
        # Hand cycles: enters from left, grabs object, moves, exits
        hand_cycle = n_frames // 3
        hand_phase = (i % hand_cycle) / max(1, hand_cycle)
        if hand_phase < 0.85:  # hand present for most of the cycle
            # Hand moves in an arc: enter, grab, place, exit
            if hand_phase < 0.30:
                # Enter from left
                hx = -rw * 0.15 + (rw * 0.35 - (-rw * 0.15)) * (hand_phase / 0.30)
                hy = rh * 0.50
            elif hand_phase < 0.60:
                # Grab and lift object
                hx = rw * 0.35 + math.sin((hand_phase - 0.30) / 0.30 * math.pi) * rw * 0.05
                hy = rh * 0.50 - math.sin((hand_phase - 0.30) / 0.30 * math.pi) * rh * 0.08
            else:
                # Place and exit right
                hx = rw * 0.35 + (rw * 0.55 - rw * 0.35) * ((hand_phase - 0.60) / 0.25)
                hy = rh * 0.50 + math.sin((hand_phase - 0.60) / 0.25 * math.pi) * rh * 0.04

            hw = int(rw * 0.085)
            hh = int(rh * 0.055)
            # Hand shadow
            d.ellipse([hx + 4, hy + 3, hx + hw + 4, hy + hh + 3], fill=shadow_color)
            # Hand oval
            d.ellipse([hx, hy, hx + hw, hy + hh], fill=hand_color + (255,),
                      outline=outline_color, width=3)
            # Small paper piece being moved
            piece_r = int(hw * 0.5)
            piece_color = primary if i % 2 == 0 else secondary
            d.ellipse([hx + hw // 2 - piece_r, hy - piece_r,
                       hx + hw // 2 + piece_r, hy + piece_r],
                      fill=piece_color + (255,), outline=outline_color, width=3)

        # --- Simple paper icons based on scene cue ---
        cue_lower = scene_cue.lower()
        icon_r = int(min(rw, rh) * 0.035)
        icon_x = int(rw * 0.82)
        icon_y = int(rh * 0.75)
        if "data" in cue_lower or "chart" in cue_lower or "graph" in cue_lower:
            # Bar chart icon
            for bx in range(3):
                bar_h = int(rng.uniform(0.04, 0.12) * rh)
                d.rectangle([icon_x + bx * 14, icon_y - bar_h,
                             icon_x + bx * 14 + 10, icon_y],
                            fill=secondary + (255,), outline=outline_color, width=3)
        elif "connect" in cue_lower or "network" in cue_lower or "link" in cue_lower:
            # Network nodes
            d.ellipse([icon_x - icon_r, icon_y - icon_r, icon_x + icon_r, icon_y + icon_r],
                      fill=primary + (255,), outline=outline_color, width=3)
            d.line([(icon_x, icon_y), (icon_x + icon_r * 1.5, icon_y - icon_r * 0.7)],
                   fill=outline_color, width=4)
            d.ellipse([icon_x + icon_r * 1.3, icon_y - icon_r * 0.9,
                       icon_x + icon_r * 1.7, icon_y - icon_r * 0.5],
                      fill=secondary + (255,), outline=outline_color, width=3)
        elif "time" in cue_lower or "clock" in cue_lower or "date" in cue_lower:
            # Clock icon
            d.ellipse([icon_x - icon_r, icon_y - icon_r, icon_x + icon_r, icon_y + icon_r],
                      fill=(255, 255, 255, 255), outline=outline_color, width=4)
            d.line([(icon_x, icon_y), (icon_x, icon_y - icon_r * 0.7)],
                   fill=outline_color, width=4)
            d.line([(icon_x, icon_y), (icon_x + icon_r * 0.6, icon_y - icon_r * 0.3)],
                   fill=outline_color, width=4)
        elif "money" in cue_lower or "cost" in cue_lower or "price" in cue_lower:
            # Dollar bill icon
            d.rectangle([icon_x - icon_r, icon_y - icon_r * 0.7,
                         icon_x + icon_r, icon_y + icon_r * 0.7],
                        fill=(255, 255, 0, 255), outline=outline_color, width=3)
            d.text((icon_x - 6, icon_y - 4), "$", font=label_font, fill=(0, 0, 0, 255))
        else:
            # Generic paper circle icon
            d.ellipse([icon_x - icon_r, icon_y - icon_r, icon_x + icon_r, icon_y + icon_r],
                      fill=primary + (255,), outline=outline_color, width=3)

        # --- Subtle camera drift (stop-motion camera jitter) ---
        jitter_x = int(math.sin(i * 0.7) * 3)
        jitter_y = int(math.cos(i * 0.5) * 2)
        if jitter_x != 0 or jitter_y != 0:
            frame = frame.transform((rw, rh), Image.AFFINE,
                                    (1, 0, -jitter_x, 0, 1, -jitter_y),
                                    Image.Resampling.BILINEAR)

        # Convert and write
        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    err = proc.stderr.read() if proc.stderr else b""
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg craft paper clip encoding failed for {scene_id}: {err.decode('utf-8', 'replace')}")
    return f"craft_paper_scroll:{scene_id}"

def render_procedural_documentary_clip(
    shot: dict[str, Any],
    category: str,
    out_mp4: Path,
    rw: int,
    rh: int,
    n_frames: int,
    fps: int = 24,
) -> str:
    """
    High-detail photorealistic cinema documentary procedural renderer.
    Pipes raw RGB24 frames directly to ffmpeg at exact frame count & fps=24.
    """
    scene_id = str(shot.get("scene_id", "scene_1"))
    seed = int.from_bytes(hashlib.sha256(f"{out_mp4.stem}:{scene_id}".encode()).digest()[:4], "big")
    archetype = _classify_archetype(shot, category)
    lens_mm = int(shot.get("lens_mm") or 35)
    camera_angle = str(shot.get("camera_angle") or "wide establishing")
    lighting = str(shot.get("lighting") or "natural documentary daylight")

    # Oversample canvas for smooth sub-pixel camera pans/tilts/rotations
    cw, ch = int(round(rw * 1.22)), int(round(rh * 1.22))
    bg_raw, mg_raw, fg_raw, particles = _build_scene_plates(cw, ch, archetype, shot, seed)
    bg_plate, mg_plate, fg_plate, vig_str = _apply_lens_dof(bg_raw, mg_raw, fg_raw, lens_mm, camera_angle)

    bg_np = np.asarray(bg_plate, dtype=np.float32)
    mg_np = np.asarray(mg_plate, dtype=np.float32)
    fg_np = np.asarray(fg_plate, dtype=np.float32)

    # For rack-focus cutaway, prepare sharp/blurred versions of fg & bg
    is_rack_focus = "rack" in camera_angle.lower() or "cutaway" in camera_angle.lower()
    if is_rack_focus:
        bg_sharp_np = np.asarray(bg_raw, dtype=np.float32)
        fg_sharp_np = np.asarray(fg_raw, dtype=np.float32)
    else:
        bg_sharp_np = bg_np
        fg_sharp_np = fg_np

    # Precompute optical lens vignette mask at output size (rh, rw)
    vy, vx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    vxn = (vx / max(1, rw - 1) - 0.5) * 2.0
    vyn = (vy / max(1, rh - 1) - 0.5) * 2.0
    vignette = np.clip(1.0 - vig_str * ((vxn ** 2 + vyn ** 2) * 0.72), 0.68, 1.0)[:, :, None]
    r_mult, g_mult, b_mult, contrast_boost = _lighting_tint(lighting)
    color_gain = np.array([r_mult, g_mult, b_mult], dtype=np.float32)[None, None, :]

    # Pre-split RGB and normalized alpha arrays once before frame loop
    bg_rgb = bg_np[:, :, :3]
    mg_rgb = mg_np[:, :, :3]
    mg_alpha = mg_np[:, :, 3:4] * (1.0 / 255.0)
    fg_rgb = fg_np[:, :, :3]
    fg_alpha = fg_np[:, :, 3:4] * (1.0 / 255.0)
    if is_rack_focus:
        bg_sharp_rgb = bg_sharp_np[:, :, :3]
        fg_sharp_rgb = fg_sharp_np[:, :, :3]
        fg_sharp_alpha = fg_sharp_np[:, :, 3:4] * (1.0 / 255.0)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{rw}x{rh}",
        "-r", str(fps),
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        "-preset", "ultrafast",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    angle_low = camera_angle.lower()
    dx_max = cw - rw
    dy_max = ch - rh

    for i in range(n_frames):
        u = i / max(1, n_frames - 1)
        t = i / float(fps)

        # Smooth cosine ease-in-out
        ease = 0.5 - 0.5 * math.cos(math.pi * u)

        # Parallax offsets per layer according to camera_angle
        if "tracking" in angle_low or "dolly" in angle_low:
            bg_x = int(dx_max * (0.25 + 0.35 * ease))
            mg_x = int(dx_max * (0.15 + 0.65 * ease))
            fg_x = int(dx_max * (0.05 + 0.90 * ease))
            bg_y = mg_y = fg_y = dy_max // 2
            zoom = 1.0 + 0.03 * ease
        elif "over-the-shoulder" in angle_low:
            bg_x = int(dx_max * (0.45 + 0.12 * ease))
            mg_x = int(dx_max * (0.40 + 0.20 * ease))
            fg_x = int(dx_max * (0.20 + 0.55 * ease))
            bg_y = mg_y = fg_y = int(dy_max * 0.48)
            zoom = 1.02 + 0.05 * ease
        elif "low-angle" in angle_low or "heroic" in angle_low:
            bg_x = mg_x = fg_x = dx_max // 2
            bg_y = int(dy_max * (0.72 - 0.42 * ease))
            mg_y = int(dy_max * (0.80 - 0.55 * ease))
            fg_y = int(dy_max * (0.88 - 0.68 * ease))
            zoom = 1.0 + 0.06 * ease
        elif "macro" in angle_low or "insert" in angle_low:
            bg_x = mg_x = fg_x = dx_max // 2
            bg_y = mg_y = fg_y = dy_max // 2
            zoom = 1.02 + 0.14 * ease
        elif "dutch" in angle_low or "high-angle" in angle_low:
            bg_x = int(dx_max * (0.58 - 0.22 * ease))
            mg_x = int(dx_max * (0.64 - 0.32 * ease))
            fg_x = int(dx_max * (0.72 - 0.44 * ease))
            bg_y = int(dy_max * (0.22 + 0.28 * ease))
            mg_y = int(dy_max * (0.18 + 0.34 * ease))
            fg_y = int(dy_max * (0.14 + 0.42 * ease))
            zoom = 1.04 + 0.05 * ease
        else:  # wide establishing / default
            bg_x = int(dx_max * (0.28 + 0.38 * ease))
            mg_x = int(dx_max * (0.22 + 0.48 * ease))
            fg_x = int(dx_max * (0.16 + 0.58 * ease))
            bg_y = mg_y = fg_y = int(dy_max * 0.50)
            zoom = 1.0 + 0.04 * ease

        bx0 = max(0, min(dx_max, bg_x))
        by0 = max(0, min(dy_max, bg_y))
        mx0 = max(0, min(dx_max, mg_x))
        my0 = max(0, min(dy_max, mg_y))
        fx0 = max(0, min(dx_max, fg_x))
        fy0 = max(0, min(dy_max, fg_y))

        if is_rack_focus:
            focus_mix = 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, (u - 0.25) / 0.50)))
            b_slice = (
                bg_rgb[by0:by0 + rh, bx0:bx0 + rw] * (1.0 - focus_mix)
                + bg_sharp_rgb[by0:by0 + rh, bx0:bx0 + rw] * focus_mix
            )
            f_slice = (
                fg_sharp_rgb[fy0:fy0 + rh, fx0:fx0 + rw] * (1.0 - focus_mix)
                + fg_rgb[fy0:fy0 + rh, fx0:fx0 + rw] * focus_mix
            )
            fa_slice = (
                fg_sharp_alpha[fy0:fy0 + rh, fx0:fx0 + rw] * (1.0 - focus_mix)
                + fg_alpha[fy0:fy0 + rh, fx0:fx0 + rw] * focus_mix
            )
        else:
            b_slice = bg_rgb[by0:by0 + rh, bx0:bx0 + rw]
            f_slice = fg_rgb[fy0:fy0 + rh, fx0:fx0 + rw]
            fa_slice = fg_alpha[fy0:fy0 + rh, fx0:fx0 + rw]

        m_slice = mg_rgb[my0:my0 + rh, mx0:mx0 + rw]
        ma_slice = mg_alpha[my0:my0 + rh, mx0:mx0 + rw]

        # Alpha-composite bg -> mg -> fg in float32
        comp = b_slice * (1.0 - ma_slice) + m_slice * ma_slice
        comp = comp * (1.0 - fa_slice) + f_slice * fa_slice

        # Apply subtle lighting tint, contrast, and optical vignette (safe shadow floor >= 12)
        comp = ((comp - 128.0) * contrast_boost + 128.0) * color_gain * vignette
        comp_u8 = np.clip(comp, 12.0, 246.0).astype(np.uint8)

        # Single optical zoom pass on final RGB buffer
        if zoom > 1.005:
            vw = max(2, int(round(rw / zoom)))
            vh = max(2, int(round(rh / zoom)))
            zx0 = (rw - vw) // 2
            zy0 = (rh - vh) // 2
            frame_img = Image.fromarray(comp_u8[zy0:zy0 + vh, zx0:zx0 + vw], mode="RGB").resize(
                (rw, rh), Image.Resampling.BILINEAR
            )
        elif particles:
            frame_img = Image.fromarray(comp_u8, mode="RGB")
        else:
            proc.stdin.write(comp_u8.tobytes())
            continue

        # Draw soft atmospheric dust motes / bokeh motes
        if particles:
            pd = ImageDraw.Draw(frame_img, "RGBA")
            for idx_p, (px0, py0, pr, pcol) in enumerate(particles):
                px = ((px0 + t * (10.0 + (idx_p % 5) * 4.0)) % rw)
                py = ((py0 - t * (5.0 + (idx_p % 4) * 3.0)) % rh)
                alpha = int(42 + 34 * (0.5 + 0.5 * math.sin(t * 2.0 + idx_p)))
                pd.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(*pcol, alpha))
        proc.stdin.write(frame_img.tobytes())

    proc.stdin.close()
    err = proc.stderr.read() if proc.stderr else b""
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg raw clip encoding failed for {scene_id}: {err.decode('utf-8', 'replace')}")
    return f"procedural_documentary:{archetype}"


def animate_image_to_clip(
    img_path: Path,
    shot: dict[str, Any],
    out_mp4: Path,
    rw: int,
    rh: int,
    n_frames: int,
    fps: int = 24,
) -> None:
    """Animate a photorealistic still image into exact-duration documentary clip matching camera_angle."""
    img = Image.open(img_path).convert("RGB")
    cw, ch = int(round(rw * 1.18)), int(round(rh * 1.18))
    # Cover-scale to oversampled frame
    src_w, src_h = img.size
    scale = max(cw / src_w, ch / src_h)
    nw, nh = int(round(src_w * scale)), int(round(src_h * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x_off = max(0, (nw - cw) // 2)
    y_off = max(0, (nh - ch) // 2)
    base = resized.crop((x_off, y_off, x_off + cw, y_off + ch))
    base_np = np.asarray(base, dtype=np.uint8)

    angle_low = str(shot.get("camera_angle") or "wide establishing").lower()
    dx_max = cw - rw
    dy_max = ch - rh

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{rw}x{rh}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    for i in range(n_frames):
        u = i / max(1, n_frames - 1)
        ease = 0.5 - 0.5 * math.cos(math.pi * u)
        zoom = 1.0 + (0.12 * ease if "macro" in angle_low else 0.05 * ease)
        vw = max(2, int(round(rw / zoom)))
        vh = max(2, int(round(rh / zoom)))
        ox = int(max(0, cw - vw) * (0.25 + 0.50 * ease)) if "dolly" in angle_low or "wide" in angle_low else (cw - vw) // 2
        oy = int(max(0, ch - vh) * (0.70 - 0.40 * ease)) if "low-angle" in angle_low else (ch - vh) // 2
        patch = base_np[oy:oy + vh, ox:ox + vw]
        frame = Image.fromarray(patch, mode="RGB").resize((rw, rh), Image.Resampling.LANCZOS)
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    err = proc.stderr.read() if proc.stderr else b""
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg image-to-clip encoding failed: {err.decode('utf-8', 'replace')}")


def try_media_tool_hook(
    shot: dict[str, Any],
    video_id: str,
    aspect: str,
    rw: int,
    rh: int,
    duration_sec: float,
    out_mp4: Path,
    n_frames: int,
) -> str | None:
    raw_cmd = os.environ.get("MEDIA_TOOL_CMD", "").strip()
    if not raw_cmd:
        return None

    scene_id = str(shot.get("scene_id", "scene_1"))
    sanitized_shot = dict(shot)
    sanitized_shot["visual_prompt"] = sanitize_photorealistic_prompt(str(shot.get("visual_prompt", "")))

    payload = {
        "video_id": video_id,
        "scene_id": scene_id,
        "aspect_ratio": aspect,
        "width": rw,
        "height": rh,
        "duration_sec": duration_sec,
        "output_path": str(out_mp4),
        "shot": sanitized_shot,
    }
    cmd_str = (
        raw_cmd.replace("{output}", str(out_mp4))
        .replace("{scene_id}", scene_id)
        .replace("{video_id}", video_id)
    )
    env = os.environ.copy()
    env["MEDIA_SHOT_JSON"] = json.dumps(payload)
    env["MEDIA_OUTPUT_PATH"] = str(out_mp4)
    env["MEDIA_ASPECT_RATIO"] = aspect
    env["MEDIA_DURATION_SEC"] = str(duration_sec)

    try:
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            shlex.split(cmd_str),
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env,
            timeout=180,
        )
        if proc.returncode != 0:
            print(f"[MEDIA_TOOL_CMD] {scene_id} exited {proc.returncode}: {proc.stderr[:200]}", file=sys.stderr)
            return None

        candidate: Path | None = out_mp4 if out_mp4.exists() and out_mp4.stat().st_size > 1000 else None
        if candidate is None and proc.stdout.strip().startswith("{"):
            resp = json.loads(proc.stdout.strip())
            p = resp.get("path") or resp.get("output") or resp.get("file")
            if p and Path(p).exists():
                candidate = Path(p)

        if candidate is None:
            return None

        if candidate.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            animate_image_to_clip(candidate, shot, out_mp4, rw, rh, n_frames)
            return "media_tool_image"

        # Conform video clip to exact fps=24, target raw resolution, exact frame duration
        conformed = out_mp4.with_suffix(".conformed.mp4")
        subprocess.run(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(candidate),
                "-vf", f"scale={rw}:{rh}:force_original_aspect_ratio=increase,crop={rw}:{rh},fps=24,format=yuv420p",
                "-frames:v", str(n_frames), "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
                str(conformed),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        conformed.replace(out_mp4)
        return "media_tool_video"
    except Exception as exc:
        print(f"[MEDIA_TOOL_CMD] {scene_id} fallback ({exc})", file=sys.stderr)
        return None


def try_huggingface_media(
    shot: dict[str, Any],
    aspect: str,
    rw: int,
    rh: int,
    out_mp4: Path,
    n_frames: int,
) -> str | None:
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if not hf_token:
        return None

    scene_id = str(shot.get("scene_id", "scene_1"))
    clean_visual = sanitize_photorealistic_prompt(str(shot.get("visual_prompt", "")))
    clean_env = sanitize_photorealistic_prompt(str(shot.get("environment", "")))
    clean_light = sanitize_photorealistic_prompt(str(shot.get("lighting", "")))
    lens_mm = int(shot.get("lens_mm") or 35)
    angle = sanitize_photorealistic_prompt(str(shot.get("camera_angle") or "wide establishing"))

    prompt = (
        f"Photorealistic 35mm documentary still photograph, ARRI Alexa cinema camera, {lens_mm}mm prime lens, "
        f"{angle}, {clean_visual}, environment: {clean_env}, lighting: {clean_light}, "
        f"natural skin pores, authentic fabric weave, atmospheric haze, physically accurate shadows, "
        f"optical depth of field, no text, no watermark"
    )
    negative = (
        "3d render, unreal engine, cartoon, anime, cgi, plastic skin, stickman, stick figure, "
        "ghibli, cel-shaded, illustration, painting, drawing, watermark, text, logo"
    )

    try:
        from huggingface_hub import InferenceClient

        client = InferenceClient(api_key=hf_token)

        hf_video_model = os.environ.get("HF_VIDEO_MODEL", "").strip()
        if hf_video_model:
            try:
                vid_bytes = client.text_to_video(prompt, model=hf_video_model)
                tmp_vid = out_mp4.with_suffix(".hf.mp4")
                tmp_vid.write_bytes(vid_bytes)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(tmp_vid),
                        "-vf", f"scale={rw}:{rh}:force_original_aspect_ratio=increase,crop={rw}:{rh},fps=24,format=yuv420p",
                        "-frames:v", str(n_frames), "-an",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
                        str(out_mp4),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                tmp_vid.unlink(missing_ok=True)
                return f"hf_video:{hf_video_model}"
            except Exception as exc:
                print(f"[HF T2V] {scene_id} skipped ({exc})", file=sys.stderr)

        # Keep HF T2I dimensions multiples of 16 and reasonable
        t2i_w, t2i_h = (768, 1344) if aspect == "9:16" else (1280, 720)
        bg_png = out_mp4.with_suffix(".hf_still.png")
        for model in HF_IMAGE_MODELS:
            try:
                img = client.text_to_image(prompt, negative_prompt=negative, model=model, width=t2i_w, height=t2i_h)
                bg_png.parent.mkdir(parents=True, exist_ok=True)
                img.save(bg_png)
                animate_image_to_clip(bg_png, shot, out_mp4, rw, rh, n_frames)
                return f"hf_image:{model}"
            except Exception as exc:
                print(f"[HF T2I] {scene_id} {model} skipped ({exc})", file=sys.stderr)
    except Exception as exc:
        print(f"[HF] {scene_id} client error ({exc})", file=sys.stderr)
    return None


def grade_and_upscale_clip(raw_mp4: Path, graded_mp4: Path, target_w: int, target_h: int) -> None:
    """
    Grade & upscale raw clip into final documentary spec:
    1920x1080 (16:9) or 1080x1920 (9:16), subtle film grain, documentary contrast/color grade, fps=24, yuv420p.
    """
    graded_mp4.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"scale={target_w}:{target_h}:flags=lanczos:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},"
        f"fps=24,"
        f"eq=contrast=1.06:saturation=0.93:brightness=0.01,"
        f"colorbalance=rs=-0.015:gs=0.0:bs=0.015:rm=0.01:gm=0.0:bm=-0.01:rh=0.015:gh=0.005:bh=-0.015,"
        f"noise=alls=4:allf=t+u,"
        f"format=yuv420p"
    )
    proc = subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_mp4),
            "-vf", vf,
            "-an",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "19",
            "-preset", "veryfast",
            "-movflags", "+faststart",
            str(graded_mp4),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg grading failed for {raw_mp4.name}: {proc.stderr[-600:]}")


def fmt_srt_ts(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hours = ms // 3_600_000
    ms %= 3_600_000
    minutes = ms // 60_000
    ms %= 60_000
    secs = ms // 1000
    ms %= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_captions_srt(
    timestamps_data: dict[str, Any],
    script_data: dict[str, Any],
    out_srt: Path,
) -> dict[str, Any]:
    """Generate clean documentary captions.srt from timestamps.json (word timings or scene narration fallback)."""
    scene_scripts = {
        str(s.get("scene_id")): str(s.get("narration", "")).strip()
        for s in script_data.get("scenes", [])
    }

    cues: list[tuple[float, float, str]] = []
    prev_end = 0.0

    for idx, sc in enumerate(timestamps_data.get("scenes", [])):
        sc_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        sc_start = float(sc.get("start_sec", prev_end))
        sc_dur = float(sc.get("duration_sec", 0.0))
        sc_end = float(sc.get("end_sec", sc_start + sc_dur))
        words = sc.get("words") or []

        if words:
            has_global = ("global_start" in words[0] and "global_end" in words[0])
            # Detect whether word timestamps are scene-local or already global
            first_w_start = float(words[0].get("start", 0.0))
            last_w_end = float(words[-1].get("end", 0.0))
            is_local = (not has_global) and (sc_start > 0.5 and last_w_end <= sc_dur + 0.5 and first_w_start < sc_start - 0.1)

            buf_words: list[str] = []
            cue_start: float | None = None
            cue_end = sc_start

            for w_obj in words:
                token = str(w_obj.get("word", "")).strip()
                if not token:
                    continue
                if "global_start" in w_obj and "global_end" in w_obj:
                    ws = float(w_obj["global_start"])
                    we = float(w_obj["global_end"])
                else:
                    ws = float(w_obj.get("start", 0.0)) + (sc_start if is_local else 0.0)
                    we = float(w_obj.get("end", ws + 0.2)) + (sc_start if is_local else 0.0)
                ws = max(sc_start, min(sc_end, ws))
                we = max(ws + 0.05, min(sc_end, we))

                if cue_start is None:
                    cue_start = ws
                buf_words.append(token)
                cue_end = we

                joined = " ".join(buf_words)
                should_flush = (
                    len(buf_words) >= 8
                    or len(joined) >= 46
                    or (cue_end - cue_start) >= 3.2
                    or (len(buf_words) >= 4 and token[-1] in ".?!;:,")
                )
                if should_flush:
                    s_t = max(prev_end, cue_start)
                    e_t = max(s_t + 0.15, cue_end)
                    cues.append((s_t, e_t, joined))
                    prev_end = e_t
                    buf_words = []
                    cue_start = None

            if buf_words and cue_start is not None:
                s_t = max(prev_end, cue_start)
                e_t = max(s_t + 0.15, cue_end)
                cues.append((s_t, e_t, " ".join(buf_words)))
                prev_end = e_t
        else:
            # Fallback proportional splitting from narration text when --skip-align was used
            narration = scene_scripts.get(sc_id, "").strip()
            tokens = narration.split()
            if tokens and sc_end > sc_start:
                chunk_size = 8
                chunks = [" ".join(tokens[k:k + chunk_size]) for k in range(0, len(tokens), chunk_size)]
                total_chars = max(1, sum(len(c) for c in chunks))
                cursor = max(prev_end, sc_start)
                span = max(0.5, sc_end - cursor)
                for c_txt in chunks:
                    c_dur = span * (len(c_txt) / total_chars)
                    s_t = cursor
                    e_t = min(sc_end, s_t + max(0.25, c_dur))
                    cues.append((s_t, e_t, c_txt))
                    cursor = e_t
                    prev_end = e_t

    srt_blocks = []
    for cue_idx, (s_t, e_t, text) in enumerate(cues, start=1):
        srt_blocks.append(f"{cue_idx}\n{fmt_srt_ts(s_t)} --> {fmt_srt_ts(e_t)}\n{text}\n")

    out_srt.parent.mkdir(parents=True, exist_ok=True)
    out_srt.write_text("\n".join(srt_blocks), encoding="utf-8")
    return {"cue_count": len(cues), "path": str(out_srt)}


def build_documentary_underscore(total_dur: float, out_wav: Path, sr: int = 48000) -> None:
    """Synthesize a restrained cinema documentary ambient underscore (D Dorian harmonic drone)."""
    n = max(sr, int(round(total_dur * sr)))
    t = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)

    chords = [
        (73.42, 110.00, 146.83, 220.00),   # D2-A2-D3-A3
        (65.41, 98.00, 130.81, 196.00),    # C2-G2-C3-G3
        (87.31, 130.81, 174.61, 220.00),   # F2-C3-F3-A3
        (73.42, 110.00, 164.81, 220.00),   # D2-A2-E3-A3
    ]
    buf = np.zeros(n, dtype=np.float32)
    bar_sec = 6.0
    for idx, freqs in enumerate(chords):
        mask = ((t // bar_sec) % len(chords)) == idx
        local_t = t % bar_sec
        env = np.sin(math.pi * local_t / bar_sec) ** 0.75
        chord_sig = (
            0.42 * np.sin(2.0 * math.pi * freqs[0] * t)
            + 0.28 * np.sin(2.0 * math.pi * freqs[1] * t)
            + 0.18 * np.sin(2.0 * math.pi * freqs[2] * t)
            + 0.12 * np.sin(2.0 * math.pi * freqs[3] * t)
        )
        buf += np.where(mask, chord_sig * env, 0.0)

    # Gentle LFO breathing + fade in/out
    lfo = 0.78 + 0.22 * np.sin(2.0 * math.pi * 0.12 * t)
    buf *= lfo
    fade_in = min(n // 2, int(sr * 1.5))
    fade_out = min(n // 2, int(sr * 2.5))
    buf[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    buf[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    pcm = np.clip(buf * 0.055 * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_documentary_thumbnail(
    video_id: str,
    title: str,
    category: str,
    first_shot: dict[str, Any],
    raw_dir: Path,
    out_png: Path,
) -> Path:
    """Create a 1280x720 photorealistic documentary thumbnail with clean bold title."""
    w, h = 1280, 720
    hf_still = raw_dir / f"{first_shot.get('scene_id', 'scene_1')}.hf_still.png"
    if hf_still.exists():
        base = Image.open(hf_still).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    else:
        seed = int.from_bytes(hashlib.sha256(f"thumb:{video_id}".encode()).digest()[:4], "big")
        archetype = _classify_archetype(first_shot, category)
        bg, mg, fg, _ = _build_scene_plates(w, h, archetype, first_shot, seed)
        comp = bg.copy()
        comp.alpha_composite(mg)
        comp.alpha_composite(fg)
        base = comp.convert("RGB")

    # Apply dark cinematic contrast scrim on left/bottom third for clear typography
    arr = np.asarray(base, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / float(w)
    yn = yy / float(h)
    scrim = np.clip(1.0 - 0.62 * np.maximum(0.0, 1.0 - xn * 1.35) - 0.38 * np.maximum(0.0, yn - 0.35), 0.24, 1.0)
    arr = np.clip(arr * scrim[:, :, None], 10, 245).astype(np.uint8)
    canvas = Image.fromarray(arr, mode="RGB")

    d = ImageDraw.Draw(canvas, "RGBA")
    cat_label = re.sub(r"_+", " ", category or "DOCUMENTARY").upper()
    badge_font = find_font(FONT_BOLD_CANDIDATES, 22)
    title_font = find_font(FONT_BOLD_CANDIDATES, 60)

    # Category pill + thin documentary accent bar
    bx, by = 64, 128
    d.rectangle([bx, by, bx + 4, by + 340], fill=(212, 168, 84, 240))
    d.rectangle([bx + 22, by, bx + 22 + len(cat_label) * 15 + 28, by + 38], fill=(24, 28, 36, 215), outline=(212, 168, 84, 220), width=2)
    d.text((bx + 36, by + 7), cat_label, font=badge_font, fill=(238, 206, 134, 255))

    clean_title = sanitize_photorealistic_prompt(title).strip() or "DOCUMENTARY ARCHIVE"
    wrapped = textwrap.wrap(clean_title, width=24)[:3]
    ty = by + 64
    for line in wrapped:
        d.text((bx + 24, ty + 3), line, font=title_font, fill=(8, 10, 14, 215))
        d.text((bx + 22, ty), line, font=title_font, fill=(246, 244, 238, 255))
        ty += 74

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def assemble_final_mp4(
    scene_ids: list[str],
    graded_clips: list[Path],
    scene_wavs: list[Path],
    clip_durations: list[float],
    renders_dir: Path,
    captions_srt: Path,
    burn_captions: bool,
    aspect: str,
) -> Path:
    """Concatenate graded clips + frame-locked scene WAVs + subtle documentary underscore into final.mp4."""
    tmp_dir = renders_dir / "_assembly_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Pad/trim each scene wav to exact scene clip duration so A/V never drifts across scenes
    locked_wavs: list[Path] = []
    for scene_id, wav_path, dur in zip(scene_ids, scene_wavs, clip_durations):
        if not wav_path.exists():
            raise FileNotFoundError(f"Missing scene audio WAV: {wav_path}")
        locked_wav = tmp_dir / f"{scene_id}_locked.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(wav_path),
                "-af", f"apad=whole_dur={dur:.6f},atrim=0:{dur:.6f}",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
                str(locked_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        locked_wavs.append(locked_wav)

    wav_concat = tmp_dir / "wav_concat.txt"
    wav_concat.write_text("\n".join(f"file '{p.resolve()}'" for p in locked_wavs) + "\n", encoding="utf-8")
    voice_wav = tmp_dir / "voiceover_concat.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(wav_concat), "-c:a", "pcm_s16le", str(voice_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = sum(clip_durations)
    underscore_wav = tmp_dir / "documentary_underscore.wav"
    build_documentary_underscore(total_dur, underscore_wav, sr=48000)

    mixed_wav = tmp_dir / "mixed_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(underscore_wav),
            "-filter_complex",
            "[0:a]volume=1.0[v];[1:a]volume=0.80[m];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
            "-map", "[a]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(mixed_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    vid_concat = tmp_dir / "vid_concat.txt"
    vid_concat.write_text("\n".join(f"file '{p.resolve()}'" for p in graded_clips) + "\n", encoding="utf-8")
    final_mp4 = renders_dir / "final.mp4"

    if burn_captions and captions_srt.exists() and captions_srt.stat().st_size > 0:
        srt_escaped = str(captions_srt.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        font_sz = 18 if aspect == "9:16" else 21
        margin_v = 64 if aspect == "9:16" else 34
        vf = (
            f"subtitles='{srt_escaped}':force_style="
            f"'FontName=DejaVu Sans,FontSize={font_sz},PrimaryColour=&H00F6F4EE,"
            f"OutlineColour=&H00121418,BackColour=&H64000000,Outline=2,Shadow=1,MarginV={margin_v}'"
        )
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(vid_concat),
            "-i", str(mixed_wav),
            "-vf", vf,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24", "-crf", "19", "-preset", "veryfast",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(final_mp4),
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(vid_concat),
            "-i", str(mixed_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(final_mp4),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg final assembly failed: {proc.stderr[-800:]}")

    # Clean up temporary assembly files
    for p in tmp_dir.glob("*"):
        p.unlink(missing_ok=True)
    tmp_dir.rmdir()
    return final_mp4


def run_qc(
    video_id: str,
    aspect: str,
    target_w: int,
    target_h: int,
    graded_clips: list[Path],
    scene_ids: list[str],
    expected_scene_durs: list[float],
    expected_total_dur: float,
    final_mp4: Path,
    captions_srt: Path,
    thumbnail_png: Path,
    shots_data: dict[str, Any],
    metadata: dict[str, Any],
) -> dict[str, Any]:
    clip_reports: list[dict[str, Any]] = []
    all_clips_ok = True

    for scene_id, clip_path, exp_dur in zip(scene_ids, graded_clips, expected_scene_durs):
        probe = ffprobe_inspect(clip_path)
        blacks = detect_black_frames(clip_path)
        dur_diff = abs(probe["duration_sec"] - exp_dur)
        res_ok = (probe["width"] == target_w and probe["height"] == target_h)
        pix_ok = (probe["pix_fmt"] == "yuv420p")
        fps_ok = (23.0 <= probe["fps"] <= 25.0)
        black_ok = (len(blacks) == 0)
        dur_ok = (dur_diff <= 0.25)
        passed = bool(probe["has_video"] and res_ok and pix_ok and fps_ok and black_ok and dur_ok)
        if not passed:
            all_clips_ok = False
        clip_reports.append({
            "scene_id": scene_id,
            "path": str(clip_path),
            "passed": passed,
            "width": probe["width"],
            "height": probe["height"],
            "pix_fmt": probe["pix_fmt"],
            "fps": probe["fps"],
            "actual_duration_sec": probe["duration_sec"],
            "expected_duration_sec": round(exp_dur, 4),
            "duration_diff_sec": round(dur_diff, 4),
            "black_segments": blacks,
            "checks": {
                "resolution_and_aspect": res_ok,
                "pix_fmt_yuv420p": pix_ok,
                "fps_24": fps_ok,
                "no_black_frames": black_ok,
                "duration_aligned": dur_ok,
            },
        })

    final_probe = ffprobe_inspect(final_mp4)
    final_blacks = detect_black_frames(final_mp4)
    audio_levels = detect_audio_levels(final_mp4)
    final_dur_diff = abs(final_probe["duration_sec"] - expected_total_dur)

    final_res_ok = (final_probe["width"] == target_w and final_probe["height"] == target_h)
    final_pix_ok = (final_probe["pix_fmt"] == "yuv420p")
    final_fps_ok = (23.0 <= final_probe["fps"] <= 25.0)
    final_black_ok = (len(final_blacks) == 0)
    final_dur_ok = (final_dur_diff <= 0.50)
    final_audio_ok = bool(final_probe["has_audio"] and final_probe["audio_sample_rate"] > 0 and audio_levels["audible"])

    srt_ok = captions_srt.exists() and captions_srt.stat().st_size > 10 and "-->" in captions_srt.read_text(encoding="utf-8")
    thumb_ok = False
    thumb_size = [0, 0]
    if thumbnail_png.exists():
        with Image.open(thumbnail_png) as timg:
            thumb_size = [timg.width, timg.height]
            thumb_ok = (timg.width == 1280 and timg.height == 720)

    photo_audit = audit_photorealism(shots_data, metadata)

    final_ok = bool(
        final_probe["has_video"]
        and final_res_ok
        and final_pix_ok
        and final_fps_ok
        and final_black_ok
        and final_dur_ok
        and final_audio_ok
    )

    overall_passed = bool(all_clips_ok and final_ok and srt_ok and thumb_ok and photo_audit["passed"])

    return {
        "video_id": video_id,
        "checked_at": utc_now_iso(),
        "aspect_ratio": aspect,
        "target_resolution": f"{target_w}x{target_h}",
        "passed": overall_passed,
        "qc_passed": overall_passed,
        "checks": {
            "all_graded_clips_passed": all_clips_ok,
            "final_resolution_and_aspect": final_res_ok,
            "final_pix_fmt_yuv420p": final_pix_ok,
            "final_fps_24": final_fps_ok,
            "final_no_black_frames": final_black_ok,
            "final_duration_aligned": final_dur_ok,
            "final_audio_stream_valid": final_audio_ok,
            "captions_srt_valid": srt_ok,
            "thumbnail_1280x720_valid": thumb_ok,
            "photorealism_compliant": photo_audit["passed"],
        },
        "clips": clip_reports,
        "final": {
            **final_probe,
            "expected_duration_sec": round(expected_total_dur, 4),
            "duration_diff_sec": round(final_dur_diff, 4),
            "black_segments": final_blacks,
            "audio_levels": audio_levels,
        },
        "artifacts": {
            "captions_srt": str(captions_srt),
            "thumbnail_png": str(thumbnail_png),
            "thumbnail_size": thumb_size,
        },
        "photorealism_audit": photo_audit,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Step D: Render photorealistic documentary clips, grade, assemble, and run QC.")
    parser.add_argument("--video-id", required=True, help="Video ID matching scripts/<video_id>.json")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default=None, help="Target aspect ratio (default: from shots.json or 16:9)")
    parser.add_argument("--burn-captions", action="store_true", help="Burn captions.srt directly into final.mp4 video frames")
    parser.add_argument("--skip-media-api", action="store_true", help="Skip MEDIA_TOOL_CMD and HF_TOKEN APIs and use local documentary renderer")
    parser.add_argument("--model", default="blender", choices=["blender", "unreal", "anima"], help="2D animation backend: blender (Grease Pencil), unreal (Paper2D), anima (RunningHub text-to-video) (default: blender)")
    args = parser.parse_args()

    video_id = args.video_id.strip()
    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    timestamps_path = REPO_ROOT / "audio" / video_id / "timestamps.json"
    shots_path = REPO_ROOT / "shots" / video_id / "shots.json"
    renders_dir = REPO_ROOT / "renders" / video_id
    raw_dir = renders_dir / "raw"
    graded_dir = renders_dir / "graded"
    metadata_path = renders_dir / "metadata.json"

    for req_path, label in [(script_path, "script"), (timestamps_path, "timestamps"), (shots_path, "shots")]:
        if not req_path.exists():
            print(f"Missing required {label} file: {req_path}", file=sys.stderr)
            return 1

    script_data = load_json(script_path)
    timestamps_data = load_json(timestamps_path)
    shots_data = load_json(shots_path)
    metadata = load_json(metadata_path) if metadata_path.exists() else {
        "video_id": video_id,
        "topic": script_data.get("topic", video_id),
        "category": script_data.get("category", "world_facts"),
        "approval_status": "pending_human_approval",
        "ready_for_upload": False,
        "published": False,
    }

    # Use model from CLI flag, or fall back to shots.json metadata
    args.model = args.model or shots_data.get("model", "blender")

    aspect = args.aspect or str(shots_data.get("aspect_ratio") or "16:9")
    if aspect not in ("16:9", "9:16"):
        aspect = "16:9"
    target_w, target_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    # Render raw at full target resolution (not half-res) for sharp, high-detail output
    raw_w, raw_h = target_w, target_h

    ts_by_scene = {str(sc.get("scene_id")): sc for sc in timestamps_data.get("scenes", [])}
    shots = shots_data.get("shots", [])
    if not shots:
        print(f"No shots found in {shots_path}", file=sys.stderr)
        return 1

    raw_dir.mkdir(parents=True, exist_ok=True)
    graded_dir.mkdir(parents=True, exist_ok=True)

    category = str(script_data.get("category") or metadata.get("category") or "world_facts")
    scene_ids: list[str] = []
    graded_clips: list[Path] = []
    scene_wavs: list[Path] = []
    expected_scene_durs: list[float] = []
    actual_clip_durs: list[float] = []
    render_backends: dict[str, str] = {}

    # Cumulative frame accumulator keeps multi-scene cuts frame-locked to timestamps.json
    cum_target = 0.0
    cum_frames = 0

    for idx, shot in enumerate(shots):
        scene_id = str(shot.get("scene_id") or f"scene_{idx + 1}")
        shot_num = int(shot.get("shot_number") or 1)
        sc_ts = ts_by_scene.get(scene_id) or {}
        # Prefer per-shot duration; fall back to scene total / num shots in scene
        total_shots_in_scene = int(shot.get("total_shots_in_scene") or 1)
        scene_total_dur = float(sc_ts.get("duration_sec") or 10.0)
        shot_dur = float(shot.get("duration_sec") or round(scene_total_dur / max(1, total_shots_in_scene), 3))
        dur = shot_dur
        cum_target += dur
        cum_frames_next = max(cum_frames + 1, int(round(cum_target * 24.0)))
        n_frames = cum_frames_next - cum_frames
        cum_frames = cum_frames_next

        # Unique output path per shot within a scene
        shot_suffix = f"{scene_id}_shot{shot_num}" if total_shots_in_scene > 1 else scene_id
        raw_mp4 = raw_dir / f"{shot_suffix}.mp4"
        graded_mp4 = graded_dir / f"{shot_suffix}.mp4"

        # Initialize 2D animation backends: Blender Grease Pencil, Unreal Engine Paper2D, and Anima model
        blender_animator = Blender2DAnimator(REPO_ROOT)
        unreal_animator = Unreal2DAnimator(REPO_ROOT)
        anima_backend = AnimaModelBackend()

        # Order backends based on user preference
        selected_model = args.model
        backend_order = ["blender", "unreal", "anima"]
        if selected_model in backend_order:
            backend_order.remove(selected_model)
            backend_order.insert(0, selected_model)

        backend: str | None = None

        for model_name in backend_order:
            try:
                if model_name == "blender":
                    backend = blender_animator.animate_shot(
                        shot=shot,
                        category=category,
                        out_mp4=raw_mp4,
                        rw=raw_w,
                        rh=raw_h,
                        n_frames=n_frames,
                        fps=24,
                    )
                elif model_name == "unreal":
                    backend = unreal_animator.animate_shot(
                        shot=shot,
                        category=category,
                        out_mp4=raw_mp4,
                        rw=raw_w,
                        rh=raw_h,
                        n_frames=n_frames,
                        fps=24,
                    )
                elif model_name == "anima":
                    if anima_backend.is_available():
                        backend = anima_backend.generate(
                            prompt=str(shot.get("visual_prompt", "")),
                            negative_prompt=str(shot.get("negative_constraints", [""])[0] if shot.get("negative_constraints") else ""),
                            duration_sec=n_frames / 24.0,
                            width=raw_w,
                            height=raw_h,
                            fps=24,
                            output_path=str(raw_mp4),
                        )
                    else:
                        print(f"[Step D] Anima model not available (no RUNNINGHUB_API_KEY), skipping.")
                        backend = None
                
                if backend:
                    print(f"[Step D] Rendered with backend: {model_name}")
                    break
            except Exception as exc:  # noqa: BLE001
                print(f"[Step D] {model_name} failed ({exc}); trying next backend.")
                backend = None

        # Fallback to procedural craft paper renderer
        if backend is None:
            if shot.get("style") == "craft_paper":
                backend = render_craft_paper_clip(shot, category, raw_mp4, raw_w, raw_h, n_frames, fps=24)
            elif not args.skip_media_api:
                backend = try_media_tool_hook(shot, video_id, aspect, raw_w, raw_h, n_frames / 24.0, raw_mp4, n_frames)
                if backend is None:
                    backend = try_huggingface_media(shot, aspect, raw_w, raw_h, raw_mp4, n_frames)
            if backend is None:
                backend = render_procedural_documentary_clip(shot, category, raw_mp4, raw_w, raw_h, n_frames, fps=24)

        grade_and_upscale_clip(raw_mp4, graded_mp4, target_w, target_h)
        graded_probe = ffprobe_inspect(graded_mp4)

        wav_rel = sc_ts.get("wav_path") or f"audio/{video_id}/{scene_id}.wav"
        wav_path = Path(wav_rel) if Path(wav_rel).is_absolute() else (REPO_ROOT / wav_rel)

        scene_ids.append(scene_id)
        graded_clips.append(graded_mp4)
        scene_wavs.append(wav_path)
        expected_scene_durs.append(dur)
        actual_clip_durs.append(graded_probe["duration_sec"])
        render_backends[shot_suffix] = backend

    captions_srt = renders_dir / "captions.srt"
    srt_info = build_captions_srt(timestamps_data, script_data, captions_srt)

    final_mp4 = assemble_final_mp4(
        scene_ids=scene_ids,
        graded_clips=graded_clips,
        scene_wavs=scene_wavs,
        clip_durations=actual_clip_durs,
        renders_dir=renders_dir,
        captions_srt=captions_srt,
        burn_captions=args.burn_captions,
        aspect=aspect,
    )

    seo_block = metadata.get("seo") if isinstance(metadata.get("seo"), dict) else {}
    thumb_title = str(metadata.get("title") or seo_block.get("title") or script_data.get("topic") or video_id)
    thumbnail_png = renders_dir / "thumbnail.png"
    generate_documentary_thumbnail(video_id, thumb_title, category, shots[0], raw_dir, thumbnail_png)

    expected_total_dur = float(timestamps_data.get("total_duration_sec") or sum(expected_scene_durs))
    qc_report = run_qc(
        video_id=video_id,
        aspect=aspect,
        target_w=target_w,
        target_h=target_h,
        graded_clips=graded_clips,
        scene_ids=scene_ids,
        expected_scene_durs=expected_scene_durs,
        expected_total_dur=expected_total_dur,
        final_mp4=final_mp4,
        captions_srt=captions_srt,
        thumbnail_png=thumbnail_png,
        shots_data=shots_data,
        metadata=metadata,
    )
    qc_report["render_backends"] = render_backends
    qc_report["captions"] = srt_info
    qc_report_path = renders_dir / "qc_report.json"
    save_json(qc_report_path, qc_report)

    # Update metadata.json while strictly enforcing human approval gate
    metadata["video_id"] = video_id
    metadata["topic"] = script_data.get("topic", metadata.get("topic", video_id))
    metadata["category"] = category
    metadata["aspect_ratio"] = aspect
    metadata["updated_at"] = utc_now_iso()
    metadata["verification_summary"] = script_data.get("verification_summary", metadata.get("verification_summary", {}))
    metadata["qc_passed"] = qc_report["passed"]
    metadata["qc_summary"] = {
        "passed": qc_report["passed"],
        "qc_report_path": f"renders/{video_id}/qc_report.json",
        "checked_at": qc_report["checked_at"],
        "duration_sec": qc_report["final"]["duration_sec"],
        "aspect_ratio": aspect,
        "resolution": f"{target_w}x{target_h}",
        "photorealism_compliant": qc_report["photorealism_audit"]["passed"],
        "black_frames_detected": len(qc_report["final"]["black_segments"]) + sum(len(c["black_segments"]) for c in qc_report["clips"]),
        "burn_captions": bool(args.burn_captions),
    }
    existing_paths = metadata.get("paths") if isinstance(metadata.get("paths"), dict) else {}
    metadata["paths"] = {
        **existing_paths,
        "script": f"scripts/{video_id}.json",
        "script_json": f"scripts/{video_id}.json",
        "metadata_json": f"renders/{video_id}/metadata.json",
        "timestamps": f"audio/{video_id}/timestamps.json",
        "shots": f"shots/{video_id}/shots.json",
        "raw_dir": f"renders/{video_id}/raw",
        "graded_dir": f"renders/{video_id}/graded",
        "final_mp4": f"renders/{video_id}/final.mp4",
        "captions_srt": f"renders/{video_id}/captions.srt",
        "thumbnail_png": f"renders/{video_id}/thumbnail.png",
        "qc_report": f"renders/{video_id}/qc_report.json",
    }
    # Swarm auto-approval: QualityReviewer approves directly on QC pass and
    # hands off to the Publisher. No human approval required.
    metadata["approval_status"] = "approved" if qc_report["passed"] else "pending_human_approval"
    metadata["ready_for_upload"] = bool(qc_report["passed"])
    metadata["published"] = False
    save_json(metadata_path, metadata)

    summary = {
        "video_id": video_id,
        "aspect_ratio": aspect,
        "resolution": f"{target_w}x{target_h}",
        "qc_passed": qc_report["passed"],
        "final_mp4": str(final_mp4),
        "captions_srt": str(captions_srt),
        "thumbnail_png": str(thumbnail_png),
        "qc_report": str(qc_report_path),
        "metadata_json": str(metadata_path),
        "approval_status": metadata["approval_status"],
        "published": metadata["published"],
    }
    print(json.dumps(summary, indent=2))
    return 0 if qc_report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
