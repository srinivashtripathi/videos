#!/usr/bin/env python3
"""
Pluggable Niche Pack Loader & Cast Override Merger.

Resolves --niche-pack <pack_id> from niches/packs/<pack_id>.json (defaulting to
channel-config.json -> active_niche_pack, fallback 'daily_life_comedy'), merges
pack-level cast_overrides cleanly onto cast/characters.json without mutating the
base registry, and exposes categories, rooms, props, preferred_cutaway_archetypes,
seo_policy, and seed_topics to Steps A, B, C, C.5, and D.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PACK_ID = "daily_life_comedy"


def _load_json(path: Path, fallback: Any = None) -> Any:
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def list_niche_packs(root: Path = REPO_ROOT) -> list[str]:
    packs_dir = root / "niches" / "packs"
    if not packs_dir.exists():
        return []
    return sorted(p.stem for p in packs_dir.glob("*.json"))


def resolve_pack_id(pack_id: str | None = None, root: Path = REPO_ROOT) -> str:
    if pack_id and str(pack_id).strip():
        return str(pack_id).strip()
    cfg = _load_json(root / "channel-config.json", {}) or {}
    return str(cfg.get("active_niche_pack") or DEFAULT_PACK_ID).strip() or DEFAULT_PACK_ID


def load_cast_registry(root: Path = REPO_ROOT) -> dict[str, Any]:
    return _load_json(root / "cast" / "characters.json", {"characters": {}, "speaker_aliases": {}}) or {
        "characters": {},
        "speaker_aliases": {},
    }


def merge_cast_overrides(base_registry: dict[str, Any], pack: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of base characters merged with pack cast_overrides (never mutates base)."""
    chars = copy.deepcopy(base_registry.get("characters") or {})
    overrides = pack.get("cast_overrides") or {}
    for cid, ov in overrides.items():
        if not isinstance(ov, dict):
            continue
        if cid not in chars:
            chars[cid] = copy.deepcopy(ov)
            continue
        for k, v in ov.items():
            if k == "accessories" and isinstance(v, list):
                merged_acc = list(chars[cid].get("accessories") or [])
                for acc in v:
                    if acc not in merged_acc:
                        merged_acc.append(acc)
                chars[cid]["accessories"] = merged_acc
            elif k == "colors" and isinstance(v, dict):
                chars[cid]["colors"] = {**(chars[cid].get("colors") or {}), **v}
            else:
                chars[cid][k] = copy.deepcopy(v)
    return {
        "characters": chars,
        "speaker_aliases": copy.deepcopy(base_registry.get("speaker_aliases") or {}),
    }


def load_niche_pack(pack_id: str | None = None, root: Path = REPO_ROOT) -> dict[str, Any]:
    resolved = resolve_pack_id(pack_id, root=root)
    pack_path = root / "niches" / "packs" / f"{resolved}.json"
    if not pack_path.exists():
        available = list_niche_packs(root)
        raise FileNotFoundError(
            f"Unknown niche pack '{resolved}' (missing {pack_path}). Available packs: {available}"
        )
    pack = _load_json(pack_path, {})
    bank_rel = pack.get("physics_bank_path")
    if bank_rel:
        bank_path = root / str(bank_rel)
        bank_doc = _load_json(bank_path, {}) or {}
        fables = list(bank_doc.get("fables") or [])
        pack["physics_fables"] = fables
        pack["physics_domains"] = list(bank_doc.get("domains") or [])
        pack["rotation_order"] = list(bank_doc.get("rotation_order") or [])
        if not pack.get("seed_topics"):
            pack["seed_topics"] = [
                {
                    "id": f["id"],
                    "topic_id": f["id"],
                    "category": f["domain"],
                    "domain": f["domain"],
                    "title_en": f["title"],
                    "hook": f["hook_action"],
                    "real_principle": f["real_principle"],
                    "simplified_for_story": f["simplified_for_story"],
                    "sources": f["sources"],
                    "district": f["district"],
                    "time_of_day": f["time_of_day"],
                    "cutaway_mode": f["cutaway_mode"],
                    "cutaway_labels": f["cutaway_labels"],
                    "protagonist_role": f["protagonist_role"],
                    "rival_role": f["rival_role"],
                    "ironic_ending_sign": f["ironic_ending_sign"],
                    "story_beats": f["story_beats"],
                }
                for f in fables
            ]
    base_cast = load_cast_registry(root=root)
    merged_cast = merge_cast_overrides(base_cast, pack)
    out = copy.deepcopy(pack)
    out["pack_id"] = out.get("pack_id") or resolved
    out["resolved_cast"] = merged_cast
    out["categories_list"] = list((out.get("categories") or {}).keys())
    return out


def infer_pack_for_category(category: str, root: Path = REPO_ROOT) -> str:
    for pid in list_niche_packs(root):
        try:
            data = _load_json(root / "niches" / "packs" / f"{pid}.json", {}) or {}
            if category in (data.get("categories") or {}):
                return pid
        except Exception:
            continue
    return resolve_pack_id(None, root=root)


def get_character_voice_profile(
    speaker: str,
    lang: str = "en",
    pack: dict[str, Any] | None = None,
    root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Resolve character profile & language-specific voice routing from cast/characters.json + pack overrides."""
    cast_doc = (pack or {}).get("resolved_cast") or load_cast_registry(root=root)
    chars = cast_doc.get("characters") or {}
    aliases = cast_doc.get("speaker_aliases") or {}
    key = str(speaker or "sam_sarcastic").strip().lower()
    char_id = aliases.get(key, key)
    char = chars.get(char_id) or chars.get("sam_sarcastic") or {}

    norm_lang = str(lang or "en").strip().lower()
    if norm_lang not in ("en", "hi", "hinglish"):
        norm_lang = "en"
    v_by_lang = char.get("voice_by_lang") or {}
    v_entry = v_by_lang.get(norm_lang) or v_by_lang.get("en") or char.get("voice") or {}

    return {
        "cast_id": char.get("cast_id") or char_id,
        "display_name": char.get("display_name") or "Sam",
        "role": char.get("role") or "Comedy Character",
        "accessories": list(char.get("accessories") or []),
        "colors": dict(char.get("colors") or {}),
        "lang": norm_lang,
        "kokoro_voice": v_entry.get("kokoro") or v_entry.get("voice_id") or "am_michael",
        "voice_blend": dict(v_entry.get("voice_blend") or char.get("voice_blend") or {}) if norm_lang == "en" else {},
        "edge_voice": v_entry.get("edge") or ("hi-IN-MadhurNeural" if norm_lang == "hi" else "en-IN-PrabhatNeural"),
        "speed": float(v_entry.get("speed") or 1.0),
        "pitch_shift_semitones": float(char.get("pitch_shift_semitones") or 0.0),
        "dsp_eq_presets": dict(char.get("dsp_eq_presets") or {}),
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Inspect pluggable niche packs & merged cast overrides.")
    parser.add_argument("--niche-pack", default=None, help="Niche pack ID")
    parser.add_argument("--list", action="store_true", help="List available niche packs")
    args = parser.parse_args()
    if args.list:
        print(json.dumps(list_niche_packs(), indent=2))
        return 0
    pack = load_niche_pack(args.niche_pack)
    print(json.dumps({
        "pack_id": pack["pack_id"],
        "display_name": pack.get("display_name"),
        "categories": pack["categories_list"],
        "rooms": pack.get("rooms"),
        "props": pack.get("props"),
        "preferred_cutaway_archetypes": pack.get("preferred_cutaway_archetypes"),
        "seed_topics_count": len(pack.get("seed_topics") or []),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
