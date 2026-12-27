#!/usr/bin/env python3
"""
B9 Whiteboard Animation Sample Renderer for:
"Why Your Brain Procrastinates Even When You Care (The Amygdala Hijack)"
Uses official b9_sketch_kit.py (SerialPen, rounded monoline pen alphabet,
8-handle editor drag, #FEFEFC borderless canvas, static #565656 captions).
"""

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SKILL_DIR = Path("/home/antigravity/stickman-video-director/skills/directing-stickman-videos")
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from b9_sketch_kit import (
    CANVAS_BG,
    GRAY,
    INK,
    RED,
    SerialPen,
    arc_pts,
    draw_cursor,
    draw_handles,
    draw_stroke,
    ease_in_out,
    lerp,
    make_circle,
    paint_b9_caption,
)

EP_DIR = Path(__file__).resolve().parent
RENDERS_DIR = EP_DIR / "renders"
FRAMES_DIR = RENDERS_DIR / "frames_b9"
STROKES_JSON = RENDERS_DIR / "strokes.json"
SCHEDULE_REPORT = RENDERS_DIR / "stroke-schedule-review.json"
VOICE_WAV = RENDERS_DIR / "sample-voice.wav"
SFX_WAV = RENDERS_DIR / "sample-sfx.wav"
MIX_WAV = RENDERS_DIR / "sample-mix.wav"
OUT_MP4 = RENDERS_DIR / "sample-b9.mp4"

W, H = 1280, 720
FPS = 30
SS = 2
TOTAL_DUR = 18.5

CAPTIONS = [
    (0.00, 2.78, "You stare at a big task and suddenly clean your desk."),
    (3.50, 4.44, "That isn't laziness."),
    (5.06, 6.82, "Your brain's alarm, the amygdala,"),
    (7.54, 9.26, "treats stress like physical danger."),
    (10.02, 12.84, "So it hijacks your focus toward an easy distraction."),
    (13.84, 16.42, "Shrink the first step and the alarm goes quiet."),
]


def build_timeline():
    strokes = []

    # ── SCENE 1 (0.0s .. 4.8s): Stickman staring at BIG TASK, then cleaning desk, "NOT LAZY" ──
    p1 = SerialPen(strokes, scene=1, t0=0.05)

    # Desk line
    p1.add_path("desk", [(170, 460), (630, 460)], dur=0.30, role="scenery")
    p1.add_path("desk", [(210, 460), (210, 560)], dur=0.14, role="scenery")
    p1.add_path("desk", [(590, 460), (590, 560)], dur=0.14, role="scenery")

    # Stick figure sitting/standing on left of desk
    p1.add_path("hero", make_circle(275, 290, 34, seed=1), dur=0.32, role="contour")
    # Eyes staring right toward task
    p1.add_path("hero", arc_pts(286, 286, 3.5, 3.5, 0, 360, 8), dur=0.06, role="detail")
    p1.add_path("hero", arc_pts(299, 286, 3.5, 3.5, 0, 360, 8), dur=0.06, role="detail")
    # Worried flat mouth
    p1.add_path("hero", [(278, 305), (298, 303)], dur=0.08, role="detail")
    # Body & arms
    p1.add_path("hero", [(275, 324), (275, 415)], dur=0.18, role="contour")
    p1.add_path("hero", [(275, 355), (325, 385), (350, 378)], dur=0.16, role="contour")
    p1.add_path("hero", [(275, 415), (255, 460)], dur=0.12, role="contour")
    p1.add_path("hero", [(275, 415), (300, 460)], dur=0.12, role="contour")

    # Giant BIG TASK stack on right side of desk
    p1.add_path("big_task", [(410, 315), (575, 315), (575, 456), (410, 456), (410, 315)], dur=0.38, role="object")
    p1.add_path("big_task", [(422, 338), (558, 338)], dur=0.10, role="detail")
    p1.add_path("big_task", [(422, 360), (545, 360)], dur=0.10, role="detail")
    p1.add_label("big_task", "BIG TASK", 425, 395, cap_h=24.0, dur=0.45, color=INK)

    # Distraction: suddenly cleaning desk (broom + sparkles on right)
    p1.advance_to(2.35)
    p1.add_path("broom", [(720, 290), (805, 435)], dur=0.22, role="object")
    p1.add_path("broom", [(780, 442), (835, 425), (848, 455), (790, 472), (780, 442)], dur=0.24, role="object")
    p1.add_label("broom", "CLEAN DESK", 705, 240, cap_h=22.0, dur=0.45, color=GRAY)

    # "NOT LAZY" in red at 3.50s
    p1.advance_to(3.50)
    p1.add_label("not_lazy", "NOT LAZY", 705, 340, cap_h=30.0, dur=0.55, color=RED)
    p1.add_path("not_lazy", [(700, 382), (915, 382)], dur=0.22, color=RED, role="object")

    # ── SCENE 2 (4.80s .. 18.50s): Brain + Amygdala, Stress=Danger, Hijack, Editor Drag Shrink ──
    p2 = SerialPen(strokes, scene=2, t0=4.85)

    # Brain contour on left
    brain_outer = [
        (170, 285), (155, 245), (175, 200), (225, 175), (295, 172),
        (355, 195), (380, 245), (368, 295), (325, 320), (275, 318),
        (235, 328), (190, 315), (170, 285),
    ]
    p2.add_path("brain", brain_outer, dur=0.70, role="contour")
    # Inner brain folds
    p2.add_path("brain", [(220, 215), (255, 202), (285, 222)], dur=0.18, role="detail")
    p2.add_path("brain", [(295, 210), (332, 225), (340, 255)], dur=0.18, role="detail")
    p2.add_label("brain", "BRAIN", 225, 132, cap_h=24.0, dur=0.35, color=INK)

    # Amygdala node inside brain (red)
    p2.advance_to(6.15)
    p2.add_path("amygdala", make_circle(275, 272, 20, 14, steps=24, seed=4), dur=0.28, color=RED, role="object")
    p2.add_label("amygdala", "AMYGDALA", 195, 345, cap_h=22.0, dur=0.45, color=RED)

    # Stress = Danger (! + bolt) at 7.54s
    p2.advance_to(7.55)
    p2.add_path("danger", [(465, 195), (442, 245), (478, 245), (452, 298)], dur=0.32, color=RED, role="object")
    p2.add_label("danger", "STRESS: DANGER", 415, 325, cap_h=22.0, dur=0.70, color=RED)

    # Hijack arrow -> Easy Distraction (phone/scroll) at 10.02s
    p2.advance_to(10.05)
    p2.add_path("hijack_arrow", [(392, 252), (560, 220), (745, 242)], dur=0.45, color=INK, role="object")
    p2.add_path("hijack_arrow", [(728, 228), (748, 243), (726, 256)], dur=0.16, color=INK, role="object")
    p2.add_label("hijack_arrow", "HIJACK", 530, 182, cap_h=22.0, dur=0.35, color=INK)

    # Distraction phone card on right
    p2.add_path("distraction", [(780, 180), (960, 180), (960, 325), (780, 325), (780, 180)], dur=0.40, role="object")
    p2.add_path("distraction", make_circle(870, 238, 22, seed=7), dur=0.22, role="detail")
    p2.add_path("distraction", [(862, 228), (882, 238), (862, 248), (862, 228)], dur=0.16, role="detail")
    p2.add_label("distraction", "DISTRACTION", 785, 342, cap_h=21.0, dur=0.50, color=GRAY)

    # Draw draggable TASK BOX at bottom-left before paused-pen editor drag (12.60s .. 13.15s)
    p2.advance_to(12.60)
    # Box at (175, 450) size 210x90 -> will be dragged & shrunk to (515, 465) size 140x65
    p2.add_path("step_box", [(175, 450), (385, 450), (385, 540), (175, 540), (175, 450)], dur=0.32, role="object")
    p2.add_label("step_box", "BIG TASK", 205, 483, cap_h=22.0, dur=0.22, color=INK)

    # After editor drag (13.20s .. 15.05s), draw calm checkmark + QUIET on right
    p2.advance_to(15.15)
    p2.add_path("calm", [(720, 485), (748, 515), (805, 450)], dur=0.35, color=INK, role="contour")
    p2.add_label("calm", "ALARM QUIET", 830, 472, cap_h=24.0, dur=0.55, color=INK)

    return strokes


def build_sfx(total_dur: float, sr: int = 24000):
    n_samples = int(total_dur * sr)
    buf = np.zeros(n_samples, dtype=np.float32)

    def add_tap(t_sec: float, freq: float = 520.0, dur: float = 0.055, amp: float = 0.14):
        i0 = int(t_sec * sr)
        m = int(dur * sr)
        if i0 + m >= n_samples:
            return
        t = np.linspace(0, dur, m, endpoint=False)
        env = np.exp(-t * 55.0)
        sig = np.sin(2 * np.pi * freq * t) * env * amp
        buf[i0 : i0 + m] += sig.astype(np.float32)

    def add_whoosh(t_sec: float, dur: float = 0.35, amp: float = 0.07):
        i0 = int(t_sec * sr)
        m = int(dur * sr)
        if i0 + m >= n_samples:
            return
        t = np.linspace(0, dur, m, endpoint=False)
        env = np.sin(np.pi * t / dur)
        freq = np.linspace(220.0, 480.0, m)
        phase = np.cumsum(2 * np.pi * freq / sr)
        sig = np.sin(phase) * env * amp
        buf[i0 : i0 + m] += sig.astype(np.float32)

    # Subtle causal taps on key diagram arrivals
    add_tap(0.35, 460.0)   # Desk/task appears
    add_tap(3.52, 620.0)   # NOT LAZY emphasis
    add_tap(6.20, 680.0)   # Amygdala highlight
    add_tap(10.50, 540.0)  # Hijack arrow lands
    add_tap(13.25, 740.0)  # Editor select
    add_whoosh(13.55, 0.45)  # Editor drag/shrink
    add_tap(14.70, 580.0)  # Editor drop/release
    add_tap(15.45, 780.0)  # Calm checkmark

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(SFX_WAV), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def render_frames(strokes):
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    for old in FRAMES_DIR.glob("frame_*.png"):
        old.unlink()

    scene1_strokes = [s for s in strokes if s["scene"] == 1]
    scene2_strokes = [s for s in strokes if s["scene"] == 2]

    # Editor drag parameters for "step_box" in Scene 2:
    # Acquire 13.20..13.50, Drag+Shrink 13.50..14.70, Release 14.70..15.00
    src_x, src_y, src_w, src_h = 175.0, 450.0, 210.0, 90.0
    dst_x, dst_y, dst_w, dst_h = 505.0, 468.0, 145.0, 62.0

    total_frames = int(round(TOTAL_DUR * FPS))
    for fidx in range(total_frames):
        t = fidx / FPS
        canvas = Image.new("RGB", (W * SS, H * SS), CANVAS_BG)
        draw = ImageDraw.Draw(canvas)

        active_strokes = scene1_strokes if t < 4.80 else scene2_strokes

        # Compute drag state for step_box
        drag_u = 0.0
        show_ui = False
        if t >= 13.20 and t < 15.00:
            show_ui = True
            if t < 13.50:
                drag_u = 0.0
            elif t < 14.70:
                drag_u = ease_in_out((t - 13.50) / 1.20)
            else:
                drag_u = 1.0
        elif t >= 15.00:
            drag_u = 1.0

        cur_x = lerp(src_x, dst_x, drag_u)
        cur_y = lerp(src_y, dst_y, drag_u)
        cur_w = lerp(src_w, dst_w, drag_u)
        cur_h = lerp(src_h, dst_h, drag_u)
        sx_scale = cur_w / src_w
        sy_scale = cur_h / src_h

        for st in active_strokes:
            if t <= st["start"]:
                continue
            if st["gid"] == "step_box" and drag_u > 0.0:
                # Transform step_box points continuously around (src_x, src_y) -> (cur_x, cur_y)
                transformed = dict(st)
                transformed["pts"] = [
                    (cur_x + (px - src_x) * sx_scale, cur_y + (py - src_y) * sy_scale)
                    for px, py in st["pts"]
                ]
                draw_stroke(draw, transformed, t, ss=SS)
            else:
                draw_stroke(draw, st, t, ss=SS)

        if show_ui:
            draw_handles(draw, (cur_x - 6, cur_y - 6, cur_w + 12, cur_h + 12), ss=SS)
            if t < 13.50:
                u_cur = ease_in_out((t - 13.20) / 0.30)
                cx = lerp(src_x + src_w + 45, src_x + src_w + 6, u_cur)
                cy = lerp(src_y + src_h + 35, src_y + src_h + 6, u_cur)
                draw_cursor(draw, cx, cy, mode="arrow", ss=SS)
            elif t < 14.70:
                cx = cur_x + cur_w + 6
                cy = cur_y + cur_h + 6
                draw_cursor(draw, cx, cy, mode="stretch_nwse", ss=SS)
            else:
                u_rel = ease_in_out((t - 14.70) / 0.30)
                cx = lerp(dst_x + dst_w + 6, dst_x + dst_w + 50, u_rel)
                cy = lerp(dst_y + dst_h + 6, dst_y + dst_h + 40, u_rel)
                draw_cursor(draw, cx, cy, mode="arrow", ss=SS)

        frame = canvas.resize((W, H), Image.Resampling.LANCZOS)

        # Static gray handwritten caption
        for c_start, c_end, c_text in CAPTIONS:
            if c_start <= t <= c_end:
                paint_b9_caption(frame, c_text)
                break

        frame.save(FRAMES_DIR / f"frame_{fidx:05d}.png")


def main():
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    strokes = build_timeline()
    STROKES_JSON.write_text(json.dumps({"strokes": strokes}, indent=2) + "\n", encoding="utf-8")

    # Verify B9 single-pen schedule (peak_simultaneous_writing == 1)
    subprocess.run(
        [
            "python3",
            str(SKILL_DIR / "scripts/b9_check_stroke_schedule.py"),
            str(STROKES_JSON),
            "--report",
            str(SCHEDULE_REPORT),
        ],
        check=True,
    )

    build_sfx(TOTAL_DUR)

    # Mix voiceover + subtle SFX
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(VOICE_WAV),
            "-i", str(SFX_WAV),
            "-filter_complex",
            f"[0:a]apad=whole_dur={TOTAL_DUR}[v];[1:a]volume=0.85[s];[v][s]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "[a]",
            "-ar", "24000",
            str(MIX_WAV),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    render_frames(strokes)

    # Encode final MP4
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES_DIR / "frame_%05d.png"),
            "-i", str(MIX_WAV),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "medium",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print(json.dumps({
        "outputMp4": str(OUT_MP4),
        "strokesJson": str(STROKES_JSON),
        "scheduleReport": str(SCHEDULE_REPORT),
        "durationSec": TOTAL_DUR,
    }, indent=2))


if __name__ == "__main__":
    main()
