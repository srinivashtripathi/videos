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
    "trading_desk",
    "bank_counter",
    "startup_stage",
    "ancient_colosseum",
    "royal_throne_room",
    "medieval_gate",
    "observatory_hill",
    "server_room",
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
    "wallet",
    "credit_card",
    "chart_monitor",
    "briefcase",
    "scroll",
    "wooden_horse",
    "crown",
    "spear",
    "stick",
    "coin_pouch",
    "server_rack",
    "fire_extinguisher",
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
    "wide", "close_left", "dutch_shock", "close_right",
    "ots_right", "macro_prop", "ots_left", "low_heroic",
]

SFX_LIST = ["bonk", "boing", "splash", "clang", "whoosh", "pop", "alarm", "squeak"]

# (keywords, room, lighting, prop, action, mood_l, mood_r, sfx, second_char, tag)
LINE_RULES: list[tuple[list[str], str, str, str, str, str, str, str, bool, str]] = [
    (["salary", "payday", "balance", "rent", "wallet", "paisa", "broke"], "bank_counter", "harsh_office", "wallet", "wave_panic", "panic", "evil_scheme", "clang", True, "BROKE!"),
    (["emi", "credit card", "interest", "gst", "fine print", "swipe", "loan"], "bank_counter", "harsh_office", "credit_card", "drop_bounce", "shock", "smug", "alarm", True, "TRAP!"),
    (["crypto", "coin", "chart", "dip", "10x", "trading", "stock", "portfolio", "moon"], "trading_desk", "night_blue", "chart_monitor", "drop_bounce", "panic", "manic_grin", "clang", True, "CRASH!"),
    (["startup", "pitch", "funding", "investor", "disrupt", "bicycle", "toaster", "ai"], "startup_stage", "harsh_office", "briefcase", "jump_shock", "deadpan", "cool_shades", "pop", True, "10X!"),
    (["trojan", "horse", "troy", "gate", "medieval", "castle"], "medieval_gate", "morning_gold", "wooden_horse", "stare_silent", "side_eye", "smug", "bonk", True, "SUS!"),
    (["caesar", "senate", "colosseum", "gladiator", "ocean", "waves", "army", "sena"], "ancient_colosseum", "morning_gold", "spear", "wave_panic", "shock", "evil_scheme", "clang", True, "YIKES!"),
    (["emperor", "king", "throne", "royal", "maharaj", "crown", "leeches", "doctor"], "royal_throne_room", "kitchen_warm", "crown", "smash_desk", "facepalm_cringe", "angry_rage", "bonk", True, "ROYAL!"),
    (["eratosthenes", "stick", "shadow", "circumference", "earth", "geometry", "parchhai"], "observatory_hill", "morning_gold", "stick", "sit_scroll", "focused", "mind_blown", "pop", True, "GENIUS!"),
    (["server", "deploy", "prod", "production", "friday", "red light", "extinguisher", "crash", "live"], "server_room", "night_blue", "server_rack", "jump_shock", "panic", "cool_shades", "alarm", True, "DOWN!"),
    (["password", "haiku", "roman", "helpdesk", "ticket", "standup", "unplugged", "wifi"], "office_cubicle", "harsh_office", "laptop", "smash_desk", "angry_rage", "deadpan", "clang", True, "ERROR!"),
    (["phone", "scroll", "bed", "pillow", "nose", "pinky", "brick", "drop straight", "naak"], "bedroom_morning", "cozy_lamp", "phone", "scroll_drop_on_face", "sleepy_yawn", "smug", "bonk", False, "BONK!"),
    (["alarm", "snooze", "6 am", "7:00", "8:52", "wake up", "ringtone", "teleport", "subah"], "bedroom_morning", "morning_gold", "alarm_clock", "jump_shock", "panic", "evil_scheme", "alarm", False, "WAKE UP!"),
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
    (["shipping", "fee", "$28", "$5", "cart math", "gadgets"], "living_room_couch", "cozy_lamp", "coin", "drop_bounce", "smug", "facepalm_cringe", "clang", False, "MATH!"),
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
    "married_life": ("living_room_couch", "cozy_lamp", "phone", "stare_silent"),
    "sarcastic_real_life": ("coffee_shop", "morning_gold", "coffee_mug", "facepalm_slump"),
    "friends_chaos": ("street_sidewalk", "morning_gold", "phone", "point_laugh"),
    "enemies_rivals": ("office_cubicle", "harsh_office", "paper", "smash_desk"),
    "daily_struggles": ("bedroom_morning", "cozy_lamp", "phone", "scroll_drop_on_face"),
    "social_awkwardness": ("elevator_interior", "harsh_office", "phone", "stare_silent"),
    "budget_delusions": ("coffee_shop", "morning_gold", "coffee_mug", "drop_bounce"),
    "crypto_hype_fails": ("trading_desk", "night_blue", "chart_monitor", "drop_bounce"),
    "emi_credit_traps": ("bank_counter", "harsh_office", "credit_card", "wave_panic"),
    "salary_day_vanish": ("bank_counter", "harsh_office", "wallet", "wave_panic"),
    "startup_bs_pitch": ("startup_stage", "harsh_office", "briefcase", "jump_shock"),
    "ancient_blunders": ("medieval_gate", "morning_gold", "wooden_horse", "wave_panic"),
    "royal_drama": ("royal_throne_room", "kitchen_warm", "crown", "smash_desk"),
    "science_petty_feuds": ("observatory_hill", "morning_gold", "stick", "drop_bounce"),
    "war_tactics_gone_wrong": ("ancient_colosseum", "morning_gold", "spear", "wave_panic"),
    "prod_deploy_chaos": ("server_room", "night_blue", "server_rack", "jump_shock"),
    "ai_buzzword_ceo": ("startup_stage", "harsh_office", "laptop", "point_laugh"),
    "helpdesk_pain": ("office_cubicle", "harsh_office", "usb_cable", "drop_bounce"),
    "password_nightmares": ("office_cubicle", "harsh_office", "laptop", "smash_desk"),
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
    if len(merged) < 3 and len(tokens) >= 9:
        step = max(3, (len(tokens) + 2) // 3)
        merged = [" ".join(tokens[i : i + step]) for i in range(0, len(tokens), step)]
    merged = merged[:6]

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
    inline_cues: list[dict[str, Any]] | None = None,
    skill_plan: dict[str, Any] | None = None,
    scene_duration_sec: float = 0.0,
    niche_pack: str | None = None,
    lang: str | None = None,
    pack_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    title = str(scene.get("title") or f"Scene {scene_idx + 1}").strip()
    narration = str(scene.get("spoken_text") or scene.get("narration") or title).strip()
    display_text = str(scene.get("display_text") or narration).strip()
    resolved_lang = str(lang or scene.get("lang") or "en").strip().lower()
    resolved_pack_id = str(niche_pack or (pack_data or {}).get("pack_id") or "daily_life_comedy").strip()
    lines = _split_lines(narration, words)
    dur_total = float(scene_duration_sec or scene.get("estimated_duration_sec") or 0.0)
    if dur_total <= 0.0 and words:
        dur_total = float(words[-1].get("end", words[-1].get("end_sec", 1.0)))
    dur_total = max(1.0, dur_total)

    # Resolve cast accessories & colors from merged pack cast registry
    left_acc: list[str] = []
    right_acc: list[str] = []
    left_color: str | None = None
    right_color: str | None = None
    left_tie: str | None = None
    right_tie: str | None = None
    scene_speaker = str(scene.get("speaker") or "lead").lower()
    try:
        from niche_loader import get_character_voice_profile, load_niche_pack
        p = pack_data or load_niche_pack(resolved_pack_id)
        l_key = "sam_sarcastic" if scene_speaker in ("lead", "narrator", "sam_sarcastic") else scene_speaker
        l_prof = get_character_voice_profile(l_key, resolved_lang, p)
        if l_key in ("dev_chaotic_friend", "friend", "vik_petty_rival", "rival", "boss"):
            r_key = "sam_sarcastic"
        elif resolved_pack_id == "daily_life_comedy":
            r_key = "maya_spouse"
        else:
            r_key = "vik_petty_rival"
        r_prof = get_character_voice_profile(r_key, resolved_lang, p)
        left_acc = list(l_prof.get("accessories") or [])
        right_acc = list(r_prof.get("accessories") or [])
        left_color = (l_prof.get("colors") or {}).get("primary")
        right_color = (r_prof.get("colors") or {}).get("primary")
        left_tie = (l_prof.get("colors") or {}).get("tie")
        right_tie = (r_prof.get("colors") or {}).get("tie")
    except Exception:
        pass

    cues_list = list(inline_cues if inline_cues is not None else (scene.get("inline_cues") or []))

    beats: list[dict[str, Any]] = []
    prev_cam = ""
    prev_mood = ""
    props_in_scene: list[str] = []

    for i, ln in enumerate(lines):
        low_l = f" {ln['text'].lower()} "
        hit = any(any(k in low_l for k in kws) for kws, *_ in LINE_RULES)
        room, light, prop, action, ml, mr, sfx, two, tag = _match_line(
            ln["text"] if hit else f"{ln['text']} {title}",
            category,
            scene_idx + i,
        )

        # Honor explicit scene hints from niche pack seed topics when present
        if i == 0 and scene.get("room") in ROOMS:
            room = str(scene["room"])
        if i == 0 and scene.get("prop") in PROPS:
            prop = str(scene["prop"])

        # Apply any inline cues whose trigger timestamp falls inside this beat window
        beat_start_s = ln["start_frac"] * dur_total
        beat_end_s = ln["end_frac"] * dur_total
        for c in cues_list:
            ct = float(c.get("trigger_time_s", -1.0))
            in_beat = (ct >= beat_start_s - 0.15 and ct <= beat_end_s + 0.15) if ct >= 0 else (i == 0)
            if not in_beat:
                continue
            ctype = str(c.get("cue_type", "")).upper()
            cval = str(c.get("value", "")).strip()
            if ctype == "ACTION" and cval in ACTIONS:
                action = cval
            elif ctype == "MOOD" and cval in MOODS:
                ml = cval
            elif ctype == "PROP" and cval in PROPS:
                prop = cval

        # Ensure acting progression across beats even on the same topic
        if i > 0 and ml == prev_mood:
            prog = ["shock", "panic", "angry_rage", "facepalm_cringe", "exhausted", "crying_sad"]
            ml = prog[(scene_idx + i) % len(prog)]
        prev_mood = ml

        # Rotate action dynamically across setup -> physics impact -> aftermath
        if i == 0 and action == "scroll_drop_on_face":
            action = "sit_scroll"
            tag = "CHILL..."
        elif i == len(lines) - 1 and len(lines) >= 3 and action in ("sit_scroll", "scroll_drop_on_face"):
            action = "facepalm_slump" if scene_idx % 2 else "scroll_drop_on_face"

        # Guarantee non-repeating snappy Rico cadence (wide -> face close-up -> reaction shock!)
        if i == 0 and scene_idx == 0:
            cam = "wide"
        elif i % 2 == 1:
            cam = "close_right" if (two and i % 4 == 1) else "close_left"
        else:
            cam = CAMERAS[(scene_idx * 2 + i * 2) % len(CAMERAS)]
        for c in cues_list:
            ct = float(c.get("trigger_time_s", -1.0))
            if str(c.get("cue_type", "")).upper() == "CAM" and c.get("value") in CAMERAS:
                if (ct >= beat_start_s - 0.15 and ct <= beat_end_s + 0.15) or (ct < 0 and i == 0):
                    cam = str(c["value"])
                    break
        if cam == prev_cam:
            cam = CAMERAS[(CAMERAS.index(cam) + 1) % len(CAMERAS)]
        prev_cam = cam

        if prop not in props_in_scene:
            props_in_scene.append(prop)

        speaker = "right" if (scene_speaker in ("buddy", "rival", "friend", "vik_petty_rival", "dev_chaotic_friend") and two) or (two and i % 2 == 1) else "left"
        gaze_target = "active_prop" if action in ("drop_bounce", "scroll_drop_on_face", "carry_heavy_snap", "chug_coffee") else ("other_speaker" if two else "active_prop")

        beats.append({
            "beat_idx": i,
            "line_text": ln["text"],
            "display_text": display_text if i == 0 else ln["text"],
            "start_frac": ln["start_frac"],
            "end_frac": ln["end_frac"],
            "duration_sec": round(max(0.5, beat_end_s - beat_start_s), 3),
            "room": room,
            "lighting": light,
            "prop": prop,
            "props_in_scene": list(props_in_scene),
            "action": action,
            "mood_left": ml,
            "mood_right": mr,
            "camera_mode": cam,
            "sfx": sfx,
            "has_second_char": two or (scene_speaker in ("buddy", "rival", "friend")) or (scene_idx % 3 == 1 and i >= 1),
            "speaker": speaker,
            "gaze_target": gaze_target,
            "speech_text": _punchy_snippet(ln["text"], 3) if resolved_lang != "hi" else tag,
            "reaction_tag": tag,
            "left_accessories": left_acc,
            "right_accessories": right_acc,
            "left_color": left_color,
            "right_color": right_color,
            "left_tie": left_tie,
            "right_tie": right_tie,
        })

    tokens = dict((skill_plan or {}).get("skill_tokens") or {})
    return {
        "source": "bloodshot_physics_comedy_director",
        "music_mood": "bright_comedy",
        "niche_pack": resolved_pack_id,
        "lang": resolved_lang,
        "primary_room": beats[0]["room"] if beats else ((pack_data or {}).get("default_room") or "living_room_couch"),
        "primary_prop": beats[0]["prop"] if beats else ((pack_data or {}).get("default_prop") or "phone"),
        "props_in_scene": props_in_scene,
        "is_first_scene": scene_idx == 0,
        "is_last_scene": scene_idx == max(0, total_scenes - 1),
        "scene_index": scene_idx,
        "total_scenes": total_scenes,
        "skill_tokens": tokens,
        "beats": beats,
    }


def enrich_cutaways_with_llm(
    all_beats: list[dict[str, Any]],
    api_key: str | None = None,
) -> None:
    """When Qwen NIM is available, customize cutaway content fields with joke-specific copy."""
    flagged = [b for b in all_beats if isinstance(b.get("cutaway"), dict) and b["cutaway"].get("enabled")]
    key = (api_key or os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    if not flagged or not key:
        return
    req_items = [
        {"idx": i, "archetype": b["cutaway"]["archetype"], "line_text": b.get("line_text", ""), "current": b["cutaway"].get("content", {})}
        for i, b in enumerate(flagged)
    ]
    sys_prompt = (
        "Write punchy, hilarious 2-5 word copy for animated comedy cutaway cards. "
        "Return ONLY valid JSON: {items: [{idx, headline, metric_formula, callout_badge, left_title, right_title}]}."
    )
    try:
        model = os.environ.get("QWEN_MODEL", "qwen/qwen3.5-35b-a3b")
        req = urllib.request.Request(
            f"{NVIDIA_BASE}/chat/completions",
            data=json.dumps({
                "model": model,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": json.dumps(req_items)},
                ],
                "temperature": 0.4,
                "max_tokens": 700,
            }).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = re.sub(r"<think>[\s\S]*?</think>", "", data.get("choices", [{}])[0].get("message", {}).get("content", ""))
        m = re.search(r"\{[\s\S]*\}", content)
        if not m:
            return
        parsed = json.loads(m.group(0))
        for item in parsed.get("items") or []:
            idx = int(item.get("idx", -1))
            if 0 <= idx < len(flagged):
                c = flagged[idx]["cutaway"].setdefault("content", {})
                for k in ("headline", "metric_formula", "callout_badge", "left_title", "right_title"):
                    if item.get(k):
                        c[k] = str(item[k]).strip()[:42]
    except Exception:
        return


def build_comedy_blueprint_with_llm(
    scene: dict[str, Any],
    category: str,
    words: list[dict[str, Any]],
    scene_idx: int = 0,
    total_scenes: int = 6,
    api_key: str | None = None,
    inline_cues: list[dict[str, Any]] | None = None,
    skill_plan: dict[str, Any] | None = None,
    scene_duration_sec: float = 0.0,
    niche_pack: str | None = None,
    lang: str | None = None,
    pack_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Use Qwen NIM when available to direct Bloodshot-style physics acting line by line."""
    base = build_deterministic_comedy_blueprint(
        scene, category, words, scene_idx, total_scenes,
        inline_cues=inline_cues, skill_plan=skill_plan, scene_duration_sec=scene_duration_sec,
        niche_pack=niche_pack, lang=lang, pack_data=pack_data,
    )
    key = (api_key if api_key is not None else (os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "")).strip()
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
                if lb["prop"] not in base["props_in_scene"]:
                    base["props_in_scene"].append(lb["prop"])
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
