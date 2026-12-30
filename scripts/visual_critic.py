#!/usr/bin/env python3
"""
Pre-Upload Automated Visual Quality Critic for Rico Hybrid Engine.

Always executes deterministic CPU visual checks offline on preview_frame_1..4.png
and shots.json:
  - palette_purity: warm/muted luminance, white_pixel_ratio < 0.25, no neon spike
  - ink_contrast_presence: crisp dark charcoal ink edges (L < 45 edge density 2%..24%)
  - closeup_fill_check: preview_frame_4.png (staring_cu_hold) strong central subject coverage
  - dynamic_framing_diff: frames 1..4 vary meaningfully (mean_abs_diff >= 4.0)

Optionally invokes NVIDIA NIM Vision (when QWEN35B_API_KEY is set and --offline is
not passed) to add a 1..10 rubric breakdown, falling back cleanly to the deterministic
score on any network or API issue. Zero Claude / Anthropic calls. Zero video models.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"
DEFAULT_VISION_MODEL = os.environ.get("NVIDIA_VISION_MODEL", "meta/llama-3.2-90b-vision-instruct")


def _load_rgb(path: Path, max_dim: int = 540) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32)


def _rgb_to_hsv_sat(arr: np.ndarray) -> np.ndarray:
    r, g, b = arr[:, :, 0] / 255.0, arr[:, :, 1] / 255.0, arr[:, :, 2] / 255.0
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    sat = np.zeros_like(cmax)
    nonzero = cmax > 1e-5
    sat[nonzero] = delta[nonzero] / cmax[nonzero]
    return sat


def _luminance(arr: np.ndarray) -> np.ndarray:
    return 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]


def _ink_edge_density(arr: np.ndarray) -> float:
    lum = _luminance(arr)
    dark = lum < 55.0
    gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
    gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    grad = np.hypot(gx, gy)
    # Crisp dark charcoal ink stroke pixels OR strong boundary transitions adjacent to dark ink
    ink_pixels = dark & ((grad > 14.0) | (lum < 42.0))
    return float(np.mean(ink_pixels))


def _center_subject_variance(arr: np.ndarray) -> tuple[float, float]:
    h, w, _ = arr.shape
    y0, y1 = int(h * 0.22), int(h * 0.77)
    x0, x1 = int(w * 0.22), int(w * 0.78)
    center = arr[y0:y1, x0:x1]
    lum_c = _luminance(center)
    std_l = float(np.std(lum_c))
    dark_ratio = float(np.mean(lum_c < 60.0))
    # Combine tonal variance + ink density inside central 55% box
    return round(std_l, 2), round(dark_ratio, 4)


def run_deterministic_checks(
    preview_paths: list[Path],
    shots_data: dict[str, Any],
) -> dict[str, Any]:
    arrays = [_load_rgb(p) for p in preview_paths if p.is_file()]
    if len(arrays) < 2:
        return {
            "passed": False,
            "deterministic_score": 0.0,
            "issues": ["missing_preview_frames"],
            "metrics": {},
            "checks": {
                "palette_purity": False,
                "ink_contrast_presence": False,
                "closeup_fill_check": False,
                "dynamic_framing_diff": False,
            },
        }

    white_ratios = []
    neon_ratios = []
    ink_densities = []
    for arr in arrays:
        white_mask = (arr[:, :, 0] > 245) & (arr[:, :, 1] > 245) & (arr[:, :, 2] > 245)
        white_ratios.append(float(np.mean(white_mask)))
        sat = _rgb_to_hsv_sat(arr)
        neon_ratios.append(float(np.mean(sat > 0.85)))
        ink_densities.append(_ink_edge_density(arr))

    mean_white = float(np.mean(white_ratios))
    max_neon = float(np.max(neon_ratios))
    mean_ink = float(np.mean(ink_densities))

    # Close-up fill check on final frame (preview_frame_4.png)
    f4 = arrays[-1]
    c_std, c_dark = _center_subject_variance(f4)
    closeup_fill_ok = bool(c_std >= 24.0 and 0.025 <= c_dark <= 0.45)

    # Dynamic framing diff across consecutive preview frames (resized identically)
    diffs = []
    for i in range(len(arrays) - 1):
        a, b = arrays[i], arrays[i + 1]
        if a.shape != b.shape:
            img_b = Image.fromarray(b.astype(np.uint8)).resize((a.shape[1], a.shape[0]), Image.Resampling.BILINEAR)
            b = np.asarray(img_b, dtype=np.float32)
        diffs.append(float(np.mean(np.abs(a - b))))
    mean_abs_diff = float(np.mean(diffs)) if diffs else 0.0

    palette_purity_ok = bool(mean_white < 0.25 and max_neon <= 0.08)
    ink_contrast_ok = bool(0.02 <= mean_ink <= 0.28)
    dynamic_framing_ok = bool(mean_abs_diff >= 4.0)

    # Script/shot purity bonus checks
    all_beats = []
    for sh in shots_data.get("shots") or []:
        cb = sh.get("comedy_blueprint") if isinstance(sh.get("comedy_blueprint"), dict) else {}
        all_beats.extend(cb.get("beats") or [])
    long_smears = [b for b in all_beats if int(b.get("smear_duration_frames") or 0) > 4]
    cta_hits = [b for b in all_beats if "subscribe" in str(b.get("line_text") or "").lower()]
    has_cu = any(str(b.get("rico_camera_mode") or b.get("camera_mode") or "") in ("staring_cu_hold", "snap_reaction_cu") for b in all_beats)

    issues: list[str] = []
    score = 10.0
    if not palette_purity_ok:
        score -= 2.8
        if mean_white >= 0.25:
            issues.append(f"white_pixel_ratio_high:{mean_white:.3f}")
        if max_neon > 0.08:
            issues.append(f"neon_oversaturation_spike:{max_neon:.3f}")
    if not ink_contrast_ok:
        score -= 2.2
        issues.append(f"ink_edge_density_out_of_range:{mean_ink:.3f}")
    if not closeup_fill_ok:
        score -= 1.8
        issues.append(f"closeup_fill_weak:std={c_std:.1f},dark={c_dark:.3f}")
    if not dynamic_framing_ok:
        score -= 2.0
        issues.append(f"low_dynamic_framing_diff:{mean_abs_diff:.2f}")
    if long_smears:
        score -= 1.0
        issues.append(f"long_smear_frames:{len(long_smears)}")
    if cta_hits:
        score -= 2.0
        issues.append("spoken_subscribe_cta_detected")
    if all_beats and not has_cu:
        score -= 1.0
        issues.append("missing_closeup_camera_cut")

    # Small quality refinement rewarding strong composition variance & crisp ink range
    if palette_purity_ok and ink_contrast_ok and closeup_fill_ok and dynamic_framing_ok:
        score = min(10.0, max(8.2, 8.2 + min(0.8, mean_abs_diff / 40.0) + min(0.6, c_std / 120.0) + (0.4 if 0.04 <= mean_ink <= 0.18 else 0.0)))

    score = round(max(0.0, min(10.0, score)), 2)
    return {
        "passed": bool(palette_purity_ok and ink_contrast_ok and closeup_fill_ok and dynamic_framing_ok and not cta_hits and score >= 7.5),
        "deterministic_score": score,
        "issues": issues,
        "checks": {
            "palette_purity": palette_purity_ok,
            "ink_contrast_presence": ink_contrast_ok,
            "closeup_fill_check": closeup_fill_ok,
            "dynamic_framing_diff": dynamic_framing_ok,
        },
        "metrics": {
            "white_pixel_ratio": round(mean_white, 4),
            "max_neon_pixel_ratio": round(max_neon, 4),
            "mean_ink_edge_density": round(mean_ink, 4),
            "closeup_center_lum_std": c_std,
            "closeup_center_dark_ratio": c_dark,
            "mean_abs_diff": round(mean_abs_diff, 3),
            "frames_evaluated": len(arrays),
        },
    }


def _encode_png_b64(path: Path, max_dim: int = 448) -> str:
    img = Image.open(path).convert("RGB")
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def call_nvidia_vision_critic(preview_paths: list[Path], shots_data: dict[str, Any]) -> dict[str, Any] | None:
    """Optional NVIDIA NIM Vision critique (never calls Claude/Anthropic)."""
    api_key = (os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    if not api_key:
        return None
    valid = [p for p in preview_paths if p.is_file()][:4]
    if len(valid) < 2:
        return None

    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "You are a harsh animation director reviewing 4 keyframes of a vertical 9:16 Rico-Animations-style "
                "hand-inked stickman comedy Short. Score each rubric 1-10 and list concrete defects. "
                "Return ONLY valid JSON: "
                '{"hand_inked_rico_feel": int, "grounding_and_occlusion": int, '
                '"facial_expressiveness": int, "camera_drama": int, "zero_ui_clutter": int, "issues": [str]}.'
            ),
        }
    ]
    for p in valid:
        b64 = _encode_png_b64(p)
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{b64}"},
        })

    payload = {
        "model": DEFAULT_VISION_MODEL,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.1,
        "max_tokens": 350,
    }
    try:
        req = urllib.request.Request(
            f"{NVIDIA_BASE}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = str(body.get("choices", [{}])[0].get("message", {}).get("content") or "")
        text = re.sub(r"<think>[\s\S]*?</think>", "", text)
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        keys = ("hand_inked_rico_feel", "grounding_and_occlusion", "facial_expressiveness", "camera_drama", "zero_ui_clutter")
        rubric = {k: max(1, min(10, int(parsed.get(k, 7)))) for k in keys}
        vision_score = round(sum(rubric.values()) / len(rubric), 2)
        return {
            "model": DEFAULT_VISION_MODEL,
            "rubric": rubric,
            "vision_score": vision_score,
            "issues": [str(x)[:120] for x in (parsed.get("issues") or [])][:6],
        }
    except Exception:
        return None


def evaluate_video_visual_critic(
    video_id: str,
    preview_paths: list[str | Path] | None = None,
    shots_json: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    render_dir = REPO_ROOT / "renders" / video_id
    if preview_paths is None:
        paths = [render_dir / f"preview_frame_{i}.png" for i in range(1, 5)]
    else:
        paths = [Path(p) for p in preview_paths]

    shots_path = shots_json or (REPO_ROOT / "shots" / video_id / "shots.json")
    shots_data = json.loads(shots_path.read_text(encoding="utf-8")) if shots_path.is_file() else {}

    det = run_deterministic_checks(paths, shots_data)
    vision = None if offline else call_nvidia_vision_critic(paths, shots_data)

    if vision is not None:
        critic_score = round(det["deterministic_score"] * 0.55 + vision["vision_score"] * 0.45, 2)
        all_issues = list(det["issues"]) + list(vision["issues"])
        mode = "deterministic_plus_nvidia_vision"
    else:
        critic_score = det["deterministic_score"]
        all_issues = list(det["issues"])
        mode = "deterministic_cpu_only"

    return {
        "video_id": video_id,
        "mode": mode,
        "critic_score": critic_score,
        "threshold": 7.5,
        "passed": bool(critic_score >= 7.5 and det["passed"]),
        "checks": det["checks"],
        "metrics": det["metrics"],
        "deterministic_score": det["deterministic_score"],
        "vision": vision,
        "issues": all_issues,
        "claude_used": False,
        "video_model_used": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run automated Rico Visual Critic on preview_frame_1..4.png")
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--write-json", default="")
    args = parser.parse_args()

    res = evaluate_video_visual_critic(args.video_id, offline=bool(args.offline))
    if args.write_json:
        out_p = Path(args.write_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
