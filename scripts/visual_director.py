#!/usr/bin/env python3
"""
Line-by-Line Visual Blueprint Director (LLM + Smart Deterministic Compiler).

Transforms each scene's narration + word timings into a rich visual_blueprint JSON
with 3-5 line-synced beats where environment, palette, focal hero motion graphic,
VFX, stat callout, camera angle, and transition all change to match the spoken line.

When QWEN35B_API_KEY or NVIDIA_API_KEY is available, calls Qwen on NVIDIA NIM
(https://integrate.api.nvidia.com/v1) to author bespoke line-by-line scene plans
and optional custom SVG diagrams. Gracefully falls back to a comprehensive
semantic compiler covering 24 worlds x 36 hero visuals x 12 VFX x 8 camera angles.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from typing import Any

NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"

SETTINGS: list[str] = [
    "cosmos_nebula",
    "black_hole_horizon",
    "solar_system",
    "deep_ocean_abyss",
    "ocean_surface",
    "volcano_magma",
    "quantum_lab",
    "microscopic_cell",
    "dna_helix_bio",
    "human_brain_neural",
    "ancient_ruins_desert",
    "historical_archive",
    "world_map_geo",
    "city_skyline_night",
    "rainy_street",
    "arctic_glacier",
    "lush_rainforest",
    "atmosphere_sky",
    "kitchen_everyday",
    "tech_datacenter",
    "subsea_cable_floor",
    "aerospace_runway",
    "desert_canyon",
    "concert_soundwave",
]

HERO_ICONS: list[str] = [
    "atom",
    "black_hole",
    "saturn_planet",
    "earth_globe",
    "rocket",
    "dna",
    "brain",
    "cell_divide",
    "eye_iris",
    "heart_pulse",
    "volcano",
    "lightning",
    "wave_spectrum",
    "prism_light",
    "thermometer",
    "clock_time",
    "hourglass",
    "magnet_field",
    "compass",
    "pyramid",
    "gears",
    "satellite",
    "airplane_wing",
    "onion_tears",
    "microwave_waves",
    "snowflake",
    "tree_canopy",
    "submarine",
    "chip_cpu",
    "bar_chart",
    "line_graph",
    "scale_balance",
    "shield",
    "radar",
    "telescope",
    "molecule",
    "sound_wave",
    "mirror_3d",
]

VFX_TYPES: list[str] = [
    "star_twinkle",
    "energy_pulse",
    "shock_ring",
    "bubbles",
    "sparks",
    "rain",
    "snow",
    "heat_waves",
    "data_stream",
    "glow_rays",
    "speed_lines",
    "floating_formulas",
]

CAMERA_MODES: list[str] = [
    "wide",
    "push_zoom",
    "pan_lr",
    "pan_rl",
    "dutch_shock",
    "low_heroic",
    "high_overview",
    "macro_insert",
]

TRANSITIONS: list[str] = [
    "whip_pan",
    "zoom_through",
    "flash_cut",
    "iris_pop",
    "slide_wipe",
]

# Rich curated color palettes per world so every environment looks cinema-grade
SETTING_PALETTES: dict[str, dict[str, str]] = {
    "cosmos_nebula": {"bgTop": "#070b22", "bgBottom": "#1e1240", "accent": "#38bdf8", "secondary": "#c084fc", "highlight": "#fde047", "ink": "#f8fafc"},
    "black_hole_horizon": {"bgTop": "#05060c", "bgBottom": "#1a0b16", "accent": "#f97316", "secondary": "#fbbf24", "highlight": "#fde047", "ink": "#f8fafc"},
    "solar_system": {"bgTop": "#080d24", "bgBottom": "#162447", "accent": "#fbbf24", "secondary": "#38bdf8", "highlight": "#fef08a", "ink": "#f8fafc"},
    "deep_ocean_abyss": {"bgTop": "#031326", "bgBottom": "#073452", "accent": "#22d3ee", "secondary": "#f97316", "highlight": "#fde047", "ink": "#ecfeff"},
    "ocean_surface": {"bgTop": "#0ea5e9", "bgBottom": "#0369a1", "accent": "#fde047", "secondary": "#7dd3fc", "highlight": "#ffffff", "ink": "#f8fafc"},
    "volcano_magma": {"bgTop": "#1c0a0a", "bgBottom": "#5c1608", "accent": "#fb923c", "secondary": "#ef4444", "highlight": "#fde047", "ink": "#fff7ed"},
    "quantum_lab": {"bgTop": "#0a1628", "bgBottom": "#0f2e42", "accent": "#2dd4bf", "secondary": "#38bdf8", "highlight": "#fde047", "ink": "#f0fdfa"},
    "microscopic_cell": {"bgTop": "#04221d", "bgBottom": "#0b453b", "accent": "#34d399", "secondary": "#a7f3d0", "highlight": "#fde047", "ink": "#ecfdf5"},
    "dna_helix_bio": {"bgTop": "#0b1930", "bgBottom": "#17375e", "accent": "#34d399", "secondary": "#60a5fa", "highlight": "#fde047", "ink": "#f8fafc"},
    "human_brain_neural": {"bgTop": "#140a29", "bgBottom": "#2e1065", "accent": "#e879f9", "secondary": "#38bdf8", "highlight": "#fde047", "ink": "#faf5ff"},
    "ancient_ruins_desert": {"bgTop": "#2c1a0f", "bgBottom": "#b4692c", "accent": "#fbbf24", "secondary": "#f59e0b", "highlight": "#fef3c7", "ink": "#fffbeb"},
    "historical_archive": {"bgTop": "#1f1812", "bgBottom": "#4a3728", "accent": "#e6b86a", "secondary": "#c9a675", "highlight": "#fef3c7", "ink": "#faf6ef"},
    "world_map_geo": {"bgTop": "#0b1e33", "bgBottom": "#163b5c", "accent": "#38bdf8", "secondary": "#fbbf24", "highlight": "#fde047", "ink": "#f8fafc"},
    "city_skyline_night": {"bgTop": "#0b1120", "bgBottom": "#1e293b", "accent": "#facc15", "secondary": "#38bdf8", "highlight": "#fde047", "ink": "#f8fafc"},
    "rainy_street": {"bgTop": "#1e293b", "bgBottom": "#334155", "accent": "#7dd3fc", "secondary": "#fde047", "highlight": "#fef08a", "ink": "#f8fafc"},
    "arctic_glacier": {"bgTop": "#0c2d48", "bgBottom": "#2e8bc0", "accent": "#bae6fd", "secondary": "#38bdf8", "highlight": "#ffffff", "ink": "#f0f9ff"},
    "lush_rainforest": {"bgTop": "#08291d", "bgBottom": "#14532d", "accent": "#4ade80", "secondary": "#facc15", "highlight": "#fef08a", "ink": "#f0fdf4"},
    "atmosphere_sky": {"bgTop": "#0c4a8a", "bgBottom": "#38bdf8", "accent": "#fde047", "secondary": "#ffffff", "highlight": "#fef9c3", "ink": "#ffffff"},
    "kitchen_everyday": {"bgTop": "#3b2314", "bgBottom": "#7c4724", "accent": "#fb923c", "secondary": "#fde047", "highlight": "#fef3c7", "ink": "#fffbeb"},
    "tech_datacenter": {"bgTop": "#060d1f", "bgBottom": "#0c2340", "accent": "#22d3ee", "secondary": "#6366f1", "highlight": "#fde047", "ink": "#ecfeff"},
    "subsea_cable_floor": {"bgTop": "#031020", "bgBottom": "#062b47", "accent": "#38bdf8", "secondary": "#22d3ee", "highlight": "#fde047", "ink": "#f0f9ff"},
    "aerospace_runway": {"bgTop": "#0f2042", "bgBottom": "#3b82b6", "accent": "#f97316", "secondary": "#7dd3fc", "highlight": "#fde047", "ink": "#f8fafc"},
    "desert_canyon": {"bgTop": "#431407", "bgBottom": "#c2410c", "accent": "#fde047", "secondary": "#fb923c", "highlight": "#fef3c7", "ink": "#fff7ed"},
    "concert_soundwave": {"bgTop": "#160a2e", "bgBottom": "#3b0764", "accent": "#f472b6", "secondary": "#38bdf8", "highlight": "#fde047", "ink": "#fdf2f8"},
}

KEYWORD_RULES: list[tuple[list[str], str, str, str]] = [
    (["black hole", "event horizon", "singularity", "accretion", "supermassive", "m87", "sgr a"], "black_hole_horizon", "black_hole", "shock_ring"),
    (["neutron star", "pulsar", "supernova", "teaspoon"], "cosmos_nebula", "saturn_planet", "energy_pulse"),
    (["boötes", "bootes", "void", "galaxy", "galaxies", "light-year", "light year", "universe", "big bang", "cosmos", "webb", "jwst", "nebula", "star"], "cosmos_nebula", "telescope", "star_twinkle"),
    (["voyager", "saturn", "titan", "jupiter", "mars", "orbit", "solar", "sun ", "planet", "moon", "asteroid", "heliopause"], "solar_system", "saturn_planet", "glow_rays"),
    (["gps", "satellite", "spacecraft", "atomic clock", "relativity", "time dilation", "einstein", "microsecond"], "solar_system", "satellite", "energy_pulse"),
    (["airplane", "plane", "wing", "airfoil", "lift", "downwash", "flight", "helicopter", "rotor", "400-ton", "jet"], "aerospace_runway", "airplane_wing", "speed_lines"),
    (["onion", "tear", "slice", "knife", "sulfur", "lachrymator", "kitchen", "cook", "alliinase"], "kitchen_everyday", "onion_tears", "bubbles"),
    (["microwave", "oven", "magnetron", "2.45", "ghz", "heat food", "water molecule", "dipole"], "kitchen_everyday", "microwave_waves", "energy_pulse"),
    (["sky", "blue", "sunset", "sunrise", "rayleigh", "sunlight", "prism", "rainbow", "wavelength", "scatter"], "atmosphere_sky", "prism_light", "glow_rays"),
    (["mirror", "reflect", "reflection", "flip", "left to right", "front to back", "optical", "z-axis"], "quantum_lab", "mirror_3d", "glow_rays"),
    (["quantum", "tunnel", "proton", "fusion", "electron", "atom", "photon", "barrier", "kelvin", "physics"], "quantum_lab", "atom", "floating_formulas"),
    (["deja vu", "déjà vu", "brain", "memory", "prefrontal", "temporal lobe", "amygdala", "neuron", "synapse", "mind", "dream", "think", "fmri", "conscious"], "human_brain_neural", "brain", "energy_pulse"),
    (["placebo", "sugar pill", "opioid", "dopamine", "medicine", "pain", "patient", "norepinephrine", "reflex"], "human_brain_neural", "heart_pulse", "energy_pulse"),
    (["goosebump", "fur", "music", "song", "chills", "awe", "skin", "muscle"], "concert_soundwave", "sound_wave", "energy_pulse"),
    (["eye", "iris", "pupil", "retina", "vision", "see", "cornea"], "human_brain_neural", "eye_iris", "glow_rays"),
    (["dna", "genome", "gene", "cell", "cells", "transdifferentiation", "reverse", "age", "immortal", "rna", "protein"], "dna_helix_bio", "dna", "bubbles"),
    (["jellyfish", "microbe", "bacteria", "fungi", "extremophile", "chemosynthesis", "organism", "worm"], "microscopic_cell", "cell_divide", "bubbles"),
    (["cable", "subsea", "fiber", "laser pulse", "internet", "data", "shark", "undersea"], "subsea_cable_floor", "submarine", "data_stream"),
    (["ai ", "llm", "token", "transformer", "embedding", "neural", "algorithm", "computer", "chip", "processor", "software", "predict"], "tech_datacenter", "chip_cpu", "data_stream"),
    (["hydrothermal", "vent", "deep ocean", "challenger deep", "mariana", "trench", "point nemo", "pacific", "beneath", "depth"], "deep_ocean_abyss", "submarine", "bubbles"),
    (["ocean", "sea", "wave", "tide", "water", "coast", "ship", "vessel", "maritime"], "ocean_surface", "compass", "bubbles"),
    (["volcano", "magma", "lava", "eruption", "tectonic", "earthquake", "crust", "core", "380°c", "boiling"], "volcano_magma", "volcano", "heat_waves"),
    (["arctic", "svalbard", "permafrost", "ice", "glacier", "antarctica", "frozen", "snow", "cold", "-18"], "arctic_glacier", "snowflake", "snow"),
    (["roman", "concrete", "antikythera", "greek", "pyramid", "egypt", "ancient", "bronze", "bce", "ruins", "temple", "pharaoh", "mohenjo", "indus"], "ancient_ruins_desert", "pyramid", "glow_rays"),
    (["gear", "mechanism", "clockwork", "engine", "turbine", "machine", "wheel", "eclipse"], "historical_archive", "gears", "sparks"),
    (["1858", "1455", "1759", "london", "sewer", "parliament", "history", "century", "invented", "printing", "archive", "letter", "manuscript"], "historical_archive", "hourglass", "glow_rays"),
    (["treaty", "strait", "malacca", "border", "nations", "trade", "diplomac", "peace", "cold war", "antarctic treaty", "global", "chokepoint", "economy", "tax", "money", "bank"], "world_map_geo", "earth_globe", "data_stream"),
    (["rainforest", "tree", "forest", "plant", "oxygen", "amazon", "jungle", "leaf", "photosynthesis"], "lush_rainforest", "tree_canopy", "glow_rays"),
    (["desert", "canyon", "sand", "dune", "drought", "arid", "heat"], "desert_canyon", "thermometer", "heat_waves"),
    (["city", "skyscraper", "night", "urban", "street", "traffic", "rain", "monday", "office", "commute"], "city_skyline_night", "bar_chart", "rain"),
    (["lightning", "thunder", "storm", "electricity", "volt", "magnetic", "magnet", "aurora"], "atmosphere_sky", "lightning", "sparks"),
    (["sound", "echo", "frequency", "hz", "noise", "decibel", "acoustic"], "concert_soundwave", "sound_wave", "energy_pulse"),
    (["clock", "time", "hour", "second", "year", "decade", "forever", "century"], "cosmos_nebula", "clock_time", "star_twinkle"),
    (["scale", "balance", "law", "newton", "force", "gravity", "mass", "weight", "pressure", "ton"], "quantum_lab", "scale_balance", "energy_pulse"),
]

CATEGORY_DEFAULT_WORLD: dict[str, tuple[str, str, str]] = {
    "hidden_facts": ("cosmos_nebula", "earth_globe", "star_twinkle"),
    "everyday_science": ("quantum_lab", "atom", "energy_pulse"),
    "scientific_facts": ("quantum_lab", "wave_spectrum", "floating_formulas"),
    "space_facts": ("cosmos_nebula", "saturn_planet", "star_twinkle"),
    "psychology_mind": ("human_brain_neural", "brain", "energy_pulse"),
    "world_facts": ("world_map_geo", "earth_globe", "glow_rays"),
    "ancient_civilizations": ("ancient_ruins_desert", "pyramid", "glow_rays"),
    "world_history": ("historical_archive", "hourglass", "glow_rays"),
    "tech_future": ("tech_datacenter", "chip_cpu", "data_stream"),
    "geopolitical_facts": ("world_map_geo", "compass", "data_stream"),
    "dark_sarcasm": ("city_skyline_night", "line_graph", "speed_lines"),
    "corporate_satire": ("city_skyline_night", "bar_chart", "speed_lines"),
    "modern_life_irony": ("rainy_street", "chip_cpu", "rain"),
    "social_absurdity": ("rainy_street", "scale_balance", "rain"),
    "existential_humor": ("cosmos_nebula", "hourglass", "star_twinkle"),
}

MOOD_BY_CATEGORY: dict[str, str] = {
    "space_facts": "cosmos_wonder",
    "hidden_facts": "mystery_science",
    "scientific_facts": "mystery_science",
    "everyday_science": "bright_curiosity",
    "psychology_mind": "mystery_science",
    "tech_future": "bright_curiosity",
    "world_facts": "cosmos_wonder",
    "ancient_civilizations": "epic_history",
    "world_history": "epic_history",
    "geopolitical_facts": "epic_history",
}

STAT_REGEX = re.compile(
    r"(\b\d[\d,\.]*\s*(?:million|billion|trillion|thousand|km/s|km|m|ft|miles|°C|°F|K|GHz|Hz|MHz|tons?|%|us|ms|years?|days?|hours?|minutes?|seconds?|BCE|CE|BC|AD)\b|\b(?:1[0-9]{3}|20[0-9]{2})\b|\$\d[\d,\.]*)",
    re.IGNORECASE,
)


def _match_line_visual(text: str, category: str, fallback_idx: int) -> tuple[str, str, str]:
    low = f" {text.lower()} "
    for keywords, setting, hero, vfx in KEYWORD_RULES:
        if any(kw in low for kw in keywords):
            return setting, hero, vfx
    base = CATEGORY_DEFAULT_WORLD.get(category, ("quantum_lab", "atom", "energy_pulse"))
    alt_settings = [base[0], "quantum_lab", "cosmos_nebula", "world_map_geo", "atmosphere_sky"]
    alt_heroes = [base[1], "wave_spectrum", "earth_globe", "clock_time", "scale_balance"]
    alt_vfx = [base[2], "glow_rays", "energy_pulse", "floating_formulas", "star_twinkle"]
    i = fallback_idx % len(alt_settings)
    return alt_settings[i], alt_heroes[i], alt_vfx[i]


def _extract_headline_tag(line: str, fallback: str) -> str:
    stop = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with",
        "by", "from", "is", "are", "was", "were", "it", "its", "this", "that", "these",
        "those", "as", "into", "when", "while", "you", "your", "our", "they", "their",
        "just", "very", "literally", "actually", "almost", "every", "most", "even", "here",
        "there", "what", "why", "how", "because", "without", "inside", "about", "like",
        "then", "than", "never", "ever", "can", "will", "would", "could", "should", "near",
    }
    norm = re.sub(r"[—–\-/]+", " ", line or "")
    words = [re.sub(r"[^A-Za-z0-9%°$]+", "", w) for w in norm.split()]
    picked = [w for w in words if len(w) >= 3 and w.lower() not in stop]
    if not picked:
        return fallback.upper()[:24].rsplit(" ", 1)[0] if len(fallback) > 24 else fallback.upper()
    out = ""
    for w in picked[:3]:
        cand = f"{out} {w}".strip() if out else w
        if len(cand) > 22:
            break
        out = cand
    return (out or picked[0][:22]).upper()


def _extract_stat_callout(line: str, default_metric: str) -> str:
    m = STAT_REGEX.search(line)
    if m:
        return m.group(0).strip().upper()[:20]
    return default_metric.upper()[:20] if default_metric else ""


def _split_narration_into_lines(narration: str, words: list[dict[str, Any]], target_beats: int = 4) -> list[dict[str, Any]]:
    """Split narration into 3-5 spoken lines/clauses synced to word timings."""
    clean = re.sub(r"\s+", " ", narration or "").strip()
    if not clean:
        return [{"text": "", "start_frac": 0.0, "end_frac": 1.0}]

    # First split on strong punctuation / em-dashes / semicolons
    raw_parts = [p.strip() for p in re.split(r"(?<=[.!?—;:]),?\s+|(?<=,)\s+(?=(?:and|but|yet|so|then|while|because|which|when|until)\b)", clean) if p.strip()]
    # Merge tiny fragments (<4 words)
    merged: list[str] = []
    for p in raw_parts:
        if merged and len(merged[-1].split()) < 4:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    if len(merged) >= 2 and len(merged[-1].split()) < 4:
        merged[-2] = f"{merged[-2]} {merged[-1]}"
        merged.pop()

    # If still only 1-2 lines and enough words, split evenly into 3-4 lines
    tokens = clean.split()
    if len(merged) < 3 and len(tokens) >= 12:
        n_parts = 4 if len(tokens) >= 24 else 3
        step = max(1, (len(tokens) + n_parts - 1) // n_parts)
        merged = [" ".join(tokens[i : i + step]) for i in range(0, len(tokens), step)]
    if len(merged) > 5:
        # Compact down to 5 rich beats
        n = len(merged)
        step = max(1, (n + 4) // 5)
        merged = [" ".join(merged[i : i + step]) for i in range(0, n, step)][:5]

    total_words = sum(max(1, len(seg.split())) for seg in merged)
    total_dur = max(0.5, float(words[-1]["end"])) if words else 1.0
    out: list[dict[str, Any]] = []
    word_cursor = 0
    cum_words = 0
    for idx, seg in enumerate(merged):
        seg_wc = max(1, len(seg.split()))
        if words and word_cursor < len(words):
            st = float(words[word_cursor].get("start", 0.0))
            end_i = min(len(words) - 1, word_cursor + seg_wc - 1)
            en = float(words[end_i].get("end", total_dur))
            start_frac = round(max(0.0, min(0.95, st / total_dur)), 3)
            end_frac = round(max(start_frac + 0.05, min(1.0, en / total_dur)), 3)
            word_cursor = end_i + 1
        else:
            start_frac = round(cum_words / total_words, 3)
            cum_words += seg_wc
            end_frac = round(cum_words / total_words, 3)
        if idx == 0:
            start_frac = 0.0
        if idx == len(merged) - 1:
            end_frac = 1.0
        out.append({"text": seg, "start_frac": start_frac, "end_frac": end_frac})
    return out


def _sanitize_svg_inner(raw: str) -> str:
    if not raw or not isinstance(raw, str):
        return ""
    s = re.sub(r"<script[\s\S]*?</script>", "", raw, flags=re.IGNORECASE)
    s = re.sub(r"<foreignObject[\s\S]*?</foreignObject>", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\son[a-z]+\s*=\s*\"[^\"]*\"", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\son[a-z]+\s*=\s*'[^']*'", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^\s*<svg[^>]*>", "", s, flags=re.IGNORECASE)
    s = re.sub(r"</svg>\s*$", "", s, flags=re.IGNORECASE)
    return s.strip()[:6000]


def _pick_camera_sequence(n: int, seed_idx: int) -> list[str]:
    seq: list[str] = []
    pool = list(CAMERA_MODES)
    for i in range(n):
        pick = pool[(seed_idx + i * 3) % len(pool)]
        if seq and pick == seq[-1]:
            pick = pool[(seed_idx + i * 3 + 1) % len(pool)]
        seq.append(pick)
    return seq


def build_deterministic_blueprint(
    scene: dict[str, Any],
    category: str,
    words: list[dict[str, Any]],
    scene_idx: int = 0,
    total_scenes: int = 6,
) -> dict[str, Any]:
    title = str(scene.get("title") or f"Scene {scene_idx + 1}").strip()
    narration = str(scene.get("narration") or title).strip()
    cits = scene.get("citations") or []
    default_metric = ""
    if isinstance(cits, list) and cits and isinstance(cits[0], dict):
        default_metric = str(cits[0].get("date_or_metric") or "").strip()

    lines = _split_narration_into_lines(narration, words)
    cams = _pick_camera_sequence(len(lines), scene_idx * 2)
    beats: list[dict[str, Any]] = []
    prev_hero = ""
    prev_setting = ""

    for i, ln in enumerate(lines):
        # Match the exact spoken line first so every line switches environment & visual accurately!
        low_line = f" {ln['text'].lower()} "
        hit = any(any(kw in low_line for kw in kws) for kws, _, _, _ in KEYWORD_RULES)
        setting, hero, vfx = _match_line_visual(
            ln["text"] if hit else f"{ln['text']} {title}",
            category,
            scene_idx + i,
        )
        # Encourage genuine visual change line by line even inside the same topic!
        if i > 0 and hero == prev_hero:
            hero_alt = {
                "airplane_wing": "scale_balance",
                "onion_tears": "molecule",
                "black_hole": "clock_time",
                "saturn_planet": "earth_globe",
                "atom": "wave_spectrum",
                "brain": "lightning",
                "dna": "cell_divide",
                "pyramid": "gears",
                "earth_globe": "compass",
                "chip_cpu": "data_stream" if "data_stream" in HERO_ICONS else "line_graph",
            }
            hero = hero_alt.get(hero, HERO_ICONS[(scene_idx * 5 + i * 7) % len(HERO_ICONS)])
        if i > 0 and setting == prev_setting:
            # Shift world flavor slightly on consecutive lines matching the same noun
            shift_map = {
                "cosmos_nebula": "solar_system",
                "black_hole_horizon": "cosmos_nebula",
                "kitchen_everyday": "microscopic_cell",
                "atmosphere_sky": "quantum_lab",
                "aerospace_runway": "atmosphere_sky",
                "quantum_lab": "tech_datacenter",
                "deep_ocean_abyss": "subsea_cable_floor",
                "human_brain_neural": "quantum_lab",
                "ancient_ruins_desert": "historical_archive",
                "world_map_geo": "city_skyline_night",
            }
            setting = shift_map.get(setting, setting)
        prev_hero = hero
        prev_setting = setting

        pal = SETTING_PALETTES.get(setting, SETTING_PALETTES["quantum_lab"])
        beats.append({
            "beat_idx": i,
            "line_text": ln["text"],
            "start_frac": ln["start_frac"],
            "end_frac": ln["end_frac"],
            "setting": setting,
            "palette": pal,
            "hero_icon": hero,
            "vfx": vfx,
            "camera_mode": cams[i],
            "transition": TRANSITIONS[(scene_idx + i) % len(TRANSITIONS)],
            "headline_tag": _extract_headline_tag(ln["text"], title),
            "stat_callout": _extract_stat_callout(ln["text"], default_metric if i == len(lines) - 1 else ""),
            "custom_svg": "",
        })

    primary_setting = beats[0]["setting"] if beats else "quantum_lab"
    raw_hook = title.upper().strip()
    hook_banner = raw_hook if len(raw_hook) <= 32 else raw_hook[:32].rsplit(" ", 1)[0].rstrip(" ,;:-—")
    return {
        "source": "deterministic_line_by_line_director",
        "music_mood": MOOD_BY_CATEGORY.get(category, "bright_curiosity"),
        "primary_setting": primary_setting,
        "palette": SETTING_PALETTES.get(primary_setting, SETTING_PALETTES["quantum_lab"]),
        "is_first_scene": scene_idx == 0,
        "is_last_scene": scene_idx == max(0, total_scenes - 1),
        "scene_index": scene_idx,
        "total_scenes": total_scenes,
        "hook_banner": hook_banner if scene_idx == 0 else "",
        "beats": beats,
    }


def build_scene_blueprint_with_llm(
    scene: dict[str, Any],
    category: str,
    words: list[dict[str, Any]],
    scene_idx: int = 0,
    total_scenes: int = 6,
    api_key: str | None = None,
) -> dict[str, Any]:
    """
    Build a line-by-line visual_blueprint for one scene.
    Uses Qwen on NVIDIA NIM when api_key is provided; always falls back cleanly
    to build_deterministic_blueprint so CI never fails.
    """
    base_bp = build_deterministic_blueprint(scene, category, words, scene_idx, total_scenes)
    key = (api_key or os.environ.get("QWEN35B_API_KEY") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    if not key:
        return base_bp

    narration = str(scene.get("narration") or "").strip()
    title = str(scene.get("title") or "").strip()
    if not narration:
        return base_bp

    lines_for_prompt = [
        {"beat_idx": b["beat_idx"], "line_text": b["line_text"]} for b in base_bp["beats"]
    ]
    sys_prompt = (
        "You are an Emmy-winning motion graphics director (Kurzgesagt / Veritasium / Vox visual quality). "
        "Given a scene's exact spoken lines, assign the PERFECT matching background world, focal hero graphic, "
        "color palette, VFX, camera angle, headline tag, and stat callout to EVERY line so the background "
        "transforms dynamically line by line to match the script. "
        "Also author one clean, vivid SVG illustration (svg_inner) for the focal concept (400x280 viewBox, "
        "NO <svg> wrapper, NO <script>, vibrant high-contrast geometric vector art using hex colors). "
        "Return ONLY valid JSON with keys:\n"
        f"- music_mood: one of ['cosmos_wonder','mystery_science','bright_curiosity','epic_history']\n"
        f"- beats: array matching EVERY input beat_idx with keys: beat_idx, setting (one of {SETTINGS}), "
        f"hero_icon (one of {HERO_ICONS}), vfx (one of {VFX_TYPES}), camera_mode (one of {CAMERA_MODES}), "
        f"transition (one of {TRANSITIONS}), headline_tag (2-4 crisp UPPERCASE words matching the line), "
        f"stat_callout (short metric/number/year from that line or ''), "
        f"accent (vibrant hex color), bgTop (dark/rich hex sky top), bgBottom (rich hex horizon bottom).\n"
        f"- custom_svg: optional clean SVG inner markup (<=1800 chars) depicting the scene's exact scientific/historical mechanism."
    )
    user_prompt = (
        f"Category: {category}\n"
        f"Scene Title: {title}\n"
        f"Full Narration: {narration}\n"
        f"Lines to illustrate: {json.dumps(lines_for_prompt)}\n"
        f"Citations: {json.dumps(scene.get('citations') or [])}\n"
        "Avoid repeating the same setting or hero_icon on consecutive lines."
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
            "max_tokens": 1400,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{NVIDIA_BASE}/chat/completions",
            data=req_body,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=28) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        content = re.sub(r"<think>[\s\S]*?</think>", "", content)
        m = re.search(r"\{[\s\S]*\}", content)
        if not m:
            return base_bp
        parsed = json.loads(m.group(0))

        if parsed.get("music_mood") in ("cosmos_wonder", "mystery_science", "bright_curiosity", "epic_history"):
            base_bp["music_mood"] = parsed["music_mood"]

        llm_beats = parsed.get("beats") or []
        by_idx = {int(b["beat_idx"]): b for b in llm_beats if isinstance(b, dict) and "beat_idx" in b}
        hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
        for b in base_bp["beats"]:
            lb = by_idx.get(b["beat_idx"])
            if not lb:
                continue
            if lb.get("setting") in SETTINGS:
                b["setting"] = lb["setting"]
                b["palette"] = dict(SETTING_PALETTES[lb["setting"]])
            if lb.get("hero_icon") in HERO_ICONS:
                b["hero_icon"] = lb["hero_icon"]
            if lb.get("vfx") in VFX_TYPES:
                b["vfx"] = lb["vfx"]
            if lb.get("camera_mode") in CAMERA_MODES:
                b["camera_mode"] = lb["camera_mode"]
            if lb.get("transition") in TRANSITIONS:
                b["transition"] = lb["transition"]
            if lb.get("headline_tag"):
                b["headline_tag"] = str(lb["headline_tag"]).strip().upper()[:26]
            if isinstance(lb.get("stat_callout"), str) and lb["stat_callout"].strip():
                b["stat_callout"] = lb["stat_callout"].strip().upper()[:20]
            if isinstance(lb.get("bgTop"), str) and hex_re.match(lb["bgTop"].strip()):
                b["palette"]["bgTop"] = lb["bgTop"].strip()
            if isinstance(lb.get("bgBottom"), str) and hex_re.match(lb["bgBottom"].strip()):
                b["palette"]["bgBottom"] = lb["bgBottom"].strip()
            if isinstance(lb.get("accent"), str) and hex_re.match(lb["accent"].strip()):
                b["palette"]["accent"] = lb["accent"].strip()

        clean_svg = _sanitize_svg_inner(str(parsed.get("custom_svg") or ""))
        if clean_svg and base_bp["beats"]:
            # Show LLM-crafted bespoke SVG artwork on the focal middle beat (or beat 0 if short)
            target_b = base_bp["beats"][min(1, len(base_bp["beats"]) - 1)]
            target_b["custom_svg"] = clean_svg

        base_bp["source"] = f"qwen_nim_visual_director:{model}"
        base_bp["primary_setting"] = base_bp["beats"][0]["setting"]
        base_bp["palette"] = base_bp["beats"][0]["palette"]
        return base_bp
    except Exception as exc:
        print(f"[Visual Director] {scene.get('scene_id', 'scene')} LLM fallback ({exc})", file=sys.stderr)
        return base_bp
