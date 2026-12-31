#!/usr/bin/env python3
"""
Pre-Render Story & Real-World Physics Critic for Millbrook Fables.

Scores scripts 0..100 across 5 weighted dimensions (pass threshold >= 80):
  1. hook_curiosity (0..20)
  2. human_conflict_stakes (0..20)
  3. real_physics_rigor (0..20)
  4. visual_cutaway_alignment (0..20)
  5. pacing_and_payoff (0..20)

CLI usage:
  python3 scripts/fable_story_critic.py --script-json scripts/<video_id>.json [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

VALID_CUTAWAY_MODES = {
    "fluid_pressure",
    "thermal_transfer",
    "torque_lever",
    "wave_resonance",
    "optics_ray",
    "buoyancy_density",
    "inertia_friction",
}

BORING_OPENERS = (
    "did you know",
    "physics is",
    "today we",
    "in this video",
    "here is how",
    "ever wondered",
    "welcome back",
)

PSEUDOSCIENCE_BANNED = (
    "free energy",
    "perpetual motion",
    "breaks gravity",
    "violates thermodynamics",
    "magic energy",
    "creates energy from nothing",
)

THIRD_PARTY_BANNED = (
    "switchpenny",
    "klokka",
    "rico",
    "dailyrico",
    "weep hole",
    "handicap footrace",
)

STAKES_KEYWORDS = (
    "bet", "wager", "race", "contract", "prize", "storm", "noon", "dusk",
    "sundown", "sunrise", "morning", "coins", "silver", "gold", "stamped",
    "square", "crowd", "laughed", "jeered", "mocked", "scoffed", "snickered",
    "boomed", "cheered", "penalty", "closed", "flooded", "commission",
)

RIVAL_ROLE_WORDS = (
    "merchant", "rival", "captain", "master", "foreman", "alderman", "squire",
    "major", "boss", "constable", "schemer", "vendor", "overseer", "inspector",
    "maker", "roofer", "neighbor", "wright", "importer", "barkeep", "challenger",
    "conductor", "angler", "ringer", "miller", "florist", "strongman", "mason",
    "brant", "garrick", "corvus", "hollis", "vane", "perrin", "bram", "drax",
    "mott", "gus", "finch", "pike", "orin", "wren", "phipps", "kent", "bardo",
    "locke", "kurt", "voss", "gant", "vex", "odo", "rolf", "sly", "brusk",
    "flint", "tor", "crowd", "guards",
)

MECHANISM_WORDS = (
    "pressure", "heat", "insulation", "conduct", "albedo", "reflect", "absorb",
    "expansion", "contract", "evaporat", "latent", "vapor", "buoyan", "displace",
    "siphon", "atmospheric", "surface tension", "surfactant", "hydrogen bond",
    "bernoulli", "venturi", "torque", "lever", "fulcrum", "counterweight",
    "pendulum", "period", "inertia", "rolling", "friction", "gravity", "center of mass",
    "equilibrium", "refraction", "snell", "resonance", "frequency", "convex",
    "focus", "faraday", "shield", "electrostatic", "mass", "capillary", "hygroscopic",
    "swelling", "freezing-point", "ions", "leidenfrost", "density", "radiation",
    "thermal", "energy", "force", "wave", "oscillat", "drag",
)


def _words(text: str) -> list[str]:
    clean = re.sub(r"\[[^\]]+\]", " ", str(text or ""))
    return re.findall(r"[A-Za-z0-9'\u0900-\u097F-]+", clean)


def _first_sentence(text: str) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    m = re.split(r"(?<=[.!?])\s+", clean, maxsplit=1)
    return m[0].strip() if m else clean


def _extract_narration(script_doc: dict[str, Any]) -> str:
    parts: list[str] = []
    for sc in script_doc.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        txt = str(sc.get("spoken_text") or sc.get("narration") or "").strip()
        if txt:
            parts.append(txt)
    return " ".join(parts).strip()


def evaluate_fable_story(
    script_doc: dict[str, Any],
    metadata_doc: dict[str, Any] | None = None,
    *,
    pass_threshold: float = 80.0,
) -> dict[str, Any]:
    """Evaluate a drafted physics fable script against the 5-part 100-point rubric."""
    meta = metadata_doc or {}
    narration = _extract_narration(script_doc)
    narration_low = narration.lower()
    word_list = _words(narration)
    word_count = len(word_list)
    first_sent = _first_sentence(narration)
    first_sent_words = len(_words(first_sent))
    notes: list[str] = []

    # 1. Hook Curiosity (0..20)
    hook_score = 20
    if first_sent_words == 0:
        hook_score = 0
        notes.append("Missing opening hook sentence.")
    elif first_sent_words > 16:
        penalty = min(10, (first_sent_words - 16) * 2)
        hook_score -= penalty
        notes.append(f"Opening sentence has {first_sent_words} words (target <= 16 words).")

    first_low = first_sent.lower()
    for bo in BORING_OPENERS:
        if first_low.startswith(bo) or bo in first_low[:40]:
            hook_score = max(0, hook_score - 15)
            notes.append(f"Boring textbook opener detected ('{bo}'); open directly on a vivid counterintuitive action.")
            break

    if not re.search(r"[A-Z][a-z]+|\b(?:wrapped|plunged|painted|dusted|hung|climbed|lashed|draped|tapped|blew|bolted|dragged|clipped|shortened|slid|poised|aimed|snapped|nailed|stood|fenced|poured|spun|hammered|scattered|tucked|flicked|drove)\b", first_sent):
        hook_score = max(0, hook_score - 4)
        notes.append("Hook sentence should show a concrete physical action.")

    # 2. Human Conflict & Stakes (0..20)
    conflict_score = 0
    has_rival = any(re.search(rf"\b{re.escape(rw)}\b", narration_low) for rw in RIVAL_ROLE_WORDS)
    has_quote = bool(re.search(r'["“”\'][^"“”\']{2,}["“”\']', narration))
    stakes_hits = sum(1 for kw in STAKES_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", narration_low))
    if has_rival or (script_doc.get("protagonist_role") and script_doc.get("rival_role")):
        conflict_score += 8
    else:
        notes.append("Add a distinct rival, skeptical official, or mocking crowd role.")
    if stakes_hits >= 2:
        conflict_score += 8
    elif stakes_hits == 1:
        conflict_score += 4
        notes.append("Strengthen explicit stakes (wager, race, deadline, contract, or public mockery).")
    else:
        notes.append("Missing clear stakes (bet, wager, race, deadline, or public mockery).")
    if has_quote:
        conflict_score += 4
    else:
        notes.append("Include at least one short spoken rival/character quote.")

    # 3. Real Physics Rigor (0..20)
    physics_score = 0
    real_principle = str(script_doc.get("real_principle") or meta.get("real_principle") or "").strip()
    simplified_note = str(script_doc.get("simplified_for_story") or meta.get("simplified_for_story") or "").strip()
    sources = list(script_doc.get("sources") or meta.get("sources") or [])
    if not sources:
        for sc in script_doc.get("scenes") or []:
            for cit in sc.get("citations") or []:
                s = str(cit.get("source") or "").strip()
                if s.startswith("http"):
                    sources.append(s)
    valid_sources = [s for s in sources if isinstance(s, str) and s.strip().startswith("http")]

    if len(real_principle) >= 24:
        physics_score += 6
    else:
        notes.append("Include a clear, verifiable real_principle explaining the causal physics law.")

    if len(simplified_note) >= 18:
        physics_score += 4
    else:
        notes.append("Include a concise simplified_for_story scientific caveat note.")

    if valid_sources:
        physics_score += 5
    else:
        notes.append("Attach at least 1 institutional HTTP source URL (OpenStax, HyperPhysics, NIST, NASA).")

    mech_hits = sum(1 for mw in MECHANISM_WORDS if mw in narration_low)
    if mech_hits >= 2:
        physics_score += 5
    elif mech_hits == 1:
        physics_score += 3
        notes.append("State the cause-and-effect physical mechanism more clearly inside the narration.")
    else:
        notes.append("Narration does not clearly explain the real physical mechanism.")

    for ps in PSEUDOSCIENCE_BANNED:
        if ps in narration_low or ps in real_principle.lower():
            physics_score = 0
            notes.append(f"Pseudoscience claim rejected: '{ps}'.")
            break

    # 4. Visual Cutaway Alignment (0..20)
    cutaway_mode = str(script_doc.get("cutaway_mode") or "").strip()
    cutaway_labels = [str(x).strip() for x in (script_doc.get("cutaway_labels") or []) if str(x).strip()]
    cutaway_score = 0
    if cutaway_mode in VALID_CUTAWAY_MODES:
        cutaway_score += 10
    else:
        notes.append(f"Invalid or missing cutaway_mode '{cutaway_mode}'; must be one of {sorted(VALID_CUTAWAY_MODES)}.")

    if 2 <= len(cutaway_labels) <= 4:
        bad_len = [lbl for lbl in cutaway_labels if len(_words(lbl)) > 3]
        if not bad_len:
            cutaway_score += 10
        else:
            cutaway_score += 6
            notes.append(f"Keep cutaway labels concise (<= 3 words each); trim: {bad_len}.")
    else:
        notes.append(f"Provide 2-4 concise cutaway_labels (got {len(cutaway_labels)}).")

    # 5. Pacing & Payoff (0..20)
    pacing_score = 20
    if not (105 <= word_count <= 155):
        if word_count < 105:
            diff = 105 - word_count
            pacing_score -= min(10, max(4, diff // 4))
            notes.append(f"Script too short ({word_count} words; target 105-155 words for ~46-54s).")
        else:
            diff = word_count - 155
            pacing_score -= min(10, max(4, diff // 4))
            notes.append(f"Script too long ({word_count} words; target 105-155 words for ~46-54s).")

    interjection_hit = bool(re.search(r'(?:what\?!|impossible!|deal[.?]|how\?!|look!|crack!|creak!|tink!|clack!|thwack!|caught!|wait[—-])', narration_low))
    if not interjection_hit:
        pacing_score = max(0, pacing_score - 5)
        notes.append("Add at least 1 crisp spoken interjection ('What?!', 'Impossible!', 'Deal.', 'How?!').")

    cta_hit = ("subscribe" in narration_low) or ("like and follow" in narration_low)
    if cta_hit:
        pacing_score = max(0, pacing_score - 12)
        notes.append("Remove spoken 'subscribe' / 'like and follow' CTA from fable narration.")

    full_blob_low = (
        f"{script_doc.get('topic', '')} {narration} "
        f"{script_doc.get('ironic_ending_sign', '')} {real_principle}"
    ).lower()
    banned_brand_hits = [b for b in THIRD_PARTY_BANNED if b in full_blob_low]
    if banned_brand_hits:
        pacing_score = 0
        notes.append(f"Remove banned third-party name(s): {', '.join(banned_brand_hits)}.")

    total_score = int(hook_score + conflict_score + physics_score + cutaway_score + pacing_score)
    passed = bool(total_score >= pass_threshold and not banned_brand_hits and physics_score > 0 and not cta_hit)

    return {
        "video_id": str(script_doc.get("video_id") or ""),
        "fable_story_score": total_score,
        "pass_threshold": pass_threshold,
        "passed": passed,
        "physics_domain": str(script_doc.get("physics_domain") or script_doc.get("category") or ""),
        "real_principle": real_principle,
        "simplified_for_story": simplified_note,
        "sources": valid_sources,
        "word_count": word_count,
        "first_sentence_words": first_sent_words,
        "cutaway_mode": cutaway_mode,
        "cutaway_labels": cutaway_labels,
        "breakdown": {
            "hook_curiosity": hook_score,
            "human_conflict_stakes": conflict_score,
            "real_physics_rigor": physics_score,
            "visual_cutaway_alignment": cutaway_score,
            "pacing_and_payoff": pacing_score,
        },
        "banned_third_party_hits": banned_brand_hits,
        "improvement_notes": notes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Score a Millbrook physics fable script before rendering.")
    parser.add_argument("--script-json", required=True, help="Path to scripts/<video_id>.json")
    parser.add_argument("--metadata-json", default="", help="Optional path to renders/<video_id>/metadata.json")
    parser.add_argument("--threshold", type=float, default=80.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    sp = Path(args.script_json)
    if not sp.is_file():
        print(f"Script JSON not found: {sp}", file=sys.stderr)
        return 2
    script_doc = json.loads(sp.read_text(encoding="utf-8"))
    meta_doc: dict[str, Any] = {}
    if args.metadata_json and Path(args.metadata_json).is_file():
        meta_doc = json.loads(Path(args.metadata_json).read_text(encoding="utf-8"))
    else:
        vid = script_doc.get("video_id") or sp.stem
        guess_meta = REPO_ROOT / "renders" / vid / "metadata.json"
        if guess_meta.is_file():
            meta_doc = json.loads(guess_meta.read_text(encoding="utf-8"))

    res = evaluate_fable_story(script_doc, meta_doc, pass_threshold=args.threshold)
    print(json.dumps(res, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
