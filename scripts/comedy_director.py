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
    "front_door_porch",
    "dining_table",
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
    "grocery_bag_stack",
    "orange_fruit",
    "front_stairs",
    "fries_tray",
    "burger_box",
    "power_drill",
    "sofa",
    "frying_pan",
    "salt_shaker",
    "sandwich",
    "hot_sauce",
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
    "phone_drop_in_bed",
    "fry_heist_at_table",
    "alarm_snooze_launch",
    "gym_flex_collapse",
    "borrowed_item_betrayal",
    "sleep_in_bed",
    "spring_out_of_bed",
    "slam_prop",
    "stumble_recoil",
    "sneak_grab_across",
    "stuff_cheeks_smug",
    "look_down_shock",
    "lean_into_lens",
    "carry_heavy_stack",
    "snap_and_launch",
    "sneak_tiptoe",
    "slap_smash",
    "point_roast",
    "dramatic_sprinkle",
    "stagger_ragdoll",
    "jaw_drop_freeze",
    "sprint_blur",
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
    "silhouette_enter",
    "wide_stage",
    "ots_speaker_l",
    "ots_speaker_r",
    "snap_reaction_cu",
    "worms_eye_twist",
    "dutch_chaos",
    "wide", "close_left", "dutch_shock", "close_right",
    "ots_right", "macro_prop", "ots_left", "low_heroic",
]

SFX_LIST = ["bonk", "boing", "splash", "clang", "whoosh", "pop", "alarm", "squeak", "plastic_snap", "orange_bounce", "bass_sting", "snap_pop"]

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
        if any(re.search(rf"\b{re.escape(k)}\b", low) for k in kws):
            return room, light, prop, act, ml, mr, sfx, two, tag
    d_room, d_light, d_prop, d_act = CATEGORY_DEFAULTS.get(category, ("living_room_couch", "cozy_lamp", "phone", "drop_bounce"))
    alt_moods = [("focused", "smug"), ("shock", "laugh_tears"), ("facepalm_cringe", "deadpan"), ("angry_rage", "evil_scheme")]
    ml, mr = alt_moods[beat_i % len(alt_moods)]
    return d_room, d_light, d_prop, d_act, ml, mr, ("boing" if beat_i % 2 else "bonk"), (beat_i % 2 == 1), ("OOF." if beat_i == 2 else "WAIT...")


_BANNED_CTA_RE = re.compile(
    r"\b(?:don'?t\s+forget\s+to\s+|please\s+|hit\s+)?(?:like\s+(?:and|&)\s+)?(?:subscribe|follow\s+for\s+more|like\s+(?:and|&)\s+follow|follow\s+me|follow\s+us)(?:\s+if\s+[^.!?]*)?[.!?]?",
    re.IGNORECASE,
)


def _strip_banned_cta(text: str) -> str:
    if not text:
        return ""
    cleaned = _BANNED_CTA_RE.sub("", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip(" ,;-")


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
    raw_spoken = scene.get("spoken_text")
    raw_narr = scene.get("narration")
    is_explicit_silent = (
        str(scene.get("beat_role") or "").strip().lower() == "staring_cu_punchline"
        or (raw_spoken == "" and not str(raw_narr or "").strip())
        or (raw_narr == "" and not str(raw_spoken or "").strip())
    )
    narration = "" if is_explicit_silent else _strip_banned_cta(str(raw_spoken if raw_spoken is not None else (raw_narr or title)).strip())
    display_text = "" if is_explicit_silent else _strip_banned_cta(str(scene.get("display_text") or narration).strip())
    resolved_lang = str(lang or scene.get("lang") or "en").strip().lower()
    resolved_pack_id = str(niche_pack or (pack_data or {}).get("pack_id") or "daily_life_comedy").strip()
    if str(scene.get("choreography_id") or "").strip():
        lines = [{"text": narration, "start_frac": 0.0, "end_frac": 1.0}]
    else:
        lines = _split_lines(narration, words)
    dur_total = float(scene_duration_sec or scene.get("estimated_duration_sec") or 0.0)
    if dur_total <= 0.0 and words:
        dur_total = float(words[-1].get("end", words[-1].get("end_sec", 1.0)))
    dur_total = max(1.0, dur_total)

    # Resolve stable spatial cast placement: Sam/lead always LEFT, partner/friend/rival always RIGHT
    left_acc: list[str] = []
    right_acc: list[str] = []
    left_color: str | None = None
    right_color: str | None = None
    left_tie: str | None = None
    right_tie: str | None = None
    speaker_aliases = {
        "lead": "sam_sarcastic",
        "buddy": "maya_spouse",
        "friend": "dev_chaotic_friend",
        "rival": "vik_petty_rival",
        "boss": "vik_petty_rival",
        "intern": "pip_innocent",
        "narrator": "narrator_roast",
    }
    raw_spk = str(scene.get("speaker_id") or scene.get("speaker") or "sam_sarcastic").lower()
    scene_speaker_id = speaker_aliases.get(raw_spk, raw_spk)
    raw_lst = str(scene.get("listener_id") or ("maya_spouse" if scene_speaker_id == "sam_sarcastic" else "sam_sarcastic")).lower()
    scene_listener_id = speaker_aliases.get(raw_lst, raw_lst)
    if scene_speaker_id == scene_listener_id:
        scene_listener_id = "maya_spouse" if scene_speaker_id == "sam_sarcastic" else "sam_sarcastic"

    left_char_id = "sam_sarcastic" if ("sam_sarcastic" in (scene_speaker_id, scene_listener_id)) else scene_speaker_id
    right_char_id = scene_listener_id if left_char_id == scene_speaker_id else scene_speaker_id
    active_side: str = "left" if scene_speaker_id == left_char_id else "right"

    try:
        from niche_loader import get_character_voice_profile, load_niche_pack
        p = pack_data or load_niche_pack(resolved_pack_id)
        l_prof = get_character_voice_profile(left_char_id, resolved_lang, p)
        r_prof = get_character_voice_profile(right_char_id, resolved_lang, p)
        left_acc = list(l_prof.get("accessories") or [])
        right_acc = list(r_prof.get("accessories") or [])
        left_color = (l_prof.get("colors") or {}).get("primary")
        right_color = (r_prof.get("colors") or {}).get("primary")
        left_tie = (l_prof.get("colors") or {}).get("tie")
        right_tie = (r_prof.get("colors") or {}).get("tie")
    except Exception:
        pass

    # Strict prop whitelist: if scene declares exact_props (including explicit []), ONLY those props are allowed!
    exact_props_explicit = isinstance(scene.get("exact_props"), list)
    raw_exact_props = [str(p).strip() for p in (scene.get("exact_props") or []) if str(p).strip() in PROPS]
    if not exact_props_explicit and not raw_exact_props and scene.get("prop") in PROPS:
        raw_exact_props = [str(scene["prop"])]
    prop_whitelist = raw_exact_props if exact_props_explicit else (raw_exact_props if raw_exact_props else None)

    cues_list = list(inline_cues if inline_cues is not None else (scene.get("inline_cues") or []))
    scene_beat_role = str(scene.get("beat_role") or "").strip().lower()
    if not scene_beat_role:
        if scene_idx == 0:
            scene_beat_role = "silhouette_hook"
        elif scene_idx == max(0, total_scenes - 1):
            scene_beat_role = "worms_eye_payoff"
        elif scene_idx == max(0, total_scenes - 2):
            scene_beat_role = "snap_cut_twist"
        else:
            scene_beat_role = "banter_escalation"

    scene_silhouette = bool(scene.get("silhouette", scene_beat_role == "silhouette_hook"))
    scene_camera = str(scene.get("camera_mode") or "").strip()
    scene_action = str(scene.get("action_choreography") or scene.get("action") or "").strip()
    scene_spk_mood = str(scene.get("speaker_mood") or "").strip()
    scene_lst_mood = str(scene.get("listener_mood") or "").strip()

    beats: list[dict[str, Any]] = []
    prev_cam = ""
    prev_mood = ""
    props_in_scene: list[str] = list(prop_whitelist) if prop_whitelist is not None else []

    for i, ln in enumerate(lines):
        low_l = f" {ln['text'].lower()} "
        hit = any(any(re.search(rf"\b{re.escape(k)}\b", low_l) for k in kws) for kws, *_ in LINE_RULES)
        room, light, prop, action, ml, mr, sfx, two, tag = _match_line(
            ln["text"] if hit else f"{ln['text']} {title}",
            category,
            scene_idx + i,
        )

        # Honor explicit scene room & strict prop whitelist (including explicit [])
        if scene.get("room") in ROOMS:
            room = str(scene["room"])
        if prop_whitelist is not None:
            prop = prop_whitelist[min(i, len(prop_whitelist) - 1)] if prop_whitelist else ""
        elif scene.get("prop") in PROPS:
            prop = str(scene["prop"])

        # Honor explicit scene choreography & moods (guarantee state progression across beats)
        if scene_action in ACTIONS and i == 0:
            action = scene_action
        elif scene_action in ACTIONS:
            action = scene_action

        if active_side == "left":
            if scene_spk_mood in MOODS:
                ml = scene_spk_mood
            if scene_lst_mood in MOODS:
                mr = scene_lst_mood
        else:
            if scene_spk_mood in MOODS:
                mr = scene_spk_mood
            if scene_lst_mood in MOODS:
                ml = scene_lst_mood

        # Apply any inline cues whose trigger timestamp falls inside this beat window
        beat_start_s = ln["start_frac"] * dur_total
        beat_end_s = ln["end_frac"] * dur_total
        pause_after_s = 0.0
        beat_silhouette = scene_silhouette and i == 0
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
                if active_side == "left":
                    ml = cval
                else:
                    mr = cval
            elif ctype == "PROP" and cval in PROPS:
                if not prop_whitelist or cval in prop_whitelist:
                    prop = cval
            elif ctype == "SILHOUETTE":
                beat_silhouette = cval.lower() in ("true", "1", "yes", "on")
            elif ctype == "PAUSE":
                try:
                    pause_after_s = max(pause_after_s, float(cval))
                except ValueError:
                    pause_after_s = max(pause_after_s, 0.30)

        # Ensure acting progression across beats (never frozen in one mood >1.5s)
        cur_active_mood = ml if active_side == "left" else mr
        if i > 0 and cur_active_mood == prev_mood:
            if scene_beat_role in ("silhouette_hook", "banter_escalation"):
                prog = ["side_eye", "smug", "confused", "deadpan"]
            else:
                prog = ["shock", "panic", "angry_rage", "laugh_tears"]
            next_mood = prog[(scene_idx + i) % len(prog)]
            if active_side == "left":
                ml = next_mood
            else:
                mr = next_mood
            cur_active_mood = next_mood
        prev_mood = cur_active_mood

        # Pick Rico 3D signature camera mode per beat role, always targeting speaker (except reaction cutaway)
        if i == 0 and scene_camera in CAMERAS:
            cam = scene_camera
        elif scene_beat_role == "silhouette_hook":
            cam = "silhouette_enter" if i == 0 else ("ots_speaker_l" if active_side == "left" else "ots_speaker_r")
        elif scene_beat_role == "snap_cut_twist":
            cam = "snap_reaction_cu" if i == 0 else "dutch_chaos"
        elif scene_beat_role == "worms_eye_payoff":
            cam = "worms_eye_twist" if i == 0 else "dutch_chaos"
        else:
            cam = ("ots_speaker_l" if active_side == "left" else "ots_speaker_r") if i % 2 == 0 else "wide_stage"

        for c in cues_list:
            ct = float(c.get("trigger_time_s", -1.0))
            if str(c.get("cue_type", "")).upper() == "CAM" and c.get("value") in CAMERAS:
                if (ct >= beat_start_s - 0.15 and ct <= beat_end_s + 0.15) or (ct < 0 and i == 0):
                    cam = str(c["value"])
                    break
        if cam == prev_cam:
            cycle = ["wide_stage", "ots_speaker_l", "ots_speaker_r", "dutch_chaos", "snap_reaction_cu", "worms_eye_twist"]
            cam = cycle[(cycle.index(cam) + 1) % len(cycle)] if cam in cycle else "wide_stage"
        prev_cam = cam

        # Upgrade SFX cue for signature Rico 3D moments
        if action in ("snap_and_launch", "carry_heavy_snap"):
            sfx = "plastic_snap" if i == 0 else "orange_bounce"
        elif cam == "snap_reaction_cu":
            sfx = "snap_pop"
        elif cam == "worms_eye_twist":
            sfx = "bass_sting"

        if prop and prop not in props_in_scene:
            props_in_scene.append(prop)

        gaze_target = "active_prop" if action in ("drop_bounce", "scroll_drop_on_face", "carry_heavy_stack", "snap_and_launch", "dramatic_sprinkle", "phone_drop_in_bed") else "other_speaker"

        beats.append({
            "beat_idx": i,
            "beat_role": scene_beat_role,
            "line_text": ln["text"],
            "display_text": display_text if i == 0 else ln["text"],
            "start_frac": ln["start_frac"],
            "end_frac": ln["end_frac"],
            "duration_sec": round(max(0.5, beat_end_s - beat_start_s), 3),
            "room": room,
            "lighting": light,
            "prop": prop,
            "exact_props": list(prop_whitelist) if prop_whitelist is not None else ([prop] if prop else []),
            "prop_state": scene.get("prop_state") if isinstance(scene.get("prop_state"), dict) else None,
            "props_in_scene": list(props_in_scene),
            "action": action,
            "action_choreography": action,
            "mood_left": ml,
            "mood_right": mr,
            "speaker_mood": ml if active_side == "left" else mr,
            "listener_mood": mr if active_side == "left" else ml,
            "camera_mode": cam,
            "camera_vantage": str(scene.get("camera_vantage") or ""),
            "vocal_emotion": str(scene.get("vocal_emotion") or ""),
            "alarm_time": str(scene.get("alarm_time") or ""),
            "choreography_id": str(scene.get("choreography_id") or ""),
            "furniture_parent": str(scene.get("furniture_parent") or ""),
            "allow_dust_fight": scene.get("allow_dust_fight") if isinstance(scene.get("allow_dust_fight"), bool) else (scene.get("allow_brawl_cloud") if isinstance(scene.get("allow_brawl_cloud"), bool) else (False if str(scene.get("choreography_id") or "") == "phone_drop_in_bed" else True)),
            "explicit_camera_mode": scene_camera if scene_camera else None,
            "silhouette": beat_silhouette,
            "pause_after_sec": pause_after_s,
            "dead_silence_s": float(scene.get("dead_silence_s") or (1.8 if is_explicit_silent else 0.0)),
            "is_silent_beat": is_explicit_silent or (not ln["text"].strip()),
            "category": category,
            "sfx": sfx,
            "has_second_char": True if scene_beat_role != "silhouette_hook" or i > 0 else False,
            "speaker": active_side,
            "speaker_id": scene_speaker_id,
            "listener_id": scene_listener_id,
            "gaze_target": gaze_target,
            "speech_text": "" if is_explicit_silent else (_punchy_snippet(ln["text"], 3) if resolved_lang != "hi" else tag),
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
        "source": "rico_3d_toon_comedy_director",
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


RICO_CAMERA_MODES = [
    "wide_tiny_stage",
    "rack_focus_prop_to_face",
    "crowd_silhouette_ots",
    "overhead_pov",
    "snap_reaction_cu",
    "worms_eye_looming",
    "staring_cu_hold",
]

_BUFF_MORPH_KEYWORDS = (
    "gym_floor",
    "flex",
    "lift",
    "muscle",
    "buff",
    "12 bags",
    "twelve bags",
    "workout",
    "bicep",
    "deadlift",
    "heavy_stack",
)

RICO_EXPRESSIONS = [
    "neutral_deadpan",
    "smug_scheming",
    "side_eye_suspicious",
    "happy_excited",
    "wide_eyed_shock",
    "dread_horror",
    "angry_rage",
    "crying_bawl",
    "manic_grin",
    "exhausted_blank",
    "embarrassed_sweat",
    "confused_squint",
    "evil_looming",
    "laugh_hard",
    "flustered_panic",
    "staring_soul",
]

RICO_BODY_MORPHS = ["skinny_bean", "normal_bean", "absurdly_buff_upper", "deflated_noodle"]
RICO_SLAPSTICK_VFX = [
    "none",
    "brawl_dust_cloud",
    "crescent_smear",
    "morph_puff_rings",
    "impact_stars",
    "sweat_drops",
    "shock_speed_lines",
]
RICO_PALETTES = ["outdoor_parchment", "interior_olive", "night_dread", "gym_muted"]

_MOOD_TO_RICO_EXPR = {
    "deadpan": "neutral_deadpan",
    "blank_stare": "staring_soul",
    "smug": "smug_scheming",
    "side_eye": "side_eye_suspicious",
    "eyeroll": "side_eye_suspicious",
    "focused": "neutral_deadpan",
    "shock": "wide_eyed_shock",
    "mind_blown": "dread_horror",
    "panic": "flustered_panic",
    "angry_rage": "angry_rage",
    "crying_sad": "crying_bawl",
    "laugh_tears": "laugh_hard",
    "manic_grin": "manic_grin",
    "evil_scheme": "evil_looming",
    "exhausted": "exhausted_blank",
    "sleepy_yawn": "exhausted_blank",
    "facepalm_cringe": "embarrassed_sweat",
    "confused": "confused_squint",
    "disgusted": "confused_squint",
    "love_hearts": "happy_excited",
    "cool_shades": "smug_scheming",
    "chug": "happy_excited",
}

_ROOM_TO_RICO_PALETTE = {
    "front_door_porch": "outdoor_parchment",
    "street_sidewalk": "outdoor_parchment",
    "medieval_gate": "outdoor_parchment",
    "ancient_colosseum": "outdoor_parchment",
    "observatory_hill": "outdoor_parchment",
    "bus_stop_rain": "night_dread",
    "server_room": "night_dread",
    "trading_desk": "night_dread",
    "bedroom_morning": "interior_olive",
    "living_room_couch": "interior_olive",
    "dining_table": "interior_olive",
    "kitchen_chaos": "interior_olive",
    "coffee_shop": "interior_olive",
    "office_cubicle": "gym_muted",
    "grocery_store": "gym_muted",
    "bank_counter": "gym_muted",
    "startup_stage": "gym_muted",
    "elevator_interior": "gym_muted",
}

_ROOM_TO_AMBIENCE = {
    "front_door_porch": "morning_birds",
    "street_sidewalk": "morning_birds",
    "observatory_hill": "morning_birds",
    "ancient_colosseum": "distant_crowd",
    "medieval_gate": "distant_crowd",
    "startup_stage": "distant_crowd",
    "bus_stop_rain": "night_crickets",
    "server_room": "room_tone",
}


def direct_rico_episode(shots_payload: dict[str, Any]) -> dict[str, Any]:
    """Enrich and strictly validate shots_payload for the authentic Rico 2.5D puppet engine."""
    shots_payload["style_profile"] = "rico_authentic_25d"
    shots_payload["renderer_backend"] = "rico_25d_puppet"
    shots_payload["allow_fullscreen_explainer_cutaways"] = False

    shots = shots_payload.get("shots") or []
    total_shots = max(1, len(shots))
    all_beats: list[dict[str, Any]] = []
    for si, shot in enumerate(shots):
        cb = shot.get("comedy_blueprint")
        if not (isinstance(cb, dict) and cb.get("beats")):
            continue
        room = str(cb.get("primary_room") or "living_room_couch")
        palette = _ROOM_TO_RICO_PALETTE.get(room, "outdoor_parchment" if si % 2 == 0 else "interior_olive")
        cb["style_profile"] = "rico_authentic_25d"
        cb["renderer_backend"] = "rico_25d_puppet"
        cb["palette"] = palette
        cb["ambience_type"] = _ROOM_TO_AMBIENCE.get(room, "room_tone")
        for bi, b in enumerate(cb["beats"]):
            b["_shot_idx"] = si
            b["_beat_in_shot"] = bi
            b["_room"] = str(b.get("room") or room)
            all_beats.append(b)

    if not all_beats:
        return shots_payload

    prev_cam = ""
    total_b = len(all_beats)
    for gi, b in enumerate(all_beats):
        si = int(b.pop("_shot_idx", 0))
        b.pop("_beat_in_shot", None)
        room = str(b.pop("_room", "living_room_couch"))
        frac = gi / max(1, total_b - 1)

        # Sanitize any banned spoken subscribe/follow CTAs leaked from LLMs
        clean_line = _strip_banned_cta(str(b.get("line_text") or ""))
        b["line_text"] = clean_line
        b["display_text"] = _strip_banned_cta(str(b.get("display_text") or clean_line))
        if b.get("speech_text"):
            b["speech_text"] = _strip_banned_cta(str(b.get("speech_text") or ""))
        is_silent_final = (gi == total_b - 1) and (not clean_line or b.get("beat_role") == "staring_cu_punchline" or bool(b.get("is_silent_beat")))

        # Check whether absurdly_buff_upper morph is strictly justified by gym/muscle/flex/12-bags context
        ctx_blob = f"{room} {clean_line} {b.get('category', '')} {b.get('action', '')} {' '.join(str(x) for x in (b.get('exact_props') or []))}".lower()
        buff_allowed = any(kw in ctx_blob for kw in _BUFF_MORPH_KEYWORDS)

        explicit_cam = str(b.get("explicit_camera_mode") or "").strip()
        beat_role = str(b.get("beat_role") or "").strip().lower()

        # 4-phase Rico arc camera choreography (honor explicit cameras & never repeat consecutive!)
        if is_silent_final or (gi == total_b - 1 and beat_role == "staring_cu_punchline"):
            cam = "staring_cu_hold"
            phase = "staring_cu_punchline"
            vfx = "none"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = max(1.6, min(2.2, float(b.get("dead_silence_s") or 1.8)))
        elif gi == 0:
            cam = explicit_cam if explicit_cam in RICO_CAMERA_MODES else "wide_tiny_stage"
            phase = "calm_setup"
            vfx = "none"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = 0.0
        elif gi == total_b - 1:
            cam = "staring_cu_hold"
            phase = "staring_cu_punchline"
            vfx = "none"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = max(1.6, min(2.2, float(b.get("dead_silence_s") or 1.8)))
        elif beat_role == "snap_cut_twist" or explicit_cam == "snap_reaction_cu":
            cam = "snap_reaction_cu"
            phase = "snap_cut_twist"
            vfx = "shock_speed_lines"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = max(0.25, float(b.get("dead_silence_s") or 0.0))
        elif gi == total_b - 2 or beat_role in ("worms_eye_payoff", "abrupt_chaos_twist") or explicit_cam == "worms_eye_looming":
            cam = "worms_eye_looming"
            phase = "abrupt_chaos_twist"
            act_s = str(b.get("action") or "")
            b_choreo_chk = str(b.get("choreography_id") or shots_payload.get("choreography_id") or "").lower()
            allow_brawl = (shots_payload.get("allow_dust_fight") is not False) and (shots_payload.get("allow_brawl_cloud") is not False) and (b.get("allow_dust_fight") is not False) and (b.get("allow_brawl_cloud") is not False) and (b_choreo_chk != "phone_drop_in_bed")
            if allow_brawl and act_s in ("snap_and_launch", "slap_smash", "stagger_ragdoll", "carry_heavy_stack"):
                vfx = "brawl_dust_cloud"
            elif b_choreo_chk == "phone_drop_in_bed" or act_s == "scroll_drop_on_face":
                vfx = "impact_stars"
            elif buff_allowed:
                vfx = "morph_puff_rings"
            elif act_s in ("sneak_grab_across", "dramatic_sprinkle", "point_roast"):
                vfx = "crescent_smear"
            else:
                vfx = "none"
            morph_l = "skinny_bean"
            morph_r = "absurdly_buff_upper" if buff_allowed else "skinny_bean"
            dead_sil = max(0.20, float(b.get("dead_silence_s") or 0.0))
        elif gi == 1:
            cam = explicit_cam if explicit_cam in RICO_CAMERA_MODES else "rack_focus_prop_to_face"
            phase = "escalation_bait"
            vfx = "crescent_smear" if str(b.get("action") or "") == "sneak_grab_across" else "none"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = 0.0
        elif explicit_cam in RICO_CAMERA_MODES:
            cam = explicit_cam
            phase = "escalation_bait" if frac < 0.55 else "abrupt_chaos_twist"
            vfx = "crescent_smear" if str(b.get("action") or "") in ("sneak_grab_across", "slap_smash") else "none"
            morph_l, morph_r = "skinny_bean", ("absurdly_buff_upper" if (buff_allowed and frac > 0.6) else "skinny_bean")
            dead_sil = float(b.get("dead_silence_s") or 0.0)
        elif gi % 3 == 0:
            cam = "overhead_pov"
            phase = "escalation_bait"
            vfx = "crescent_smear"
            morph_l, morph_r = "skinny_bean", "skinny_bean"
            dead_sil = 0.0
        else:
            cam = "crowd_silhouette_ots"
            phase = "abrupt_chaos_twist" if frac > 0.55 else "escalation_bait"
            vfx = "impact_stars" if frac > 0.55 else "none"
            morph_l, morph_r = "skinny_bean", ("absurdly_buff_upper" if (buff_allowed and frac > 0.6) else "skinny_bean")
            dead_sil = 0.20 if frac > 0.55 else 0.0

        if cam == prev_cam:
            cam = RICO_CAMERA_MODES[(RICO_CAMERA_MODES.index(cam) + 1) % len(RICO_CAMERA_MODES)]
        prev_cam = cam

        expr_l = _MOOD_TO_RICO_EXPR.get(str(b.get("mood_left") or "deadpan"), "neutral_deadpan")
        expr_r = _MOOD_TO_RICO_EXPR.get(str(b.get("mood_right") or "smug"), "smug_scheming")
        if phase == "staring_cu_punchline":
            if b.get("speaker") == "left":
                expr_l = "staring_soul"
            else:
                expr_r = "staring_soul"
        elif phase == "snap_cut_twist":
            if b.get("speaker") == "left":
                expr_l = "wide_eyed_shock"
                expr_r = "smug_scheming"
            else:
                expr_r = "wide_eyed_shock"
                expr_l = "smug_scheming"
        elif phase == "abrupt_chaos_twist":
            if b.get("speaker") == "left":
                expr_l = "wide_eyed_shock"
                expr_r = "evil_looming"
            else:
                expr_r = "evil_looming"
                expr_l = "dread_horror"

        # Assign distinct multi-angle camera_vantage per beat (changes full room layout & perspective!)
        explicit_vantage = str(b.get("camera_vantage") or "").strip()
        valid_vantages = (
            "vantage_wide_establishing",
            "vantage_side_action",
            "vantage_low_prop_worms_eye",
            "vantage_ots_doorway",
            "vantage_closeup_reaction",
        )
        if explicit_vantage in valid_vantages:
            vantage = explicit_vantage
        elif cam in ("staring_cu_hold", "snap_reaction_cu"):
            vantage = "vantage_closeup_reaction"
        elif cam == "worms_eye_looming":
            vantage = "vantage_low_prop_worms_eye"
        elif cam == "crowd_silhouette_ots":
            vantage = "vantage_ots_doorway"
        elif cam in ("rack_focus_prop_to_face", "overhead_pov") or str(b.get("action") or "") in ("sleep_in_bed", "slam_prop", "sprint_blur", "sneak_grab_across", "scroll_drop_on_face"):
            vantage = "vantage_side_action"
        else:
            vantage = "vantage_wide_establishing"

        # Assign vocal_emotion dynamically for Step B voice acting modulation
        explicit_emo = str(b.get("vocal_emotion") or "").strip().lower()
        act_low = str(b.get("action") or "").lower()
        if explicit_emo:
            vocal_emo = explicit_emo
        elif act_low == "sleep_in_bed" or "sleep" in str(b.get("mood_left") or ""):
            vocal_emo = "sleepy_mumble"
        elif phase in ("snap_cut_twist", "abrupt_chaos_twist") or b.get("speaker_mood") in ("panic", "shock"):
            vocal_emo = "frantic_panic" if b.get("speaker_mood") != "evil_scheme" else "angry_shout"
        elif b.get("speaker_mood") == "smug":
            vocal_emo = "sarcastic_deadpan"
        elif act_low == "sneak_grab_across":
            vocal_emo = "whisper_sneak"
        else:
            vocal_emo = "smug_casual"

        # Readable digital alarm clock progression on bedroom_morning beats
        choreo_id_eff = str(b.get("choreography_id") or shots_payload.get("choreography_id") or "").strip()
        allow_brawl_eff = (shots_payload.get("allow_dust_fight") is not False) and (shots_payload.get("allow_brawl_cloud") is not False) and (b.get("allow_dust_fight") is not False) and (b.get("allow_brawl_cloud") is not False) and (choreo_id_eff != "phone_drop_in_bed")
        furn_parent_eff = str(b.get("furniture_parent") or shots_payload.get("furniture_parent") or "").strip()
        if not furn_parent_eff:
            if room == "bedroom_morning":
                furn_parent_eff = "bed_nightstand"
            elif room in ("dining_table", "coffee_shop", "kitchen_chaos", "office_cubicle", "cinema_booth", "bank_counter"):
                furn_parent_eff = "dining_table"
            elif room == "gym_floor":
                furn_parent_eff = "gym_bench"
            elif room == "front_door_porch":
                furn_parent_eff = "front_porch"

        alarm_time = str(b.get("alarm_time") or "").strip()
        if not alarm_time and room == "bedroom_morning":
            if choreo_id_eff == "phone_drop_in_bed":
                alarm_time = "1:13" if (phase in ("snap_cut_twist", "abrupt_chaos_twist", "staring_cu_punchline") or frac >= 0.45) else "1:12"
            else:
                alarm_time = "8:52" if (phase in ("snap_cut_twist", "abrupt_chaos_twist", "staring_cu_punchline") or frac >= 0.45) else "7:00"

        # Populate 4-angle turn rig — NEVER flip midground dialogue character into back_ots away from partner!
        if cam in ("staring_cu_hold", "snap_reaction_cu"):
            view_l, view_r = "front", "front"
        elif vantage == "vantage_side_action":
            view_l, view_r = "side_profile", "three_quarter"
        elif cam == "worms_eye_looming":
            view_l, view_r = "three_quarter", "three_quarter"
        else:
            view_l, view_r = "three_quarter", "three_quarter"

        if phase == "snap_cut_twist":
            extreme_pose = "hyper_detailed_shock_face"
        elif act_low == "stuff_cheeks_smug" and phase == "abrupt_chaos_twist":
            extreme_pose = "none"  # keep crisp puffed cheeks + stolen fry cleanly
        elif act_low == "sneak_grab_across":
            extreme_pose = "puffy_cheek_snatch"
        elif act_low == "lean_into_lens":
            extreme_pose = "looming_hand_into_lens"
        elif act_low in ("trip_slip", "stagger_ragdoll"):
            extreme_pose = "collapsed_limb_pile"
        elif expr_l == "dread_horror" or expr_r == "dread_horror":
            extreme_pose = "tiny_tremble_shadow"
        else:
            extreme_pose = "none"

        room_has_table = room in ("dining_table", "coffee_shop", "kitchen_chaos", "office_cubicle", "cinema_booth", "bank_counter")
        prop_anchor = "nightstand" if (room == "bedroom_morning" and b.get("prop") == "alarm_clock") else ("table" if room_has_table else ("hand_right" if act_low in ("carry_heavy_stack", "stuff_cheeks_smug") else "physics_arc"))

        if not allow_brawl_eff and vfx == "brawl_dust_cloud":
            vfx = "impact_stars"

        b.pop("allow_brawl_cloud", None)
        b["choreography_id"] = choreo_id_eff
        b["furniture_parent"] = furn_parent_eff
        b["allow_dust_fight"] = allow_brawl_eff
        b["rico_phase"] = phase
        b["rico_camera_mode"] = cam
        b["camera_mode"] = cam
        b["camera_vantage"] = vantage
        b["vocal_emotion"] = vocal_emo
        if alarm_time:
            b["alarm_time"] = alarm_time
            ps = dict(b.get("prop_state") or {}) if isinstance(b.get("prop_state"), dict) else {}
            ac_state = dict(ps.get("alarm_clock") or {}) if isinstance(ps.get("alarm_clock"), dict) else {}
            ac_state["displayTime"] = alarm_time
            ac_state["anchor"] = "nightstand"
            ps["alarm_clock"] = ac_state
            b["prop_state"] = ps
        b["view_angle"] = view_r if b.get("speaker") == "right" else view_l
        b["view_angle_left"] = view_l
        b["view_angle_right"] = view_r
        b["extreme_pose"] = extreme_pose
        b["prop_anchor"] = prop_anchor
        b["palette"] = _ROOM_TO_RICO_PALETTE.get(room, "outdoor_parchment" if si == 0 else "interior_olive")
        b["expression_left"] = expr_l if expr_l in RICO_EXPRESSIONS else "neutral_deadpan"
        b["expression_right"] = expr_r if expr_r in RICO_EXPRESSIONS else "smug_scheming"
        b["body_morph_left"] = morph_l if morph_l in RICO_BODY_MORPHS else "skinny_bean"
        b["body_morph_right"] = morph_r if morph_r in RICO_BODY_MORPHS else "skinny_bean"
        b["morph_target"] = morph_r if b.get("speaker") == "right" else morph_l
        b["slapstick_vfx"] = vfx if vfx in RICO_SLAPSTICK_VFX else "none"
        b["smear_duration_frames"] = 3 if vfx == "crescent_smear" else 0
        b["morph_pop_frames"] = 6 if vfx == "morph_puff_rings" else 0
        b["dead_silence_s"] = max(float(b.get("pause_after_sec") or 0.0), dead_sil)
        # Hard guard: zero fullscreen corporate/explainer cutaway bleed in Rico 2.5D mode
        b["cutaway"] = {"enabled": False}
        # Rico SFX hint mapping for soundboard
        if phase == "staring_cu_punchline":
            b["sfx"] = "vine_boom"
        elif vfx == "brawl_dust_cloud":
            b["sfx"] = "cartoon_brawl"
        elif vfx == "morph_puff_rings":
            b["sfx"] = "deflate_squeak" if "deflated" in (morph_l, morph_r) else "vine_boom"
        elif cam == "snap_reaction_cu":
            b["sfx"] = "gasp_shock"
        elif cam == "worms_eye_looming":
            b["sfx"] = "dread_horn"
        elif vfx == "crescent_smear":
            b["sfx"] = "whoosh_smear"
        elif dead_sil >= 0.25:
            b["sfx"] = "record_scratch"
        elif str(b.get("action") or "") == "sneak_grab_across":
            b["sfx"] = "whoosh_smear"
        elif phase == "calm_setup":
            b["sfx"] = "none"

    first_room = str(all_beats[0].get("room") or "living_room_couch")
    shots_payload["palette"] = _ROOM_TO_RICO_PALETTE.get(first_room, "outdoor_parchment")
    shots_payload["ambience_type"] = _ROOM_TO_AMBIENCE.get(first_room, "morning_birds")
    shots_payload["cutaway_count"] = 0
    return shots_payload


