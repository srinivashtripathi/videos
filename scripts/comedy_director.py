#!/usr/bin/env python3
"""
Line-by-Line Daily-Life Stickman Comedy Director (Bloodshot Acting & Physics Grammar).

Splits each scene's narration line-by-line / clause-by-clause into slapstick acting
beats synced to faster-whisper word timings, assigning matching:
  - Daily-life room (12 distinct illustrated environments)
  - 3-point lighting mood (morning_gold, kitchen_warm, rainy_overcast, cozy_lamp, harsh_office, night_blue)
  - Real-physics prop (14 bouncing/falling/flying objects)
  - Physical action choreography (scroll_drop_on_face, trip_slip, drop_bounce, carry_heavy_snap, etc.)
  - Expressive human moods (all 22 moods)
  - Multi-angle virtual camera mode (rotating per line)
  - Comedy Foley SFX cue (bonk, boing, splash, clang, whoosh, pop, alarm, squeak)
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from typing import Any

NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"

ROOMS = [
    "bedroom_morning",
    "kitchen_chaos",
    "bathroom_mirror",
    "bus_stop_rain",
    "street_sidewalk",
    "living_room_couch",
    "grocery_store",
    "office_cubicle",
    "elevator_interior",
    "staircase_hall",
    "coffee_shop",
    "laundry_bedroom",
]

LIGHTINGS = [
    "morning_gold",
    "kitchen_warm",
    "rainy_overcast",
    "cozy_lamp",
    "harsh_office",
    "night_blue",
]

PROPS = [
    "phone",
    "toast",
    "coffee_mug",
    "grocery_bag",
    "umbrella",
    "alarm_clock",
    "banana",
    "bowl",
    "laptop",
    "paper",
    "usb_cable",
    "coin",
    "chair",
    "sock",
]

ACTIONS = [
    "scroll_drop_on_face",
    "carry_heavy_snap",
    "trip_slip",
    "drop_bounce",
    "sprint_miss",
    "smash_desk",
    "jump_shock",
    "sit_scroll",
    "wave_panic",
    "chug_coffee",
    "awkward_jog",
    "stare_silent",
    "point_laugh",
    "facepalm_slump",
]

MOODS = [
    "laugh_tears", "deadpan", "smug", "chug", "exhausted", "shock", "focused", "panic",
    "angry_rage", "crying_sad", "side_eye", "eyeroll", "confused", "mind_blown",
    "manic_grin", "evil_scheme", "disgusted", "love_hearts", "cool_shades",
    "sleepy_yawn", "facepalm_cringe", "blank_stare",
]

CAMERAS = [
    "wide", "ots_left", "ots_right", "close_left", "close_right",
    "low_heroic", "dutch_shock", "macro_prop", "pan_lr",
]

SFX_LIST = ["bonk", "boing", "splash", "clang", "whoosh", "pop", "alarm", "squeak"]

# (keywords, room, lighting, prop, action, mood_l, mood_r, sfx, second_char, tag)
LINE_RULES: list[tuple[list[str], str, str, str, str, str, str, str, bool, str]] = [
    (["phone", "scroll", "bed", "pillow", "nose", "pinky", "brick", "drop straight"], "bedroom_morning", "cozy_lamp", "phone", "scroll_drop_on_face", "sleepy_yawn", "smug", "bonk", False, "BONK!"),
    (["alarm", "snooze", "6 am", "7:00", "8:52", "wake up", "ringtone", "teleport"], "bedroom_morning", "morning_gold", "alarm_clock", "jump_shock", "panic", "evil_scheme", "alarm", False, "WAKE UP!"),
    (["blanket", "sheet", "fitted", "elastic", "laundry", "burrito", "fold"], "laundry_bedroom", "morning_gold", "sock", "wave_panic", "confused", "laugh_tears", "boing", False, "SNAP!"),
    (["wet sock", "sock", "puddle hiding", "ice-cube"], "kitchen_chaos", "kitchen_warm", "sock", "jump_shock", "disgusted", "deadpan", "splash", False, "SPLAT!"),
    (["shower", "glacier", "geyser", "knob", "bathroom", "millimeter", "hot spray"], "bathroom_mirror", "morning_gold", "coffee_mug", "jump_shock", "panic", "smug", "splash", False, "SCALD!"),
    (["toast", "butter", "carpet", "counter", "half-flip", "breakfast"], "kitchen_chaos", "kitchen_warm", "toast", "drop_bounce", "shock", "deadpan", "bonk", False, "FLIP!"),
    (["microwave", "soup", "lava", "bowl", "frozen", "antarctica", "spoon", "broth"], "kitchen_chaos", "kitchen_warm", "bowl", "drop_bounce", "panic", "confused", "clang", False, "HOT!"),
    (["coffee", "mug", "white shirt", "spill", "latte", "bean", "espresso"], "coffee_shop", "morning_gold", "coffee_mug", "chug_coffee", "crying_sad", "smug", "splash", True, "SPILL!"),
    (["banana", "self-checkout", "checkout", "robot", "bagging area", "gum", "robbed", "scanner", "grocery store"], "grocery_store", "harsh_office", "banana", "drop_bounce", "shock", "deadpan", "alarm", True, "BEEP!"),
    (["plastic bag", "grocery bag", "one-trip", "two easy trips", "twelve", "oranges", "car"], "street_sidewalk", "morning_gold", "grocery_bag", "carry_heavy_snap", "focused", "laugh_tears", "boing", True, "SNAP!"),
    (["pinky toe", "table leg", "chair leg", "barefoot", "stubbed", "dark"], "living_room_couch", "night_blue", "chair", "trip_slip", "angry_rage", "evil_scheme", "bonk", False, "OUCH!!"),
    (["bus", "sprint", "two blocks", "dress shoes", "driver", "traffic", "pulling away"], "bus_stop_rain", "rainy_overcast", "umbrella", "sprint_miss", "panic", "smug", "whoosh", True, "NOOO!"),
    (["umbrella", "storm", "wind", "gust", "soaked", "rain", "satellite dish"], "bus_stop_rain", "rainy_overcast", "umbrella", "wave_panic", "disgusted", "laugh_tears", "splash", False, "FLIP!"),
    (["elevator", "stranger", "dead silence", "floor number", "door-close"], "elevator_interior", "harsh_office", "phone", "stare_silent", "side_eye", "blank_stare", "pop", True, "..."),
    (["holding the door", "door from", "fifty feet", "awkward jog", "knee jog"], "staircase_hall", "morning_gold", "coffee_mug", "awkward_jog", "exhausted", "smug", "whoosh", True, "JOG!"),
    (["store", "milk", "candles", "clearance", "cart", "receipt", "$140"], "grocery_store", "harsh_office", "grocery_bag", "carry_heavy_snap", "love_hearts", "crying_sad", "pop", True, "BROKE!"),
    (["shipping", "fee", "$28", "$5", "wallet", "cart math", "gadgets"], "living_room_couch", "cozy_lamp", "coin", "drop_bounce", "smug", "facepalm_cringe", "clang", False, "MATH!"),
    (["mute", "mic", "roast", "slide deck", "meeting", "video call", "unmute"], "office_cubicle", "harsh_office", "laptop", "smash_desk", "panic", "side_eye", "pop", True, "LIVE!"),
    (["printer", "jam", "paper", "confetti", "blank test", "deadline"], "office_cubicle", "harsh_office", "paper", "smash_desk", "angry_rage", "evil_scheme", "clang", True, "JAM!"),
    (["usb", "plug", "three flips", "cable", "earbuds", "tangled", "pocket", "spaghetti"], "office_cubicle", "harsh_office", "usb_cable", "wave_panic", "confused", "manic_grin", "boing", False, "HOW?!"),
    (["chair", "squeak", "quiet", "office", "whale call", "leg falls asleep"], "office_cubicle", "harsh_office", "chair", "stare_silent", "facepalm_cringe", "side_eye", "squeak", True, "CREAK!"),
]

CATEGORY_DEFAULTS: dict[str, tuple[str, str, str, str]] = {
    "morning_chaos": ("bedroom_morning", "morning_gold", "alarm_clock", "jump_shock"),
    "kitchen_fails": ("kitchen_chaos", "kitchen_warm", "toast", "drop_bounce"),
    "commute_struggles": ("bus_stop_rain", "rainy_overcast", "umbrella", "sprint_miss"),
    "home_chores": ("living_room_couch", "cozy_lamp", "grocery_bag", "carry_heavy_snap"),
    "shopping_money": ("grocery_store", "harsh_office", "coin", "drop_bounce"),
    "work_school_life": ("office_cubicle", "harsh_office", "laptop", "smash_desk"),
}


def _split_lines(narration: str, words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clean = re.sub(r"\s+", " ", narration or "").strip()
    if not clean:
        return [{"text": "", "start_frac": 0.0, "end_frac": 1.0}]
    raw = [p.strip() for p in re.split(r"(?<=[.!?—;:]),?\s+|(?<=,)\s+(?=(?:and|but|then|so|yet|until|while)\b)", clean) if p.strip()]
    merged: list[str] = []
    for p in raw:
        if merged and len(merged[-1].split()) < 4:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    if len(merged) >= 2 and len(merged[-1].split()) < 4:
        merged[-2] = f"{merged[-2]} {merged[-1]}"
        merged.pop()
    tokens = clean.split()
    if len(merged) < 3 and len(tokens) >= 12:
        step = max(1, (len(tokens) + 2) // 3)
        merged = [" ".join(tokens[i : i + step]) for i in range(0, len(tokens), step)]
    merged = merged[:4]

    total_w = sum(max(1, len(s.split())) for s in merged)
    total_d = max(0.5, float(words[-1].get("end", words[-1].get("end_sec", 1.0)))) if words else 1.0
    out: list[dict[str, Any]] = []
    cursor = 0
    cum = 0
    for idx, seg in enumerate(merged):
        wc = max(1, len(seg.split()))
        if words and cursor < len(words):
            w_s = words[cursor].get("start", words[cursor].get("start_sec", 0.0))
            sf = round(max(0.0, min(0.92, float(w_s) / total_d)), 3)
            end_i = min(len(words) - 1, cursor + wc - 1)
            w_e = words[end_i].get("end", words[end_i].get("end_sec", total_d))
            ef = round(max(sf + 0.08, min(1.0, float(w_e) / total_d)), 3)
            cursor = end_i + 1
        else:
            sf = round(cum / total_w, 3)
            cum += wc
            ef = round(cum / total_w, 3)
        if idx == 0:
            sf = 0.0
        if idx == len(merged) - 1:
            ef = 1.0
        out.append({"text": seg, "start_frac": sf, "end_frac": ef})
    return out


def _punchy_snippet(line: str, max_words: int = 3) -> str:
    norm = re.sub(r"[—–\-]+", " ", line or "")
    toks = [re.sub(r"[^A-Za-z0-9!?$%']", "", w) for w in norm.split()]
    toks = [t for t in toks if len(t) >= 2]
    skip = {"the", "and", "your", "you", "that", "this", "with", "from", "into", "when", "then", "just", "for", "one", "area", "in", "at", "on", "of", "to"}
    pick = [t for t in toks if t.lower() not in skip][:max_words]
    if not pick:
        pick = toks[:max_words]
    # Keep whole words only so speech bubbles never chop letters mid-word
    out_words: list[str] = []
    cur_len = 0
    for w in pick:
        wu = w.upper()
        add_len = len(wu) + (1 if out_words else 0)
        if out_words and cur_len + add_len > 22:
            break
        out_words.append(wu)
        cur_len += add_len
    return " ".join(out_words)


def _match_line(text: str, category: str, beat_i: int) -> tuple[str, str, str, str, str, str, str, bool, str]:
    low = f" {text.lower()} "
    for kws, room, light, prop, act, ml, mr, sfx, two, tag in LINE_RULES:
        if any(k in low for k in kws):
            return room, light, prop, act, ml, mr, sfx, two, tag
    d_room, d_light, d_prop, d_act = CATEGORY_DEFAULTS.get(category, ("living_room_couch", "cozy_lamp", "phone", "drop_bounce"))
    alt_moods = [("focused", "smug"), ("shock", "laugh_tears"), ("facepalm_cringe", "deadpan"), ("angry_rage", "evil_scheme")]
    ml, mr = alt_moods[beat_i % len(alt_moods)]
    return d_room, d_light, d_prop, d_act, ml, mr, ("boing" if beat_i % 2 else "bonk"), (beat_i % 2 == 1), ("OOF." if beat_i == 2 else "WAIT...")


def build_deterministic_comedy_blueprint(
    scene: dict[str, Any],
    category: str,
    words: list[dict[str, Any]],
    scene_idx: int = 0,
    total_scenes: int = 6,
) -> dict[str, Any]:
    title = str(scene.get("title") or f"Scene {scene_idx + 1}").strip()
    narration = str(scene.get("narration") or title).strip()
    lines = _split_lines(narration, words)

    beats: list[dict[str, Any]] = []
    prev_cam = ""
    prev_mood = ""
    for i, ln in enumerate(lines):
        low_l = f" {ln['text'].lower()} "
        hit = any(any(k in low_l for k in kws) for kws, *_ in LINE_RULES)
        room, light, prop, action, ml, mr, sfx, two, tag = _match_line(
            ln["text"] if hit else f"{ln['text']} {title}",
            category,
            scene_idx + i,
        )
        # Ensure acting progression across beats even on the same topic!
        if i > 0 and ml == prev_mood:
            prog = ["shock", "panic", "angry_rage", "facepalm_cringe", "exhausted", "crying_sad"]
            ml = prog[(scene_idx + i) % len(prog)]
        prev_mood = ml

        # Rotate action dynamically across setup -> physics impact -> aftermath!
        if i == 0 and action == "scroll_drop_on_face":
            action = "sit_scroll"
            tag = "CHILL..."
        elif i == len(lines) - 1 and len(lines) >= 3 and action in ("sit_scroll", "scroll_drop_on_face"):
            action = "facepalm_slump" if scene_idx % 2 else "scroll_drop_on_face"

        # Guarantee non-repeating camera angle on consecutive lines
        cam = CAMERAS[(scene_idx * 2 + i * 3) % len(CAMERAS)]
        if cam == prev_cam:
            cam = CAMERAS[(scene_idx * 2 + i * 3 + 1) % len(CAMERAS)]
        prev_cam = cam

        beats.append({
            "beat_idx": i,
            "line_text": ln["text"],
            "start_frac": ln["start_frac"],
            "end_frac": ln["end_frac"],
            "room": room,
            "lighting": light,
            "prop": prop,
            "action": action,
            "mood_left": ml,
            "mood_right": mr,
            "camera_mode": cam,
            "sfx": sfx,
            "has_second_char": two or (scene_idx % 3 == 1 and i >= 1),
            "speaker": "right" if (two and i % 2 == 1) else "left",
            "speech_text": _punchy_snippet(ln["text"], 3),
            "reaction_tag": tag,
        })

    return {
        "source": "bloodshot_physics_comedy_director",
        "music_mood": "bright_comedy",
        "primary_room": beats[0]["room"] if beats else "living_room_couch",
        "primary_prop": beats[0]["prop"] if beats else "phone",
        "is_first_scene": scene_idx == 0,
        "is_last_scene": scene_idx == max(0, total_scenes - 1),
        "scene_index": scene_idx,
        "total_scenes": total_scenes,
        "beats": beats,
    }


def build_comedy_blueprint_with_llm(
    scene: dict[str, Any],
    category: str,
    words: list[dict[str, Any]],
    scene_idx: int = 0,
    total_scenes: int = 6,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Use Qwen NIM when available to direct Bloodshot-style physics acting line by line."""
    base = build_deterministic_comedy_blueprint(scene, category, words, scene_idx, total_scenes)
    key = (api_key or os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    if not key:
        return base

    lines_prompt = [{"beat_idx": b["beat_idx"], "line_text": b["line_text"]} for b in base["beats"]]
    sys_prompt = (
        "You are a slapstick stickman animation director following Bloodshot acting & physics craft "
        "(two-bone IK, center-of-mass weight, gravity bounces, gaze-first, 3-point lighting). "
        "Assign the EXACT matching daily-life room, lighting, physics prop, physical action, facial moods, "
        "camera angle, SFX cue, and 2-3 word comic speech bubble to EVERY spoken line. "
        "Return ONLY valid JSON: {beats: [{beat_idx, "
        f"room (one of {ROOMS}), lighting (one of {LIGHTINGS}), prop (one of {PROPS}), "
        f"action (one of {ACTIONS}), mood_left (one of {MOODS}), mood_right (one of {MOODS}), "
        f"camera_mode (one of {CAMERAS}), sfx (one of {SFX_LIST}), "
        "has_second_char (bool), speech_text (<=20 chars), reaction_tag (<=8 chars)}]}."
    )
    user_prompt = (
        f"Category: {category}\nScene Title: {scene.get('title', '')}\n"
        f"Narration: {scene.get('narration', '')}\nLines: {json.dumps(lines_prompt)}"
    )
    try:
        model = os.environ.get("QWEN_MODEL", "qwen/qwen3.5-35b-a3b")
        req_body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
            "max_tokens": 1100,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{NVIDIA_BASE}/chat/completions",
            data=req_body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = re.sub(r"<think>[\s\S]*?</think>", "", data.get("choices", [{}])[0].get("message", {}).get("content", ""))
        m = re.search(r"\{[\s\S]*\}", content)
        if not m:
            return base
        parsed = json.loads(m.group(0))
        by_idx = {int(b["beat_idx"]): b for b in (parsed.get("beats") or []) if isinstance(b, dict) and "beat_idx" in b}
        for b in base["beats"]:
            lb = by_idx.get(b["beat_idx"])
            if not lb:
                continue
            if lb.get("room") in ROOMS:
                b["room"] = lb["room"]
            if lb.get("lighting") in LIGHTINGS:
                b["lighting"] = lb["lighting"]
            if lb.get("prop") in PROPS:
                b["prop"] = lb["prop"]
            if lb.get("action") in ACTIONS:
                b["action"] = lb["action"]
            if lb.get("mood_left") in MOODS:
                b["mood_left"] = lb["mood_left"]
            if lb.get("mood_right") in MOODS:
                b["mood_right"] = lb["mood_right"]
            if lb.get("camera_mode") in CAMERAS:
                b["camera_mode"] = lb["camera_mode"]
            if lb.get("sfx") in SFX_LIST:
                b["sfx"] = lb["sfx"]
            if isinstance(lb.get("has_second_char"), bool):
                b["has_second_char"] = lb["has_second_char"]
            if lb.get("speech_text"):
                b["speech_text"] = str(lb["speech_text"]).strip().upper()[:22]
            if lb.get("reaction_tag"):
                b["reaction_tag"] = str(lb["reaction_tag"]).strip().upper()[:9]
        base["source"] = f"qwen_bloodshot_comedy_director:{model}"
        base["primary_room"] = base["beats"][0]["room"]
        base["primary_prop"] = base["beats"][0]["prop"]
        return base
    except Exception as exc:
        print(f"[Comedy Director] {scene.get('scene_id', 'scene')} fallback ({exc})", file=sys.stderr)
        return base
