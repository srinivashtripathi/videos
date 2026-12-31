#!/usr/bin/env python3
"""
Procedural tactile diorama textures for Millbrook 3D worlds (CPU-only PIL + NumPy).

Generates rich hand-painted surface maps (cobblestone, plaster stucco, terracotta
roof tiles, aged timber beams, wool burlap, ice crystal, mossy meadow grass) plus
custom hand-lettered ironic wooden signboards for each episode.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / ".cache" / "diorama_textures"


def _rng(seed_name: str) -> np.random.Generator:
    digest = hashlib.sha256(seed_name.encode("utf-8")).digest()
    seed_int = int.from_bytes(digest[:4], "big")
    return np.random.default_rng(seed_int)


def _find_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ]
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _add_speckle(arr: np.ndarray, rng: np.random.Generator, amp: float = 14.0) -> np.ndarray:
    noise = rng.normal(0.0, amp, size=(arr.shape[0], arr.shape[1], 1))
    return np.clip(arr.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def make_cobblestone(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_cobblestone")
    img = Image.new("RGB", (size, size), (84, 78, 70))
    draw = ImageDraw.Draw(img)
    rows = 10
    row_h = size // rows
    for r in range(rows):
        y0 = r * row_h + 3
        y1 = (r + 1) * row_h - 3
        offset = (r % 2) * (size // 12)
        x = -offset
        while x < size + 64:
            w = int(rng.integers(50, 78))
            tone = int(rng.integers(142, 188))
            warm = int(rng.integers(-8, 16))
            col = (
                max(60, min(225, tone + warm)),
                max(60, min(220, tone + int(warm * 0.4))),
                max(55, min(208, tone - 10)),
            )
            draw.rounded_rectangle([x + 3, y0, x + w - 3, y1], radius=9, fill=col, outline=(62, 56, 48), width=2)
            # subtle top highlight
            draw.line([x + 10, y0 + 4, x + w - 12, y0 + 4], fill=(min(255, col[0] + 22), min(255, col[1] + 20), min(255, col[2] + 16)), width=2)
            x += w
    return Image.fromarray(_add_speckle(np.asarray(img), rng, 11.0))


def make_plaster_wall(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_plaster")
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :, 0] = 228
    base[:, :, 1] = 212
    base[:, :, 2] = 180
    # soft horizontal plaster brush variation
    yy, xx = np.mgrid[0:size, 0:size]
    wave = (np.sin(xx * 0.045) * 6.0 + np.cos(yy * 0.06) * 5.0 + np.sin((xx + yy) * 0.025) * 7.0)
    base += wave[:, :, None]
    img = Image.fromarray(_add_speckle(base, rng, 9.0))
    draw = ImageDraw.Draw(img)
    # subtle timber flecks and warm weathering near bottom
    for _ in range(36):
        rx = int(rng.integers(0, size))
        ry = int(rng.integers(0, size))
        rad = int(rng.integers(8, 28))
        shade = int(rng.integers(186, 214))
        draw.ellipse([rx - rad, ry - rad // 2, rx + rad, ry + rad // 2], outline=(shade, shade - 16, shade - 36), width=1)
    return img


def make_terracotta_roof(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_terracotta")
    img = Image.new("RGB", (size, size), (112, 48, 32))
    draw = ImageDraw.Draw(img)
    rows = 12
    cols = 10
    rh = size // rows
    cw = size // cols
    for r in range(rows):
        off = (r % 2) * (cw // 2)
        for c in range(-1, cols + 2):
            x0 = c * cw + off
            y0 = r * rh
            r_col = int(rng.integers(168, 212))
            g_col = int(rng.integers(76, 108))
            b_col = int(rng.integers(48, 68))
            draw.rounded_rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + rh + 6], radius=10, fill=(r_col, g_col, b_col), outline=(74, 30, 20), width=2)
            draw.line([x0 + 8, y0 + 6, x0 + cw - 8, y0 + 6], fill=(min(255, r_col + 24), min(255, g_col + 18), min(255, b_col + 12)), width=2)
    return Image.fromarray(_add_speckle(np.asarray(img), rng, 8.5))


def make_timber_beam(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_timber")
    yy, xx = np.mgrid[0:size, 0:size]
    grain = np.sin(yy * 0.14 + np.sin(xx * 0.025) * 2.5) * 14.0 + np.sin(yy * 0.42) * 5.0
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :, 0] = 114 + grain
    base[:, :, 1] = 74 + grain * 0.72
    base[:, :, 2] = 46 + grain * 0.48
    img = Image.fromarray(_add_speckle(base, rng, 6.0))
    draw = ImageDraw.Draw(img)
    for py in range(0, size, size // 4):
        draw.line([0, py, size, py], fill=(48, 30, 18), width=3)
    return img


def make_wool_burlap(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_wool")
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :, 0] = 198
    base[:, :, 1] = 178
    base[:, :, 2] = 142
    yy, xx = np.mgrid[0:size, 0:size]
    weave = ((np.sin(xx * 0.55) > 0).astype(np.float32) * 14.0 - 7.0) + ((np.sin(yy * 0.55) > 0).astype(np.float32) * 14.0 - 7.0)
    base += weave[:, :, None]
    return Image.fromarray(_add_speckle(base, rng, 12.0))


def make_ice_crystal(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_ice")
    base = np.zeros((size, size, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size]
    grad = np.sin(xx * 0.02 + yy * 0.015) * 16.0
    base[:, :, 0] = 176 + grad * 0.7
    base[:, :, 1] = 220 + grad * 0.6
    base[:, :, 2] = 236 + grad * 0.4
    img = Image.fromarray(_add_speckle(base, rng, 5.5))
    draw = ImageDraw.Draw(img)
    for _ in range(24):
        x0 = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        dx = int(rng.integers(-90, 90))
        dy = int(rng.integers(-90, 90))
        draw.line([x0, y0, x0 + dx, y0 + dy], fill=(232, 246, 252), width=2)
    return img


def make_grass_meadow(size: int = 512) -> Image.Image:
    rng = _rng("millbrook_grass")
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :, 0] = 104
    base[:, :, 1] = 136
    base[:, :, 2] = 74
    img = Image.fromarray(_add_speckle(base, rng, 13.0))
    draw = ImageDraw.Draw(img)
    for _ in range(260):
        x = int(rng.integers(0, size))
        y = int(rng.integers(0, size))
        h = int(rng.integers(6, 18))
        g_col = int(rng.integers(112, 168))
        draw.line([x, y, x + int(rng.integers(-4, 5)), y - h], fill=(g_col - 26, g_col, 56), width=2)
    return img


def make_awning_stripe(color_hex: str = "#B64B3A", size: int = 512) -> Image.Image:
    rng = _rng(f"awning_{color_hex}")
    h = color_hex.lstrip("#")
    rgb = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    cream = (242, 232, 206)
    img = Image.new("RGB", (size, size), cream)
    draw = ImageDraw.Draw(img)
    stripe = size // 8
    for i in range(8):
        if i % 2 == 0:
            draw.rectangle([i * stripe, 0, (i + 1) * stripe, size], fill=rgb)
    return Image.fromarray(_add_speckle(np.asarray(img), rng, 5.0))


def make_sign_texture(text: str, out_path: Path, watermark: str = "@sri1994-x5r") -> Path:
    """Create a tactile hand-lettered wooden signboard texture."""
    w, h = 640, 240
    img = make_timber_beam(640).resize((w, h))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, w - 10, h - 10], fill=(238, 224, 186), outline=(58, 38, 24), width=8)
    draw.rectangle([22, 22, w - 22, h - 22], outline=(146, 108, 62), width=3)

    clean = str(text or "MILLBROOK").strip().upper()
    font = _find_font(44 if len(clean) <= 18 else 34)
    words = clean.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        cand = f"{cur} {wd}".strip()
        if len(cand) <= 18:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    lines = lines[:2]

    total_h = len(lines) * 52
    y_start = (h - total_h) // 2 - 6
    for idx, ln in enumerate(lines):
        bbox = draw.textbbox((0, 0), ln, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((w - tw) // 2, y_start + idx * 52), ln, fill=(36, 26, 20), font=font)

    if watermark:
        wf = _find_font(18)
        wb = draw.textbbox((0, 0), watermark, font=wf)
        ww = wb[2] - wb[0]
        draw.text(((w - ww) // 2, h - 48), watermark, fill=(108, 92, 68), font=wf)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def generate_all_textures(out_dir: Path = DEFAULT_OUT_DIR, force: bool = False) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = {
        "cobblestone": make_cobblestone,
        "plaster_wall": make_plaster_wall,
        "terracotta_roof": make_terracotta_roof,
        "timber_beam": make_timber_beam,
        "wool_burlap": make_wool_burlap,
        "ice_crystal": make_ice_crystal,
        "grass_meadow": make_grass_meadow,
        "awning_red": lambda: make_awning_stripe("#A64035"),
        "awning_blue": lambda: make_awning_stripe("#3D6278"),
    }
    paths: dict[str, str] = {}
    for name, fn in builders.items():
        fp = out_dir / f"{name}.png"
        if force or not fp.is_file():
            fn().save(fp, format="PNG")
        paths[name] = str(fp)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate procedural Millbrook 3D diorama textures.")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--sign-text", default="")
    parser.add_argument("--sign-out", default="")
    args = parser.parse_args()

    out = generate_all_textures(Path(args.out_dir), force=args.force)
    if args.sign_text and args.sign_out:
        out["sign"] = str(make_sign_texture(args.sign_text, Path(args.sign_out)))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
