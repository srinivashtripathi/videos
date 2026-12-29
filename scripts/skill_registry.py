#!/usr/bin/env python3
"""
Phase 1: Auto-Discovering Skill Registry, Quarantine Filter & Novelty-First Router.

Scans every folder under .agents/skills/ (150+ existing and any future newly added skills),
quarantines video/diffusion model skills to safe 2D aesthetic tokens only, strips all
Claude/Anthropic references, caches a fingerprinted manifest in .cache/skills_manifest.json,
rotates skills evenly per episode via .cache/skills_usage_history.json, routes parametric
cutaway archetypes to spoken comedy beats, and audits coverage into qc_report.json.

CLI:
  python3 scripts/skill_registry.py --scan [--force]
  python3 scripts/skill_registry.py --plan-episode --video-id <id> --category <cat> --topic "<text>"
  python3 scripts/skill_registry.py --audit-qc --video-id <id>
  python3 scripts/skill_registry.py --dump-rules scripting_pacing
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
CACHE_DIR = REPO_ROOT / ".cache"
MANIFEST_PATH = CACHE_DIR / "skills_manifest.json"
USAGE_HISTORY_PATH = CACHE_DIR / "skills_usage_history.json"

CORE_SKILLS: list[str] = [
    "bloodshot",
    "animated-drawings",
    "animejs",
    "cartoon-stickman-sketch",
    "krita",
    "libresprite",
    "waifu2x",
]

QUARANTINE_PATTERNS = re.compile(
    r"(tooncrafter|animatediff|animegan|magic-animate|comfyui|diffusers|wan2|ltx-video|\bsvd\b|controlnet|torch\.cuda|safetensors)",
    re.IGNORECASE,
)

CLAUDE_PATTERNS = re.compile(
    r"\b(claude|anthropic|sonnet|opus|haiku)\b",
    re.IGNORECASE,
)

HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")

CUTAWAY_ARCHETYPES: list[str] = [
    "papercut_diorama",
    "manim_chart_gag",
    "diagram_breakdown",
    "kinetic_typographic_card",
    "split_reality_vs_expectation",
    "spotlight_hud_overlay",
]

DEFAULT_PALETTES: list[dict[str, str]] = [
    {"bg_hex": "#0F172A", "surface_hex": "#1E293B", "ink_hex": "#F8FAFC", "accent_hex": "#38BDF8", "danger_hex": "#EF4444"},
    {"bg_hex": "#FEF3C7", "surface_hex": "#FFFFFF", "ink_hex": "#0F172A", "accent_hex": "#F59E0B", "danger_hex": "#DC2626"},
    {"bg_hex": "#ECFDF5", "surface_hex": "#FFFFFF", "ink_hex": "#064E3B", "accent_hex": "#10B981", "danger_hex": "#EF4444"},
    {"bg_hex": "#1E1B4B", "surface_hex": "#312E81", "ink_hex": "#F8FAFC", "accent_hex": "#FACC15", "danger_hex": "#FB7185"},
    {"bg_hex": "#FFF1F2", "surface_hex": "#FFFFFF", "ink_hex": "#4C0519", "accent_hex": "#F43F5E", "danger_hex": "#9F1239"},
    {"bg_hex": "#111827", "surface_hex": "#1F2937", "ink_hex": "#F9FAFB", "accent_hex": "#22D3EE", "danger_hex": "#F97316"},
]

ARCHETYPE_KEYWORDS: dict[str, list[str]] = {
    "manim_chart_gag": ["math", "percent", "%", "minute", "second", "clock", "alarm", "late", "money", "$", "budget", "chart", "graph", "equation", "ratio", "stat", "odds", "probability", "time", "sleep"],
    "papercut_diorama": ["house", "room", "bed", "kitchen", "street", "bus", "rain", "store", "office", "world", "story", "paper", "card", "desk", "bag"],
    "diagram_breakdown": ["gravity", "physics", "angle", "flip", "toast", "butter", "force", "drop", "bounce", "spill", "how", "why", "system", "layer", "mechanism", "anatomy"],
    "kinetic_typographic_card": ["rule", "never", "always", "literally", "plot twist", "spoiler", "panic", "scream", "whisper", "quote", "line", "message", "text"],
    "split_reality_vs_expectation": ["plan", "expect", "reality", "brain", "promise", "actually", "versus", "vs", "instead", "confidence", "hero", "mistake", "pretend", "attempt", "five-minute"],
    "spotlight_hud_overlay": ["scan", "checkout", "warning", "alert", "error", "battery", "aura", "hp", "status", "system", "detect", "wifi", "mic", "mute", "alarm", "danger", "survival"],
}

ARCHETYPE_TRANSITIONS: dict[str, tuple[str, str]] = {
    "papercut_diorama": ("paper_flip", "iris_snap"),
    "manim_chart_gag": ("whip_pan_left", "iris_snap"),
    "diagram_breakdown": ("slide_up_pop", "whip_pan_left"),
    "kinetic_typographic_card": ("iris_snap", "slide_up_pop"),
    "split_reality_vs_expectation": ("whip_pan_left", "paper_flip"),
    "spotlight_hud_overlay": ("iris_snap", "whip_pan_left"),
}


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _stable_seed(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def _find_skill_doc(skill_dir: Path) -> Path | None:
    for name in ("SKILL.md", "skill.md", "README.md", "readme.md"):
        candidate = skill_dir / name
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def _compute_fingerprint(skills_dir: Path) -> str:
    h = hashlib.sha256()
    if not skills_dir.exists():
        return h.hexdigest()
    for entry in sorted(skills_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir():
            continue
        doc = _find_skill_doc(entry)
        if doc is not None:
            st = doc.stat()
            h.update(f"{entry.name}|{doc.name}|{int(st.st_mtime)}|{st.st_size}\n".encode("utf-8"))
        else:
            h.update(f"{entry.name}|none\n".encode("utf-8"))
    return h.hexdigest()


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, parts[2]


def _sanitize_rules(body: str, max_lines: int = 8) -> tuple[list[str], bool]:
    """Extract concise non-Claude, non-video-model actionable rule lines from a skill doc."""
    claude_stripped = False
    rules: list[str] = []
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if CLAUDE_PATTERNS.search(line):
            claude_stripped = True
            continue
        if QUARANTINE_PATTERNS.search(line):
            continue
        if line.startswith(("-", "*", "#")) or (len(line) > 25 and not line.startswith("```") and not line.startswith("http")):
            cleaned = re.sub(r"^[#*\-\d.)\s]+", "", line).strip()
            cleaned = re.sub(r"\s+", " ", cleaned)
            if 16 <= len(cleaned) <= 180:
                rules.append(cleaned)
        if len(rules) >= max_lines:
            break
    return rules, claude_stripped


def _extract_style_tokens(skill_id: str, archetype: str, body: str) -> dict[str, Any]:
    seed = _stable_seed(skill_id)
    base_pal = dict(DEFAULT_PALETTES[seed % len(DEFAULT_PALETTES)])
    found_hexes = [c.upper() for c in HEX_COLOR_RE.findall(body)]
    # Normalize 3-digit hexes and avoid pure monochrome overriding accent
    unique_hexes: list[str] = []
    for hx in found_hexes:
        if len(hx) == 4:
            hx = "#" + "".join(ch * 2 for ch in hx[1:])
        if hx not in unique_hexes:
            unique_hexes.append(hx)
    if len(unique_hexes) >= 2:
        for hx in unique_hexes:
            if hx not in ("#000000", "#FFFFFF", "#111111", "#EEEEEE"):
                base_pal["accent_hex"] = hx
                break
    return {
        **base_pal,
        "line_boil_fps": 8 if archetype in ("papercut_diorama", "diagram_breakdown", "split_reality_vs_expectation") else 4,
        "stroke_width": 3.0 if archetype != "manim_chart_gag" else 2.5,
        "paper_grain": 0.14 if archetype == "papercut_diorama" else 0.04,
        "drop_shadow_depth": 10 if archetype == "papercut_diorama" else 5,
        "spring_stiffness": 240 if archetype in ("kinetic_typographic_card", "spotlight_hud_overlay") else 180,
        "spring_damping": 18 if archetype in ("kinetic_typographic_card", "spotlight_hud_overlay") else 22,
        "style_seed": seed % 99991,
    }


def _classify_archetype(skill_id: str, description: str) -> str:
    blob = f"{skill_id} {description}".lower()
    if any(k in blob for k in ("papercut", "paper-cut", "paper-trail", "collage", "dossier", "storybook", "fable", "diorama", "lofi")):
        return "papercut_diorama"
    if any(k in blob for k in ("manim", "math", "chart", "data-card", "gold-studio", "money-news", "veritasium", "curve")):
        return "manim_chart_gag"
    if any(k in blob for k in ("split", "vs", "choice", "riddle", "survival-odds", "compare", "expectation", "parable")):
        return "split_reality_vs_expectation"
    if any(k in blob for k in ("hud", "noir", "desktop", "phone-chat", "ps1", "sim-flight", "mark-rober", "engineering", "scifi", "layer-stack")):
        return "spotlight_hud_overlay"
    if any(k in blob for k in ("kinetic", "quote", "word-edit", "launch-promo", "psa", "caption", "news-reel", "x-posts", "big-think")):
        return "kinetic_typographic_card"
    if any(k in blob for k in ("diagram", "anatomy", "isotype", "docent", "ifrit", "stick-figure", "ted-ed", "kurzgesagt", "crashcourse", "vox", "map", "explainer")):
        return "diagram_breakdown"
    return CUTAWAY_ARCHETYPES[_stable_seed(skill_id) % len(CUTAWAY_ARCHETYPES)]


def _classify_bucket(skill_id: str, text_blob: str) -> tuple[str, bool, str]:
    """Returns (bucket, video_model_blocked, execution_mode)."""
    # Check skill ID directly AND body for strong video-model markers
    id_hit = bool(QUARANTINE_PATTERNS.search(skill_id))
    body_hits = QUARANTINE_PATTERNS.findall(text_blob)
    if id_hit or (skill_id not in CORE_SKILLS and len(body_hits) >= 2 and not skill_id.startswith("explainer-")):
        return "quarantined_model", True, "tokens_only_quarantined"

    sid = skill_id.lower()
    if sid in ("video-talkcraft", "ams-captions-and-subtitles", "ams-voice-and-audio", "vertical-reels", "captions-and-subtitles") or any(
        k in sid for k in ("hook", "script", "voice", "caption", "seo", "strategy")
    ):
        return "scripting_pacing", False, "prompt_rules"

    if sid in ("bloodshot", "animated-drawings", "animejs", "motion-dev", "libresprite"):
        return "rig_physics", False, "runtime_engine"

    if sid in ("cartoon-stickman-sketch", "krita"):
        return "character_style", False, "runtime_engine"

    if sid in ("pixijs", "waifu2x", "three-best-practices", "r3f-best-practices", "ams-editing-and-export", "ams-motion-graphics") or sid.startswith("remotion-"):
        return "stage_postfx", False, "runtime_engine"

    return "cutaway_renderer", False, "parametric_cutaway"


def _extract_safe_2d_hints(skill_id: str, body: str) -> dict[str, Any]:
    blob = f"{skill_id} {body}".lower()
    return {
        "enable_smear_frames": any(k in blob for k in ("smear", "in-between", "interpolation", "squash", "toon")),
        "enable_speed_lines": any(k in blob for k in ("speed line", "anime", "motion line", "camera", "zoom", "whip", "pan")),
        "enable_cel_shading": any(k in blob for k in ("cel-shad", "cel shad", "palette", "outline", "line weight", "line-art")),
    }


def _extract_keywords(skill_id: str, description: str, archetype: str) -> list[str]:
    base = set(ARCHETYPE_KEYWORDS.get(archetype, []))
    for tok in re.findall(r"[a-z]{3,}", f"{skill_id.replace('-', ' ')} {description}".lower()):
        if tok not in ("the", "and", "for", "with", "that", "this", "from", "use", "when", "make", "makes", "video", "reel", "style", "skill", "code", "into", "your"):
            base.add(tok)
    return sorted(base)[:24]


def scan_skills(root: Path = REPO_ROOT, force: bool = False) -> dict[str, Any]:
    """Scan .agents/skills/ and write .cache/skills_manifest.json."""
    skills_dir = root / ".agents" / "skills"
    cache_dir = root / ".cache"
    manifest_path = cache_dir / "skills_manifest.json"
    cache_dir.mkdir(parents=True, exist_ok=True)

    fingerprint = _compute_fingerprint(skills_dir)
    if not force and manifest_path.exists():
        try:
            cached = json.loads(manifest_path.read_text(encoding="utf-8"))
            if cached.get("fingerprint") == fingerprint and isinstance(cached.get("skills"), list):
                return cached
        except Exception:
            pass

    skills: list[dict[str, Any]] = []
    bucket_counts: dict[str, int] = {}
    quarantined_count = 0
    claude_stripped_count = 0

    if skills_dir.exists():
        for entry in sorted(skills_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir():
                continue
            skill_id = entry.name
            doc = _find_skill_doc(entry)
            raw_text = ""
            mtime = int(entry.stat().st_mtime)
            if doc is not None:
                try:
                    raw_text = doc.read_text(encoding="utf-8", errors="ignore")[:24000]
                    mtime = int(doc.stat().st_mtime)
                except Exception:
                    raw_text = ""
            fm, body = _parse_frontmatter(raw_text)
            description = fm.get("description", "")
            # Strip Claude refs from description as well
            claude_in_desc = bool(CLAUDE_PATTERNS.search(description))
            if claude_in_desc:
                description = CLAUDE_PATTERNS.sub("", description).strip()

            bucket, blocked, exec_mode = _classify_bucket(skill_id, f"{description}\n{body[:6000]}")
            rules, claude_in_body = _sanitize_rules(body, max_lines=8)
            claude_stripped = claude_in_desc or claude_in_body
            if claude_stripped:
                claude_stripped_count += 1
            if blocked:
                quarantined_count += 1

            archetype = _classify_archetype(skill_id, description)
            tokens = _extract_style_tokens(skill_id, archetype, raw_text)
            hints = _extract_safe_2d_hints(skill_id, raw_text)
            keywords = _extract_keywords(skill_id, description, archetype)

            bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1
            skills.append({
                "skill_id": skill_id,
                "name": fm.get("name", skill_id),
                "description": description[:280],
                "bucket": bucket,
                "archetype": archetype if bucket == "cutaway_renderer" else None,
                "execution_mode": exec_mode,
                "video_model_blocked": blocked,
                "claude_references_stripped": claude_stripped,
                "has_doc": doc is not None,
                "source_mtime": mtime,
                "rules": rules,
                "style_tokens": tokens,
                "safe_2d_hints": hints,
                "keywords": keywords,
            })

    manifest = {
        "schema_version": 1,
        "scanned_at": _now_iso(),
        "fingerprint": fingerprint,
        "total_skills": len(skills),
        "bucket_counts": bucket_counts,
        "quarantined_count": quarantined_count,
        "claude_stripped_count": claude_stripped_count,
        "core_skills": CORE_SKILLS,
        "video_models_allowed": False,
        "claude_allowed": False,
        "skills": skills,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def load_usage_history(root: Path = REPO_ROOT) -> dict[str, Any]:
    path = root / ".cache" / "skills_usage_history.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("counts"), dict):
                return data
        except Exception:
            pass
    return {"updated_at": _now_iso(), "episodes_audited": [], "counts": {}}


def save_usage_history(history: dict[str, Any], root: Path = REPO_ROOT) -> None:
    path = root / ".cache" / "skills_usage_history.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    history["updated_at"] = _now_iso()
    path.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")


def get_distilled_rules(bucket: str, root: Path = REPO_ROOT, limit: int = 12) -> list[str]:
    manifest = scan_skills(root=root, force=False)
    out: list[str] = []
    for sk in manifest.get("skills", []):
        if sk.get("bucket") != bucket or sk.get("video_model_blocked"):
            continue
        for rule in sk.get("rules") or []:
            if not CLAUDE_PATTERNS.search(rule) and not QUARANTINE_PATTERNS.search(rule):
                out.append(f"[{sk['skill_id']}] {rule}")
            if len(out) >= limit:
                return out
    return out


def build_episode_skill_plan(
    video_id: str,
    category: str,
    topic_text: str,
    root: Path = REPO_ROOT,
    preferred_archetypes: list[str] | None = None,
    niche_pack: str | None = None,
) -> dict[str, Any]:
    """Select all 7 core skills + 3 novelty-rotated diverse cutaway skills for this episode."""
    manifest = scan_skills(root=root, force=False)
    history = load_usage_history(root=root)
    counts: dict[str, int] = history.get("counts") or {}

    pref_set = set(preferred_archetypes or [])
    if not pref_set and niche_pack:
        try:
            sys.path.insert(0, str(REPO_ROOT / "scripts"))
            from niche_loader import load_niche_pack
            p = load_niche_pack(niche_pack, root=root)
            pref_set = set(p.get("preferred_cutaway_archetypes") or [])
        except Exception:
            pass

    by_id = {s["skill_id"]: s for s in manifest.get("skills", [])}
    topic_words = set(re.findall(r"[a-z0-9]{3,}", f"{category} {topic_text}".lower()))

    core_selected: list[dict[str, Any]] = []
    for cid in CORE_SKILLS:
        sk = by_id.get(cid)
        if sk:
            core_selected.append({
                "skill_id": sk["skill_id"],
                "bucket": sk["bucket"],
                "execution_mode": sk["execution_mode"],
                "style_tokens": sk["style_tokens"],
            })

    # Collect safe 2D aesthetic hints from quarantined video-model skills (NEVER executed)
    quarantined_hints = {
        "enable_smear_frames": False,
        "enable_speed_lines": False,
        "enable_cel_shading": False,
        "source_skills": [],
    }
    for sk in manifest.get("skills", []):
        if sk.get("video_model_blocked"):
            h = sk.get("safe_2d_hints") or {}
            if h.get("enable_smear_frames"):
                quarantined_hints["enable_smear_frames"] = True
            if h.get("enable_speed_lines"):
                quarantined_hints["enable_speed_lines"] = True
            if h.get("enable_cel_shading"):
                quarantined_hints["enable_cel_shading"] = True
            quarantined_hints["source_skills"].append(sk["skill_id"])

    # Novelty-first cutaway rotation weighted toward niche pack preferred archetypes:
    # (usage_count ASC, preferred_arch_miss ASC, -keyword_hits ASC, -source_mtime ASC)
    candidates = [
        s for s in manifest.get("skills", [])
        if s.get("bucket") == "cutaway_renderer" and not s.get("video_model_blocked")
    ]
    scored = []
    for sk in candidates:
        u_cnt = int(counts.get(sk["skill_id"], 0))
        arch_miss = 0 if (not pref_set or sk.get("archetype") in pref_set) else 1
        kw_hits = len(topic_words.intersection(set(sk.get("keywords") or [])))
        scored.append((u_cnt, arch_miss, -kw_hits, -int(sk.get("source_mtime", 0)), sk["skill_id"], sk))
    scored.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4]))

    chosen_cutaways: list[dict[str, Any]] = []
    used_archetypes: set[str] = set()
    # First pass: distinct archetypes for visual diversity
    for _, _, _, _, _, sk in scored:
        arch = sk.get("archetype") or "diagram_breakdown"
        if arch in used_archetypes:
            continue
        used_archetypes.add(arch)
        chosen_cutaways.append({
            "skill_id": sk["skill_id"],
            "archetype": arch,
            "usage_count_before": int(counts.get(sk["skill_id"], 0)),
            "style_tokens": sk["style_tokens"],
            "keywords": sk.get("keywords") or [],
        })
        if len(chosen_cutaways) >= 3:
            break
    # Backfill if fewer than 3 unique archetypes existed
    if len(chosen_cutaways) < 3:
        already = {c["skill_id"] for c in chosen_cutaways}
        for _, _, _, _, _, sk in scored:
            if sk["skill_id"] in already:
                continue
            chosen_cutaways.append({
                "skill_id": sk["skill_id"],
                "archetype": sk.get("archetype") or "diagram_breakdown",
                "usage_count_before": int(counts.get(sk["skill_id"], 0)),
                "style_tokens": sk["style_tokens"],
                "keywords": sk.get("keywords") or [],
            })
            if len(chosen_cutaways) >= 3:
                break

    scripting_ids = [
        s["skill_id"] for s in manifest.get("skills", [])
        if s.get("bucket") == "scripting_pacing" and not s.get("video_model_blocked")
    ][:6]

    plan = {
        "video_id": video_id,
        "category": category,
        "topic": topic_text,
        "created_at": _now_iso(),
        "total_discovered_skills": manifest["total_skills"],
        "quarantined_count": manifest["quarantined_count"],
        "video_model_used": False,
        "claude_used": False,
        "core_skills": core_selected,
        "scripting_skills": scripting_ids,
        "cutaway_palette": chosen_cutaways,
        "skill_tokens": {
            "enable_smear_frames": quarantined_hints["enable_smear_frames"],
            "enable_speed_lines": quarantined_hints["enable_speed_lines"],
            "enable_cel_shading": quarantined_hints["enable_cel_shading"],
            "quarantined_token_sources": quarantined_hints["source_skills"],
            "line_boil_fps": 8,
        },
    }

    out_path = root / "shots" / video_id / "skill_plan.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return plan


def _build_default_cutaway_content(archetype: str, beat: dict[str, Any], topic_text: str) -> dict[str, Any]:
    line = str(beat.get("line_text") or topic_text or "DAILY CHAOS").strip()
    tag = str(beat.get("reaction_tag") or "OOF.").strip().upper()
    short_title = re.sub(r"[^A-Za-z0-9 &'-]+", "", str(beat.get("speech_text") or "DAILY MATH")).strip().upper()[:24] or "REALITY CHECK"

    if archetype == "manim_chart_gag":
        return {
            "headline": short_title if len(short_title) >= 4 else "MORNING MATH",
            "metric_formula": "PLAN 100% -> CHAOS 120%",
            "data_points": [
                {"label": "Confidence", "value": 94, "color_role": "muted"},
                {"label": "Skill", "value": 8, "color_role": "danger"},
                {"label": "Panic", "value": 100, "color_role": "accent"},
            ],
            "callout_badge": tag,
        }
    if archetype == "split_reality_vs_expectation":
        return {
            "headline": "PLAN VS REALITY",
            "left_title": "EXPECTATION",
            "left_body": "Smooth, calm, zero spills",
            "right_title": "REALITY",
            "right_body": line[:54],
            "callout_badge": tag,
        }
    if archetype == "diagram_breakdown":
        return {
            "headline": "PHYSICS BREAKDOWN",
            "metric_formula": "g = 9.81 m/s²",
            "data_points": [
                {"label": "Slip Angle", "value": 72, "color_role": "accent"},
                {"label": "Reaction Delay", "value": 88, "color_role": "danger"},
                {"label": "Recovery", "value": 4, "color_role": "muted"},
            ],
            "callout_badge": tag,
        }
    if archetype == "spotlight_hud_overlay":
        return {
            "headline": f"STATUS: {tag}",
            "metric_formula": "AURA: -999 | HP: 12%",
            "data_points": [
                {"label": "Dignity", "value": 6, "color_role": "danger"},
                {"label": "Witnesses", "value": 84, "color_role": "accent"},
            ],
            "callout_badge": "DETECTED",
        }
    if archetype == "papercut_diorama":
        return {
            "headline": short_title,
            "metric_formula": "LIVE SCENE CARD",
            "data_points": [
                {"label": "Chaos", "value": 91, "color_role": "danger"},
                {"label": "Relatable", "value": 99, "color_role": "accent"},
            ],
            "callout_badge": tag,
        }
    # kinetic_typographic_card
    return {
        "headline": short_title,
        "metric_formula": line[:48].upper(),
        "data_points": [],
        "callout_badge": tag,
    }


def route_cutaways_for_beats(
    all_beats: list[dict[str, Any]],
    skill_plan: dict[str, Any],
    topic_text: str,
    fps: int = 24,
) -> list[dict[str, Any]]:
    """
    Guarantee 1-4 non-adjacent parametric cutaways across the episode's spoken beats.
    Mutates beat dicts in place (setting beat['cutaway']) and returns the modified list.
    """
    palette = skill_plan.get("cutaway_palette") or []
    if not all_beats or not palette:
        return all_beats

    target_count = max(1, min(4, len(all_beats) // 3 or 1))
    # Score candidate beat indices (skip very first beat index 0 so hook stays in live action)
    scored_beats: list[tuple[int, int, dict[str, Any]]] = []
    for idx, beat in enumerate(all_beats):
        text_low = f"{beat.get('line_text', '')} {beat.get('reaction_tag', '')} {beat.get('action', '')}".lower()
        words = set(re.findall(r"[a-z0-9%$]{2,}", text_low))
        best_score = 0
        best_entry = palette[idx % len(palette)]
        for entry in palette:
            arch = entry.get("archetype") or "diagram_breakdown"
            kws = set(ARCHETYPE_KEYWORDS.get(arch, [])) | set(entry.get("keywords") or [])
            score = len(words.intersection(kws))
            if score > best_score:
                best_score = score
                best_entry = entry
        # Slight penalty for index 0 so opening frame is always the stickman room action
        if idx == 0 and len(all_beats) > 1:
            best_score -= 3
        scored_beats.append((best_score, idx, best_entry))

    scored_beats.sort(key=lambda x: (-x[0], x[1]))
    chosen_indices: list[int] = []
    chosen_map: dict[int, dict[str, Any]] = {}
    for _, idx, entry in scored_beats:
        # Enforce non-adjacent placement
        if any(abs(idx - ci) <= 1 for ci in chosen_indices):
            continue
        chosen_indices.append(idx)
        chosen_map[idx] = entry
        if len(chosen_indices) >= target_count:
            break

    # Guarantee at least 1 cutaway even for very short 2-beat tests
    if not chosen_indices:
        fallback_idx = 1 if len(all_beats) > 1 else 0
        chosen_indices.append(fallback_idx)
        chosen_map[fallback_idx] = palette[0]

    for idx in sorted(chosen_indices):
        beat = all_beats[idx]
        entry = chosen_map[idx]
        arch = entry.get("archetype") or "diagram_breakdown"
        enter_tr, exit_tr = ARCHETYPE_TRANSITIONS.get(arch, ("whip_pan_left", "iris_snap"))
        beat_dur_s = float(beat.get("duration_sec") or 2.8)
        dur_frames = max(36, min(96, int(round(beat_dur_s * fps * 0.85))))
        beat["cutaway"] = {
            "enabled": True,
            "skill_id": entry["skill_id"],
            "archetype": arch,
            "display_mode": "full_cutaway" if arch != "spotlight_hud_overlay" else "hud_overlay",
            "enter_transition": enter_tr,
            "exit_transition": exit_tr,
            "duration_frames": dur_frames,
            "content": _build_default_cutaway_content(arch, beat, topic_text),
            "style_tokens": entry.get("style_tokens") or DEFAULT_PALETTES[0],
        }
    return all_beats


def audit_and_record_qc(video_id: str, root: Path = REPO_ROOT) -> dict[str, Any]:
    """Audit skills applied during this episode, update usage history, and inject skills_coverage into qc_report.json."""
    manifest = scan_skills(root=root, force=False)
    plan_path = root / "shots" / video_id / "skill_plan.json"
    shots_path = root / "shots" / video_id / "shots.json"
    qc_path = root / "renders" / video_id / "qc_report.json"

    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.exists() else {}
    shots_doc = json.loads(shots_path.read_text(encoding="utf-8")) if shots_path.exists() else {}

    applied_ids: set[str] = set()
    for sk in plan.get("core_skills") or []:
        if sk.get("skill_id"):
            applied_ids.add(str(sk["skill_id"]))
    for sid in plan.get("scripting_skills") or []:
        applied_ids.add(str(sid))

    cutaway_skills: list[str] = []
    for shot in shots_doc.get("shots") or []:
        cb = shot.get("comedy_blueprint") or {}
        for beat in cb.get("beats") or []:
            cw = beat.get("cutaway") or {}
            if cw.get("enabled") and cw.get("skill_id"):
                sid = str(cw["skill_id"])
                applied_ids.add(sid)
                if sid not in cutaway_skills:
                    cutaway_skills.append(sid)

    # Record usage counts (idempotent per video_id)
    history = load_usage_history(root=root)
    audited_eps: list[str] = history.setdefault("episodes_audited", [])
    if video_id not in audited_eps:
        counts: dict[str, int] = history.setdefault("counts", {})
        for sid in sorted(applied_ids):
            counts[sid] = int(counts.get(sid, 0)) + 1
        audited_eps.append(video_id)
        save_usage_history(history, root=root)

    coverage = {
        "total_discovered_skills": int(manifest.get("total_skills", 0)),
        "quarantined_skills_count": int(manifest.get("quarantined_count", 0)),
        "claude_stripped_count": int(manifest.get("claude_stripped_count", 0)),
        "skills_applied_this_episode": sorted(applied_ids),
        "skills_applied_count": len(applied_ids),
        "cutaway_skills_rendered": cutaway_skills,
        "video_model_used": False,
        "claude_used": False,
        "coverage_passed": len(applied_ids) >= 5 and int(manifest.get("total_skills", 0)) > 0,
    }

    if qc_path.exists():
        qc = json.loads(qc_path.read_text(encoding="utf-8"))
        qc["skills_coverage"] = coverage
        qc_path.write_text(json.dumps(qc, indent=2) + "\n", encoding="utf-8")

    return coverage


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-discovering skill registry & novelty-first cutaway router.")
    parser.add_argument("--scan", action="store_true", help="Scan .agents/skills/ and update .cache/skills_manifest.json")
    parser.add_argument("--force", action="store_true", help="Force full rescan ignoring cached fingerprint")
    parser.add_argument("--plan-episode", action="store_true", help="Build shots/{video_id}/skill_plan.json")
    parser.add_argument("--audit-qc", action="store_true", help="Audit coverage and update qc_report.json & usage history")
    parser.add_argument("--dump-rules", help="Print sanitized distilled rules JSON array for a bucket")
    parser.add_argument("--video-id", help="Video ID for --plan-episode or --audit-qc")
    parser.add_argument("--category", default="morning_chaos", help="Category for --plan-episode")
    parser.add_argument("--topic", default="", help="Topic text for --plan-episode")
    parser.add_argument("--root", default=str(REPO_ROOT), help="Repository root path")
    args = parser.parse_args()

    root = Path(args.root).resolve()

    if args.dump_rules:
        rules = get_distilled_rules(args.dump_rules, root=root)
        print(json.dumps(rules, indent=2))
        return 0

    if args.scan or (not args.plan_episode and not args.audit_qc):
        manifest = scan_skills(root=root, force=args.force)
        print(json.dumps({
            "manifest_path": str(root / ".cache" / "skills_manifest.json"),
            "total_skills": manifest["total_skills"],
            "bucket_counts": manifest["bucket_counts"],
            "quarantined_count": manifest["quarantined_count"],
            "claude_stripped_count": manifest["claude_stripped_count"],
            "video_models_allowed": manifest["video_models_allowed"],
            "claude_allowed": manifest["claude_allowed"],
        }, indent=2))

    if args.plan_episode:
        if not args.video_id:
            print("--video-id required with --plan-episode", file=sys.stderr)
            return 1
        plan = build_episode_skill_plan(args.video_id, args.category, args.topic, root=root)
        print(json.dumps(plan, indent=2))

    if args.audit_qc:
        if not args.video_id:
            print("--video-id required with --audit-qc", file=sys.stderr)
            return 1
        cov = audit_and_record_qc(args.video_id, root=root)
        print(json.dumps(cov, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
