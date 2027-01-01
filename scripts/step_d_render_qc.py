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

FORBIDDEN_BUZZWORDS = [
    "unreal engine",
    "unreal",
    "plastic skin",
    "ghibli",
    "octane render",
    "sakuga",
]

FORBIDDEN_PATTERNS = [
    (term, re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE))
    for term in FORBIDDEN_BUZZWORDS
]

HF_IMAGE_MODELS = [
    "black-forest-labs/FLUX.1-schnell",
    "stabilityai/stable-diffusion-xl-base-1.0",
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


def _sanitize_svg_inner(svg_str: str) -> str:
    s = str(svg_str or "").strip()
    if not s:
        return ""
    s = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", s, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"\son[a-z]+\s*=\s*(['\"]).*?\1", "", s, flags=re.IGNORECASE | re.DOTALL)
    m = re.search(r"<\s*svg[^>]*>(.*?)<\s*/\s*svg\s*>", s, flags=re.IGNORECASE | re.DOTALL)
    inner = m.group(1).strip() if m else s
    if not any(tag in inner.lower() for tag in ("<rect", "<circle", "<path", "<line", "<polygon", "<ellipse", "<text", "<g")):
        return ""
    return inner[:6000]


def try_qwen_media(
    shot: dict[str, Any],
    sc_meta: dict[str, Any],
    category: str,
    aspect: str,
    rw: int,
    rh: int,
    out_mp4: Path,
    n_frames: int,
) -> tuple[str | None, dict[str, Any]]:
    """
    Uses QWEN35B_API_KEY / NVIDIA_API_KEY / DASHSCOPE_API_KEY for video generation:
    1) If a DashScope sk- key is configured, attempts Wanx T2V video synthesis.
    2) Uses Qwen on NVIDIA NIM (https://integrate.api.nvidia.com/v1) to author
       scene-specific 3D rig selection, key labels, and custom animated SVG diagram markup
       matched to the scene's narration for Remotion + Three.js rendering.
    """
    api_key = (
        os.environ.get("QWEN35B_API_KEY")
        or os.environ.get("NVIDIA_API_KEY")
        or os.environ.get("DASHSCOPE_API_KEY")
        or ""
    ).strip()
    if not api_key:
        return None, {}

    import urllib.request
    scene_id = str(shot.get("scene_id") or "scene_1")
    title = str(sc_meta.get("title") or scene_id)
    narration = str(sc_meta.get("narration") or "")

    # 1. Optional DashScope Wanx T2V if using a DashScope sk- key
    dash_key = os.environ.get("DASHSCOPE_API_KEY", "").strip() or (api_key if api_key.startswith("sk-") else "")
    if dash_key:
        try:
            prompt = f"Photorealistic documentary cinema shot, {title}. {narration[:220]}"
            payload = json.dumps({
                "model": os.environ.get("QWEN_VIDEO_MODEL", "wanx2.1-t2v-turbo"),
                "input": {"prompt": prompt},
                "parameters": {"size": "720*1280" if aspect == "9:16" else "1280*720", "duration": 5},
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://dashscope.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis",
                data=payload,
                headers={
                    "Authorization": f"Bearer {dash_key}",
                    "Content-Type": "application/json",
                    "X-DashScope-Async": "enable",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                task_id = json.loads(resp.read().decode("utf-8")).get("output", {}).get("task_id")
            if task_id:
                for _ in range(24):
                    time.sleep(5)
                    t_req = urllib.request.Request(
                        f"https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}",
                        headers={"Authorization": f"Bearer {dash_key}"},
                    )
                    with urllib.request.urlopen(t_req, timeout=15) as t_resp:
                        t_data = json.loads(t_resp.read().decode("utf-8"))
                    status = t_data.get("output", {}).get("task_status")
                    if status == "SUCCEEDED":
                        vid_url = t_data.get("output", {}).get("video_url")
                        if vid_url:
                            tmp_vid = out_mp4.with_suffix(".qwen.mp4")
                            urllib.request.urlretrieve(vid_url, str(tmp_vid))
                            subprocess.run(
                                [
                                    "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(tmp_vid),
                                    "-vf", f"scale={rw}:{rh}:force_original_aspect_ratio=increase,crop={rw}:{rh},fps=24,format=yuv420p",
                                    "-frames:v", str(n_frames), "-an",
                                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
                                    str(out_mp4),
                                ],
                                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            )
                            tmp_vid.unlink(missing_ok=True)
                            return "qwen_wanx_video", {}
                    elif status in ("FAILED", "CANCELED"):
                        break
        except Exception as exc:
            print(f"[QWEN Wanx] {scene_id} skipped ({exc})", file=sys.stderr)

    # 2. NVIDIA NIM Qwen scene visual & SVG diagram director
    if not narration:
        return None, {}
    valid_rigs = [
        "stickman_desk_burnout", "stickman_meeting_pain", "stickman_wallet_cry",
        "stickman_brain_overthink", "stickman_phone_doomscroll", "stickman_treadmill_ratrace",
        "stickman_street_commute", "stickman_bank_chart",
        "hydrothermal_vent", "microbe_chemosynthesis", "pressure_vessel", "deep_sea_trench",
        "subsea_cable", "space_telescope", "voyager_spacecraft", "gps_relativity_sat",
        "arctic_seed_vault", "radiation_fungi", "volcano_magma", "dna_genetics",
        "maritime_strait", "helicopter_lift", "planetary_orbit", "mechanical_gears",
        "ancient_monument", "geopolitical_globe", "science_atom_wave",
    ]
    is_sarcasm = category in {"dark_sarcasm", "corporate_satire", "modern_life_irony", "social_absurdity", "existential_humor"}
    sys_prompt = (
        "You are an expert 2D/3D cartoon motion-graphics director" + (" for a dark-sarcasm stickman sketch channel" if is_sarcasm else "") + ". Return ONLY valid JSON with keys: "
        "rig_type (one of: " + ", ".join(valid_rigs) + "), "
        "key_labels (array of 2 short uppercase labels <=24 chars), "
        "svg_inner (clean SVG elements for a 400x280 viewBox, dark-theme high contrast using #38bdf8, #fbbf24, #34d399, #f8fafc, "
        + ("drawing witty dark-sarcasm sketch HUD annotations, speech bubbles, sarcasm meters, or exploding charts matching the narration" if is_sarcasm else "visually explaining the exact objects, arrows, and numbers in the narration")
        + "; NO <svg> wrapper, NO <script>)."
    )
    user_prompt = f"Category: {category}\nTitle: {title}\nNarration: {narration}\nCitations: {json.dumps(sc_meta.get('citations') or [])}"
    try:
        model = os.environ.get("QWEN_MODEL", "qwen/qwen3.5-35b-a3b")
        req_body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.25,
            "max_tokens": 900,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://integrate.api.nvidia.com/v1/chat/completions",
            data=req_body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        m = re.search(r"\{[\s\S]*\}", content)
        if m:
            parsed = json.loads(m.group(0))
            out_meta: dict[str, Any] = {}
            if parsed.get("rig_type") in valid_rigs:
                out_meta["rig_type"] = parsed["rig_type"]
            if isinstance(parsed.get("key_labels"), list) and parsed["key_labels"]:
                out_meta["key_labels"] = [str(x).upper()[:26] for x in parsed["key_labels"][:2]]
            clean_svg = _sanitize_svg_inner(parsed.get("svg_inner", ""))
            if clean_svg:
                out_meta["custom_svg"] = clean_svg
            return None, out_meta
    except Exception as exc:
        print(f"[QWEN NIM Visuals] {scene_id} fallback ({exc})", file=sys.stderr)
    return None, {}


def grade_and_upscale_clip(raw_mp4: Path, graded_mp4: Path, target_w: int, target_h: int, is_cartoon: bool = False) -> None:
    """
    Grade & upscale raw clip into final spec:
    - Cartoon stickman scenes (waifu2x / AnimeGANv2 line-art principle): crisp Lanczos upscale,
      gentle unsharp mask, vibrant colors, NO noisy photographic film grain.
    - Documentary scenes: subtle film grain, documentary contrast/color grade.
    """
    graded_mp4.parent.mkdir(parents=True, exist_ok=True)
    if is_cartoon:
        vf = (
            f"scale={target_w}:{target_h}:flags=lanczos:force_original_aspect_ratio=increase,"
            f"crop={target_w}:{target_h},"
            f"fps=24,"
            f"unsharp=5:5:0.42:5:5:0.0,"
            f"eq=contrast=1.04:saturation=1.08:brightness=0.01,"
            f"format=yuv420p"
        )
    else:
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


def build_documentary_underscore(
    total_dur: float,
    out_wav: Path,
    sr: int = 48000,
    mood: str = "bright_curiosity",
    cut_times: list[float] | None = None,
    sfx_events: list[tuple[float, str]] | None = None,
    silence_windows: list[tuple[float, float]] | None = None,
) -> None:
    """Synthesize a mood-adaptive ambient/comedy score + transition & Foley SFX synced to scene cuts/beats."""
    n = max(sr, int(round(total_dur * sr)))
    t = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)

    mood_chords: dict[str, list[tuple[float, float, float, float]]] = {
        "bright_comedy": [
            (130.81, 164.81, 196.00, 261.63),  # C major upbeat
            (98.00, 123.47, 146.83, 196.00),   # G major bounce
            (110.00, 130.81, 164.81, 220.00),  # A minor playful
            (87.31, 110.00, 130.81, 174.61),   # F major lift
        ],
        "cosmos_wonder": [
            (65.41, 98.00, 146.83, 196.00),   # Csus2
            (55.00, 82.41, 130.81, 196.00),   # Am7
            (73.42, 110.00, 164.81, 220.00),  # Dm9
            (61.74, 92.50, 146.83, 185.00),   # G/B shimmer
        ],
        "mystery_science": [
            (73.42, 110.00, 146.83, 207.65),  # Dm(maj)/Dorian
            (65.41, 98.00, 130.81, 196.00),   # C5
            (58.27, 87.31, 130.81, 174.61),   # Bbmaj7
            (69.30, 103.83, 138.59, 207.65),  # C# tension resolve
        ],
        "epic_history": [
            (55.00, 82.41, 110.00, 164.81),   # A minor epic
            (43.65, 65.41, 87.31, 130.81),    # F major
            (65.41, 98.00, 130.81, 196.00),   # C major
            (49.00, 73.42, 98.00, 146.83),    # G major
        ],
        "bright_curiosity": [
            (87.31, 130.81, 174.61, 220.00),  # Fmaj7
            (98.00, 146.83, 196.00, 246.94),  # G6
            (82.41, 123.47, 164.81, 196.00),  # Em7
            (110.00, 164.81, 220.00, 261.63), # Am9
        ],
    }
    chords = mood_chords.get(mood, mood_chords["bright_curiosity"])
    buf = np.zeros(n, dtype=np.float32)
    is_comedy = mood == "bright_comedy"
    bar_sec = 2.4 if is_comedy else 4.5
    for idx, freqs in enumerate(chords):
        mask = ((t // bar_sec) % len(chords)) == idx
        local_t = t % bar_sec
        env = np.sin(math.pi * local_t / bar_sec) ** (0.45 if is_comedy else 0.7)
        chord_sig = (
            0.38 * np.sin(2.0 * math.pi * freqs[0] * t)
            + 0.28 * np.sin(2.0 * math.pi * freqs[1] * t)
            + 0.20 * np.sin(2.0 * math.pi * freqs[2] * t)
            + 0.14 * np.sin(2.0 * math.pi * freqs[3] * t)
        )
        pulse_hz = 3.33 if is_comedy else (1.85 if mood == "bright_curiosity" else 1.1)
        pulse = (0.70 + 0.30 * np.sin(2.0 * math.pi * pulse_hz * t)) if is_comedy else (0.82 + 0.18 * np.sin(2.0 * math.pi * pulse_hz * t))
        buf += np.where(mask, chord_sig * env * pulse, 0.0)

    # Playful pizzicato / marimba-like bounce arp for comedy, gentle ping for explainers
    arp_notes = [freqs[2] * (2.0 if not is_comedy else 3.0) for freqs in chords]
    step_sec = 0.30 if is_comedy else 0.75
    step_idx = (t // step_sec).astype(np.int32)
    local_step = t % step_sec
    arp_env = np.exp(-local_step * (11.5 if is_comedy else 5.2)) * (0.26 if is_comedy else 0.22)
    arp_freq = np.choose(step_idx % len(arp_notes), arp_notes)
    buf += np.sin(2.0 * math.pi * arp_freq * t) * arp_env
    if is_comedy:
        # Subtle walking bass pluck on every 0.6s beat
        bass_notes = [freqs[0] * 0.5 for freqs in chords]
        bass_idx = (t // 0.6).astype(np.int32)
        bass_local = t % 0.6
        bass_env = np.exp(-bass_local * 9.0) * 0.30
        bass_freq = np.choose(bass_idx % len(bass_notes), bass_notes)
        buf += np.sin(2.0 * math.pi * bass_freq * t) * bass_env

    # Add soft transition chime + airy whoosh on each scene cut
    rng = np.random.default_rng(42)
    if cut_times:
        for ct in cut_times:
            if ct <= 0.1 or ct >= total_dur - 0.1:
                continue
            i0 = max(0, int((ct - 0.12) * sr))
            i1 = min(n, int((ct + 0.28) * sr))
            seg_len = i1 - i0
            if seg_len <= 16:
                continue
            lt = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False, dtype=np.float32)
            whoosh_env = np.sin(math.pi * np.clip(lt / (seg_len / sr), 0.0, 1.0)) ** 1.4
            chime = 0.16 * np.sin(2.0 * math.pi * 523.25 * lt) * np.exp(-lt * 10.0)
            noise = rng.normal(0.0, 0.06, seg_len).astype(np.float32) * whoosh_env
            buf[i0:i1] += chime + noise

    # Synthesize crisp cartoon comedy Foley SFX synced to Bloodshot physics beat events
    if sfx_events:
        for evt_t, sfx_name in sfx_events:
            if evt_t < 0.05 or evt_t >= total_dur - 0.08:
                continue
            sfx_key = str(sfx_name or "").strip().lower()
            dur_s = 0.34 if sfx_key in {"alarm", "clang", "splash"} else 0.22
            i0 = max(0, int(evt_t * sr))
            i1 = min(n, int((evt_t + dur_s) * sr))
            seg_len = i1 - i0
            if seg_len <= 16:
                continue
            lt = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False, dtype=np.float32)
            if sfx_key == "bonk":
                # Pitch-dropping hollow wood/head bonk
                f = 340.0 * np.exp(-lt * 14.0) + 95.0
                phase = 2.0 * math.pi * np.cumsum(f) / sr
                sig = 0.65 * np.sin(phase) * np.exp(-lt * 18.0)
            elif sfx_key == "boing":
                # Classic spring bounce wobble
                f = 190.0 + 170.0 * np.sin(2.0 * math.pi * 13.0 * lt) * np.exp(-lt * 5.0)
                phase = 2.0 * math.pi * np.cumsum(f) / sr
                sig = 0.45 * np.sin(phase) * np.exp(-lt * 7.5)
            elif sfx_key == "splash":
                # Filtered burst noise + droplet chirp
                noise = rng.normal(0.0, 0.42, seg_len).astype(np.float32)
                drop = 0.25 * np.sin(2.0 * math.pi * (520.0 + 380.0 * lt) * lt)
                sig = (noise + drop) * np.exp(-lt * 9.5)
            elif sfx_key == "clang":
                # Metallic pot/pan ringing harmonics
                sig = (
                    0.35 * np.sin(2.0 * math.pi * 620.0 * lt)
                    + 0.28 * np.sin(2.0 * math.pi * 942.0 * lt)
                    + 0.22 * np.sin(2.0 * math.pi * 1410.0 * lt)
                ) * np.exp(-lt * 7.0)
            elif sfx_key == "alarm":
                # Urgent double-beep alarm clock
                beep = ((lt % 0.14) < 0.08).astype(np.float32)
                sig = 0.34 * np.sin(2.0 * math.pi * 1046.5 * lt) * beep
            elif sfx_key == "squeak":
                # Rising-falling rubber/shoe squeak
                f = 1200.0 + 550.0 * np.sin(2.0 * math.pi * 9.0 * lt)
                phase = 2.0 * math.pi * np.cumsum(f) / sr
                sig = 0.30 * np.sin(phase) * np.exp(-lt * 12.0)
            elif sfx_key == "pop":
                # Crisp bubble/idea pop
                f = 280.0 + 680.0 * (lt / max(dur_s, 0.05))
                phase = 2.0 * math.pi * np.cumsum(f) / sr
                sig = 0.42 * np.sin(phase) * np.exp(-lt * 22.0)
            else:
                # Default crisp whoosh
                env_w = np.sin(math.pi * np.clip(lt / dur_s, 0.0, 1.0)) ** 1.3
                sig = rng.normal(0.0, 0.28, seg_len).astype(np.float32) * env_w
            buf[i0:i1] += sig

    # Rico comedic dead-air silence drops (-60 dB) on [PAUSE] and snap_reaction_cu beats
    if silence_windows:
        ramp_n = max(16, int(0.020 * sr))
        env_sil = np.ones(n, dtype=np.float32)
        for ws, we in silence_windows:
            i0 = max(0, min(n, int(round(ws * sr))))
            i1 = max(i0, min(n, int(round(we * sr))))
            if i1 - i0 <= 16:
                continue
            env_sil[i0:i1] = 0.001
            r0 = max(0, i0 - ramp_n)
            if i0 > r0:
                env_sil[r0:i0] = np.minimum(env_sil[r0:i0], np.linspace(1.0, 0.001, i0 - r0, dtype=np.float32))
            r1 = min(n, i1 + ramp_n)
            if r1 > i1:
                env_sil[i1:r1] = np.minimum(env_sil[i1:r1], np.linspace(0.001, 1.0, r1 - i1, dtype=np.float32))
        buf *= env_sil

    fade_in = min(n // 2, int(sr * 0.6))
    fade_out = min(n // 2, int(sr * 1.4))
    buf[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    buf[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    pcm = np.clip(buf * 0.14 * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _synth_foley_mono(sfx_key: str, sr: int, pitch_mul: float, rng: np.random.Generator) -> np.ndarray:
    dur_s = 0.34 if sfx_key in {"alarm", "clang", "splash"} else 0.22
    seg_len = max(64, int(round(dur_s * sr)))
    lt = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False, dtype=np.float32)
    if sfx_key == "bonk":
        f = (340.0 * np.exp(-lt * 14.0) + 95.0) * pitch_mul
        return 0.72 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-lt * 18.0)
    if sfx_key == "boing":
        f = (190.0 + 170.0 * np.sin(2.0 * math.pi * 13.0 * lt) * np.exp(-lt * 5.0)) * pitch_mul
        return 0.50 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-lt * 7.5)
    if sfx_key == "splash":
        noise = rng.normal(0.0, 0.44, seg_len).astype(np.float32)
        drop = 0.26 * np.sin(2.0 * math.pi * (520.0 + 380.0 * lt) * pitch_mul * lt)
        return (noise + drop) * np.exp(-lt * 9.5)
    if sfx_key == "clang":
        return (
            0.36 * np.sin(2.0 * math.pi * 620.0 * pitch_mul * lt)
            + 0.28 * np.sin(2.0 * math.pi * 942.0 * pitch_mul * lt)
            + 0.22 * np.sin(2.0 * math.pi * 1410.0 * pitch_mul * lt)
        ) * np.exp(-lt * 7.0)
    if sfx_key == "alarm":
        beep = ((lt % 0.14) < 0.08).astype(np.float32)
        return 0.36 * np.sin(2.0 * math.pi * 1046.5 * pitch_mul * lt) * beep
    if sfx_key == "squeak":
        f = (1200.0 + 550.0 * np.sin(2.0 * math.pi * 9.0 * lt)) * pitch_mul
        return 0.34 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-lt * 12.0)
    if sfx_key == "pop":
        f = (280.0 + 680.0 * (lt / max(dur_s, 0.05))) * pitch_mul
        return 0.46 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-lt * 22.0)
    if sfx_key == "plastic_snap":
        # Crisp plastic handle tear + elastic recoil snap
        crack = rng.normal(0.0, 0.72, seg_len).astype(np.float32) * np.exp(-lt * 65.0)
        twang = 0.55 * np.sin(2.0 * math.pi * (420.0 * np.exp(-lt * 10.0) + 120.0) * pitch_mul * lt) * np.exp(-lt * 18.0)
        return crack + twang
    if sfx_key == "orange_bounce":
        # Rapid multi-thud bounces for tumbling oranges
        sig = np.zeros(seg_len, dtype=np.float32)
        for off_s, amp, f0 in ((0.0, 0.65, 220.0), (0.085, 0.46, 260.0), (0.15, 0.30, 310.0)):
            m = lt >= off_s
            tl = np.maximum(0.0, lt - off_s)
            sig += np.where(m, amp * np.sin(2.0 * math.pi * (f0 * np.exp(-tl * 26.0) + 75.0) * pitch_mul * tl) * np.exp(-tl * 30.0), 0.0)
        return sig
    if sfx_key == "bass_sting":
        # Dramatic low comedy bass sting for worm's-eye twist reveal
        dur_b = max(seg_len, int(0.45 * sr))
        tb = np.linspace(0.0, dur_b / sr, dur_b, endpoint=False, dtype=np.float32)
        f = (118.0 * np.exp(-tb * 4.0) + 52.0) * pitch_mul
        sub = 0.72 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-tb * 4.5)
        punch = 0.35 * np.sin(2.0 * math.pi * 165.0 * pitch_mul * tb) * np.exp(-tb * 14.0)
        return (sub + punch)[:seg_len]
    if sfx_key == "snap_pop":
        # Sharp close-up reaction pop
        f = (520.0 + 980.0 * np.exp(-lt * 40.0)) * pitch_mul
        return 0.62 * np.sin(2.0 * math.pi * np.cumsum(f) / sr) * np.exp(-lt * 34.0)
    env_w = np.sin(math.pi * np.clip(lt / dur_s, 0.0, 1.0)) ** 1.3
    return rng.normal(0.0, 0.30, seg_len).astype(np.float32) * env_w


def apply_room_reverb_stereo(left: np.ndarray, right: np.ndarray, sr: int, room: str) -> tuple[np.ndarray, np.ndarray]:
    """Apply room-accurate short reverb via pedalboard (fast C++) or scipy FFT convolution fallback."""
    params = {
        "bathroom_mirror": (0.45, 0.28),
        "elevator_interior": (0.28, 0.24),
        "staircase_hall": (0.50, 0.24),
        "kitchen_chaos": (0.22, 0.16),
        "grocery_store": (0.38, 0.18),
        "bus_stop_rain": (0.18, 0.12),
    }
    decay_s, wet = params.get(room, (0.16, 0.10))
    try:
        from pedalboard import Pedalboard, Reverb  # type: ignore
        board = Pedalboard([Reverb(room_size=min(0.85, decay_s * 1.4), wet_level=wet, dry_level=1.0 - wet * 0.4)])
        stereo = np.stack([left, right], axis=0).astype(np.float32)
        out = board(stereo, sr)
        return out[0], out[1]
    except Exception:
        pass
    try:
        from scipy.signal import fftconvolve  # type: ignore
        ir_len = max(128, int(round(sr * decay_s)))
        rng = np.random.default_rng(1337)
        t_ir = np.linspace(0.0, decay_s, ir_len, endpoint=False, dtype=np.float32)
        ir = rng.normal(0.0, 1.0, ir_len).astype(np.float32) * np.exp(-t_ir * (6.0 / max(0.08, decay_s)))
        ir[0] = 1.0
        ir /= (np.linalg.norm(ir) + 1e-6)
        wl = fftconvolve(left, ir, mode="full")[: len(left)].astype(np.float32)
        wr = fftconvolve(right, ir, mode="full")[: len(right)].astype(np.float32)
        return left * (1.0 - wet * 0.35) + wl * wet, right * (1.0 - wet * 0.35) + wr * wet
    except Exception:
        return left, right


def build_stereo_foley_stem(
    total_dur: float,
    out_wav: Path,
    physics_events: list[dict[str, Any]] | None = None,
    fallback_sfx: list[tuple[float, str]] | None = None,
    primary_room: str = "bedroom_morning",
    sr: int = 48000,
) -> dict[str, Any]:
    """Synthesize stereo physics-synced Foley stem with +/-8% pitch jitter, x_norm panning & room ambience."""
    n = max(sr, int(round(total_dur * sr)))
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(2026)

    # Subtle room ambience bed
    if primary_room == "bus_stop_rain":
        amb = rng.normal(0.0, 0.012, n).astype(np.float32)
        left += amb
        right += np.roll(amb, 37)
    elif primary_room in ("office_cubicle", "elevator_interior", "grocery_store"):
        t_amb = np.linspace(0.0, total_dur, n, endpoint=False, dtype=np.float32)
        hum = 0.008 * np.sin(2.0 * math.pi * 60.0 * t_amb) + 0.004 * np.sin(2.0 * math.pi * 120.0 * t_amb)
        left += hum
        right += hum

    placed = 0
    if physics_events:
        for ev in physics_events:
            ev_t = float(ev.get("time_s", -1.0))
            if ev_t < 0.0 or ev_t >= total_dur - 0.05:
                continue
            sfx_key = str(ev.get("sfx_hint") or "bonk").strip().lower()
            intensity = max(0.25, min(1.0, float(ev.get("intensity", 0.7))))
            x_norm = max(0.0, min(1.0, float(ev.get("x_norm", 0.5))))
            pitch_mul = 1.0 + float(rng.uniform(-0.08, 0.08))
            sig = _synth_foley_mono(sfx_key, sr, pitch_mul, rng) * intensity
            i0 = max(0, int(round(ev_t * sr)))
            i1 = min(n, i0 + len(sig))
            seg = sig[: i1 - i0]
            if len(seg) > 0:
                gl = math.cos(x_norm * math.pi * 0.5)
                gr = math.sin(x_norm * math.pi * 0.5)
                left[i0:i1] += seg * gl
                right[i0:i1] += seg * gr
                placed += 1
    elif fallback_sfx:
        for ev_t, sfx_name in fallback_sfx:
            if ev_t < 0.05 or ev_t >= total_dur - 0.08:
                continue
            pitch_mul = 1.0 + float(rng.uniform(-0.08, 0.08))
            sig = _synth_foley_mono(str(sfx_name or "bonk").lower(), sr, pitch_mul, rng) * 0.65
            i0 = max(0, int(round(ev_t * sr)))
            i1 = min(n, i0 + len(sig))
            seg = sig[: i1 - i0]
            if len(seg) > 0:
                left[i0:i1] += seg * 0.707
                right[i0:i1] += seg * 0.707
                placed += 1

    left, right = apply_room_reverb_stereo(left, right, sr, primary_room)
    stereo = np.stack([left, right], axis=1)
    pcm = np.clip(stereo * 0.42 * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return {"events_placed": placed, "room": primary_room, "path": str(out_wav)}


def generate_documentary_thumbnail(
    video_id: str,
    title: str,
    category: str,
    first_shot: dict[str, Any],
    raw_dir: Path,
    out_png: Path,
    hook_override: str = "",
) -> Path:
    """Create a vibrant, high-CTR 1280x720 explainer thumbnail matching the opening world palette."""
    w, h = 1280, 720
    hf_still = raw_dir / f"{first_shot.get('scene_id', 'scene_1')}.hf_still.png"
    bp = first_shot.get("visual_blueprint") if isinstance(first_shot.get("visual_blueprint"), dict) else {}
    pal = bp.get("palette") if isinstance(bp.get("palette"), dict) else {}

    def _hex_to_rgb(hx: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
        m = re.match(r"^#?([0-9a-fA-F]{6})$", str(hx or "").strip())
        if not m:
            return fallback
        s = m.group(1)
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    c_top = _hex_to_rgb(pal.get("bgTop", ""), (8, 16, 42))
    c_bot = _hex_to_rgb(pal.get("bgBottom", ""), (22, 42, 86))
    c_acc = _hex_to_rgb(pal.get("accent", ""), (56, 189, 248))
    c_hi = _hex_to_rgb(pal.get("highlight", ""), (253, 224, 71))

    if hf_still.exists():
        img = Image.open(hf_still).convert("RGB")
        # Aspect-preserving cover crop so stills never squash
        sw, sh = img.size
        scale = max(w / sw, h / sh)
        nw, nh = int(round(sw * scale)), int(round(sh * scale))
        img = img.resize((nw, nh), Image.Resampling.LANCZOS)
        left, top = (nw - w) // 2, (nh - h) // 2
        base = img.crop((left, top, left + w, top + h))
    else:
        # Clean, vibrant, aspect-perfect studio gradient backdrop matching the video's palette (zero duplicate text)
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
        arr = np.zeros((h, w, 3), dtype=np.float32)
        for ch in range(3):
            arr[:, :, ch] = c_top[ch] * (1.0 - yy) + c_bot[ch] * yy
        glow = np.exp(-(((xx - 0.78) ** 2) / 0.11 + ((yy - 0.48) ** 2) / 0.22))
        glow2 = np.exp(-(((xx - 0.18) ** 2) / 0.14 + ((yy - 0.82) ** 2) / 0.18))
        for ch in range(3):
            arr[:, :, ch] = np.clip(arr[:, :, ch] + glow * c_acc[ch] * 0.65 + glow2 * c_hi[ch] * 0.22, 0, 255)
        base = Image.fromarray(arr.astype(np.uint8), mode="RGB")
        bd = ImageDraw.Draw(base, "RGBA")
        # Stylized luminous orbital rings + focal energy sphere on right side for Shorts/YouTube CTR pop
        cx, cy = int(w * 0.79), int(h * 0.49)
        for r, alpha, lw in [(260, 45, 3), (205, 85, 4), (150, 130, 5)]:
            bd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*c_acc, alpha), width=lw)
        bd.ellipse([cx - 88, cy - 88, cx + 88, cy + 88], fill=(*c_acc, 75), outline=(*c_hi, 235), width=6)
        bd.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=(*c_hi, 240))

    # Subtle contrast scrim on left side so big hook headline pops at phone-screen size
    arr = np.asarray(base, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / float(w)
    scrim = np.clip(1.0 - 0.55 * np.maximum(0.0, 1.0 - xn * 1.45), 0.32, 1.0)
    arr = np.clip(arr * scrim[:, :, None], 8, 250).astype(np.uint8)
    canvas = Image.fromarray(arr, mode="RGB")

    d = ImageDraw.Draw(canvas, "RGBA")
    cat_label = re.sub(r"_+", " ", category or "COMEDY").upper()
    badge_font = find_font(FONT_BOLD_CANDIDATES, 26)
    title_font = find_font(FONT_BOLD_CANDIDATES, 82)

    bx, by = 64, 118
    d.rounded_rectangle([bx, by, bx + len(cat_label) * 18 + 38, by + 48], radius=12, fill=(*c_hi, 255))
    d.text((bx + 18, by + 9), cat_label, font=badge_font, fill=(15, 23, 42, 255))

    clean_title = (hook_override or sanitize_photorealistic_prompt(title) or "WAIT—WHAT?!").strip().upper()
    wrapped = textwrap.wrap(clean_title, width=14)[:3]
    ty = by + 76
    for idx, line in enumerate(wrapped):
        fill_col = (*c_hi, 255) if idx == len(wrapped) - 1 else (255, 255, 255, 255)
        d.text((bx + 6, ty + 6), line, font=title_font, fill=(8, 12, 24, 235))
        d.text((bx, ty), line, font=title_font, fill=fill_col)
        ty += 98

    # Bold accent border bottom
    d.rectangle([0, h - 12, w, h], fill=(*c_acc, 255))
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
    music_mood: str = "bright_curiosity",
    sfx_events: list[tuple[float, str]] | None = None,
    physics_events: list[dict[str, Any]] | None = None,
    primary_room: str = "bedroom_morning",
    silence_windows: list[tuple[float, float]] | None = None,
) -> Path:
    """Concatenate graded clips + frame-locked scene WAVs + mood-adaptive score + stereo physics Foley + -14 LUFS mastering."""
    tmp_dir = renders_dir / "_assembly_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    locked_wavs: list[Path] = []
    cut_times: list[float] = []
    cum_t = 0.0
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
        cum_t += dur
        cut_times.append(cum_t)

    wav_concat = tmp_dir / "wav_concat.txt"
    wav_concat.write_text("\n".join(f"file '{p.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in locked_wavs) + "\n", encoding="utf-8")
    voice_wav = tmp_dir / "voiceover_concat.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(wav_concat), "-c:a", "pcm_s16le", str(voice_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    total_dur = sum(clip_durations)
    underscore_wav = tmp_dir / "documentary_underscore.wav"
    build_documentary_underscore(
        total_dur,
        underscore_wav,
        sr=48000,
        mood=music_mood,
        cut_times=cut_times[:-1],
        sfx_events=None,  # Foley moved into dedicated stereo physics-synced stem with room reverb
        silence_windows=silence_windows,
    )
    foley_wav = tmp_dir / "stereo_foley.wav"
    build_stereo_foley_stem(
        total_dur=total_dur,
        out_wav=foley_wav,
        physics_events=physics_events,
        fallback_sfx=sfx_events,
        primary_room=primary_room,
        sr=48000,
    )

    # Broadcast -14 LUFS mastering + vocal presence EQ + clean music bed + stereo Foley stem
    mixed_wav = tmp_dir / "mixed_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(underscore_wav),
            "-i", str(foley_wav),
            "-filter_complex",
            "[0:a]highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=2.5,volume=1.15[v];"
            "[1:a]volume=0.30[m];"
            "[2:a]volume=0.58[f];"
            "[v][m][f]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0:LRA=11[a]",
            "-map", "[a]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(mixed_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    vid_concat = tmp_dir / "vid_concat.txt"
    vid_concat.write_text("\n".join(f"file '{p.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in graded_clips) + "\n", encoding="utf-8")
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


def inspect_video_frames_qc(final_mp4: Path, duration_sec: float, num_samples: int = 8) -> dict[str, Any]:
    """Sample evenly spaced frames from final.mp4 to catch pure-white voids and frozen renders."""
    if not final_mp4.exists() or duration_sec <= 0.1:
        return {"sampled": 0, "white_pixel_ratio": 1.0, "mean_frame_motion": 0.0, "white_void_ok": False, "motion_ok": False}
    arrays: list[np.ndarray] = []
    white_ratios: list[float] = []
    tmp_dir = final_mp4.parent / "_qc_samples"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        for i in range(num_samples):
            frac = (i + 0.5) / num_samples
            ts = max(0.0, min(duration_sec - 0.05, duration_sec * frac))
            out_png = tmp_dir / f"s_{i}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.3f}", "-i", str(final_mp4), "-frames:v", "1", str(out_png)],
                check=False,
            )
            if not out_png.exists():
                continue
            with Image.open(out_png) as im:
                rgb = im.convert("RGB").resize((180, 320)) if im.height > im.width else im.convert("RGB").resize((320, 180))
                arr = np.asarray(rgb, dtype=np.float32)
                white_mask = (arr[:, :, 0] > 245) & (arr[:, :, 1] > 245) & (arr[:, :, 2] > 245)
                white_ratios.append(float(np.mean(white_mask)))
                arrays.append(arr)
    finally:
        for p in tmp_dir.glob("*"):
            p.unlink(missing_ok=True)
        try:
            tmp_dir.rmdir()
        except OSError:
            pass

    mean_white = float(np.mean(white_ratios)) if white_ratios else 1.0
    diffs: list[float] = []
    for i in range(1, len(arrays)):
        diffs.append(float(np.mean(np.abs(arrays[i] - arrays[i - 1]))))
    mean_motion = float(np.mean(diffs)) if diffs else 0.0
    return {
        "sampled": len(arrays),
        "white_pixel_ratio": round(mean_white, 4),
        "mean_frame_motion": round(mean_motion, 3),
        "white_void_ok": mean_white < 0.35,
        "motion_ok": mean_motion >= 1.5,
    }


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
    renderer_backend: str = "three_3d_toon",
    voiceover_duration_sec: float = 0.0,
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
    vo_dur = voiceover_duration_sec if voiceover_duration_sec > 0 else expected_total_dur
    final_dur_diff = abs(final_probe["duration_sec"] - vo_dur)

    final_res_ok = (final_probe["width"] == target_w and final_probe["height"] == target_h)
    final_pix_ok = (final_probe["pix_fmt"] == "yuv420p")
    final_fps_ok = (23.0 <= final_probe["fps"] <= 25.0)
    final_black_ok = (len(final_blacks) == 0)
    final_dur_ok = (final_dur_diff <= 0.60)
    final_audio_ok = bool(final_probe["has_audio"] and final_probe["audio_sample_rate"] > 0 and audio_levels["audible"])

    frame_stats = inspect_video_frames_qc(final_mp4, final_probe["duration_sec"], num_samples=8)
    white_void_ok = bool(frame_stats["white_void_ok"])
    motion_ok = bool(frame_stats["motion_ok"])

    # Banned legacy placeholder check
    shots_blob = json.dumps(shots_data).lower()
    no_banned_placeholders = ("10x ai idea" not in shots_blob)

    is_comedy_video = any(
        isinstance(s.get("comedy_blueprint"), dict) and s["comedy_blueprint"].get("beats")
        for s in (shots_data.get("shots") or [])
    )
    three_backend_ok = (renderer_backend == "three_3d_toon") if is_comedy_video else True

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
        and white_void_ok
        and motion_ok
        and three_backend_ok
        and no_banned_placeholders
    )

    overall_passed = bool(all_clips_ok and final_ok and srt_ok and thumb_ok and photo_audit["passed"])

    return {
        "video_id": video_id,
        "checked_at": utc_now_iso(),
        "aspect_ratio": aspect,
        "target_resolution": f"{target_w}x{target_h}",
        "renderer_backend": renderer_backend,
        "white_pixel_ratio": frame_stats["white_pixel_ratio"],
        "mean_frame_motion": frame_stats["mean_frame_motion"],
        "duration_sync_ok": final_dur_ok,
        "voiceover_duration_sec": round(vo_dur, 4),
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
            "white_void_check": white_void_ok,
            "motion_freeze_check": motion_ok,
            "three_renderer_used_check": three_backend_ok,
            "no_banned_placeholders": no_banned_placeholders,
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
    parser.add_argument("--niche-pack", default=None, help="Niche pack ID (default: script niche_pack or channel-config)")
    parser.add_argument("--lang", default=None, help="Language code: en, hi, hinglish")
    parser.add_argument("--skip-media-api", action="store_true", help="Skip MEDIA_TOOL_CMD and HF_TOKEN APIs and use local documentary renderer")
    parser.add_argument("--force-2d", action="store_true", help="Explicitly opt into legacy 2D Canvas fallback instead of ThreeDailyStage 3D WebGL")
    parser.add_argument("--render-engine", choices=["auto", "blender_gp", "remotion_4angle"], default="auto", help="Rico Hybrid engine selector (default: auto)")
    parser.add_argument("--style-profile", default="", help="Optional explicit style profile (e.g. fable_3d_diorama, rico_authentic_25d)")
    parser.add_argument("--offline", action="store_true", help="Keep Visual Critic strictly offline CPU-only")
    parser.add_argument("--show-subscribe-pill", action="store_true", help="Show red Subscribe end pill during last 2.5s (default: false)")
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

    # Dispatch Millbrook 3D Diorama + 2D Physics Cutaway Fable Engine
    resolved_profile = str(
        args.style_profile
        or script_data.get("style_profile")
        or shots_data.get("style_profile")
        or ""
    ).strip()
    resolved_pack = str(
        args.niche_pack
        or script_data.get("niche_pack")
        or shots_data.get("niche_pack")
        or ""
    ).strip()
    # Dispatch Mechanics-of-everything Remotion mechanism engine (GPU/Blender-free)
    if (
        resolved_profile == "mechanism_motion"
        or str(shots_data.get("renderer_backend") or "") == "remotion_mechanism"
        or str(script_data.get("renderer_backend") or "") == "remotion_mechanism"
    ):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from mechanism_pipeline import run_mechanism_pipeline
        return run_mechanism_pipeline(
            video_id=video_id,
            aspect=args.aspect or str(shots_data.get("aspect_ratio") or "9:16"),
            niche_pack=resolved_pack or "mechanics_of_everything",
            lang=str(args.lang or script_data.get("lang") or shots_data.get("lang") or "en"),
            burn_captions=bool(args.burn_captions),
            offline=bool(args.offline or args.skip_media_api),
        )

    if resolved_profile == "fable_3d_diorama" or resolved_pack == "fable_twist_50s":
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from fable_step_d_module import run_fable_3d_diorama_pipeline
        return run_fable_3d_diorama_pipeline(
            video_id=video_id,
            aspect=args.aspect or str(shots_data.get("aspect_ratio") or "9:16"),
            niche_pack=resolved_pack or "fable_twist_50s",
            lang=str(args.lang or script_data.get("lang") or shots_data.get("lang") or "en"),
            offline=bool(args.offline or args.skip_media_api),
        )

    # Dispatch 99% Rico Hybrid Engine (Blender GP 3D-to-2D <-> 4-Angle Remotion Puppet)
    if not args.force_2d and (
        str(shots_data.get("style_profile") or "") == "rico_authentic_25d"
        or str(shots_data.get("renderer_backend") or "") in ("rico_25d_puppet", "blender_gp_3d2d")
    ):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from rico_step_d_module import run_rico_25d_pipeline
        return run_rico_25d_pipeline(
            video_id=video_id,
            aspect=args.aspect or str(shots_data.get("aspect_ratio") or "9:16"),
            niche_pack=str(args.niche_pack or script_data.get("niche_pack") or shots_data.get("niche_pack") or "daily_life_comedy"),
            lang=str(args.lang or script_data.get("lang") or shots_data.get("lang") or "en"),
            burn_captions=bool(args.burn_captions),
            show_subscribe_pill=bool(args.show_subscribe_pill),
            render_engine=str(args.render_engine),
            offline=bool(args.offline or args.skip_media_api),
        )

    metadata = load_json(metadata_path) if metadata_path.exists() else {
        "video_id": video_id,
        "topic": script_data.get("topic", video_id),
        "category": script_data.get("category", "world_facts"),
        "approval_status": "pending_human_approval",
        "ready_for_upload": False,
        "published": False,
    }

    aspect = args.aspect or str(shots_data.get("aspect_ratio") or "16:9")
    if aspect not in ("16:9", "9:16"):
        aspect = "16:9"
    target_w, target_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    raw_w, raw_h = (540, 960) if aspect == "9:16" else (960, 540)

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
    reported_primary_backend = "three_3d_toon"
    actual_vo_total_sec = 0.0

    for idx, shot in enumerate(shots):
        scene_id = str(shot.get("scene_id") or f"scene_{idx + 1}")
        sc_ts = ts_by_scene.get(scene_id) or {}
        wav_rel_check = sc_ts.get("wav_path") or f"audio/{video_id}/{scene_id}.wav"
        wav_check_path = Path(wav_rel_check) if Path(wav_rel_check).is_absolute() else (REPO_ROOT / wav_rel_check)
        measured_wav_dur = 0.0
        if wav_check_path.exists():
            try:
                measured_wav_dur = float(ffprobe_inspect(wav_check_path).get("duration_sec") or 0.0)
            except Exception:
                measured_wav_dur = 0.0
        dur = measured_wav_dur if measured_wav_dur > 0.05 else float(sc_ts.get("duration_sec") or shot.get("duration_sec") or 6.0)
        actual_vo_total_sec += dur
        n_frames = max(24, int(math.ceil(dur * 24.0)))

        raw_mp4 = raw_dir / f"{scene_id}.mp4"
        graded_mp4 = graded_dir / f"{scene_id}.mp4"

        sc_meta = next((s for s in (script_data.get("scenes") or []) if str(s.get("scene_id")) == scene_id), {})
        qwen_meta: dict[str, Any] = {}
        backend: str | None = None
        if not args.skip_media_api:
            backend = try_media_tool_hook(shot, video_id, aspect, raw_w, raw_h, n_frames / 24.0, raw_mp4, n_frames)
            if backend is None:
                backend, qwen_meta = try_qwen_media(shot, sc_meta, category, aspect, raw_w, raw_h, raw_mp4, n_frames)
            if backend is None and not qwen_meta.get("custom_svg"):
                backend = try_huggingface_media(shot, aspect, raw_w, raw_h, raw_mp4, n_frames)
        if backend is None:
            remotion_script = REPO_ROOT / "scripts" / "remotion_explainer" / "render_scene.mjs"
            remotion_modules = REPO_ROOT / "scripts" / "remotion_explainer" / "node_modules"
            node_bin = shutil.which("node") or ""
            if node_bin and remotion_script.exists() and remotion_modules.exists():
                remotion_spec_path = raw_dir / f"{scene_id}.remotion.json"
                arch_map = {
                    "orbital_telemetry": "planetary_orbit",
                    "bronze_mechanism": "mechanical_gears",
                    "limestone_monument": "ancient_monument",
                    "archival_chamber": "geopolitical_globe",
                    "rain_street": "geopolitical_globe",
                    "optical_lab": "science_atom_wave",
                }
                rig_type = str(qwen_meta.get("rig_type") or shot.get("rig_type") or _classify_archetype(shot, category))
                rig_type = arch_map.get(rig_type, rig_type)

                # Line-by-line daily-life Bloodshot comedy blueprint (priority for comedy categories)
                daily_comedy_cats = {
                    "morning_chaos",
                    "kitchen_fails",
                    "commute_struggles",
                    "home_chores",
                    "shopping_money",
                    "work_school_life",
                }
                comedy_bp = shot.get("comedy_blueprint") if isinstance(shot.get("comedy_blueprint"), dict) and shot["comedy_blueprint"].get("beats") else None
                if comedy_bp is None and (category in daily_comedy_cats or str(rig_type).startswith("stickman_")):
                    try:
                        sys.path.insert(0, str(REPO_ROOT / "scripts"))
                        from comedy_director import build_comedy_blueprint_with_llm
                        bp_key = "" if args.skip_media_api else None
                        comedy_bp = build_comedy_blueprint_with_llm(
                            scene=sc_meta or {"scene_id": scene_id, "title": str(metadata.get("title") or scene_id), "narration": ""},
                            category=category,
                            words=sc_ts.get("words") or [],
                            scene_idx=idx,
                            total_scenes=len(shots),
                            api_key=bp_key,
                        )
                        shot["comedy_blueprint"] = comedy_bp
                    except Exception as cb_exc:
                        print(f"[Step D] comedy_blueprint warning for {scene_id}: {cb_exc}", file=sys.stderr)

                # Line-by-line explainer visual blueprint (fallback for non-comedy categories)
                visual_bp = shot.get("visual_blueprint") if isinstance(shot.get("visual_blueprint"), dict) and shot["visual_blueprint"].get("beats") else None
                if comedy_bp is None and visual_bp is None and not str(rig_type).startswith("stickman_"):
                    try:
                        sys.path.insert(0, str(REPO_ROOT / "scripts"))
                        from visual_director import build_scene_blueprint_with_llm
                        bp_key = "" if args.skip_media_api else None
                        visual_bp = build_scene_blueprint_with_llm(
                            scene=sc_meta or {"scene_id": scene_id, "title": str(metadata.get("title") or scene_id), "narration": ""},
                            category=category,
                            words=sc_ts.get("words") or [],
                            scene_idx=idx,
                            total_scenes=len(shots),
                            api_key=bp_key,
                        )
                        shot["visual_blueprint"] = visual_bp
                    except Exception as bp_exc:
                        print(f"[Step D] visual_blueprint warning for {scene_id}: {bp_exc}", file=sys.stderr)
                if visual_bp is not None and qwen_meta.get("custom_svg"):
                    beats_list = visual_bp.get("beats") or []
                    if beats_list:
                        beats_list[min(1, len(beats_list) - 1)]["custom_svg"] = qwen_meta["custom_svg"]

                remotion_spec = {
                    "scene_id": scene_id,
                    "title": str(sc_meta.get("title") or metadata.get("title") or scene_id),
                    "category_label": category.replace("_", " ").upper(),
                    "rig_type": rig_type,
                    "key_labels": qwen_meta.get("key_labels") or shot.get("key_labels") or [scene_id.upper()],
                    "camera_angle": shot.get("camera_angle", "wide establishing"),
                    "lens_mm": shot.get("lens_mm", 35),
                    "duration_sec": n_frames / 24.0,
                    "aspect_ratio": aspect,
                    "narration": str(sc_meta.get("narration") or ""),
                    "citations": sc_meta.get("citations") or [],
                    "words": sc_ts.get("words") or [],
                    "custom_svg": qwen_meta.get("custom_svg") or "",
                    "visual_blueprint": visual_bp,
                    "comedy_blueprint": comedy_bp,
                    "physics_track_path": str(REPO_ROOT / "shots" / video_id / "physics_track.json"),
                    "physics_events_path": str(REPO_ROOT / "shots" / video_id / "physics_events.json"),
                    "prosody_path": str(REPO_ROOT / "audio" / video_id / "prosody.json"),
                    "skill_plan_path": str(REPO_ROOT / "shots" / video_id / "skill_plan.json"),
                    "skill_tokens": shot.get("skill_tokens") or (comedy_bp or {}).get("skill_tokens") or {},
                    "force_2d": bool(args.force_2d),
                    "is_final_scene": (idx == len(shots) - 1),
                    "lang": str(args.lang or script_data.get("lang") or "en"),
                }
                remotion_spec_path.write_text(json.dumps(remotion_spec, indent=2), encoding="utf-8")
                rm_cmd = [node_bin, str(remotion_script), "--shot-json", str(remotion_spec_path), "--out-mp4", str(raw_mp4)]
                if args.force_2d:
                    rm_cmd.append("--force-2d")
                proc = subprocess.run(
                    rm_cmd,
                    capture_output=True, text=True, timeout=300,
                )
                if proc.returncode == 0 and raw_mp4.exists() and raw_mp4.stat().st_size > 1000:
                    parsed_backend = ""
                    for ln_out in reversed((proc.stdout or "").splitlines()):
                        ln_s = ln_out.strip()
                        if ln_s.startswith("{") and "backend" in ln_s:
                            try:
                                parsed_backend = str(json.loads(ln_s).get("backend") or "")
                                break
                            except Exception:
                                pass
                    if comedy_bp and comedy_bp.get("beats"):
                        reported_primary_backend = parsed_backend or ("canvas2d_forced" if args.force_2d else "three_3d_toon")
                        backend = f"{reported_primary_backend}:{comedy_bp.get('primary_room', rig_type)}"
                    elif visual_bp and visual_bp.get("beats"):
                        bp_tag = "qwen" if "qwen" in str(visual_bp.get("source", "")) else "dynamic"
                        backend = f"remotion_dynamic_explainer_{bp_tag}:{visual_bp.get('primary_setting', rig_type)}"
                    else:
                        q_tag = "_qwen" if qwen_meta.get("custom_svg") else ""
                        backend = f"remotion_threejs_webgl{q_tag}:{rig_type}"
                else:
                    if comedy_bp and comedy_bp.get("beats") and not args.force_2d:
                        raise RuntimeError(
                            f"ThreeDailyStage 3D WebGL render failed for {scene_id} (rc={proc.returncode}); "
                            f"refusing silent 2D white-void fallback! stderr: {proc.stderr[-800:]}"
                        )
                    print(f"[Step D] Remotion WebGL failed for {scene_id} (rc={proc.returncode}): {proc.stderr[-600:]}", file=sys.stderr)
        if backend is None:
            blender_bin = shutil.which("blender") or ""
            blender_script = REPO_ROOT / "scripts" / "blender_explainer.py"
            if blender_bin and blender_script.exists():
                shot_spec_path = raw_dir / f"{scene_id}.blender.json"
                shot_spec = {
                    "rig_type": shot.get("rig_type") or _classify_archetype(shot, category),
                    "key_labels": shot.get("key_labels") or [scene_id.upper()],
                    "camera_angle": shot.get("camera_angle", "wide establishing"),
                    "lens_mm": shot.get("lens_mm", 35),
                    "duration_sec": n_frames / 24.0,
                    "aspect_ratio": aspect,
                }
                # Map step_d archetype names to blender_explainer rigs if needed
                arch_map = {
                    "orbital_telemetry": "planetary_orbit",
                    "bronze_mechanism": "mechanical_gears",
                    "limestone_monument": "ancient_monument",
                    "archival_chamber": "geopolitical_globe",
                    "rain_street": "geopolitical_globe",
                    "optical_lab": "science_atom_wave",
                }
                shot_spec["rig_type"] = arch_map.get(shot_spec["rig_type"], shot_spec["rig_type"])
                shot_spec_path.write_text(json.dumps(shot_spec, indent=2), encoding="utf-8")
                fbx_path = raw_dir / f"{scene_id}.fbx"
                proc = subprocess.run(
                    [
                        blender_bin, "--background", "--python", str(blender_script), "--",
                        "--shot-json", str(shot_spec_path),
                        "--out-mp4", str(raw_mp4),
                        "--export-fbx", str(fbx_path),
                    ],
                    capture_output=True, text=True, timeout=600,
                )
                if proc.returncode == 0 and raw_mp4.exists() and raw_mp4.stat().st_size > 1000:
                    backend = f"blender_3d_workbench:{shot_spec['rig_type']}"
                else:
                    print(f"[Step D] Blender 3D failed for {scene_id} (rc={proc.returncode}): {proc.stderr[-600:]}", file=sys.stderr)
        if backend is None:
            backend = render_procedural_documentary_clip(shot, category, raw_mp4, raw_w, raw_h, n_frames, fps=24)

        b_str = str(backend or "")
        is_crisp_graphics = ("stickman_" in b_str) or ("dynamic_explainer" in b_str) or ("bloodshot_comedy" in b_str) or ("three_3d_toon" in b_str)
        grade_and_upscale_clip(raw_mp4, graded_mp4, target_w, target_h, is_cartoon=is_crisp_graphics)
        graded_probe = ffprobe_inspect(graded_mp4)

        wav_rel = sc_ts.get("wav_path") or f"audio/{video_id}/{scene_id}.wav"
        wav_path = Path(wav_rel) if Path(wav_rel).is_absolute() else (REPO_ROOT / wav_rel)

        scene_ids.append(scene_id)
        graded_clips.append(graded_mp4)
        scene_wavs.append(wav_path)
        expected_scene_durs.append(dur)
        actual_clip_durs.append(graded_probe["duration_sec"])
        render_backends[scene_id] = backend

    captions_srt = renders_dir / "captions.srt"
    srt_info = build_captions_srt(timestamps_data, script_data, captions_srt)

    # Pick mood-adaptive music bed & collect Foley SFX events from Bloodshot comedy blueprints
    first_cb = shots[0].get("comedy_blueprint") if isinstance(shots[0].get("comedy_blueprint"), dict) else {}
    first_bp = shots[0].get("visual_blueprint") if isinstance(shots[0].get("visual_blueprint"), dict) else {}
    comedy_cats = {
        "morning_chaos", "kitchen_fails", "commute_struggles",
        "home_chores", "shopping_money", "work_school_life",
        "married_life", "sarcastic_real_life", "friends_chaos",
        "enemies_rivals", "daily_struggles", "social_awkwardness",
        "dark_sarcasm", "corporate_satire", "modern_life_irony",
        "social_absurdity", "existential_humor",
        "budget_delusions", "crypto_hype_fails", "emi_credit_traps",
        "salary_day_vanish", "startup_bs_pitch",
        "ancient_blunders", "royal_drama", "science_petty_feuds",
        "war_tactics_gone_wrong",
        "prod_deploy_chaos", "ai_buzzword_ceo", "helpdesk_pain",
        "password_nightmares",
    }
    default_mood = "bright_comedy" if (first_cb or category in comedy_cats) else "bright_curiosity"
    music_mood = str(first_cb.get("music_mood") or first_bp.get("music_mood") or default_mood)

    sfx_events: list[tuple[float, str]] = []
    cum_t = 0.0
    for shot, clip_dur in zip(shots, actual_clip_durs):
        cb = shot.get("comedy_blueprint") if isinstance(shot.get("comedy_blueprint"), dict) else {}
        for b in (cb.get("beats") or []):
            sfx_name = str(b.get("sfx") or "").strip().lower()
            if sfx_name and sfx_name != "none":
                sf = float(b.get("start_frac") or 0.0)
                ef = float(b.get("end_frac") or min(1.0, sf + 0.25))
                # Trigger impact Foley slightly into the beat (matching physics drop impact)
                offset_frac = sf + 0.22 * max(0.0, ef - sf)
                sfx_events.append((cum_t + offset_frac * clip_dur, sfx_name))
        cum_t += clip_dur

    physics_events_path = REPO_ROOT / "shots" / video_id / "physics_events.json"
    physics_events_list: list[dict[str, Any]] = []
    if physics_events_path.exists():
        try:
            loaded_pe = json.loads(physics_events_path.read_text(encoding="utf-8"))
            if isinstance(loaded_pe, list):
                physics_events_list = loaded_pe
        except Exception:
            physics_events_list = []
    primary_room = str(first_cb.get("primary_room") or "bedroom_morning")

    silence_windows: list[tuple[float, float]] = []
    for pw in (timestamps_data.get("pause_windows") or []):
        try:
            ps = float(pw.get("start_s", 0.0))
            pe = float(pw.get("end_s", ps + 0.30))
            if pe > ps:
                silence_windows.append((ps, pe))
        except Exception:
            pass
    # Also drop music cleanly for 0.30s right at the start of snap_reaction_cu / snap_cut_twist beats
    cum_sw = 0.0
    for shot, clip_dur in zip(shots, actual_clip_durs):
        cb = shot.get("comedy_blueprint") if isinstance(shot.get("comedy_blueprint"), dict) else {}
        for b in (cb.get("beats") or []):
            if str(b.get("camera_mode") or "") == "snap_reaction_cu" or str(b.get("beat_role") or "") == "snap_cut_twist":
                bs = cum_sw + float(b.get("start_frac") or 0.0) * clip_dur
                silence_windows.append((max(0.0, bs), max(0.0, bs + 0.32)))
        cum_sw += clip_dur

    final_mp4 = assemble_final_mp4(
        scene_ids=scene_ids,
        graded_clips=graded_clips,
        scene_wavs=scene_wavs,
        clip_durations=actual_clip_durs,
        renders_dir=renders_dir,
        captions_srt=captions_srt,
        burn_captions=args.burn_captions,
        aspect=aspect,
        music_mood=music_mood,
        sfx_events=sfx_events,
        physics_events=physics_events_list,
        primary_room=primary_room,
        silence_windows=silence_windows,
    )

    # Build viral SEO growth package (pack- & language-aware title, tiered hashtags, pinned comment, retention audit)
    resolved_pack = args.niche_pack or script_data.get("niche_pack") or metadata.get("niche_pack") or "daily_life_comedy"
    resolved_lang = args.lang or script_data.get("lang") or metadata.get("lang") or "en"
    seo_block = metadata.get("seo") if isinstance(metadata.get("seo"), dict) else {}
    growth_pkg: dict[str, Any] = {}
    try:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from growth_seo import build_growth_package
        growth_pkg = build_growth_package(
            script_data,
            existing_seo=seo_block,
            aspect=aspect,
            niche_pack=resolved_pack,
            lang=resolved_lang,
        )
    except Exception as g_exc:
        print(f"[Step D] growth_seo warning: {g_exc}", file=sys.stderr)

    # Grab a live rendered frame from scene 1 for the high-CTR thumbnail backdrop
    thumb_frame = raw_dir / "thumb_source_frame.png"
    first_shot_thumb = dict(shots[0])
    if graded_clips and graded_clips[0].exists():
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.4", "-i", str(graded_clips[0]), "-frames:v", "1", str(thumb_frame)],
            check=False,
        )
        if thumb_frame.exists():
            first_shot_thumb["video_frame_override"] = str(thumb_frame)

    thumb_title = str(growth_pkg.get("title") or metadata.get("title") or seo_block.get("title") or script_data.get("topic") or video_id)
    thumbnail_png = renders_dir / "thumbnail.png"
    generate_documentary_thumbnail(
        video_id, thumb_title, category, first_shot_thumb, raw_dir, thumbnail_png,
        hook_override=str(growth_pkg.get("thumbnail_hook") or ""),
    )

    expected_total_dur = float(actual_vo_total_sec or timestamps_data.get("total_duration_sec") or sum(expected_scene_durs))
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
        renderer_backend=reported_primary_backend,
        voiceover_duration_sec=actual_vo_total_sec,
    )
    qc_report["qc_passed"] = bool(qc_report.get("passed"))
    qc_report["render_backends"] = render_backends
    qc_report["silence_windows_count"] = len(silence_windows)
    qc_report["captions"] = srt_info
    qc_report["physics_events_count"] = len(physics_events_list)
    qc_report_path = renders_dir / "qc_report.json"
    save_json(qc_report_path, qc_report)

    # Audit skill coverage, enforce zero video-model / zero Claude flags, & update usage rotation history
    try:
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from skill_registry import audit_and_record_qc
        skills_cov = audit_and_record_qc(video_id, root=REPO_ROOT)
        qc_report["skills_coverage"] = skills_cov
    except Exception as cov_exc:
        print(f"[Step D] skills_coverage audit warning: {cov_exc}", file=sys.stderr)

    # Update metadata.json while strictly enforcing human approval gate
    metadata["video_id"] = video_id
    metadata["niche_pack"] = resolved_pack
    metadata["lang"] = resolved_lang
    metadata["topic"] = script_data.get("topic", metadata.get("topic", video_id))
    metadata["category"] = category
    metadata["aspect_ratio"] = aspect
    metadata["updated_at"] = utc_now_iso()
    if growth_pkg:
        metadata["seo"] = {
            **seo_block,
            "title": growth_pkg["title"],
            "description": growth_pkg["description"],
            "hashtags": growth_pkg["hashtags"],
            "tags": growth_pkg["tags"],
            "categoryId": growth_pkg["categoryId"],
            "pinned_comment": growth_pkg["pinned_comment"],
            "thumbnail_hook": growth_pkg["thumbnail_hook"],
            "retention_audit": growth_pkg["retention_audit"],
        }
        metadata["title"] = growth_pkg["title"]
        metadata["hashtags"] = growth_pkg["hashtags"]
        metadata["pinned_comment"] = growth_pkg["pinned_comment"]
        metadata["retention_audit"] = growth_pkg["retention_audit"]
    metadata["music_mood"] = music_mood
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
    # Mandatory human approval gate — Step D NEVER publishes or auto-approves
    metadata["approval_status"] = "pending_human_approval"
    metadata["ready_for_upload"] = False
    metadata["published"] = False
    save_json(metadata_path, metadata)

    summary = {
        "video_id": video_id,
        "aspect_ratio": aspect,
        "resolution": f"{target_w}x{target_h}",
        "qc_passed": qc_report["passed"],
        "music_mood": music_mood,
        "seo_title": metadata.get("title", ""),
        "hashtags": metadata.get("hashtags", []),
        "retention_score": (metadata.get("retention_audit") or {}).get("score"),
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
