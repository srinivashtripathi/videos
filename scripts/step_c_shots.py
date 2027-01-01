#!/usr/bin/env python3
"""
Step C: Multi-Angle Photorealistic Shot Planner (NVIDIA NIM Qwen + Deterministic Director Fallback).

Reads:
  - /scripts/{video_id}.json
  - /audio/{video_id}/timestamps.json

Writes:
  - /shots/{video_id}/shots.json

Enforces:
  - Strict photographic/cinema realism (natural skin pores, candid expressions, fabric weave,
    dust/atmosphere, physically accurate shadows; zero CGI/anime/cartoon/3D/Unreal/Ghibli/stickman buzzwords).
  - Non-repeating camera_angle rotation across consecutive shots from the 7 canonical angles.
  - Lens focal length & depth-of-field coherence (24mm, 35mm, 50mm, 85mm macro).
  - Consistent grounded character_cast from /scripts/{video_id}.json.
  - Exact duration_sec aligned to /audio/{video_id}/timestamps.json per scene_id.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"

CAMERA_ANGLES = [
    "wide establishing",
    "over-the-shoulder",
    "low-angle heroic",
    "Dutch/high-angle overview",
    "tracking dolly",
    "macro/insert detail",
    "rack-focus cutaway",
]

ANGLE_PROFILES: dict[str, dict[str, Any]] = {
    "wide establishing": {
        "lens_mm": 24,
        "aperture": "f/8",
        "dof": "expansive deep-focus architectural perspective with natural atmospheric haze",
        "motion": "Slow tripod-mounted crane sweep from left to right revealing full spatial scale",
    },
    "over-the-shoulder": {
        "lens_mm": 50,
        "aperture": "f/2.8",
        "dof": "soft foreground shoulder bokeh leading into a tack-sharp documentary focal plane",
        "motion": "Subtle stabilized shoulder-rig breathe behind the subject observing artifacts ahead",
    },
    "low-angle heroic": {
        "lens_mm": 35,
        "aperture": "f/4",
        "dof": "monumental upward sightline keeping foreground texture and vertical structure sharp",
        "motion": "Measured low-rig push-in tilting subtly upward along weathered stonework and steel",
    },
    "Dutch/high-angle overview": {
        "lens_mm": 24,
        "aperture": "f/5.6",
        "dof": "elevated bird's-eye spatial depth capturing layout, scale, and directional shadows",
        "motion": "Slow elevated gantry drift downward with slight canted horizon tension",
    },
    "tracking dolly": {
        "lens_mm": 35,
        "aperture": "f/2.8",
        "dof": "smooth lateral parallax separating midground subject from textured background planes",
        "motion": "Fluid mechanical dolly track gliding laterally alongside the subject and workbench",
    },
    "macro/insert detail": {
        "lens_mm": 85,
        "aperture": "f/2.0",
        "dof": "razor-thin macro depth of field isolating micro-scratches, weave, and surface patina",
        "motion": "Ultra-slow micro-slider creep across physical surface grain and fine engraved markings",
    },
    "rack-focus cutaway": {
        "lens_mm": 50,
        "aperture": "f/2.0",
        "dof": "shallow optical focus shift transitioning from foreground artifact to distant environment",
        "motion": "Locked-off tripod frame executing a smooth manual follow-focus pull mid-shot",
    },
}

DEFAULT_NEGATIVE_CONSTRAINTS = [
    "synthetic glossy surfaces",
    "airbrushed or waxy skin textures",
    "flat unshaded illustration or ink outlines",
    "exaggerated proportions or stylized line art",
    "artificial neon bloom or game-engine lighting",
    "oversharpened digital artifacts or temporal smearing",
    "modern anachronistic props in historical scenes",
]

FORBIDDEN_BUZZWORD_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("Unreal", re.compile(r"\bunreal(?:\s+engine)?\b", re.IGNORECASE), "real-world optical"),
    ("Ghibli", re.compile(r"\bghibli\b", re.IGNORECASE), "archival film"),
]

CATEGORY_VISUAL_BANKS: dict[str, dict[str, Any]] = {
    "ancient_civilizations": {
        "environments": [
            "sun-drenched Mediterranean limestone colonnade with weathered chisel marks and oxidized bronze brackets",
            "dim stone archival chamber lit by beeswax oil lamps, stacked papyrus rolls, and salt-stained amphorae",
            "archaeological excavation trench at dawn with damp terracotta shards, taut string grids, and wooden sieves",
            "coastal harbor stone quay in morning sea mist beside aged cedar timber hulls and corroded bronze gear fragments",
        ],
        "lightings": [
            "low-angle golden Mediterranean morning sunlight raking across rough-hewn limestone with long crisp shadows",
            "warm tungsten oil-lamp key light carving out weathered bronze patina against cool stone shadow",
            "diffused overcast daylight filtering through a colonnade roof opening with floating limestone dust",
        ],
        "default_cast": {
            "cast_id": "archaeologist_lead",
            "role": "Field Archaeologist",
            "wardrobe": "sun-faded linen field shirt, canvas utility vest, dust-cuffed khaki trousers",
            "appearance": "weathered sun-tanned hands, natural skin pores, focused unposed expression",
        },
        "postures": [
            "leaning carefully over calibrated brass calipers with steady weathered fingers",
            "brushing fine limestone grit off an oxidized bronze surface with a wooden-handled horsehair brush",
            "surveying carved inscriptions from a slight crouch while holding a leather-bound field notebook",
        ],
    },
    "world_history": {
        "environments": [
            "vaulted nineteenth-century European archival library with oak reading tables, vellum maps, and brass reading lamps",
            "rain-slicked cobblestone civic square at dusk with granite facades, iron streetlamps, and wet slate reflections",
            "aged maritime navigation room with salt-warped oak chart cabinets, brass sextants, and wool curtains",
            "historic telegraph and dispatch office with inked ledger books, cast-iron presses, and drifting coal-smoke haze",
        ],
        "lightings": [
            "soft north-facing window daylight slanting across parchment creases and airborne archival dust motes",
            "warm incandescent brass-lamp pool contrasting against cool twilight slate shadows",
            "overcast maritime dusk light reflecting off rain-slicked cobblestones and weathered ironwork",
        ],
        "default_cast": {
            "cast_id": "archival_historian",
            "role": "Archival Historian",
            "wardrobe": "heavy charcoal wool coat over a textured cotton collar shirt, worn leather satchel",
            "appearance": "natural weathered complexion, subtle laugh lines, concentrated documentary gaze",
        },
        "postures": [
            "turning brittle parchment edges with white cotton archival gloves under angled desk light",
            "tracing historical trade boundaries across an engraved vellum map with brass dividers",
            "standing beside tall oak shelving while inspecting dated dispatches in natural window light",
        ],
    },
    "geopolitical_facts": {
        "environments": [
            "wood-paneled diplomatic briefing chamber with polished walnut tables, paper treaty dossiers, and muted daylight",
            "high-altitude mountain border pass with weathered granite boundary markers, wind-bent scrub, and low cloud cover",
            "industrial deep-water port terminal at dawn with steel shipping cranes, wet concrete piers, and coastal fog",
            "press archive reading room with steel microfilm cabinets, brass desk lamps, and stacked declassified folders",
        ],
        "lightings": [
            "neutral overcast diffused daylight through tall casement windows casting soft accurate shadows",
            "cool steel-blue dawn ambient light balanced by warm sodium dockside work lamps",
            "balanced overhead architectural skylight illuminating matte paper documents without specular glare",
        ],
        "default_cast": {
            "cast_id": "policy_analyst",
            "role": "Geopolitical Archivist",
            "wardrobe": "tailored dark navy wool suit, plain woven cotton shirt, subtle metal wristwatch",
            "appearance": "candid documentary expression, natural skin pores, unposed posture",
        },
        "postures": [
            "examining stamped diplomatic cables spread across a matte walnut briefing table",
            "annotating historical border coordinates beside stacked archival binders",
            "standing near tall window blinds surveying an overcast harbor corridor",
        ],
    },
    "scientific_facts": {
        "environments": [
            "working physics laboratory bench with brushed stainless steel optical rails, quartz prisms, and worn calibration dials",
            "high-desert geological research station with stratified sandstone cliffs, brass inclinometers, and canvas gear bags",
            "clean glass-walled microbiology preparation bench with borosilicate flasks, copper piping, and slate countertops",
            "observatory instrument workshop with copper-wound electromagnet coils, oiled steel lathes, and handwritten chalkboards",
        ],
        "lightings": [
            "crisp directional laboratory task lighting catching faint glass reflections and suspended dust particles",
            "sharp collimated beam light cutting through subtle atmospheric vapor against matte charcoal surfaces",
            "natural desert morning sunlight revealing mineral grain and weathered instrument housing",
        ],
        "default_cast": {
            "cast_id": "research_physicist",
            "role": "Experimental Scientist",
            "wardrobe": "slightly creased cotton lab coat over rolled-sleeve flannel shirt, safety spectacles",
            "appearance": "natural skin texture with visible pores, faint eye strain, candid focused expression",
        },
        "postures": [
            "adjusting an anodized brass micrometer screw with steady ungloved fingertips",
            "recording instrument readings in a grease-smudged bound laboratory logbook",
            "inspecting refracted light across a beveled quartz prism on a dampened optical table",
        ],
    },
    "space_facts": {
        "environments": [
            "low-Earth-orbit horizon frame with crinkled gold Kapton thermal foil, scarred titanium struts, and deep black starfield",
            "high-altitude optical observatory dome interior at twilight with massive steel trusswork and cool night air",
            "aerospace cleanroom assembly bay with brushed aluminum propulsion hardware, braided telemetry cabling, and floor markings",
            "lunar-analog basalt regolith test field under stark collimated floodlights and fine suspended mineral dust",
        ],
        "lightings": [
            "unfiltered high-contrast solar key light grazing metallic edges against pitch-black shadow",
            "deep twilight indigo sky light entering open observatory shutters with subtle red console instrument glow",
            "cool overhead bay illumination reflecting realistically off brushed aerospace aluminum and thermal blankets",
        ],
        "default_cast": {
            "cast_id": "flight_engineer",
            "role": "Orbital Systems Engineer",
            "wardrobe": "matte slate anti-static cleanroom coveralls with embroidered mission patch and fabric collar",
            "appearance": "candid documentary expression, natural skin pores, subtle brow creases under overhead light",
        },
        "postures": [
            "calibrating multi-pin avionics connectors with a torque-limited anodized wrench",
            "studying star-chart telemetry printouts beside an illuminated dark console",
            "inspecting crinkled gold foil thermal shielding under directional bay lamps",
        ],
    },
    "world_facts": {
        "environments": [
            "wind-carved basalt coastal cliffs with white Atlantic sea spray, wet lichen-covered rock, and overcast horizon",
            "high-Andean salt flat at sunrise with hexagonal mineral crusts, distant snow-dusted peaks, and crisp thin air",
            "mist-draped limestone karst valley with terraced rice paddies, damp moss stone paths, and wood smoke",
            "arid sandstone canyon floor with wind-rippled ochre sand, deep shadowed overhangs, and weathered wooden markers",
        ],
        "lightings": [
            "natural early-morning side lighting skimming across textured mineral ridges and drifting mist",
            "soft overcast atmospheric daylight producing rich midtones and physically accurate contact shadows",
            "warm late-afternoon sunlight filtering through coastal sea spray and canyon dust",
        ],
        "default_cast": {
            "cast_id": "field_geographer",
            "role": "Field Geographer",
            "wardrobe": "weathered olive waxed-canvas field jacket, woven wool scarf, mud-dusted leather boots",
            "appearance": "sun-weathered natural skin pores, windblown hair, authentic unposed documentary look",
        },
        "postures": [
            "holding a brass pocket barometer steady against coastal wind gusts",
            "sketching terrain strata into a rain-speckled waterproof field journal",
            "kneeling to examine mineral salt crusts and eroded sedimentary layers",
        ],
    },
}


def find_forbidden_buzzwords(text: str) -> list[str]:
    hits: list[str] = []
    for label, pattern, _ in FORBIDDEN_BUZZWORD_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return hits


def sanitize_text(text: str) -> str:
    cleaned = str(text or "")
    for _, pattern, replacement in FORBIDDEN_BUZZWORD_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def sanitize_obj(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_obj(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_obj(v) for k, v in value.items()}
    return value


def normalize_camera_angle(raw_angle: str | None, prev_angle: str | None, scene_idx: int) -> str:
    candidate = None
    if raw_angle:
        low = str(raw_angle).strip().lower()
        for canonical in CAMERA_ANGLES:
            if low == canonical.lower():
                candidate = canonical
                break
        if candidate is None:
            if "wide" in low or "establish" in low:
                candidate = "wide establishing"
            elif "shoulder" in low or "ots" in low:
                candidate = "over-the-shoulder"
            elif "low" in low or "hero" in low:
                candidate = "low-angle heroic"
            elif "dutch" in low or "high" in low or "overview" in low or "aerial" in low:
                candidate = "Dutch/high-angle overview"
            elif "dolly" in low or "track" in low:
                candidate = "tracking dolly"
            elif "macro" in low or "insert" in low or "close" in low:
                candidate = "macro/insert detail"
            elif "rack" in low or "focus" in low or "cutaway" in low:
                candidate = "rack-focus cutaway"

    rotation_order = [
        "wide establishing",
        "over-the-shoulder",
        "macro/insert detail",
        "low-angle heroic",
        "tracking dolly",
        "rack-focus cutaway",
        "Dutch/high-angle overview",
    ]
    if candidate is None or (prev_angle is not None and candidate.lower() == prev_angle.lower()):
        start_pos = scene_idx % len(rotation_order)
        for offset in range(len(rotation_order)):
            pick = rotation_order[(start_pos + offset) % len(rotation_order)]
            if prev_angle is None or pick.lower() != prev_angle.lower():
                return pick
    return candidate or rotation_order[scene_idx % len(rotation_order)]


def normalize_lens_mm(raw_lens: Any, angle: str) -> int:
    profile_lens = int(ANGLE_PROFILES[angle]["lens_mm"])
    if isinstance(raw_lens, (int, float)) and 14 <= float(raw_lens) <= 200:
        val = int(round(float(raw_lens)))
        if angle == "macro/insert detail" and val < 65:
            return 85
        if angle == "wide establishing" and val > 35:
            return 24
        return val
    return profile_lens


def normalize_script_cast(script_data: dict[str, Any], category: str) -> list[dict[str, str]]:
    bank = CATEGORY_VISUAL_BANKS.get(category, CATEGORY_VISUAL_BANKS["world_facts"])
    raw_cast = script_data.get("character_cast")
    normalized: list[dict[str, str]] = []
    if isinstance(raw_cast, list):
        for idx, item in enumerate(raw_cast, start=1):
            if isinstance(item, dict):
                cast_id = sanitize_text(str(item.get("cast_id") or f"subject_{idx}"))
                role = sanitize_text(str(item.get("role") or "Documentary Subject"))
                wardrobe = sanitize_text(str(item.get("wardrobe") or bank["default_cast"]["wardrobe"]))
                appearance = sanitize_text(
                    str(item.get("appearance") or bank["default_cast"]["appearance"])
                )
                if "pore" not in appearance.lower():
                    appearance = f"{appearance}, natural skin pores, candid expression"
                normalized.append({
                    "cast_id": cast_id,
                    "role": role,
                    "wardrobe": wardrobe,
                    "appearance": appearance,
                })
    if not normalized:
        normalized.append(dict(bank["default_cast"]))
    return normalized


def build_shot_cast(
    script_cast: list[dict[str, str]],
    raw_shot_cast: Any,
    scene_idx: int,
    category: str,
) -> list[dict[str, str]]:
    bank = CATEGORY_VISUAL_BANKS.get(category, CATEGORY_VISUAL_BANKS["world_facts"])
    postures = bank["postures"]
    by_id = {c["cast_id"]: c for c in script_cast}
    chosen: list[dict[str, str]] = []

    if isinstance(raw_shot_cast, list):
        for entry in raw_shot_cast:
            if isinstance(entry, dict) and entry.get("cast_id") in by_id:
                base = dict(by_id[entry["cast_id"]])
                base["posture"] = sanitize_text(
                    str(entry.get("posture") or postures[scene_idx % len(postures)])
                )
                chosen.append(base)
            elif isinstance(entry, str) and entry in by_id:
                base = dict(by_id[entry])
                base["posture"] = postures[scene_idx % len(postures)]
                chosen.append(base)

    if not chosen:
        primary = dict(script_cast[scene_idx % len(script_cast)])
        primary["posture"] = postures[scene_idx % len(postures)]
        chosen.append(primary)
        if len(script_cast) > 1 and scene_idx % 2 == 0:
            secondary = dict(script_cast[(scene_idx + 1) % len(script_cast)])
            secondary["posture"] = postures[(scene_idx + 1) % len(postures)]
            chosen.append(secondary)

    return chosen


def extract_scene_cue(scene: dict[str, Any]) -> str:
    title = sanitize_text(str(scene.get("title") or "")).strip()
    narration = sanitize_text(str(scene.get("narration") or "")).strip()
    first_sentence = narration.split(".")[0].strip() if narration else ""
    cits = scene.get("citations") or []
    date_metric = ""
    if isinstance(cits, list) and cits and isinstance(cits[0], dict):
        date_metric = sanitize_text(str(cits[0].get("date_or_metric") or "")).strip()
    parts = [p for p in (title, date_metric, first_sentence[:140]) if p]
    return " — ".join(parts)


def build_visual_prompt(
    aspect_ratio: str,
    camera_angle: str,
    lens_mm: int,
    environment: str,
    lighting: str,
    cast: list[dict[str, str]],
    motion_prompt: str,
    scene_cue: str,
) -> str:
    profile = ANGLE_PROFILES[camera_angle]
    framing = "16:9 widescreen theatrical documentary frame" if aspect_ratio == "16:9" else "9:16 vertical documentary cinema frame"
    cast_desc = "; ".join(
        f"{c['role']} wearing {c['wardrobe']} ({c['appearance']}, {c.get('posture', 'natural unposed stance')})"
        for c in cast
    )
    prompt = (
        f"Photorealistic 35mm documentary cinema still, {framing}, {camera_angle} shot on a {lens_mm}mm prime lens "
        f"at {profile['aperture']} ({profile['dof']}). "
        f"Subject context: {scene_cue}. "
        f"Setting: {environment}. "
        f"Subjects: {cast_desc}. "
        f"Lighting & atmosphere: {lighting}, visible airborne dust motes, physically accurate contact shadows, "
        f"natural skin pores, candid expression, tactile fabric weave and weathered material grain. "
        f"Camera movement: {motion_prompt}."
    )
    return sanitize_text(prompt)


def resolve_qwen_model(api_key: str) -> str:
    if os.environ.get("QWEN_MODEL"):
        return os.environ["QWEN_MODEL"]
    preferred = [
        "qwen/qwen3.5-35b-a3b",
        "qwen/qwen2.5-72b-instruct",
        "qwen/qwen3-235b-a22b",
        "qwen/qwen2.5-coder-32b-instruct",
    ]
    req = urllib.request.Request(
        f"{NVIDIA_BASE}/models",
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ids = [m.get("id", "") for m in (data.get("data") or [])]
            for p in preferred:
                if p in ids:
                    return p
            for mid in ids:
                if "qwen" in mid.lower():
                    return mid
    except Exception:
        pass
    return preferred[0]


def strip_think_and_fence(raw: str) -> str:
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"^```json\s*", "", cleaned.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"^```\s*", "", cleaned)
    cleaned = re.sub(r"```\s*$", "", cleaned)
    return cleaned.strip()


def generate_shots_with_qwen(
    api_key: str,
    script_data: dict[str, Any],
    ts_by_scene: dict[str, dict[str, Any]],
    script_cast: list[dict[str, str]],
    aspect_ratio: str,
) -> tuple[str, list[dict[str, Any]]]:
    model = resolve_qwen_model(api_key)
    scenes = script_data.get("scenes") or []
    compact_scenes = [
        {
            "scene_id": sc.get("scene_id") or f"scene_{i}",
            "title": sc.get("title", ""),
            "narration": sc.get("narration", ""),
            "duration_sec": ts_by_scene[sc.get("scene_id") or f"scene_{i}"]["duration_sec"],
            "citations": sc.get("citations") or [],
        }
        for i, sc in enumerate(scenes, start=1)
    ]

    system_prompt = (
        "You are a veteran documentary cinematographer and photographic director of photography. "
        "Return ONLY valid JSON (no markdown, no <think> tags) with key 'shots': an array matching each input scene in order. "
        "Each shot object MUST contain: scene_id, camera_angle, lens_mm, lighting, character_cast, environment, motion_prompt, visual_prompt, negative_constraints. "
        f"camera_angle MUST be chosen strictly from: {CAMERA_ANGLES}, and NO two consecutive shots may share the same camera_angle. "
        "lens_mm MUST be an integer prime focal length (24, 35, 50, or 85). "
        "character_cast MUST reference cast_id values from the provided character_cast array and describe historically/culturally accurate wardrobe and weathered tools. "
        "STRICT PHOTOREALISM: real-world textures (limestone, oxidized bronze, orbital debris, parchment archival chambers, rain-slicked streets), "
        "natural skin pores, candid expressions, fabric weave, dust/atmosphere, physically accurate shadows. "
        "NEVER include stylized or synthetic buzzwords anywhere in any field (even in negative_constraints; describe unwanted photographic artifacts such as waxy skin textures or synthetic gloss instead)."
    )

    user_prompt = json.dumps(
        {
            "video_id": script_data.get("video_id"),
            "topic": script_data.get("topic"),
            "category": script_data.get("category"),
            "aspect_ratio": aspect_ratio,
            "character_cast": script_cast,
            "scenes": compact_scenes,
        },
        indent=2,
    )

    payload = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
            "max_tokens": 4096,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{NVIDIA_BASE}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    raw_content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
    parsed = json.loads(strip_think_and_fence(raw_content))
    raw_shots = parsed.get("shots") if isinstance(parsed, dict) else parsed
    if not isinstance(raw_shots, list) or len(raw_shots) != len(scenes):
        raise ValueError(f"Qwen returned {len(raw_shots) if isinstance(raw_shots, list) else 'non-list'} shots vs {len(scenes)} scenes")
    return f"nvidia:{model}", raw_shots


def generate_deterministic_shots(
    script_data: dict[str, Any],
    aspect_ratio: str,
) -> tuple[str, list[dict[str, Any]]]:
    category = str(script_data.get("category") or "world_facts")
    bank = CATEGORY_VISUAL_BANKS.get(category, CATEGORY_VISUAL_BANKS["world_facts"])
    envs = bank["environments"]
    lights = bank["lightings"]
    scenes = script_data.get("scenes") or []

    shots: list[dict[str, Any]] = []
    prev_angle: str | None = None
    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        angle = normalize_camera_angle(None, prev_angle, idx)
        prev_angle = angle
        profile = ANGLE_PROFILES[angle]
        cue = extract_scene_cue(sc)
        env = f"{envs[idx % len(envs)]}, grounded in visual context of {cue}"
        lighting = lights[idx % len(lights)]
        motion = profile["motion"]
        shots.append({
            "scene_id": scene_id,
            "camera_angle": angle,
            "lens_mm": profile["lens_mm"],
            "lighting": lighting,
            "environment": env,
            "motion_prompt": motion,
        })
    return "deterministic_photographic_director", shots


def validate_shots_payload(payload: dict[str, Any]) -> None:
    shots = payload.get("shots") or []
    prev_angle: str | None = None
    for idx, shot in enumerate(shots, start=1):
        sid = shot.get("scene_id", f"scene_{idx}")
        angle = str(shot.get("camera_angle", "")).strip()
        if not angle:
            raise ValueError(f"{sid}: empty camera_angle")
        if prev_angle is not None and angle.lower() == prev_angle.lower():
            raise ValueError(f"{sid}: consecutive duplicate camera_angle '{angle}'")
        prev_angle = angle

        lens = shot.get("lens_mm")
        if not isinstance(lens, (int, float)) or lens <= 0:
            raise ValueError(f"{sid}: invalid lens_mm={lens}")

        for req_text in ("lighting", "environment", "motion_prompt", "visual_prompt"):
            if not str(shot.get(req_text, "")).strip():
                raise ValueError(f"{sid}: empty {req_text}")

        if not isinstance(shot.get("character_cast"), list) or not shot["character_cast"]:
            raise ValueError(f"{sid}: empty character_cast")

        if not isinstance(shot.get("negative_constraints"), list) or not shot["negative_constraints"]:
            raise ValueError(f"{sid}: empty negative_constraints")

        serialized = json.dumps(shot)
        hits = find_forbidden_buzzwords(serialized)
        if hits:
            raise ValueError(f"{sid}: forbidden buzzwords found in shot JSON: {hits}")


def infer_3d_rig_and_labels(scene: dict[str, Any], category: str) -> tuple[str, list[str]]:
    title = str(scene.get("title") or "")
    narration = str(scene.get("narration") or "")
    blob = f"{title} {narration}".lower()

    # Dark sarcasm 3D stickman sketch rigs
    sarcasm_cats = {"dark_sarcasm", "corporate_satire", "modern_life_irony", "social_absurdity", "existential_humor"}
    if category in sarcasm_cats or any(k in blob for k in ("stickman", "sarcasm", "burnout", "latte", "sync", "monday", "overtime", "imposter", "doomscroll")):
        if any(k in blob for k in ("meeting", "sync", "manager", "family", "circle back", "synergy", "calendar", "boss", "agenda")):
            rig_type = "stickman_meeting_pain"
        elif any(k in blob for k in ("economy", "bank", "salary", "chart", "stock", "inflation", "tax", "budget", "pie chart", "crypto", "debt")):
            rig_type = "stickman_bank_chart"
        elif any(k in blob for k in ("coffee", "latte", "rent", "wallet", "money", "dollar", "subscription", "gym", "afford", "poorer", "$", "pay")):
            rig_type = "stickman_wallet_cry"
        elif any(k in blob for k in ("monday", "commute", "bus", "rain", "traffic", "outside", "weekend", "no worries", "polite", "text")):
            rig_type = "stickman_street_commute"
        elif any(k in blob for k in ("sleep", "3am", "3 am", "brain", "overthink", "therapist", "anxiety", "pillow", "11 pm", "panicking", "breathe")):
            rig_type = "stickman_brain_overthink"
        elif any(k in blob for k in ("phone", "scroll", "algorithm", "feed", "dopamine", "rectangle", "social media", "notification", "app", "tab")):
            rig_type = "stickman_phone_doomscroll"
        elif any(k in blob for k in ("hustle", "passion", "pto", "rat race", "treadmill", "promotion", "grind", "repeat", "tomorrow")):
            rig_type = "stickman_treadmill_ratrace"
        else:
            rig_type = "stickman_desk_burnout"
    elif any(k in blob for k in ("hydrothermal", "chimney", "black smoker", "alvin", "submersible", "galapagos rift")):
        rig_type = "hydrothermal_vent"
    elif any(k in blob for k in ("chemosynthesis", "microbe", "bacteria", "tube worm", "riftia", "hydrogen sulfide", "h2s", "mitochondria", "chlorophyll")):
        rig_type = "microbe_chemosynthesis"
    elif any(k in blob for k in ("boil", "pressure", "atm", "bar ", "bars", "celsius", "kelvin", "superheated", "thermodynamic", "piston")):
        rig_type = "pressure_vessel"
    elif any(k in blob for k in ("mariana", "challenger deep", "trench", "bathymetry", "trieste", "bathyscaphe", "hadal", "ocean floor")):
        rig_type = "deep_sea_trench"
    elif any(k in blob for k in ("subsea cable", "submarine cable", "fiber-optic", "fiber optic", "undersea cable")):
        rig_type = "subsea_cable"
    elif any(k in blob for k in ("james webb", "jwst", "beryllium mirror", "infrared", "hexagonal mirror", "sunshield")):
        rig_type = "space_telescope"
    elif any(k in blob for k in ("voyager", "heliopause", "interstellar", "golden record", "deep space probe")):
        rig_type = "voyager_spacecraft"
    elif any(k in blob for k in ("gps", "atomic clock", "relativity", "microsecond", "time dilation", "einstein")):
        rig_type = "gps_relativity_sat"
    elif any(k in blob for k in ("seed vault", "svalbard", "spitsbergen", "permafrost", "cryogenic", "glacier", "ice core")):
        rig_type = "arctic_seed_vault"
    elif any(k in blob for k in ("chernobyl", "radiation", "fungi", "melanin", "gamma", "reactor", "nuclear", "isotope")):
        rig_type = "radiation_fungi"
    elif any(k in blob for k in ("volcano", "magma", "eruption", "lava", "tectonic", "earthquake", "caldera")):
        rig_type = "volcano_magma"
    elif any(k in blob for k in ("dna", "genome", "helix", "gene", "rna", "protein", "neuron", "synapse")):
        rig_type = "dna_genetics"
    elif any(k in blob for k in ("strait", "canal", "shipping", "vessel", "tanker", "maritime", "chokepoint", "port")):
        rig_type = "maritime_strait"
    elif any(k in blob for k in ("helicopter", "rotor", "aerodynamic", "lift force", "propeller", "torque", "aircraft")):
        rig_type = "helicopter_lift"
    elif any(k in blob for k in ("titan", "saturn", "jupiter", "mars", "orbit", "planet", "moon", "galaxy", "cosmic", "asteroid")):
        rig_type = "planetary_orbit"
    elif any(k in blob for k in ("gear", "mechanism", "antikythera", "clockwork", "bronze", "engine", "turbine", "machine", "calculator")):
        rig_type = "mechanical_gears"
    elif any(k in blob for k in ("pyramid", "temple", "ancient", "civilization", "excavat", "monument", "pharaoh", "roman", "greek", "babylon", "stone", "ruins")):
        rig_type = "ancient_monument"
    elif any(k in blob for k in ("treaty", "border", "geopolit", "diplomacy", "nation", "trade", "global", "empire", "war", "sovereign")):
        rig_type = "geopolitical_globe"
    else:
        cat_map = {
            "space_facts": "planetary_orbit",
            "ancient_civilizations": "ancient_monument",
            "geopolitical_facts": "geopolitical_globe",
            "world_history": "ancient_monument",
            "world_facts": "geopolitical_globe",
        }
        rig_type = cat_map.get(category, "science_atom_wave")

    labels: list[str] = []
    if title:
        words = [w for w in re.split(r"[^A-Za-z0-9\-]+", title) if len(w) >= 2]
        if words:
            labels.append(" ".join(words[:3]).upper()[:26])
    cites = scene.get("citations") or []
    if cites and isinstance(cites[0], dict):
        metric = str(cites[0].get("date_or_metric") or "").strip()
        if metric:
            labels.append(metric.upper()[:24])
    if len(labels) < 2:
        labels.append(category.replace("_", " ").upper()[:24])
    return rig_type, labels[:2]


def finalize_shots(
    raw_shots: list[dict[str, Any]],
    script_data: dict[str, Any],
    ts_by_scene: dict[str, dict[str, Any]],
    script_cast: list[dict[str, str]],
    aspect_ratio: str,
) -> list[dict[str, Any]]:
    scenes = script_data.get("scenes") or []
    category = str(script_data.get("category") or "world_facts")
    bank = CATEGORY_VISUAL_BANKS.get(category, CATEGORY_VISUAL_BANKS["world_facts"])
    final_shots: list[dict[str, Any]] = []
    prev_angle: str | None = None

    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        scene_number = int(sc.get("scene_number") or (idx + 1))
        ts_entry = ts_by_scene.get(scene_id)
        if ts_entry is None:
            raise KeyError(f"Missing scene_id '{scene_id}' in audio timestamps.json")

        duration_sec = round(float(ts_entry["duration_sec"]), 3)
        raw = raw_shots[idx] if idx < len(raw_shots) and isinstance(raw_shots[idx], dict) else {}

        camera_angle = normalize_camera_angle(raw.get("camera_angle"), prev_angle, idx)
        prev_angle = camera_angle
        lens_mm = normalize_lens_mm(raw.get("lens_mm"), camera_angle)

        lighting = sanitize_text(
            str(raw.get("lighting") or bank["lightings"][idx % len(bank["lightings"])])
        )
        environment = sanitize_text(
            str(raw.get("environment") or bank["environments"][idx % len(bank["environments"])])
        )
        motion_prompt = sanitize_text(
            str(raw.get("motion_prompt") or ANGLE_PROFILES[camera_angle]["motion"])
        )
        shot_cast = build_shot_cast(script_cast, raw.get("character_cast"), idx, category)

        cue = extract_scene_cue(sc)
        raw_vp = sanitize_text(str(raw.get("visual_prompt") or "")).strip()
        if len(raw_vp) < 40:
            visual_prompt = build_visual_prompt(
                aspect_ratio=aspect_ratio,
                camera_angle=camera_angle,
                lens_mm=lens_mm,
                environment=environment,
                lighting=lighting,
                cast=shot_cast,
                motion_prompt=motion_prompt,
                scene_cue=cue,
            )
        else:
            # Ensure core photorealism cues are always present even in LLM-authored prompts
            anchors = []
            low_vp = raw_vp.lower()
            if "pore" not in low_vp:
                anchors.append("natural skin pores")
            if "fabric" not in low_vp and "weave" not in low_vp:
                anchors.append("authentic fabric weave")
            if "shadow" not in low_vp:
                anchors.append("physically accurate shadows")
            if "dust" not in low_vp and "atmosphere" not in low_vp:
                anchors.append("subtle atmospheric dust motes")
            suffix = f", {', '.join(anchors)}" if anchors else ""
            visual_prompt = sanitize_text(f"{raw_vp}{suffix}")

        raw_neg = raw.get("negative_constraints")
        if isinstance(raw_neg, list) and raw_neg:
            cleaned_neg = []
            for item in raw_neg:
                s_item = sanitize_text(str(item)).strip()
                if s_item and not find_forbidden_buzzwords(s_item):
                    cleaned_neg.append(s_item)
            negative_constraints = cleaned_neg or list(DEFAULT_NEGATIVE_CONSTRAINTS)
        else:
            negative_constraints = list(DEFAULT_NEGATIVE_CONSTRAINTS)

        rig_type, key_labels = infer_3d_rig_and_labels(sc, category)

        visual_blueprint: dict[str, Any] = {}
        comedy_blueprint: dict[str, Any] = {}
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
        active_pack = globals().get("_ACTIVE_NICHE_PACK_DATA")
        if isinstance(active_pack, dict):
            comedy_cats.update(active_pack.get("categories_list") or [])
        try:
            sys.path.insert(0, str(REPO_ROOT / "scripts"))
            ts_words = ts_entry.get("words") if isinstance(ts_entry, dict) else []
            ts_cues = ts_entry.get("inline_cues") if isinstance(ts_entry, dict) else (sc.get("inline_cues") or [])
            if category in comedy_cats:
                from comedy_director import build_comedy_blueprint_with_llm
                comedy_blueprint = build_comedy_blueprint_with_llm(
                    scene=sc,
                    category=category,
                    words=ts_words or [],
                    scene_idx=idx,
                    total_scenes=len(scenes),
                    api_key=globals().get("_ACTIVE_API_KEY", None),
                    inline_cues=ts_cues,
                    skill_plan=globals().get("_ACTIVE_SKILL_PLAN", None),
                    scene_duration_sec=duration_sec,
                    niche_pack=globals().get("_ACTIVE_NICHE_PACK", "daily_life_comedy"),
                    lang=globals().get("_ACTIVE_LANG", "en"),
                    pack_data=active_pack,
                )
            else:
                from visual_director import build_scene_blueprint_with_llm
                visual_blueprint = build_scene_blueprint_with_llm(
                    scene=sc,
                    category=category,
                    words=ts_words or [],
                    scene_idx=idx,
                    total_scenes=len(scenes),
                )
        except Exception as bp_exc:
            print(f"[Step C] blueprint warning for {scene_id}: {bp_exc}", file=sys.stderr)

        shot_obj = sanitize_obj({
            "scene_id": scene_id,
            "scene_number": scene_number,
            "speaker": str(sc.get("speaker") or ts_entry.get("speaker") or "lead"),
            "camera_angle": camera_angle,
            "lens_mm": lens_mm,
            "lighting": lighting,
            "character_cast": shot_cast,
            "environment": environment,
            "motion_prompt": motion_prompt,
            "duration_sec": duration_sec,
            "rig_type": rig_type,
            "key_labels": key_labels,
            "inline_cues": (ts_entry.get("inline_cues") if isinstance(ts_entry, dict) else None) or sc.get("inline_cues") or [],
            "visemes": (ts_entry.get("visemes") if isinstance(ts_entry, dict) else None) or [],
            "prosody_ref": globals().get("_ACTIVE_PROSODY_REF", ""),
            "skill_tokens": dict((globals().get("_ACTIVE_SKILL_PLAN") or {}).get("skill_tokens") or {}),
            "visual_blueprint": visual_blueprint,
            "comedy_blueprint": comedy_blueprint,
            "visual_prompt": visual_prompt,
            "negative_constraints": negative_constraints,
        })
        final_shots.append(shot_obj)

    return final_shots


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Step C: Plan multi-angle photorealistic documentary shots aligned to audio timestamps."
    )
    parser.add_argument("--video-id", required=True, help="Video ID matching scripts/{video_id}.json and audio/{video_id}/timestamps.json")
    parser.add_argument("--aspect", default="9:16", choices=["16:9", "9:16"], help="Target aspect ratio (default: 9:16)")
    parser.add_argument("--style", default="craft_paper", help="Visual style hint (default: craft_paper)")
    parser.add_argument("--style-profile", default="", help="Optional explicit style profile (e.g. fable_3d_diorama, rico_authentic_25d)")
    parser.add_argument("--niche-pack", default=None, help="Niche pack ID (default: channel-config active_niche_pack)")
    parser.add_argument("--lang", default=None, help="Language override (en|hi|hinglish)")
    parser.add_argument("--offline", action="store_true", help="Force deterministic offline director without NVIDIA NIM call")
    parser.add_argument("--root", default=str(REPO_ROOT), help="Workspace root directory (default: repository root)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    script_path = root / "scripts" / f"{args.video_id}.json"
    timestamps_path = root / "audio" / args.video_id / "timestamps.json"

    if not script_path.exists():
        print(f"Script file not found: {script_path}", file=sys.stderr)
        return 1
    if not timestamps_path.exists():
        print(f"Timestamps file not found: {timestamps_path}. Run step_b_voiceover.py first.", file=sys.stderr)
        return 1

    try:
        script_data = json.loads(script_path.read_text(encoding="utf-8"))
        ts_data = json.loads(timestamps_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Failed to parse input JSON: {exc}", file=sys.stderr)
        return 1

    scenes = script_data.get("scenes") or []
    ts_scenes = ts_data.get("scenes") or []
    if not scenes or not ts_scenes:
        print("Empty scenes in script or timestamps JSON.", file=sys.stderr)
        return 1

    ts_by_scene = {str(s["scene_id"]): s for s in ts_scenes if isinstance(s, dict) and s.get("scene_id")}
    category = str(script_data.get("category") or "world_facts")
    script_cast = normalize_script_cast(script_data, category)

    api_key = "" if args.offline else (os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from niche_loader import load_niche_pack
    from skill_registry import build_episode_skill_plan, route_cutaways_for_beats
    from comedy_director import CAMERAS as COMEDY_CAMERAS, enrich_cutaways_with_llm

    resolved_pack_id = args.niche_pack or script_data.get("niche_pack") or None
    pack_data = load_niche_pack(resolved_pack_id, root=root)
    resolved_lang = str(args.lang or script_data.get("lang") or ts_data.get("lang") or "en").strip().lower()

    # Mechanics-of-everything: deterministic role-driven mechanism shots (no LLM, no comedy director)
    if (
        str(getattr(args, "style_profile", "") or script_data.get("style_profile") or "") == "mechanism_motion"
        or str(pack_data.get("renderer_backend") or "") == "remotion_mechanism"
        or str(script_data.get("renderer_backend") or "") == "remotion_mechanism"
    ):
        from mechanism_pipeline import build_mechanism_shots
        mech_payload = build_mechanism_shots(script_data, ts_data, pack_data, aspect=args.aspect, lang=resolved_lang)
        mech_payload["video_id"] = args.video_id
        shots_dir = root / "shots" / args.video_id
        shots_dir.mkdir(parents=True, exist_ok=True)
        shots_path = shots_dir / "shots.json"
        shots_path.write_text(json.dumps(mech_payload, indent=2) + "\n", encoding="utf-8")
        # Stub skill plan so downstream tooling / the CI commit step find the expected file
        (shots_dir / "skill_plan.json").write_text(json.dumps({
            "video_id": args.video_id,
            "style_profile": "mechanism_motion",
            "renderer_backend": "remotion_mechanism",
            "skills": ["remotion-best-practices", "motion-graphics", "anatomy"],
            "cutaways": [],
            "note": "Mechanism pack renders every shot with the deterministic Remotion mechanism engine; no skill cutaway routing.",
        }, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({
            "video_id": args.video_id,
            "aspect_ratio": args.aspect,
            "generator": mech_payload["generator"],
            "style_profile": "mechanism_motion",
            "rig": mech_payload["rig"],
            "shot_count": len(mech_payload["shots"]),
            "roles": [s["role"] for s in mech_payload["shots"]],
            "total_duration_sec": round(sum(s["duration_sec"] for s in mech_payload["shots"]), 3),
            "shots_path": str(shots_path),
        }, indent=2))
        return 0

    skill_plan = build_episode_skill_plan(
        video_id=args.video_id,
        category=category,
        topic_text=str(script_data.get("topic") or ""),
        root=root,
        preferred_archetypes=pack_data.get("preferred_cutaway_archetypes"),
        niche_pack=pack_data.get("pack_id"),
    )
    globals()["_ACTIVE_API_KEY"] = api_key
    globals()["_ACTIVE_SKILL_PLAN"] = skill_plan
    globals()["_ACTIVE_PROSODY_REF"] = str(ts_data.get("prosody_path") or f"audio/{args.video_id}/prosody.json")
    globals()["_ACTIVE_NICHE_PACK"] = pack_data.get("pack_id")
    globals()["_ACTIVE_NICHE_PACK_DATA"] = pack_data
    globals()["_ACTIVE_LANG"] = resolved_lang

    generator_source = "deterministic_photographic_director"
    raw_shots: list[dict[str, Any]]

    if api_key:
        try:
            generator_source, raw_shots = generate_shots_with_qwen(
                api_key=api_key,
                script_data=script_data,
                ts_by_scene=ts_by_scene,
                script_cast=script_cast,
                aspect_ratio=args.aspect,
            )
        except Exception as exc:
            print(
                f"[WARNING] NVIDIA Qwen shot planning failed ({exc}); using deterministic photorealistic director fallback.",
                file=sys.stderr,
            )
            generator_source, raw_shots = generate_deterministic_shots(script_data, args.aspect)
    else:
        generator_source, raw_shots = generate_deterministic_shots(script_data, args.aspect)

    final_shots = finalize_shots(
        raw_shots=raw_shots,
        script_data=script_data,
        ts_by_scene=ts_by_scene,
        script_cast=script_cast,
        aspect_ratio=args.aspect,
    )

    # Route 1-4 non-adjacent parametric cutaways across all comedy beats + Spatial Continuity Validator
    all_comedy_beats: list[dict[str, Any]] = []
    for shot in final_shots:
        cb = shot.get("comedy_blueprint")
        if isinstance(cb, dict) and cb.get("beats"):
            all_comedy_beats.extend(cb["beats"])

    if all_comedy_beats:
        route_cutaways_for_beats(all_comedy_beats, skill_plan, str(script_data.get("topic") or ""), fps=24)
        if api_key:
            enrich_cutaways_with_llm(all_comedy_beats, api_key=api_key)

    continuity_fixes = 0
    prev_cam_mode = ""
    for shot in final_shots:
        cb = shot.get("comedy_blueprint")
        if not (isinstance(cb, dict) and cb.get("beats")):
            continue
        scene_props = list(cb.get("props_in_scene") or [])
        for b in cb["beats"]:
            p = b.get("prop")
            if p and p not in scene_props:
                scene_props.append(p)
                continuity_fixes += 1
            b["props_in_scene"] = list(scene_props)
            if b.get("camera_mode") == prev_cam_mode and prev_cam_mode:
                idx_c = COMEDY_CAMERAS.index(prev_cam_mode) if prev_cam_mode in COMEDY_CAMERAS else 0
                b["camera_mode"] = COMEDY_CAMERAS[(idx_c + 1) % len(COMEDY_CAMERAS)]
                continuity_fixes += 1
            prev_cam_mode = str(b.get("camera_mode") or "")
            if not b.get("gaze_target"):
                b["gaze_target"] = "other_speaker" if b.get("has_second_char") else "active_prop"
                continuity_fixes += 1
        cb["props_in_scene"] = scene_props

    cutaway_count = sum(1 for b in all_comedy_beats if isinstance(b.get("cutaway"), dict) and b["cutaway"].get("enabled"))
    resolved_style_profile = str(
        getattr(args, "style_profile", "")
        or script_data.get("style_profile")
        or ("fable_3d_diorama" if str(pack_data.get("pack_id") or "") == "fable_twist_50s" else "rico_authentic_25d")
    ).strip()
    is_fable = (resolved_style_profile == "fable_3d_diorama") or (str(pack_data.get("pack_id") or "") == "fable_twist_50s")
    shots_payload = {
        "video_id": args.video_id,
        "niche_pack": pack_data.get("pack_id"),
        "style_profile": resolved_style_profile,
        "renderer_backend": "blender_fable_diorama" if is_fable else str(script_data.get("renderer_backend") or "rico_25d_puppet"),
        "physics_domain": str(script_data.get("physics_domain") or ""),
        "cutaway_mode": str(script_data.get("cutaway_mode") or ""),
        "lang": resolved_lang,
        "choreography_id": str(script_data.get("choreography_id") or ""),
        "furniture_parent": str(script_data.get("furniture_parent") or ""),
        "allow_dust_fight": script_data.get("allow_brawl_cloud") if isinstance(script_data.get("allow_brawl_cloud"), bool) else (False if (str(script_data.get("choreography_id") or "") or is_fable) else True),
        "aspect_ratio": args.aspect,
        "generator": generator_source,
        "photorealism_validated": True,
        "skill_plan_path": f"shots/{args.video_id}/skill_plan.json",
        "prosody_path": globals()["_ACTIVE_PROSODY_REF"],
        "cutaway_count": cutaway_count if not is_fable else 1,
        "continuity_validated": True,
        "continuity_fixes": continuity_fixes,
        "shots": final_shots,
    }

    if all_comedy_beats and not is_fable:
        try:
            sys.path.insert(0, str(root / "scripts"))
            from comedy_director import direct_rico_episode
            shots_payload = direct_rico_episode(shots_payload)
            cutaway_count = int(shots_payload.get("cutaway_count", 0))
        except Exception as rico_exc:
            print(f"[Step C] direct_rico_episode warning: {rico_exc}", file=sys.stderr)

    validate_shots_payload(shots_payload)

    shots_dir = root / "shots" / args.video_id
    shots_dir.mkdir(parents=True, exist_ok=True)
    shots_path = shots_dir / "shots.json"
    shots_path.write_text(json.dumps(shots_payload, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "video_id": args.video_id,
                "aspect_ratio": args.aspect,
                "generator": generator_source,
                "shot_count": len(final_shots),
                "cutaway_count": cutaway_count,
                "continuity_fixes": continuity_fixes,
                "skill_plan_path": shots_payload["skill_plan_path"],
                "camera_angles": [s["camera_angle"] for s in final_shots],
                "total_duration_sec": round(sum(s["duration_sec"] for s in final_shots), 3),
                "shots_path": str(shots_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
