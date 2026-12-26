#!/usr/bin/env python3
"""
Generate A8 Studio Ghibli animated video clips using Hugging Face models (HF_TOKEN)
with an automatic local A8 gouache + hand-inked stickman animator fallback.

Tier 1: Hugging Face InferenceClient.text_to_video (Wan2.1 / HunyuanVideo / CogVideoX)
Tier 2: Hugging Face InferenceClient.text_to_image (FLUX.1-schnell) + animated A8 stickman cel overlay
Tier 3: Local procedural Studio Ghibli gouache backdrop + animated A8 stickman (zero API needed)
"""

import argparse
import json
import math
import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HF_VIDEO_MODELS = [
    "Wan-AI/Wan2.1-T2V-14B",
    "tencent/HunyuanVideo",
    "THUDM/CogVideoX-5b",
]
HF_IMAGE_MODEL = "black-forest-labs/FLUX.1-schnell"


def try_hf_text_to_video(hf_token: str, prompt: str, out_mp4: Path) -> bool:
    if not hf_token:
        return False
    try:
        from huggingface_hub import InferenceClient

        client = InferenceClient(api_key=hf_token)
        for model in HF_VIDEO_MODELS:
            try:
                video_bytes = client.text_to_video(prompt, model=model)
                if video_bytes and len(video_bytes) > 10_000:
                    out_mp4.parent.mkdir(parents=True, exist_ok=True)
                    out_mp4.write_bytes(video_bytes)
                    print(f"[HF T2V] Generated {out_mp4.name} using {model}")
                    return True
            except Exception as e:
                print(f"[HF T2V] {model} skipped: {e}")
    except Exception as e:
        print(f"[HF T2V] Client error: {e}")
    return False


def try_hf_text_to_image(hf_token: str, prompt: str, out_png: Path) -> bool:
    if not hf_token:
        return False
    try:
        from huggingface_hub import InferenceClient

        client = InferenceClient(api_key=hf_token)
        bg_prompt = (
            "Hand-painted Studio Ghibli gouache background scenery, warm sunlit timber study with open window, "
            "cobalt sky, leafy trees outside, buttercream walls, honey-oak wooden desk, soft dry-brush texture, "
            "no people, no text, no borders. " + prompt[:240]
        )
        img = client.text_to_image(bg_prompt, model=HF_IMAGE_MODEL)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_png)
        print(f"[HF T2I] Generated background {out_png.name} using {HF_IMAGE_MODEL}")
        return True
    except Exception as e:
        print(f"[HF T2I] {HF_IMAGE_MODEL} skipped: {e}")
    return False


def paint_ghibli_backdrop(w: int, h: int, scene_idx: int) -> Image.Image:
    """Create a warm hand-painted Studio Ghibli gouache interior/window backdrop."""
    img = Image.new("RGB", (w, h), (247, 236, 206))
    d = ImageDraw.Draw(img)

    # Buttercream wall + subtle warm gradient bands
    for y in range(0, int(h * 0.72), 6):
        shade = int(246 - (y / h) * 18)
        d.rectangle([0, y, w, y + 6], fill=(shade, shade - 11, shade - 40))

    # Honey-oak floorboards
    floor_y = int(h * 0.72)
    d.rectangle([0, floor_y, w, h], fill=(196, 146, 92))
    for i in range(6):
        py = floor_y + i * int((h - floor_y) / 6)
        d.line([(0, py), (w, py)], fill=(154, 108, 62), width=2)

    # Sunlit window on left/right depending on scene
    wx0 = int(w * (0.08 if scene_idx % 2 == 0 else 0.62))
    wy0 = int(h * 0.10)
    wx1 = wx0 + int(w * 0.28)
    wy1 = int(h * 0.56)

    # Cobalt sky & distant green hills inside window
    d.rectangle([wx0, wy0, wx1, wy1], fill=(92, 158, 224))
    d.ellipse([wx0 - 30, wy1 - 75, wx0 + 180, wy1 + 40], fill=(116, 176, 114))
    d.ellipse([wx0 + 110, wy1 - 95, wx1 + 40, wy1 + 40], fill=(88, 152, 92))
    # Fluffy Ghibli clouds
    d.ellipse([wx0 + 30, wy0 + 28, wx0 + 130, wy0 + 78], fill=(252, 250, 244))
    d.ellipse([wx0 + 85, wy0 + 18, wx0 + 195, wy0 + 74], fill=(252, 250, 244))

    # Window frame
    d.rectangle([wx0, wy0, wx1, wy1], outline=(102, 68, 42), width=8)
    d.line([(wx0 + (wx1 - wx0) // 2, wy0), (wx0 + (wx1 - wx0) // 2, wy1)], fill=(102, 68, 42), width=5)
    d.line([(wx0, wy0 + (wy1 - wy0) // 2), (wx1, wy0 + (wy1 - wy0) // 2)], fill=(102, 68, 42), width=5)

    # Warm wooden desk in midground
    dx0, dy0, dx1, dy1 = int(w * 0.36), int(h * 0.58), int(w * 0.78), int(h * 0.64)
    d.rectangle([dx0, dy0, dx1, dy1], fill=(166, 112, 64), outline=(42, 32, 26), width=3)
    d.rectangle([dx0 + 22, dy1, dx0 + 38, floor_y + 18], fill=(138, 92, 50), outline=(42, 32, 26), width=2)
    d.rectangle([dx1 - 38, dy1, dx1 - 22, floor_y + 18], fill=(138, 92, 50), outline=(42, 32, 26), width=2)

    # Props on desk (paper stack + vermilion accent)
    d.rectangle([dx0 + 45, dy0 - 28, dx0 + 125, dy0], fill=(250, 245, 232), outline=(42, 32, 26), width=2)
    d.rectangle([dx0 + 45, dy0 - 16, dx0 + 125, dy0 - 11], fill=(198, 62, 48))

    return img.filter(ImageFilter.SMOOTH_MORE)


def draw_a8_stickman(d: ImageDraw.ImageDraw, x: float, y: float, t: float, scene_idx: int):
    """Draw the frozen A8 hand-inked stickman (ivory circle head, dot eyes, mouth, sky-blue vest, navy scarf)."""
    ink = (26, 24, 24)
    ivory = (250, 244, 232)
    vest_blue = (108, 168, 224)
    scarf_navy = (42, 64, 108)

    bob = math.sin(t * 4.5) * 3.0
    walk = math.sin(t * 5.0) * 18.0 if scene_idx == 1 else math.sin(t * 2.2) * 5.0

    head_cy = y - 140 + bob
    shoulder_y = y - 102 + bob
    hip_y = y - 48 + bob

    # Cast shadow on floor
    d.ellipse([x - 36, y - 8, x + 36, y + 10], fill=(142, 108, 86))

    # Legs (Y-shaped hip)
    d.line([(x, hip_y), (x - 16 + walk * 0.6, y)], fill=ink, width=5)
    d.line([(x, hip_y), (x + 16 - walk * 0.6, y)], fill=ink, width=5)

    # Thin-line torso + compact sky-blue work vest leaving neck & Y-hip visible
    d.line([(x, head_cy + 28), (x, hip_y)], fill=ink, width=5)
    d.polygon([(x - 15, shoulder_y + 2), (x + 15, shoulder_y + 2), (x + 12, hip_y - 10), (x - 12, hip_y - 10)], fill=vest_blue, outline=ink)

    # Arms branching from shoulder
    reach = math.sin(t * 3.2) * 16.0
    d.line([(x, shoulder_y), (x - 30, shoulder_y + 28 + reach * 0.4)], fill=ink, width=4)
    d.line([(x, shoulder_y), (x + 36 + reach * 0.5, shoulder_y + 12 - reach * 0.5)], fill=ink, width=4)

    # Trailing navy scarf
    scarf_wave = math.sin(t * 4.0) * 8.0
    d.line([(x, shoulder_y - 4), (x - 34, shoulder_y + 8 + scarf_wave), (x - 52, shoulder_y + 16 - scarf_wave)], fill=scarf_navy, width=7)

    # Ivory circle head + two dot eyes + short mouth stroke (no blush/nose/ears)
    r = 28
    d.ellipse([x - r, head_cy - r, x + r, head_cy + r], fill=ivory, outline=ink, width=4)
    d.ellipse([x + 6, head_cy - 6, x + 11, head_cy - 1], fill=ink)
    d.ellipse([x + 17, head_cy - 6, x + 22, head_cy - 1], fill=ink)
    d.line([(x + 8, head_cy + 10), (x + 19, head_cy + 9)], fill=ink, width=3)


def render_local_a8_clip(bg_img: Image.Image | None, out_mp4: Path, w: int, h: int, dur: float, scene_idx: int):
    fps = 30
    total_frames = int(round(dur * fps))
    frames_dir = out_mp4.parent / f"_frames_{out_mp4.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)

    base_bg = bg_img.resize((w, h), Image.Resampling.LANCZOS) if bg_img else paint_ghibli_backdrop(w, h, scene_idx)
    floor_y = int(h * 0.78)

    for i in range(total_frames):
        t = i / fps
        u = i / max(1, total_frames - 1)
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame)

        # Gentle sunbeam dust motes & drifting green leaves
        for k in range(5):
            lx = (w * (0.15 + 0.18 * k) + t * (28 + k * 6)) % w
            ly = (h * (0.18 + 0.11 * k) + math.sin(t * 2.0 + k) * 14) % (h * 0.65)
            d.ellipse([lx, ly, lx + 9, ly + 5], fill=(116, 178, 104))

        # Stickman movement across the sunlit room
        start_x = w * (0.24 if scene_idx == 0 else 0.30 if scene_idx == 1 else 0.42)
        end_x = w * (0.34 if scene_idx == 0 else 0.56 if scene_idx == 1 else 0.48)
        cx = start_x + (end_x - start_x) * u
        draw_a8_stickman(d, cx, floor_y, t, scene_idx)

        frame.save(frames_dir / f"f_{i:05d}.png")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(frames_dir / "f_%05d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "fast",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for f in frames_dir.glob("*.png"):
        f.unlink()
    frames_dir.rmdir()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate A8 Studio Ghibli video clips via Hugging Face or local animator.")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--aspect", default="16:9")
    parser.add_argument("--duration", type=float, default=6.0)
    parser.add_argument("--scene-index", type=int, default=0)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    out_mp4 = Path(args.output).resolve()
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    w, h = (720, 1280) if args.aspect == "9:16" else (1280, 720)

    if try_hf_text_to_video(hf_token, args.prompt, out_mp4):
        mode = "huggingface_text_to_video"
    else:
        bg_png = out_mp4.with_suffix(".bg.png")
        bg_img = Image.open(bg_png).convert("RGB") if try_hf_text_to_image(hf_token, args.prompt, bg_png) else None
        render_local_a8_clip(bg_img, out_mp4, w, h, args.duration, args.scene_index)
        mode = "huggingface_flux_plus_a8_stickman" if bg_img else "local_a8_gouache_stickman"

    print(json.dumps({"output": str(out_mp4), "mode": mode, "aspect": args.aspect, "duration": args.duration}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
