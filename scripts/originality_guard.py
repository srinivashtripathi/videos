#!/usr/bin/env python3
"""
Anti-copyright originality guard for generated comedy scripts.

Checks every drafted script against:
  1. Hard-banned copied viral plots/phrases.
  2. 3-gram Jaccard similarity against all prior scripts under scripts/*.json
     (rejects/flags if similarity >= 0.30).

CLI usage:
  python3 scripts/originality_guard.py --video-id <video_id> [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_THRESHOLD = 0.30

# Hard-banned viral plot signatures (all must match within a single script blob)
BANNED_PLOT_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("snail_chef_salt", (r"\bsnail\b", r"\bchef\b", r"\bsalt\b")),
    ("avengers_doomsday_12_tickets", (r"\b12\s+tickets\b", r"\bavengers\b|\bdoomsday\b")),
    ("bodybuilder_deflating_park", (r"\bbodybuilder\b", r"\bdeflat\w*\b", r"\bpark\b")),
    ("cherries_sweet_dreams", (r"\bcherr(?:y|ies)\b", r"\bsweet\s+dreams\b")),
    ("retaining_wall_weep_holes", (r"\bretaining\s+wall\b", r"\bweep\s+holes?\b")),
    ("handicap_footrace", (r"\bhandicap\s+footrace\b",)),
    ("clock_hand_moving_heist", (r"\bclock[- ]hand\b", r"\bmov(?:e|ing)\b")),
    ("carnival_bell_pulley", (r"\bcarnival\s+bell\b", r"\bpulley\b")),
    ("dynamite_bucket_vault", (r"\bdynamite\b", r"\bbucket\b", r"\bvault\b")),
]

# Also block direct third-party branding strings inside user-facing script dialogue/titles
BANNED_BRAND_PATTERN = re.compile(
    r"\b(?:dailyrico\w*|rico\s*animations?|@dailyrico\w*|rico|switchpenny|klokka)\b",
    re.IGNORECASE,
)


def _normalize_tokens(text: str) -> list[str]:
    clean = re.sub(r"\[[^\]]+\]", " ", str(text or ""))
    clean = re.sub(r"[^\w\s']", " ", clean.lower())
    return [tok for tok in clean.split() if len(tok) > 1]


def _three_grams(text: str) -> set[tuple[str, str, str]]:
    toks = _normalize_tokens(text)
    if len(toks) < 3:
        return set()
    return {(toks[i], toks[i + 1], toks[i + 2]) for i in range(len(toks) - 2)}


def _extract_script_text(script_data: dict[str, Any]) -> str:
    parts: list[str] = [str(script_data.get("topic") or "")]
    for sc in script_data.get("scenes") or []:
        parts.append(str(sc.get("spoken_text") or sc.get("narration") or ""))
        parts.append(str(sc.get("title") or ""))
    return " ".join(p for p in parts if p).strip()


def check_script_originality(
    video_id: str,
    script_data: dict[str, Any],
    *,
    root: Path = REPO_ROOT,
    threshold: float = DEFAULT_THRESHOLD,
    ignore_verify_prefix: bool = True,
) -> dict[str, Any]:
    """Validate script uniqueness and absence of banned copied plots/branding."""
    blob = _extract_script_text(script_data)
    blob_low = blob.lower()
    target_grams = _three_grams(blob)

    banned_hits: list[str] = []
    for label, regexes in BANNED_PLOT_PATTERNS:
        if all(re.search(rx, blob_low) for rx in regexes):
            banned_hits.append(label)

    brand_hits = [m.group(0) for m in BANNED_BRAND_PATTERN.finditer(blob)]

    scripts_dir = root / "scripts"
    max_sim = 0.0
    most_similar_id = ""
    compared_count = 0

    if target_grams and scripts_dir.is_dir():
        for p in sorted(scripts_dir.glob("*.json")):
            other_id = p.stem
            if other_id == video_id:
                continue
            if ignore_verify_prefix and other_id.startswith("verify_"):
                continue
            try:
                other_doc = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(other_doc, dict) or not other_doc.get("scenes"):
                continue
            other_blob = _extract_script_text(other_doc)
            other_grams = _three_grams(other_blob)
            if not other_grams:
                continue
            compared_count += 1
            inter = len(target_grams & other_grams)
            union = len(target_grams | other_grams)
            sim = (inter / union) if union else 0.0
            if sim > max_sim:
                max_sim = sim
                most_similar_id = other_id

    max_sim_rounded = round(max_sim, 4)
    similarity_ok = max_sim < threshold
    banned_ok = len(banned_hits) == 0
    brand_ok = len(brand_hits) == 0
    passed = bool(similarity_ok and banned_ok and brand_ok)

    reasons: list[str] = []
    if not similarity_ok:
        reasons.append(f"3-gram Jaccard similarity {max_sim_rounded:.4f} >= {threshold:.2f} (closest: {most_similar_id})")
    if not banned_ok:
        reasons.append(f"matched banned plot signature(s): {', '.join(banned_hits)}")
    if not brand_ok:
        reasons.append(f"contains third-party brand phrase(s): {', '.join(sorted(set(brand_hits)))}")

    return {
        "video_id": video_id,
        "originality_passed": passed,
        "max_prior_similarity": max_sim_rounded,
        "most_similar_video_id": most_similar_id,
        "threshold": threshold,
        "compared_scripts": compared_count,
        "banned_plot_hits": banned_hits,
        "third_party_brand_hits": sorted(set(brand_hits)),
        "reasons": reasons,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check comedy script originality against prior scripts & banned plots.")
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    script_path = REPO_ROOT / "scripts" / f"{args.video_id}.json"
    if not script_path.is_file():
        print(f"Script not found: {script_path}", file=sys.stderr)
        return 2
    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    result = check_script_originality(args.video_id, script_data, root=REPO_ROOT, threshold=args.threshold)
    print(json.dumps(result, indent=2))
    return 0 if result["originality_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
