#!/usr/bin/env python3
"""
Generate realistic Studio Ghibli-style animated chapter clips for 5+ minute videos.
Supports:
  1. Hugging Face FLUX.1-schnell / SDXL (via HF_TOKEN) + smooth Ken Burns camera & atmospheric particles
  2. High-detail local painterly Studio Ghibli multi-environment renderer + shaded articulated character
"""

import argparse
import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HF_IMAGE_MODELS = [
    "black-forest-labs/FLUX.1-schnell",
    "stabilityai/stable-diffusion-xl-base-1.0",
]


def try_hf_text_to_image(hf_token: str, env_desc: str, action_desc: str, out_png: Path, w: int, h: int) -> bool:
    if not hf_token:
        return False
    try:
        from huggingface_hub import InferenceClient

        client = InferenceClient(api_key=hf_token)
        prompt = (
            f"Studio Ghibli anime film still, detailed hand-painted gouache and watercolor background, "
            f"realistic lighting, atmospheric depth, expressive illustrated character with natural hair, eyes, "
            f"and layered clothing, {env_desc}, {action_desc}, cinematic composition, no text, no watermark"
        )
        for model in HF_IMAGE_MODELS:
            try:
                img = client.text_to_image(prompt, model=model, width=w, height=h)
                out_png.parent.mkdir(parents=True, exist_ok=True)
                img.save(out_png)
                print(f"[HF T2I] Generated {out_png.name} via {model}")
                return True
            except Exception as e:
                print(f"[HF T2I] {model} skipped: {e}")
    except Exception as e:
        print(f"[HF T2I] Client error: {e}")
    return False


def make_gradient(w: int, h: int, top_rgb, bot_rgb) -> Image.Image:
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    t = np.linspace(0.0, 1.0, h)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr[:] = np.clip(top * (1.0 - t) + bot * t, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def paint_realistic_backdrop(w: int, h: int, scene_idx: int) -> Image.Image:
    """Paint 6 distinct, atmospheric Studio Ghibli environments on a larger canvas for camera pan/zoom."""
    theme = scene_idx % 6

    if theme in (0, 2):  # Warm sunlit study / lantern-lit library
        top_c = (242, 224, 186) if theme == 0 else (72, 54, 48)
        bot_c = (212, 178, 128) if theme == 0 else (44, 32, 28)
        img = make_gradient(w, h, top_c, bot_c)
        d = ImageDraw.Draw(img, "RGBA")

        # Tall wooden bookshelves with varied colored book spines
        shelf_col = (94, 62, 38) if theme == 0 else (62, 40, 26)
        book_colors = [(164, 68, 56), (68, 108, 138), (186, 146, 68), (82, 124, 86), (132, 92, 68)]
        for bx in range(int(w * 0.04), int(w * 0.96), int(w * 0.22)):
            if theme == 0 and int(w * 0.34) < bx < int(w * 0.62):
                continue
            d.rectangle([bx, int(h * 0.08), bx + int(w * 0.18), int(h * 0.74)], fill=shelf_col, outline=(36, 24, 18), width=3)
            for sy in range(int(h * 0.14), int(h * 0.70), int(h * 0.12)):
                d.line([(bx, sy), (bx + int(w * 0.18), sy)], fill=(54, 34, 22), width=6)
                cx = bx + 8
                idx = 0
                while cx < bx + int(w * 0.18) - 14:
                    bw = 10 + (idx * 5) % 9
                    bh = int(h * 0.08) + (idx * 3) % 14
                    d.rectangle([cx, sy - bh, cx + bw, sy - 3], fill=book_colors[(idx + theme) % len(book_colors)], outline=(32, 22, 18))
                    cx += bw + 2
                    idx += 1

        if theme == 0:
            # Grand sunlit window with distant hills & sky cleanly bounded
            wx0, wy0, wx1, wy1 = int(w * 0.36), int(h * 0.10), int(w * 0.64), int(h * 0.56)
            d.rectangle([wx0, wy0, wx1, wy1], fill=(104, 174, 232))
            d.polygon([(wx0, wy1), (wx0 + 70, wy1 - 72), (wx0 + 180, wy1 - 42), (wx1, wy1 - 85), (wx1, wy1)], fill=(96, 158, 96))
            d.ellipse([wx0 + 40, wy0 + 35, wx0 + 180, wy0 + 88], fill=(252, 250, 244, 220))
            d.rectangle([wx0, wy0, wx1, wy1], outline=(84, 54, 34), width=10)
            d.line([(wx0 + (wx1 - wx0) // 2, wy0), (wx0 + (wx1 - wx0) // 2, wy1)], fill=(84, 54, 34), width=6)
            # Volumetric sunbeam
            d.polygon([(wx0, wy1), (wx1, wy1), (wx1 + 190, h), (wx0 + 40, h)], fill=(255, 244, 198, 48))
        else:
            # Hanging warm amber lanterns
            for lx in (int(w * 0.34), int(w * 0.52), int(w * 0.70)):
                d.line([(lx, 0), (lx, int(h * 0.22))], fill=(30, 22, 18), width=3)
                d.ellipse([lx - 55, int(h * 0.16), lx + 55, int(h * 0.34)], fill=(255, 196, 92, 48))
                d.ellipse([lx - 18, int(h * 0.21), lx + 18, int(h * 0.29)], fill=(255, 214, 128), outline=(72, 42, 22), width=3)

        # Detailed oak floorboards & desk with legs
        floor_y = int(h * 0.74)
        d.rectangle([0, floor_y, w, h], fill=(148, 102, 62))
        for py in range(floor_y, h, 24):
            d.line([(0, py), (w, py)], fill=(108, 72, 42), width=2)
        dx0, dy0, dx1, dy1 = int(w * 0.52), int(h * 0.62), int(w * 0.86), int(h * 0.68)
        d.rectangle([dx0 + 18, dy1, dx0 + 34, floor_y + 24], fill=(96, 62, 36), outline=(36, 24, 18), width=2)
        d.rectangle([dx1 - 34, dy1, dx1 - 18, floor_y + 24], fill=(96, 62, 36), outline=(36, 24, 18), width=2)
        d.rectangle([dx0, dy0, dx1, dy1], fill=(124, 82, 48), outline=(36, 24, 18), width=3)
        d.rectangle([dx0 + 40, int(h * 0.59), dx0 + 145, dy0], fill=(246, 240, 226), outline=(42, 32, 24), width=2)

    elif theme in (1, 4):  # Misty coastal hillside or golden-hour lakeside
        sky_top = (86, 152, 218) if theme == 1 else (238, 148, 96)
        sky_bot = (206, 232, 246) if theme == 1 else (252, 216, 158)
        img = make_gradient(w, h, sky_top, sky_bot)
        d = ImageDraw.Draw(img, "RGBA")

        # Soft layered Ghibli clouds
        for cx, cy, rx, ry in [(w * 0.22, h * 0.20, 140, 42), (w * 0.68, h * 0.16, 180, 50), (w * 0.45, h * 0.28, 120, 32)]:
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(255, 250, 242, 200))

        # Distant misty mountain ridges
        d.polygon([(0, int(h * 0.58)), (int(w * 0.28), int(h * 0.38)), (int(w * 0.58), int(h * 0.54)), (int(w * 0.86), int(h * 0.36)), (w, int(h * 0.52)), (w, h), (0, h)], fill=(124, 152, 168, 220))
        d.polygon([(0, int(h * 0.66)), (int(w * 0.36), int(h * 0.48)), (int(w * 0.72), int(h * 0.62)), (w, int(h * 0.46)), (w, h), (0, h)], fill=(86, 134, 96))

        if theme == 4:
            # Reflective lake water
            water_y = int(h * 0.66)
            d.rectangle([0, water_y, w, h], fill=(78, 122, 148))
            for ry in range(water_y + 8, h, 18):
                d.line([(int(w * 0.1), ry), (int(w * 0.9), ry)], fill=(250, 212, 154, 95), width=3)
            # Wooden dock foreground
            d.polygon([(0, int(h * 0.78)), (int(w * 0.62), int(h * 0.75)), (int(w * 0.68), h), (0, h)], fill=(138, 96, 58), outline=(48, 32, 20))
        else:
            # Lush foreground hillside path & pine silhouettes
            d.polygon([(0, int(h * 0.74)), (w, int(h * 0.68)), (w, h), (0, h)], fill=(104, 154, 82))
            d.polygon([(int(w * 0.15), h), (int(w * 0.42), int(h * 0.72)), (int(w * 0.58), int(h * 0.72)), (int(w * 0.78), h)], fill=(212, 186, 142))

    elif theme == 3:  # Rain-kissed cobblestone street at dusk
        img = make_gradient(w, h, (42, 54, 84), (92, 108, 142))
        d = ImageDraw.Draw(img, "RGBA")
        # Cozy European-style shopfronts with warm glowing windows
        for bx, bw, bh, col in [(0.05, 0.24, 0.58, (132, 94, 78)), (0.30, 0.26, 0.64, (112, 124, 106)), (0.58, 0.28, 0.60, (148, 114, 86))]:
            x0, y0, x1, y1 = int(w * bx), int(h * (0.74 - bh)), int(w * (bx + bw)), int(h * 0.74)
            d.rectangle([x0, y0, x1, y1], fill=col, outline=(32, 28, 34), width=3)
            # Warm lit window
            wx0, wy0, wx1, wy1 = x0 + 36, y0 + int(bh * h * 0.45), x1 - 36, y1 - 24
            d.rectangle([wx0, wy0, wx1, wy1], fill=(252, 212, 128), outline=(48, 36, 28), width=4)
            d.ellipse([wx0 - 30, wy0 - 20, wx1 + 30, wy1 + 30], fill=(255, 206, 112, 42))
        # Wet cobblestone street
        d.rectangle([0, int(h * 0.74), w, h], fill=(64, 68, 82))
        for ry in range(int(h * 0.76), h, 22):
            for rx in range(20, w, 58):
                d.ellipse([rx, ry, rx + 42, ry + 12], fill=(78, 84, 98), outline=(44, 48, 58))

    else:  # Twilight hilltop observatory
        img = make_gradient(w, h, (26, 36, 74), (118, 92, 138))
        d = ImageDraw.Draw(img, "RGBA")
        # Stars & crescent moon
        for i in range(45):
            sx = int((i * 197 + 43) % w)
            sy = int((i * 113 + 29) % int(h * 0.58))
            r = 2 if i % 3 else 3
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 248, 222, 210))
        d.ellipse([int(w * 0.76), int(h * 0.12), int(w * 0.84), int(h * 0.24)], fill=(252, 236, 178))
        d.ellipse([int(w * 0.78), int(h * 0.11), int(w * 0.86), int(h * 0.23)], fill=(44, 52, 92))
        # Observatory terrace & brass telescope silhouette
        d.rectangle([0, int(h * 0.74), w, h], fill=(56, 52, 68))
        d.line([(int(w * 0.68), int(h * 0.76)), (int(w * 0.74), int(h * 0.54))], fill=(142, 112, 64), width=8)
        d.line([(int(w * 0.80), int(h * 0.76)), (int(w * 0.74), int(h * 0.54))], fill=(142, 112, 64), width=8)
        d.line([(int(w * 0.64), int(h * 0.58)), (int(w * 0.86), int(h * 0.44))], fill=(198, 158, 86), width=18)

    return img.filter(ImageFilter.SMOOTH)


def draw_realistic_character(d: ImageDraw.ImageDraw, x: float, y: float, t: float, scene_idx: int):
    """Draw a detailed, shaded Studio Ghibli-inspired animated character with natural clothing, hair, and expressive face."""
    ink = (32, 26, 28)
    skin = (248, 222, 198)
    skin_shadow = (224, 188, 162)
    hair = (64, 46, 42)
    coat = (88, 146, 198)
    coat_shadow = (62, 108, 158)
    scarf = (194, 68, 56)
    pants = (58, 66, 82)
    shoes = (74, 48, 36)

    bob = math.sin(t * 4.2) * 3.5
    stride = math.sin(t * 4.6) * 20.0
    arm_swing = math.sin(t * 3.4) * 14.0

    head_cy = y - 168 + bob
    shoulder_y = y - 122 + bob
    hip_y = y - 62 + bob

    # Soft ground shadow
    d.ellipse([x - 42, y - 10, x + 42, y + 12], fill=(24, 22, 28, 95))

    # Articulated legs & shoes
    d.line([(x - 8, hip_y), (x - 14 + stride * 0.6, y - 14)], fill=pants, width=16)
    d.line([(x + 8, hip_y), (x + 14 - stride * 0.6, y - 14)], fill=pants, width=16)
    d.ellipse([x - 24 + stride * 0.6, y - 18, x + 2 + stride * 0.6, y - 2], fill=shoes, outline=ink, width=2)
    d.ellipse([x - 2 - stride * 0.6, y - 18, x + 24 - stride * 0.6, y - 2], fill=shoes, outline=ink, width=2)

    # Back arm
    d.line([(x - 12, shoulder_y + 8), (x - 32 - arm_swing * 0.5, shoulder_y + 48)], fill=coat_shadow, width=13)
    d.ellipse([x - 38 - arm_swing * 0.5, shoulder_y + 42, x - 24 - arm_swing * 0.5, shoulder_y + 56], fill=skin, outline=ink, width=2)

    # Shaded jacket/coat torso
    d.polygon([
        (x - 22, shoulder_y), (x + 22, shoulder_y),
        (x + 26, hip_y + 10), (x - 26, hip_y + 10),
    ], fill=coat, outline=ink)
    d.polygon([
        (x - 22, shoulder_y), (x - 4, shoulder_y),
        (x - 6, hip_y + 10), (x - 26, hip_y + 10),
    ], fill=coat_shadow)

    # Flowing red-vermilion scarf
    wave = math.sin(t * 4.5) * 9.0
    d.line([(x, shoulder_y - 2), (x - 34, shoulder_y + 10 + wave), (x - 58, shoulder_y + 20 - wave)], fill=scarf, width=11)
    d.ellipse([x - 18, shoulder_y - 8, x + 18, shoulder_y + 10], fill=scarf, outline=ink, width=2)

    # Front arm (gesturing naturally)
    d.line([(x + 14, shoulder_y + 8), (x + 38 + arm_swing * 0.6, shoulder_y + 32 - arm_swing * 0.4)], fill=coat, width=13)
    d.ellipse([x + 32 + arm_swing * 0.6, shoulder_y + 26 - arm_swing * 0.4, x + 46 + arm_swing * 0.6, shoulder_y + 40 - arm_swing * 0.4], fill=skin, outline=ink, width=2)

    # Neck & shaded expressive head
    d.rectangle([x - 7, head_cy + 24, x + 7, shoulder_y + 2], fill=skin_shadow)
    r = 31
    d.ellipse([x - r, head_cy - r, x + r, head_cy + r], fill=skin, outline=ink, width=3)

    # Layered hair with soft bangs (above eyes)
    d.chord([x - r - 3, head_cy - r - 5, x + r + 3, head_cy + r - 10], start=185, end=355, fill=hair, outline=ink, width=2)
    d.polygon([(x - 27, head_cy - 14), (x - 8, head_cy - 7), (x + 12, head_cy - 15), (x + 27, head_cy - 7), (x + 28, head_cy - 24), (x - 27, head_cy - 24)], fill=hair)

    # Expressive eyes (with blink & white highlight) + mouth
    blink = (int(t * 10) % 37) == 0
    for ex in (x + 3, x + 18):
        if blink:
            d.line([(ex - 4, head_cy + 2), (ex + 4, head_cy + 2)], fill=ink, width=2)
        else:
            d.ellipse([ex - 4, head_cy - 2, ex + 4, head_cy + 7], fill=ink)
            d.ellipse([ex - 2, head_cy - 1, ex + 1, head_cy + 2], fill=(255, 255, 255))
    mouth_open = abs(math.sin(t * 7.5)) * 3.5
    d.ellipse([x + 6, head_cy + 13, x + 16, head_cy + 16 + mouth_open], fill=(164, 72, 72), outline=ink, width=2)


def render_clip(bg_img: Image.Image | None, out_mp4: Path, w: int, h: int, dur: float, scene_idx: int):
    fps = 24
    total_frames = max(24, int(round(dur * fps)))
    frames_dir = out_mp4.parent / f"_frames_{out_mp4.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Render onto a 1.15x larger canvas for smooth Ken Burns pan & zoom
    cw, ch = int(w * 1.15), int(h * 1.15)
    has_hf_bg = bg_img is not None
    base_bg = bg_img.resize((cw, ch), Image.Resampling.LANCZOS) if has_hf_bg else paint_realistic_backdrop(cw, ch, scene_idx)
    floor_y = int(ch * 0.80)

    for i in range(total_frames):
        t = i / fps
        u = i / max(1, total_frames - 1)
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame, "RGBA")

        # Atmospheric floating particles (fireflies / sun dust / rain)
        for k in range(10):
            px = (cw * (0.08 + 0.09 * k) + t * (22 + k * 4)) % cw
            py = (ch * (0.14 + 0.08 * k) + math.sin(t * 1.8 + k) * 18) % (ch * 0.78)
            d.ellipse([px, py, px + 6, py + 6], fill=(255, 244, 198, 150))

        # Only draw our articulated character on local painterly backdrops (HF T2I already includes the character)
        if not has_hf_bg:
            sx = cw * (0.26 if scene_idx % 2 == 0 else 0.34)
            ex = cw * (0.44 if scene_idx % 2 == 0 else 0.56)
            cx = sx + (ex - sx) * u
            draw_realistic_character(d, cx, floor_y, t, scene_idx)

        # Smooth Ken Burns pan & gentle zoom crop to exact (w, h)
        zoom = 1.0 + 0.08 * (u if scene_idx % 2 == 0 else (1.0 - u))
        crop_w = int(cw / zoom)
        crop_h = int(ch / zoom)
        max_dx = max(0, cw - crop_w)
        max_dy = max(0, ch - crop_h)
        ox = int(max_dx * (u if scene_idx % 2 == 0 else (1.0 - u)))
        oy = int(max_dy * 0.45)

        cropped = frame.crop((ox, oy, ox + crop_w, oy + crop_h)).resize((w, h), Image.Resampling.BILINEAR)
        cropped.save(frames_dir / f"f_{i:05d}.jpg", quality=92)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for f in frames_dir.glob("*.jpg"):
        f.unlink()
    frames_dir.rmdir()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate realistic Studio Ghibli-style animated chapter clips.")
    parser.add_argument("--environment", default="sunlit timber study")
    parser.add_argument("--action", default="character thinking at desk")
    parser.add_argument("--aspect", default="16:9")
    parser.add_argument("--duration", type=float, default=28.0)
    parser.add_argument("--scene-index", type=int, default=0)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    out_mp4 = Path(args.output).resolve()
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    w, h = (720, 1280) if args.aspect == "9:16" else (1280, 720)

    bg_png = out_mp4.with_suffix(".bg.png")
    bg_img = Image.open(bg_png).convert("RGB") if try_hf_text_to_image(hf_token, args.environment, args.action, bg_png, w, h) else None
    render_clip(bg_img, out_mp4, w, h, args.duration, args.scene_index)
    mode = "huggingface_flux_kenburns" if bg_img else "local_painterly_ghibli_character"

    print(json.dumps({"output": str(out_mp4), "mode": mode, "duration": args.duration}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
