#!/usr/bin/env python3
"""
Generate high-quality realistic anime-style Cartoon & Marvel battle scenes for 5+ min videos.
Supports:
  1. Hugging Face FLUX.1-schnell / SDXL (via HF_TOKEN) + Ken Burns camera & anime clash particles
  2. Local dramatic anime battle arena renderer with two opposing shaded fighters, glowing auras,
     energy clash shockwaves, and dynamic speed lines.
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
            f"High-budget Japanese anime battle film still, ufotable and Studio MAPPA dynamic lighting, "
            f"ultra-detailed realistic anime characters in mid-combat, expressive shaded faces, dramatic capes and armor, "
            f"glowing energy aura, impact sparks, {env_desc}, {action_desc}, cinematic depth of field, no text, no watermark"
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


def paint_anime_arena(w: int, h: int, scene_idx: int) -> Image.Image:
    """Paint 6 dramatic anime battle arenas (Shibuya neon rooftop, stormy temple, cyber city, astral, bamboo, volcanic)."""
    theme = scene_idx % 6

    if theme in (0, 2):  # Neon Shibuya rooftop / Burning cyber intersection
        sky_top = (12, 16, 38) if theme == 0 else (34, 14, 24)
        sky_bot = (34, 48, 86) if theme == 0 else (112, 42, 34)
        img = make_gradient(w, h, sky_top, sky_bot)
        d = ImageDraw.Draw(img, "RGBA")

        # Distant anime city skyline with lit neon windows
        for i, bx in enumerate(range(0, w, int(w * 0.085))):
            bh = int(h * (0.28 + ((i * 37) % 30) / 100.0))
            bw = int(w * 0.078)
            by0 = int(h * 0.72) - bh
            col = (22, 26, 46) if theme == 0 else (28, 22, 32)
            d.rectangle([bx, by0, bx + bw, int(h * 0.74)], fill=col, outline=(14, 16, 28))
            neon = (64, 212, 255, 190) if (i + theme) % 2 == 0 else (255, 72, 118, 190)
            for wy in range(by0 + 14, int(h * 0.70), 20):
                for wx in range(bx + 8, bx + bw - 10, 16):
                    if (wx + wy) % 3 != 0:
                        d.rectangle([wx, wy, wx + 8, wy + 10], fill=neon)

        # Cracked rooftop / battleground floor
        floor_y = int(h * 0.74)
        d.rectangle([0, floor_y, w, h], fill=(38, 42, 54))
        d.line([(0, floor_y), (w, floor_y)], fill=(92, 180, 232, 140), width=3)
        # Impact cracks
        d.line([(w // 2, floor_y + 20), (w // 2 - 140, h)], fill=(18, 20, 28), width=4)
        d.line([(w // 2, floor_y + 20), (w // 2 + 160, h)], fill=(18, 20, 28), width=4)

    elif theme in (1, 5):  # Stormy Asgardian temple / Volcanic canyon
        sky_top = (18, 22, 42) if theme == 1 else (38, 14, 12)
        sky_bot = (64, 78, 118) if theme == 1 else (168, 56, 26)
        img = make_gradient(w, h, sky_top, sky_bot)
        d = ImageDraw.Draw(img, "RGBA")

        # Jagged mountain peaks
        d.polygon([(0, int(h * 0.74)), (int(w * 0.22), int(h * 0.36)), (int(w * 0.45), int(h * 0.62)), (int(w * 0.72), int(h * 0.32)), (w, int(h * 0.68)), (w, h), (0, h)], fill=(28, 30, 44))
        # Jagged lightning bolt in sky
        lx = int(w * (0.28 if theme == 1 else 0.72))
        bolt_col = (148, 226, 255, 230) if theme == 1 else (255, 206, 92, 230)
        d.line([(lx, 0), (lx - 28, int(h * 0.22)), (lx + 24, int(h * 0.26)), (lx - 18, int(h * 0.56))], fill=bolt_col, width=6)

        floor_y = int(h * 0.74)
        d.rectangle([0, floor_y, w, h], fill=(44, 42, 52) if theme == 1 else (48, 28, 24))
        if theme == 5:
            # Glowing magma fissures
            d.line([(int(w * 0.12), h), (int(w * 0.42), floor_y + 24), (int(w * 0.78), h)], fill=(255, 118, 38), width=6)

    elif theme == 3:  # Astral mirror dimension
        img = make_gradient(w, h, (24, 12, 52), (96, 38, 128))
        d = ImageDraw.Draw(img, "RGBA")
        # Floating geometric mirror shards
        for i in range(9):
            sx = int((i * 173 + 60) % w)
            sy = int((i * 97 + 40) % int(h * 0.65))
            d.polygon([(sx, sy), (sx + 75, sy - 28), (sx + 110, sy + 42), (sx + 25, sy + 64)], fill=(128, 86, 214, 90), outline=(214, 178, 255, 180))
        d.rectangle([0, int(h * 0.74), w, h], fill=(32, 20, 62))

    else:  # Moonlit bamboo forest dojo
        img = make_gradient(w, h, (12, 24, 34), (36, 62, 74))
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([int(w * 0.42), int(h * 0.10), int(w * 0.58), int(h * 0.34)], fill=(248, 242, 212, 225))
        for bx in range(40, w, 95):
            d.line([(bx, 0), (bx + 12, int(h * 0.74))], fill=(22, 42, 34), width=12)
        d.rectangle([0, int(h * 0.74), w, h], fill=(24, 32, 28))

    return img.filter(ImageFilter.SMOOTH)


def draw_anime_fighter(d: ImageDraw.ImageDraw, x: float, y: float, facing: int, t: float, primary_col, aura_col, cape_col):
    """Draw a realistic shaded anime combatant in dynamic fighting stance with glowing aura and eyes."""
    ink = (18, 16, 22)
    skin = (242, 214, 192)
    hair = (28, 26, 34) if facing == 1 else (232, 232, 242)

    bob = math.sin(t * 7.5 + facing) * 5.0
    lunge = math.sin(t * 5.0) * 14.0 * facing

    head_cy = y - 154 + bob
    shoulder_y = y - 112 + bob
    hip_y = y - 56 + bob

    # Glowing anime power aura behind fighter
    for rad, alpha in [(95, 36), (68, 58), (44, 82)]:
        d.ellipse([x - rad, y - 180 - rad * 0.3, x + rad, y + 10], fill=(*aura_col, alpha))

    # Dynamic flowing cape / energy scarf
    wave = math.sin(t * 8.0) * 14.0
    d.polygon([
        (x, shoulder_y),
        (x - facing * 78, shoulder_y + 22 + wave),
        (x - facing * 94, y - 18 - wave),
        (x - facing * 12, hip_y + 10),
    ], fill=(*cape_col, 225), outline=ink)

    # Wide martial-arts stance legs
    d.line([(x - 8, hip_y), (x - 36 * facing, y - 8)], fill=(36, 40, 54), width=18)
    d.line([(x + 8, hip_y), (x + 38 * facing + lunge * 0.4, y - 8)], fill=(36, 40, 54), width=18)

    # Shaded armored/suit torso
    d.polygon([
        (x - 24, shoulder_y), (x + 24, shoulder_y),
        (x + 18, hip_y + 8), (x - 18, hip_y + 8),
    ], fill=primary_col, outline=ink)

    # Striking arm extended toward opponent with glowing fist aura
    fx = x + facing * (64 + lunge * 0.5)
    fy = shoulder_y + 14 - bob * 0.6
    d.line([(x + facing * 12, shoulder_y + 8), (fx, fy)], fill=primary_col, width=15)
    d.ellipse([fx - 18, fy - 18, fx + 18, fy + 18], fill=(*aura_col, 140))
    d.ellipse([fx - 9, fy - 9, fx + 9, fy + 9], fill=skin, outline=ink, width=2)

    # Back guard arm
    d.line([(x - facing * 12, shoulder_y + 10), (x - facing * 34, shoulder_y + 38)], fill=primary_col, width=13)

    # Shaded anime head + spiky hair + glowing combat eyes
    r = 28
    d.ellipse([x - r, head_cy - r, x + r, head_cy + r], fill=skin, outline=ink, width=3)
    d.polygon([
        (x - 30, head_cy - 6), (x - 24, head_cy - 36), (x - 4, head_cy - 24),
        (x + 10, head_cy - 40), (x + 28, head_cy - 20), (x + 30, head_cy - 6),
    ], fill=hair, outline=ink)
    # Glowing eyes facing opponent
    ex = x + facing * 10
    d.ellipse([ex - 6, head_cy - 3, ex + 6, head_cy + 4], fill=(255, 255, 255))
    d.ellipse([ex - 3, head_cy - 2, ex + 3, head_cy + 3], fill=aura_col)


def render_clip(bg_img: Image.Image | None, out_mp4: Path, w: int, h: int, dur: float, scene_idx: int):
    fps = 24
    total_frames = max(24, int(round(dur * fps)))
    frames_dir = out_mp4.parent / f"_frames_{out_mp4.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)

    cw, ch = int(w * 1.15), int(h * 1.15)
    has_hf_bg = bg_img is not None
    base_bg = bg_img.resize((cw, ch), Image.Resampling.LANCZOS) if has_hf_bg else paint_anime_arena(cw, ch, scene_idx)
    floor_y = int(ch * 0.80)

    for i in range(total_frames):
        t = i / fps
        u = i / max(1, total_frames - 1)
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame, "RGBA")

        if not has_hf_bg:
            # Two opposing Marvel/Cartoon anime-style fighters clashing
            clash_x = cw * 0.50
            gap = cw * (0.18 - 0.06 * abs(math.sin(t * 2.5)))
            draw_anime_fighter(d, clash_x - gap, floor_y, 1, t, (212, 46, 54), (68, 212, 255), (34, 68, 154))
            draw_anime_fighter(d, clash_x + gap, floor_y, -1, t, (44, 42, 58), (255, 68, 92), (168, 32, 48))

            # Central energy clash burst & anime speed lines
            burst_r = 26 + abs(math.sin(t * 11.0)) * 28
            cy = floor_y - 102
            d.ellipse([clash_x - burst_r * 1.5, cy - burst_r * 1.5, clash_x + burst_r * 1.5, cy + burst_r * 1.5], fill=(255, 224, 132, 75))
            d.ellipse([clash_x - burst_r * 0.7, cy - burst_r * 0.7, clash_x + burst_r * 0.7, cy + burst_r * 0.7], fill=(255, 255, 255, 200))

            # Radial sakuga speed lines
            for k in range(14):
                ang = (k / 14.0) * math.pi * 2.0 + t * 0.8
                r0 = 160 + (k % 3) * 45
                r1 = cw * 0.65
                d.line([
                    (clash_x + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                    (clash_x + math.cos(ang) * r1, cy + math.sin(ang) * r1),
                ], fill=(255, 255, 255, 55), width=2)

        # Sparks & embers
        for k in range(12):
            px = (cw * (0.1 + 0.08 * k) + t * (90 + k * 14)) % cw
            py = (ch * (0.2 + 0.06 * k) - t * (35 + k * 5)) % (ch * 0.82)
            d.ellipse([px, py, px + 5, py + 5], fill=(255, 198, 92, 185))

        # Dynamic anime camera zoom/pan
        zoom = 1.0 + 0.10 * (u if scene_idx % 2 == 0 else (1.0 - u))
        crop_w = int(cw / zoom)
        crop_h = int(ch / zoom)
        ox = int(max(0, cw - crop_w) * 0.5)
        oy = int(max(0, ch - crop_h) * 0.48)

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
    parser = argparse.ArgumentParser(description="Generate anime-style Cartoon & Marvel battle clips.")
    parser.add_argument("--environment", default="rain-soaked neon Shibuya skyscraper rooftop")
    parser.add_argument("--action", default="two anime combatants clashing")
    parser.add_argument("--aspect", default="16:9")
    parser.add_argument("--duration", type=float, default=24.0)
    parser.add_argument("--scene-index", type=int, default=0)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    out_mp4 = Path(args.output).resolve()
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    w, h = (720, 1280) if args.aspect == "9:16" else (1280, 720)

    bg_png = out_mp4.with_suffix(".bg.png")
    bg_img = Image.open(bg_png).convert("RGB") if try_hf_text_to_image(hf_token, args.environment, args.action, bg_png, w, h) else None
    render_clip(bg_img, out_mp4, w, h, args.duration, args.scene_index)
    mode = "huggingface_flux_anime_battle" if bg_img else "local_anime_battle_arena"

    print(json.dumps({"output": str(out_mp4), "mode": mode, "duration": args.duration}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
