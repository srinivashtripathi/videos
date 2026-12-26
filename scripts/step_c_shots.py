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

# Shot recipe system — 124+ cinematic shot recipes for dynamic video generation
from shot_recipes import SHOT_RECIPES, get_recipe, list_recipes_by_category, build_shot_prompt, build_negative_prompt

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

CRAFT_PAPER_NEGATIVE_CONSTRAINTS = [
    "photorealistic",
    "3d render",
    "cgi",
    "unreal engine",
    "plastic skin",
    "smooth photorealistic skin",
    "realistic human",
    "live action",
    "cinema camera",
    "depth of field blur",
    "bokeh",
    "film grain",
    "photograph",
    "photography",
]

CRAFT_PAPER_ENVIRONMENTS: dict[str, list[str]] = {
    "world_facts": [
        "layered cut-paper ocean trench with deep blue abyss paper layers and white foam wave crests",
        "stacked paper continents on a textured craft-paper world map with torn-edge coastlines",
        "paper-craft arctic landscape with white crepe-paper snow and layered iceberg strata",
        "multi-layer paper canyon with ochre and sienna cardstock ridges and crepe-paper desert scrub",
    ],
    "scientific_facts": [
        "cut-paper laboratory with layered cardstock beakers, folded paper microscopes, and crepe-paper chemical swirls",
        "paper-craft DNA helix with twisted colored paper strands on a textured craft-paper bench",
        "layered paper volcano with red crepe-paper lava flow and brown cardstock rock strata",
        "multi-layer paper weather system with cotton-ball cloud layers and blue paper rain streaks",
    ],
    "space_facts": [
        "layered cut-paper cosmos with black cardstock space, silver foil stars, and colored paper planets",
        "paper-craft rocket with folded paper fins and crepe-paper flame exhaust on black paper sky",
        "stacked paper moon phases with crater textures cut from grey cardstock and silver paper",
        "multi-layer paper galaxy with purple and blue crepe-paper nebula swirls and foil stars",
    ],
    "geopolitical_facts": [
        "cut-paper world map with layered cardstock country borders and torn-edge paper coastlines",
        "paper-craft port with folded paper shipping containers and blue crepe-paper water layers",
        "multi-layer paper border fence with barbed-wire paper strips and cardstock watchtowers",
        "layered paper treaty table with folded paper documents and wax-seal paper circles",
    ],
    "world_history": [
        "cut-paper medieval castle with layered cardstock towers and crepe-paper flags on cardstock hills",
        "paper-craft printing press with folded paper gears and layered paper bookshelves",
        "multi-layer paper ancient city with ochre cardstock buildings and paper-tile rooftops",
        "layered paper battlefield with folded paper soldiers and crepe-paper smoke plumes",
    ],
    "ancient_civilizations": [
        "cut-paper pyramid with layered cardstock stone blocks and crepe-paper desert dunes",
        "paper-craft ancient temple with folded paper columns and textured craft-paper ruins",
        "multi-layer paper artifact with cut-paper bronze gears and layered cardstock inscriptions",
        "layered paper excavation site with cardstock trench grids and paper-sift soil layers",
    ],
}

CRAFT_PAPER_LIGHTINGS: dict[str, list[str]] = {
    "world_facts": [
        "soft diffused craft-paper studio lighting with gentle shadow under each paper layer",
        "warm paper-lamp glow from behind layered cut-paper elements",
        "even flat craft-paper illumination showing cardstock texture and torn edges",
    ],
    "scientific_facts": [
        "bright craft-paper lab lighting with subtle shadows between paper layers",
        "cool white paper-studio light highlighting cut-paper experiment layers",
        "flat craft-paper illumination with gentle depth shadows between paper strata",
    ],
    "space_facts": [
        "deep black craft-paper space with backlit paper planet layers and foil star glint",
        "soft paper-glow behind cut-paper nebula layers with subtle cardstock shadow",
        "flat craft-paper cosmic lighting on layered paper starfield and planet strata",
    ],
    "geopolitical_facts": [
        "neutral craft-paper office lighting with soft shadows under paper map layers",
        "warm paper-desk lamp glow on layered cut-paper documents and cardstock borders",
        "flat craft-paper illumination showing torn paper edge textures and layer depth",
    ],
    "world_history": [
        "warm craft-paper candlelight glow on layered paper castle and scroll elements",
        "soft paper-studio daylight on cut-paper historical scene with gentle layer shadows",
        "flat craft-paper illumination highlighting cardstock texture and torn paper edges",
    ],
    "ancient_civilizations": [
        "warm craft-paper sunlight on layered paper pyramid and desert dune strata",
        "soft paper-lamp glow behind cut-paper temple columns and artifact layers",
        "flat craft-paper illumination showing cardstock block texture and torn paper edges",
    ],
}

CRAFT_PAPER_MOTION = {
    "scroll_left": "Camera scrolls smoothly left-to-right across layered paper craft scene, revealing sequential cut-paper elements with parallax between cardstock strata",
    "scroll_right": "Camera scrolls smoothly right-to-left across layered paper craft scene, revealing sequential cut-paper elements with parallax between cardstock strata",
    "scroll_down": "Camera tilts downward scrolling across layered paper craft from top paper layer to bottom cardstock base",
    "scroll_up": "Camera tilts upward scrolling across layered paper craft from base cardstock to top paper elements",
    "scroll_zoom": "Camera slowly scrolls and zooms across layered paper craft, pushing in on folded paper details with parallax depth",
}

CRAFT_PAPER_CAST: dict[str, dict[str, str]] = {
    "world_facts": {
        "cast_id": "paper_explorer",
        "role": "Paper Craft Explorer",
        "wardrobe": "folded paper jacket and cardstock trousers with crepe-paper texture",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
    "scientific_facts": {
        "cast_id": "paper_scientist",
        "role": "Paper Craft Scientist",
        "wardrobe": "folded paper lab coat and cardstock safety glasses with crepe-paper collar",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
    "space_facts": {
        "cast_id": "paper_astronaut",
        "role": "Paper Craft Astronaut",
        "wardrobe": "folded paper spacesuit with cardstock helmet and foil visor details",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
    "geopolitical_facts": {
        "cast_id": "paper_diplomat",
        "role": "Paper Craft Diplomat",
        "wardrobe": "folded paper suit and cardstock tie with crepe-paper lapels",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
    "world_history": {
        "cast_id": "paper_historian",
        "role": "Paper Craft Historian",
        "wardrobe": "folded paper coat and cardstock hat with crepe-paper texture",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
    "ancient_civilizations": {
        "cast_id": "paper_archaeologist",
        "role": "Paper Craft Archaeologist",
        "wardrobe": "folded paper field jacket and cardstock boots with crepe-paper texture",
        "appearance": "flat paper-cut figure with folded-paper limbs and natural cardstock grain",
    },
}

FORBIDDEN_BUZZWORD_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("3D render", re.compile(r"\b3d[-\s]*render(?:ing|ed|s)?\b", re.IGNORECASE), "photographic capture"),
    ("Unreal", re.compile(r"\bunreal(?:\s+engine)?\b", re.IGNORECASE), "real-world optical"),
    ("cartoon", re.compile(r"\bcartoons?\b", re.IGNORECASE), "documentary"),
    ("CGI gloss", re.compile(r"\bcgi\s*gloss\b", re.IGNORECASE), "natural surface sheen"),
    ("CGI", re.compile(r"\bcgi\b", re.IGNORECASE), "real-world cinematography"),
    ("plastic skin", re.compile(r"\bplastic\s*skin\b", re.IGNORECASE), "natural skin texture"),
    ("anime", re.compile(r"\banime\b", re.IGNORECASE), "live-action documentary"),
    ("stickman", re.compile(r"\bstick[-\s]?(?:man|men|figure|figures)\b", re.IGNORECASE), "human subject"),
    ("Ghibli", re.compile(r"\bghibli\b", re.IGNORECASE), "archival film"),
    ("cel-shaded", re.compile(r"\bcel[-\s]*shad(?:ed|ing)\b", re.IGNORECASE), "naturally lit"),
    ("stylized", re.compile(r"\b(?:pixar|disney|sakuga|manga|chibi|toon|2d\s*vector)\b", re.IGNORECASE), "photographic"),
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
    ts_by_scene: dict[str, dict[str, Any]] | None = None,
    style: str = "photorealistic",
) -> tuple[str, list[dict[str, Any]]]:
    category = str(script_data.get("category") or "world_facts")
    scenes = script_data.get("scenes") or []

    if style == "craft_paper":
        return generate_craft_paper_shots(script_data, aspect_ratio)

    bank = CATEGORY_VISUAL_BANKS.get(category, CATEGORY_VISUAL_BANKS["world_facts"])
    envs = bank["environments"]
    lights = bank["lightings"]

    shots: list[dict[str, Any]] = []
    prev_angle: str | None = None
    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        scene_number = int(sc.get("scene_number") or (idx + 1))
        ts_entry = ts_by_scene.get(scene_id) if ts_by_scene else None
        scene_dur = round(float(ts_entry["duration_sec"]), 3) if ts_entry else 10.0
        cue = extract_scene_cue(sc)

        # Use visual_direction from script, or fall back to recipe selection
        vd = sc.get("visual_direction") or {}
        shot_type = str(vd.get("shot_type") or "wide_establishing")
        camera_movement = str(vd.get("camera_movement") or "slow_push_in")
        visual_focus = str(vd.get("visual_focus") or cue)
        lighting_mood = str(sc.get("lighting_mood") or lights[idx % len(lights)])

        # Select 2-3 shot recipes per scene based on duration
        num_subshots = min(3, max(2, round(scene_dur / 8.0)))
        per_shot_dur = round(scene_dur / num_subshots, 3)

        # Pick diverse recipes for this scene
        recipe_categories = ["establishing", "character", "action", "detail", "mood"]
        cat_idx = idx % len(recipe_categories)
        available_recipes = list_recipes_by_category(recipe_categories[cat_idx])
        if not available_recipes:
            available_recipes = list(SHOT_RECIPES.values())

        for s_idx in range(num_subshots):
            recipe = available_recipes[s_idx % len(available_recipes)]

            # Rotate camera angle so consecutive shots never repeat
            if prev_angle is not None and recipe.camera_angle.lower() == prev_angle.lower():
                # Find a different angle
                other_recipes = [r for r in SHOT_RECIPES.values() if r.camera_angle.lower() != prev_angle.lower()]
                if other_recipes:
                    recipe = other_recipes[s_idx % len(other_recipes)]
            prev_angle = recipe.camera_angle

            env = f"{envs[idx % len(envs)]}, grounded in visual context of {cue}"
            shot_dur = round(per_shot_dur, 3)
            if s_idx == num_subshots - 1:
                shot_dur = round(scene_dur - (per_shot_dur * (num_subshots - 1)), 3)

            # Build detailed visual prompt from recipe
            shot_cast = build_shot_cast(script_cast, None, idx, category)
            visual_prompt = build_shot_prompt(
                recipe=recipe,
                subject=visual_focus or cue,
                environment=env,
                aspect_ratio=args.aspect if 'args' in locals() else "16:9",
            )

            shots.append({
                "scene_id": scene_id,
                "scene_number": scene_number,
                "shot_number": s_idx + 1,
                "total_shots_in_scene": num_subshots,
                "camera_angle": recipe.camera_angle,
                "lens_mm": recipe.lens_mm,
                "lighting": f"{recipe.lighting}, {lighting_mood}",
                "character_cast": shot_cast,
                "environment": env,
                "motion_prompt": f"{recipe.camera_movement} - {visual_focus}",
                "duration_sec": shot_dur,
                "visual_prompt": visual_prompt,
                "negative_constraints": list(build_negative_prompt(recipe).split(", "))[:8],
                "recipe_id": recipe.id,
                "recipe_name": recipe.name,
                "style": "photorealistic",
            })

    return "shot_recipe_director", shots


def generate_craft_paper_shots(
    script_data: dict[str, Any],
    aspect_ratio: str,
) -> tuple[str, list[dict[str, Any]]]:
    """Generate layered cut-paper craft style shots with scrolling camera motion."""
    category = str(script_data.get("category") or "world_facts")
    envs = CRAFT_PAPER_ENVIRONMENTS.get(category, CRAFT_PAPER_ENVIRONMENTS["world_facts"])
    lights = CRAFT_PAPER_LIGHTINGS.get(category, CRAFT_PAPER_LIGHTINGS["world_facts"])
    cast = CRAFT_PAPER_CAST.get(category, CRAFT_PAPER_CAST["world_facts"])
    scenes = script_data.get("scenes") or []

    scroll_modes = list(CRAFT_PAPER_MOTION.values())
    shots: list[dict[str, Any]] = []
    prev_scroll: str | None = None
    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        cue = extract_scene_cue(sc)

        # Rotate scroll direction so consecutive shots don't repeat the same motion
        scroll = scroll_modes[idx % len(scroll_modes)]
        while prev_scroll is not None and scroll == prev_scroll:
            scroll = scroll_modes[(idx + 1) % len(scroll_modes)]
        prev_scroll = scroll

        env = f"{envs[idx % len(envs)]}, grounded in visual context of {cue}"
        lighting = lights[idx % len(lights)]

        shots.append({
            "scene_id": scene_id,
            "camera_angle": "wide establishing",
            "lens_mm": 35,
            "lighting": lighting,
            "environment": env,
            "motion_prompt": scroll,
            "style": "craft_paper",
            "character_cast": [cast],
            "negative_constraints": list(CRAFT_PAPER_NEGATIVE_CONSTRAINTS),
            "visual_prompt": (
                f"Layered cut-paper craft paper scene, {aspect_ratio} documentary frame, "
                f"{env}. Subjects: {cast['role']} wearing {cast['wardrobe']} "
                f"({cast['appearance']}). {lighting}. {scroll}. "
                "Flat paper-cut figures with folded-paper limbs, visible cardstock grain, "
                "torn paper edges, layered paper strata with gentle parallax depth, "
                "handcrafted papercraft aesthetic, stop-motion paper animation style."
            ),
        })
    return "deterministic_craft_paper_director", shots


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

        # Scan text fields for forbidden buzzwords, but exclude negative_constraints
        # (they intentionally list terms to AVOID, especially for craft_paper style).
        text_fields = (
            str(shot.get("camera_angle", "")) + " "
            + str(shot.get("lighting", "")) + " "
            + str(shot.get("environment", "")) + " "
            + str(shot.get("motion_prompt", "")) + " "
            + str(shot.get("visual_prompt", "")) + " "
            + json.dumps(shot.get("character_cast", []))
        )
        hits = find_forbidden_buzzwords(text_fields)
        if hits:
            raise ValueError(f"{sid}: forbidden buzzwords found in shot fields: {hits}")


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
    shot_counter = 0

    # Shot-style templates used to expand each scene into multiple animated shots.
    SHOT_EXPANSION = [
        {
            "shot_offset": 0,
            "angle_shift": 0,
            "lens_shift": 0,
            "movement": "slow_push_in",
            "focus_suffix": "— establishing the full scene context",
        },
        {
            "shot_offset": 1,
            "angle_shift": 2,
            "lens_shift": 1,
            "movement": "slow_pull_out",
            "focus_suffix": "— medium view of the subject in context",
        },
        {
            "shot_offset": 2,
            "angle_shift": 4,
            "lens_shift": 2,
            "movement": "pan_right",
            "focus_suffix": "— close detail insert of key visual element",
        },
    ]

    ANGLE_LIST = list(CAMERA_ANGLES)
    LENS_LIST = [24, 35, 50, 85]

    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        scene_number = int(sc.get("scene_number") or (idx + 1))
        ts_entry = ts_by_scene.get(scene_id)
        if ts_entry is None:
            raise KeyError(f"Missing scene_id '{scene_id}' in audio timestamps.json")

        scene_dur = round(float(ts_entry["duration_sec"]), 3)
        num_subshots = min(3, max(2, round(scene_dur / 8.0)))  # 2-3 shots per scene
        per_shot_dur = round(scene_dur / num_subshots, 3)

        raw = raw_shots[idx] if idx < len(raw_shots) and isinstance(raw_shots[idx], dict) else {}
        vd = raw.get("visual_direction") or sc.get("visual_direction") or {}
        base_angle = str(vd.get("shot_type") or raw.get("camera_angle") or "wide_establishing")
        base_movement = str(vd.get("camera_movement") or "slow_push_in")
        base_focus = str(vd.get("visual_focus") or extract_scene_cue(sc))
        base_lighting = str(sc.get("lighting_mood") or raw.get("lighting") or bank["lightings"][idx % len(bank["lightings"])])
        base_env = str(raw.get("environment") or bank["environments"][idx % len(bank["environments"])])

        shot_cast = build_shot_cast(script_cast, raw.get("character_cast"), idx, category)

        for s_idx in range(num_subshots):
            shot_counter += 1
            tmpl = SHOT_EXPANSION[s_idx % len(SHOT_EXPANSION)]

            # Rotate camera angle so consecutive shots never repeat
            angle_idx = (ANGLE_LIST.index(base_angle) if base_angle in ANGLE_LIST else 0) + tmpl["angle_shift"] + s_idx
            camera_angle = ANGLE_LIST[angle_idx % len(ANGLE_LIST)]
            if prev_angle is not None and camera_angle.lower() == prev_angle.lower():
                camera_angle = ANGLE_LIST[(angle_idx + 1) % len(ANGLE_LIST)]
            prev_angle = camera_angle

            profile = ANGLE_PROFILES[camera_angle]
            lens_mm = LENS_LIST[(profile["lens_mm"] // 25 + tmpl["lens_shift"] + s_idx) % len(LENS_LIST)]
            lighting = sanitize_text(f"{base_lighting}, {tmpl['focus_suffix']}")
            environment = sanitize_text(f"{base_env} ({tmpl['focus_suffix'].strip('— ').strip()})")
            movement = f"{tmpl['movement']} across {base_focus.lower()}"
            motion_prompt = sanitize_text(movement)

            shot_dur = round(per_shot_dur, 3)
            if s_idx == num_subshots - 1:
                shot_dur = round(scene_dur - (per_shot_dur * (num_subshots - 1)), 3)

            cue = f"{extract_scene_cue(sc)} | sub-shot {s_idx + 1} of {num_subshots}"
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

            shot_obj = sanitize_obj({
                "scene_id": scene_id,
                "scene_number": scene_number,
                "shot_number": s_idx + 1,
                "total_shots_in_scene": num_subshots,
                "camera_angle": camera_angle,
                "lens_mm": lens_mm,
                "lighting": lighting,
                "character_cast": shot_cast,
                "environment": environment,
                "motion_prompt": motion_prompt,
                "duration_sec": shot_dur,
                "visual_prompt": visual_prompt,
                "negative_constraints": negative_constraints,
                "style": raw.get("style") or ("craft_paper" if sc.get("style") == "craft_paper" else None),
            })
            final_shots.append(shot_obj)

    return final_shots


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Step C: Plan multi-angle photorealistic documentary shots aligned to audio timestamps."
    )
    parser.add_argument("--video-id", required=True, help="Video ID matching scripts/{video_id}.json and audio/{video_id}/timestamps.json")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="Target aspect ratio (default: 16:9)")
    parser.add_argument("--offline", action="store_true", help="Force deterministic offline director without NVIDIA NIM call")
    parser.add_argument("--style", default="craft_paper", choices=["craft_paper", "photorealistic"], help="Visual style (default: craft_paper)")
    parser.add_argument("--root", default=str(REPO_ROOT), help="Workspace root directory (default: repository root)")
    parser.add_argument("--model", default="blender", choices=["blender", "unreal", "anima"], help="2D animation backend: blender (Grease Pencil), unreal (Paper2D), anima (RunningHub text-to-video) (default: blender)")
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
            generator_source, raw_shots = generate_deterministic_shots(script_data, args.aspect, style=args.style)
    else:
        generator_source, raw_shots = generate_deterministic_shots(script_data, args.aspect, style=args.style)

    final_shots = finalize_shots(
        raw_shots=raw_shots,
        script_data=script_data,
        ts_by_scene=ts_by_scene,
        script_cast=script_cast,
        aspect_ratio=args.aspect,
    )

    shots_payload = {
        "video_id": args.video_id,
        "aspect_ratio": args.aspect,
        "generator": generator_source,
        "model": args.model,
        "photorealism_validated": True,
        "shots": final_shots,
    }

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
