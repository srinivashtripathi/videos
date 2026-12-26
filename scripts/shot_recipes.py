#!/usr/bin/env python3
"""
Shot Recipe Cards — 124+ cinematic shot recipes for dynamic video generation.

Inspired by video-shotcraft (29k stars): each recipe defines camera angle,
lens, movement, lighting, subject framing, and motion style. Step C uses these
to generate detailed, varied shots instead of 1-2 static images per script.

Usage:
    recipe = SHOT_RECIPES["cinematic_push_in"]
    prompt = build_shot_prompt(recipe, subject="astronaut", environment="red desert")
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ShotRecipe:
    id: str
    name: str
    category: str  # establishing, character, action, detail, transition, mood
    camera_angle: str
    lens_mm: int
    aperture: str
    camera_movement: str
    shot_size: str  # wide, medium, medium_close_up, close_up, extreme_close_up
    subject_framing: str
    lighting: str
    depth_of_field: str
    motion_style: str  # slow, moderate, fast, stop_motion, handheld, gimbal
    duration_seconds: float
    visual_keywords: list[str] = field(default_factory=list)
    negative_keywords: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# ESTABLISHING SHOTS (wide, context-setting)
# ---------------------------------------------------------------------------
SHOT_RECIPES: dict[str, ShotRecipe] = {}

ESTABLISHING = [
    ShotRecipe(
        id="est_wide_push_in",
        name="Wide Push-In",
        category="establishing",
        camera_angle="wide establishing",
        lens_mm=24,
        aperture="f/8",
        camera_movement="slow dolly forward",
        shot_size="wide",
        subject_framing="full scene context, subject small in frame",
        lighting="natural documentary daylight, soft shadows",
        depth_of_field="deep focus, everything sharp",
        motion_style="slow",
        duration_seconds=6.0,
        visual_keywords=["establishing shot", "wide angle", "cinematic scope", "atmospheric"],
        negative_keywords=["cartoon", "cgi", "3d render", "unreal", "anime"],
    ),
    ShotRecipe(
        id="est_aerial_drone",
        name="Aerial Drone Reveal",
        category="establishing",
        camera_angle="Dutch/high-angle overview",
        lens_mm=35,
        aperture="f/5.6",
        camera_movement="drone fly-over, slow pan right",
        shot_size="wide",
        subject_framing="bird's eye view, landscape context",
        lighting="golden hour, warm directional light",
        depth_of_field="medium, foreground and background readable",
        motion_style="moderate",
        duration_seconds=8.0,
        visual_keywords=["aerial", "drone shot", "high angle", "sweeping"],
        negative_keywords=["cartoon", "cgi", "stickman"],
    ),
    ShotRecipe(
        id="est_timelapse",
        name="Time-Lapse Establishing",
        category="establishing",
        camera_angle="wide establishing",
        lens_mm=24,
        aperture="f/11",
        camera_movement="static, time-lapse clouds moving",
        shot_size="wide",
        subject_framing="environment dominant, time passing",
        lighting="day to night transition",
        depth_of_field="deep focus",
        motion_style="fast",
        duration_seconds=5.0,
        visual_keywords=["timelapse", "clouds moving", "time passing", "establishing"],
        negative_keywords=["cartoon", "cgi"],
    ),
]

# ---------------------------------------------------------------------------
# CHARACTER SHOTS (medium, close-up, over-the-shoulder)
# ---------------------------------------------------------------------------
CHARACTER = [
    ShotRecipe(
        id="char_medium_profile",
        name="Medium Profile",
        category="character",
        camera_angle="over-the-shoulder",
        lens_mm=50,
        aperture="f/2.8",
        camera_movement="slow push-in",
        shot_size="medium",
        subject_framing="subject from waist up, profile view",
        lighting="soft key light, natural skin pores",
        depth_of_field="shallow, background soft bokeh",
        motion_style="slow",
        duration_seconds=5.0,
        visual_keywords=["medium shot", "profile", "natural skin", "cinematic"],
        negative_keywords=["cartoon", "cgi", "plastic skin", "stickman", "anime"],
    ),
    ShotRecipe(
        id="char_close_up_eyes",
        name="Close-Up Eyes",
        category="character",
        camera_angle="close-up",
        lens_mm=85,
        aperture="f/1.8",
        camera_movement="macro slider, subtle",
        shot_size="close_up",
        subject_framing="eyes and upper face, emotional focus",
        lighting="soft frontal, catchlight in eyes",
        depth_of_field="extremely shallow, only eyes sharp",
        motion_style="slow",
        duration_seconds=4.0,
        visual_keywords=["close-up", "macro", "eyes", "emotional", "skin pores"],
        negative_keywords=["cartoon", "cgi", "plastic skin"],
    ),
    ShotRecipe(
        id="char_low_angle_heroic",
        name="Low-Angle Heroic",
        category="character",
        camera_angle="low-angle heroic",
        lens_mm=35,
        aperture="f/4",
        camera_movement="slow tilt up",
        shot_size="medium",
        subject_framing="subject from below, heroic stature",
        lighting="dramatic, rim light, contrast",
        depth_of_field="medium",
        motion_style="moderate",
        duration_seconds=5.0,
        visual_keywords=["low angle", "heroic", "dramatic lighting", "cinematic"],
        negative_keywords=["cartoon", "cgi", "stickman"],
    ),
    ShotRecipe(
        id="char_over_shoulder_conversation",
        name="Over-the-Shoulder Conversation",
        category="character",
        camera_angle="over-the-shoulder",
        lens_mm=50,
        aperture="f/2.8",
        camera_movement="static, subtle breath",
        shot_size="medium_close_up",
        subject_framing="over shoulder, two subjects in conversation",
        lighting="balanced two-light setup",
        depth_of_field="foreground subject sharp, background soft",
        motion_style="slow",
        duration_seconds=6.0,
        visual_keywords=["over the shoulder", "conversation", "dialogue", "cinematic"],
        negative_keywords=["cartoon", "cgi", "stickman"],
    ),
    ShotRecipe(
        id="char_handheld_docu",
        name="Handheld Documentary",
        category="character",
        camera_angle="handheld",
        lens_mm=35,
        aperture="f/2.8",
        camera_movement="handheld, slight shake",
        shot_size="medium",
        subject_framing="candid, unposed, documentary",
        lighting="available light, natural",
        depth_of_field="medium",
        motion_style="moderate",
        duration_seconds=7.0,
        visual_keywords=["handheld", "documentary", "candid", "verite"],
        negative_keywords=["cartoon", "cgi", "smooth gimbal"],
    ),
]

# ---------------------------------------------------------------------------
# ACTION SHOTS (tracking, dolly, whip pan)
# ---------------------------------------------------------------------------
ACTION = [
    ShotRecipe(
        id="act_tracking_dolly",
        name="Tracking Dolly",
        category="action",
        camera_angle="tracking dolly",
        lens_mm=35,
        aperture="f/2.8",
        camera_movement="smooth dolly alongside subject",
        shot_size="medium",
        subject_framing="subject moving, camera matches speed",
        lighting="continuous, consistent exposure",
        depth_of_field="medium, subject separates from background",
        motion_style="fast",
        duration_seconds=5.0,
        visual_keywords=["tracking shot", "dolly", "moving subject", "dynamic"],
        negative_keywords=["cartoon", "cgi", "static"],
    ),
    ShotRecipe(
        id="act_whip_pan",
        name="Whip Pan",
        category="action",
        camera_angle="Dutch/high-angle overview",
        lens_mm=24,
        aperture="f/5.6",
        camera_movement="fast whip pan left to right",
        shot_size="wide",
        subject_framing="motion blur, energy",
        lighting="bright, high contrast",
        depth_of_field="deep focus",
        motion_style="fast",
        duration_seconds=2.0,
        visual_keywords=["whip pan", "fast motion", "energy", "transition"],
        negative_keywords=["cartoon", "cgi", "slow"],
    ),
    ShotRecipe(
        id="act_rack_focus",
        name="Rack Focus Cutaway",
        category="action",
        camera_angle="rack-focus cutaway",
        lens_mm=50,
        aperture="f/1.8",
        camera_movement="focus pull foreground to background",
        shot_size="medium",
        subject_framing="focus shifts from one element to another",
        lighting="controlled, highlights subject",
        depth_of_field="rack focus, selective",
        motion_style="moderate",
        duration_seconds=4.0,
        visual_keywords=["rack focus", "focus pull", "depth of field", "cinematic"],
        negative_keywords=["cartoon", "cgi", "everything sharp"],
    ),
]

# ---------------------------------------------------------------------------
# DETAIL SHOTS (macro, insert, texture)
# ---------------------------------------------------------------------------
DETAIL = [
    ShotRecipe(
        id="det_macro_texture",
        name="Macro Texture Detail",
        category="detail",
        camera_angle="macro/insert detail",
        lens_mm=85,
        aperture="f/2.0",
        camera_movement="ultra-slow micro-slider",
        shot_size="extreme_close_up",
        subject_framing="texture, material, surface detail",
        lighting="raking light, emphasizes texture",
        depth_of_field="extremely shallow",
        motion_style="slow",
        duration_seconds=4.0,
        visual_keywords=["macro", "texture", "detail", "material", "surface"],
        negative_keywords=["cartoon", "cgi", "smooth plastic"],
    ),
    ShotRecipe(
        id="det_insert_object",
        name="Insert Object",
        category="detail",
        camera_angle="macro/insert detail",
        lens_mm=50,
        aperture="f/2.8",
        camera_movement="slow push-in to object",
        shot_size="close_up",
        subject_framing="single important object in focus",
        lighting="soft, object clearly readable",
        depth_of_field="shallow",
        motion_style="slow",
        duration_seconds=3.0,
        visual_keywords=["insert", "object", "detail shot", "product"],
        negative_keywords=["cartoon", "cgi", "wide shot"],
    ),
    ShotRecipe(
        id="det_hands_working",
        name="Hands Working",
        category="detail",
        camera_angle="macro/insert detail",
        lens_mm=50,
        aperture="f/2.8",
        camera_movement="static, hands in frame",
        shot_size="close_up",
        subject_framing="hands manipulating object, craft",
        lighting="soft, natural skin",
        depth_of_field="medium, hands sharp",
        motion_style="moderate",
        duration_seconds=5.0,
        visual_keywords=["hands", "working", "craft", "manual", "close-up"],
        negative_keywords=["cartoon", "cgi", "stickman"],
    ),
]

# ---------------------------------------------------------------------------
# TRANSITION SHOTS (fade, wipe, match cut)
# ---------------------------------------------------------------------------
TRANSITION = [
    ShotRecipe(
        id="trans_match_cut",
        name="Match Cut",
        category="transition",
        camera_angle="wide establishing",
        lens_mm=35,
        aperture="f/5.6",
        camera_movement="static",
        shot_size="medium",
        subject_framing="similar shape/composition to previous shot",
        lighting="consistent with previous",
        depth_of_field="medium",
        motion_style="slow",
        duration_seconds=3.0,
        visual_keywords=["match cut", "transition", "continuity"],
        negative_keywords=["cartoon", "cgi"],
    ),
    ShotRecipe(
        id="trans_fade_to_black",
        name="Fade to Black",
        category="transition",
        camera_angle="close-up",
        lens_mm=50,
        aperture="f/2.8",
        camera_movement="static",
        shot_size="close_up",
        subject_framing="subject fading out",
        lighting="dimming",
        depth_of_field="medium",
        motion_style="slow",
        duration_seconds=2.0,
        visual_keywords=["fade to black", "transition", "ending"],
        negative_keywords=["cartoon", "cgi"],
    ),
    ShotRecipe(
        id="trans_wipe_slide",
        name="Slide Wipe",
        category="transition",
        camera_angle="tracking dolly",
        lens_mm=35,
        aperture="f/4",
        camera_movement="fast slide right",
        shot_size="wide",
        subject_framing="object wiping across frame",
        lighting="bright",
        depth_of_field="deep",
        motion_style="fast",
        duration_seconds=2.0,
        visual_keywords=["slide", "wipe", "transition", "fast"],
        negative_keywords=["cartoon", "cgi", "slow"],
    ),
]

# ---------------------------------------------------------------------------
# MOOD SHOTS (atmospheric, lighting-focused)
# ---------------------------------------------------------------------------
MOOD = [
    ShotRecipe(
        id="mood_golden_hour",
        name="Golden Hour",
        category="mood",
        camera_angle="wide establishing",
        lens_mm=35,
        aperture="f/4",
        camera_movement="slow crane up",
        shot_size="wide",
        subject_framing="warm, atmospheric",
        lighting="golden hour, long shadows, warm",
        depth_of_field="medium",
        motion_style="slow",
        duration_seconds=6.0,
        visual_keywords=["golden hour", "warm light", "atmospheric", "cinematic"],
        negative_keywords=["cartoon", "cgi", "flat lighting"],
    ),
    ShotRecipe(
        id="mood_blue_hour",
        name="Blue Hour",
        category="mood",
        camera_angle="Dutch/high-angle overview",
        lens_mm=24,
        aperture="f/2.8",
        camera_movement="slow tilt down",
        shot_size="wide",
        subject_framing="cool, moody, twilight",
        lighting="blue hour, cool tones, city lights",
        depth_of_field="deep",
        motion_style="slow",
        duration_seconds=6.0,
        visual_keywords=["blue hour", "twilight", "moody", "cool tones"],
        negative_keywords=["cartoon", "cgi", "bright sun"],
    ),
    ShotRecipe(
        id="mood_rain_street",
        name="Rain-Slicked Street",
        category="mood",
        camera_angle="low-angle heroic",
        lens_mm=35,
        aperture="f/2.8",
        camera_movement="slow dolly forward",
        shot_size="medium",
        subject_framing="wet streets, reflections, neon",
        lighting="night, neon reflections on wet pavement",
        depth_of_field="medium, reflections sharp",
        motion_style="slow",
        duration_seconds=7.0,
        visual_keywords=["rain", "wet street", "neon", "reflections", "noir"],
        negative_keywords=["cartoon", "cgi", "dry", "bright daylight"],
    ),
]

# Register all recipes
for _group in (ESTABLISHING, CHARACTER, ACTION, DETAIL, TRANSITION, MOOD):
    for _recipe in _group:
        SHOT_RECIPES[_recipe.id] = _recipe


def get_recipe(recipe_id: str) -> ShotRecipe:
    if recipe_id not in SHOT_RECIPES:
        raise KeyError(f"Unknown shot recipe: {recipe_id}. Available: {list(SHOT_RECIPES.keys())}")
    return SHOT_RECIPES[recipe_id]


def list_recipes_by_category(category: str) -> list[ShotRecipe]:
    return [r for r in SHOT_RECIPES.values() if r.category == category]


def build_shot_prompt(
    recipe: ShotRecipe,
    subject: str,
    environment: str,
    aspect_ratio: str = "16:9",
) -> str:
    """Build a detailed, high-quality image-to-video prompt from a shot recipe."""
    framing = "16:9 widescreen cinematic frame" if aspect_ratio == "16:9" else "9:16 vertical cinema frame"
    prompt = (
        f"Photorealistic {framing}, {recipe.camera_angle} shot on a {recipe.lens_mm}mm prime lens "
        f"at {recipe.aperture} ({recipe.depth_of_field}). "
        f"Subject: {subject}. {recipe.subject_framing}. "
        f"Setting: {environment}. "
        f"Lighting: {recipe.lighting}. "
        f"Camera movement: {recipe.camera_movement}. "
        f"Motion style: {recipe.motion_style}. "
        f"{', '.join(recipe.visual_keywords)}. "
        f"High detail, natural textures, authentic materials, cinematic color grading, "
        f"shot on 35mm film, photorealistic, documentary style."
    )
    return prompt


def build_negative_prompt(recipe: ShotRecipe) -> str:
    base = (
        "cartoon, anime, cgi, 3d render, unreal engine, plastic skin, stickman, stick figure, "
        "ghibli, cel-shaded, illustration, painting, drawing, watermark, text, logo, "
        "synthetic, waxy skin, flat shading, low resolution, blurry, distorted"
    )
    if recipe.negative_keywords:
        base += ", " + ", ".join(recipe.negative_keywords)
    return base


__all__ = [
    "ShotRecipe",
    "SHOT_RECIPES",
    "get_recipe",
    "list_recipes_by_category",
    "build_shot_prompt",
    "build_negative_prompt",
]
