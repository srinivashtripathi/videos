#!/usr/bin/env python3
"""
Viral YouTube Shorts SEO, Tiered Hashtags, Retention Audit & Growth Engine.

Builds high-CTR curiosity-gap titles, structured descriptions, strictly tiered
non-spammy hashtags (6-8 tags max — avoiding YouTube >15 tag penalties),
search tags (<=480 chars), pinned engagement comment, and thumbnail hook text.
"""

from __future__ import annotations

import re
from typing import Any

NICHE_HASHTAGS: dict[str, list[str]] = {
    "morning_chaos": ["#Stickman", "#Relatable", "#MorningHumor", "#ComedyShorts"],
    "kitchen_fails": ["#Stickman", "#CookingFails", "#Relatable", "#ComedyShorts"],
    "commute_struggles": ["#Stickman", "#CommuteLife", "#Relatable", "#FunnyShorts"],
    "home_chores": ["#Stickman", "#Adulting", "#Relatable", "#ComedyShorts"],
    "shopping_money": ["#Stickman", "#ShoppingHumor", "#Relatable", "#FunnyShorts"],
    "work_school_life": ["#Stickman", "#WorkHumor", "#Relatable", "#ComedyShorts"],
    "hidden_facts": ["#DidYouKnow", "#HiddenFacts", "#MindBlown"],
    "everyday_science": ["#EverydayScience", "#ScienceExplained", "#DidYouKnow"],
    "scientific_facts": ["#ScienceFacts", "#Physics", "#MindBlown"],
    "space_facts": ["#SpaceFacts", "#Astronomy", "#Universe"],
    "psychology_mind": ["#PsychologyFacts", "#BrainScience", "#MindBlown"],
    "world_facts": ["#WorldFacts", "#Geography", "#Earth"],
    "ancient_civilizations": ["#AncientHistory", "#Archaeology", "#HistoryFacts"],
    "world_history": ["#WorldHistory", "#HistoryExplained", "#DidYouKnow"],
    "tech_future": ["#TechExplained", "#HowItWorks", "#FutureTech"],
    "geopolitical_facts": ["#Geopolitics", "#WorldExplained", "#Maps"],
    "dark_sarcasm": ["#DarkHumor", "#Sarcasm", "#FunnyShorts"],
    "corporate_satire": ["#CorporateHumor", "#WorkLife", "#Satire"],
    "modern_life_irony": ["#Relatable", "#ModernLife", "#Satire"],
    "social_absurdity": ["#Relatable", "#Comedy", "#Satire"],
    "existential_humor": ["#DarkHumor", "#Overthinking", "#FunnyShorts"],
}

NICHE_TAGS: dict[str, list[str]] = {
    "morning_chaos": ["stickman comedy", "morning fails", "relatable shorts", "funny stick figure"],
    "kitchen_fails": ["stickman comedy", "kitchen fails", "cooking humor", "funny animation"],
    "commute_struggles": ["stickman comedy", "commute struggles", "relatable comedy", "funny shorts"],
    "home_chores": ["stickman comedy", "daily life fails", "relatable humor", "stick figure animation"],
    "shopping_money": ["stickman comedy", "shopping humor", "relatable shorts", "funny animation"],
    "work_school_life": ["stickman comedy", "office humor", "school humor", "relatable shorts"],
    "hidden_facts": ["unknown facts", "hidden facts", "things you didnt know", "mind blowing facts"],
    "everyday_science": ["everyday science", "science explained", "how things work", "physics in real life"],
    "scientific_facts": ["science facts", "physics explained", "scientific discoveries", "stem explainer"],
    "space_facts": ["space facts", "astronomy shorts", "astrophysics", "universe explained"],
    "psychology_mind": ["psychology facts", "brain facts", "neuroscience", "human behavior"],
    "world_facts": ["world facts", "earth facts", "geography shorts", "nature facts"],
    "ancient_civilizations": ["ancient civilizations", "archaeology facts", "ancient engineering", "lost history"],
    "world_history": ["world history", "history explained", "historical facts", "forgotten history"],
    "tech_future": ["how technology works", "tech explained", "ai explained", "engineering shorts"],
    "geopolitical_facts": ["geopolitics explained", "global trade", "world maps", "international facts"],
}

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "under", "your",
    "you", "how", "why", "what", "when", "where", "who", "actually", "really", "every",
    "just", "about", "inside", "makes", "does", "never", "ever", "still", "than", "then",
    "they", "their", "them", "been", "were", "have", "has", "will", "would", "could",
    "should", "more", "most", "some", "many", "only", "very", "here", "there", "also",
    "literally", "stays", "slows", "down", "near", "back", "ton", "tons", "like", "make",
    "made", "things", "thing", "way", "ways", "reason", "whole", "entire",
}

PINNED_COMMENT_TEMPLATES: dict[str, str] = {
    "morning_chaos": "Be honest—how many times have you hit snooze this week? Comment your record! 😂👇",
    "kitchen_fails": "Which kitchen fail has personally victimized you the hardest? Tell us below! 😭👇",
    "commute_struggles": "Have you ever missed a bus by 2 seconds while the driver watched? Drop your story! 👇",
    "home_chores": "One-trip grocery rule: brave hero or future chiropractor visit? Vote below! 👇",
    "shopping_money": "What's the dumbest thing you bought just to unlock 'free shipping'? Confess below! 😂👇",
    "work_school_life": "Rate your worst accidental unmute / printer jam disaster from 1 to 10! 👇",
    "hidden_facts": "Which of these facts shocked you the most? Drop your guess for tomorrow's explainer below! 👇",
    "everyday_science": "Be honest—did school teach you the myth or the real answer? Comment below! 👇",
    "scientific_facts": "What everyday science mystery should we break down next? Top comment gets made into a video! 👇",
    "space_facts": "Space Question: If you had a free ticket to orbit this safely for 1 hour, would you go? YES or NO? 👇",
    "psychology_mind": "Have you experienced this yourself? Tell us what happened in the comments! 👇",
    "world_facts": "Which extreme place on Earth fascinates you the most? Comment below! 👇",
    "ancient_civilizations": "Do you think modern engineers will ever beat ancient structures that last 2,000+ years? 👇",
    "world_history": "Wild how one moment in history changed daily life today. What event should we cover next? 👇",
    "tech_future": "Does understanding how this works surprise you—or scare you a little? Comment below! 👇",
    "geopolitical_facts": "Which global chokepoint, border, or treaty should we map out next? 👇",
}


def _clean_hashtag_token(word: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", word)
    if len(cleaned) < 4 or cleaned.lower() in STOP_WORDS:
        return ""
    return f"#{cleaned[0].upper()}{cleaned[1:]}"


def optimize_title(raw_title: str, topic: str, is_short: bool = True) -> str:
    """Keep title high-CTR, front-loaded, <=68 chars (plus optional #Shorts)."""
    base = re.sub(r"\s*#shorts\b", "", str(raw_title or topic or "Relatable Stickman Comedy"), flags=re.IGNORECASE).strip()
    base = re.sub(r"\s+", " ", base)
    if len(base) > 68:
        cut = base[:68].rsplit(" ", 1)[0].rstrip(" ,;:-—")
        base = cut if len(cut) >= 24 else base[:68]
    if is_short and "#shorts" not in base.lower() and len(base) <= 60:
        return f"{base} #Shorts"
    return base


def build_tiered_hashtags(topic: str, category: str, scenes: list[dict[str, Any]], max_count: int = 7, broad_tag: str | None = "#StickmanComedy") -> list[str]:
    """
    Build a high-signal, non-spammy tiered hashtag list (strictly 6-8 tags):
      - Tier 1 (Broad Discovery): #Shorts, #StickmanComedy
      - Tier 2 (Niche Category): 2-3 curated niche tags
      - Tier 3 (Topic Long-Tail): 2-3 exact subject hashtags from title/narration
    """
    tags: list[str] = []
    seen: set[str] = set()

    def add_tag(h: str) -> None:
        key = h.lower()
        if h and h.startswith("#") and len(h) >= 4 and key not in seen and len(tags) < max_count:
            seen.add(key)
            tags.append(h)

    # Tier 1: broad
    add_tag("#Shorts")
    if broad_tag:
        add_tag(broad_tag)

    # Tier 2: niche
    for nh in NICHE_HASHTAGS.get(category, ["#FunnyShorts", "#Relatable"] if broad_tag else [])[:3]:
        add_tag(nh)

    # Tier 3: topic-specific
    blob = f"{topic} " + " ".join(str(s.get("title") or "") for s in scenes[:3])
    candidates = re.findall(r"[A-Za-z][A-Za-z0-9]{3,}", blob)
    for w in candidates:
        if len(tags) >= max_count:
            break
        add_tag(_clean_hashtag_token(w))

    # Ensure at least 6 if topic words were short
    for fallback in ("#Comedy", "#Animation", "#Relatable"):
        if len(tags) >= 6:
            break
        add_tag(fallback)

    return tags[:max_count]


def build_search_tags(topic: str, category: str, scenes: list[dict[str, Any]]) -> list[str]:
    raw: list[str] = []
    raw.extend([
        "shorts",
        "stickman comedy",
        "stick figure animation",
        "funny shorts",
        "relatable comedy",
    ])
    raw.extend(NICHE_TAGS.get(category, ["stickman animation", "comedy shorts"]))
    # Add short topic phrase
    clean_topic = re.sub(r"[^A-Za-z0-9\s]", "", topic).strip().lower()
    if clean_topic:
        raw.append(clean_topic[:55])
        topic_words = [w for w in clean_topic.split() if len(w) > 3 and w not in STOP_WORDS]
        if len(topic_words) >= 2:
            raw.append(" ".join(topic_words[:3]))
            raw.append(" ".join(topic_words[:2]) + " comedy")

    # Deduplicate and cap total character budget <=460 (YouTube limit 500)
    out: list[str] = []
    seen: set[str] = set()
    budget = 0
    for item in raw:
        t = item.strip()
        if not t or t.lower() in seen:
            continue
        if budget + len(t) + 2 > 460:
            break
        seen.add(t.lower())
        out.append(t)
        budget += len(t) + 2
    return out


def build_thumbnail_hook(topic: str, scenes: list[dict[str, Any]]) -> str:
    """Create a punchy 2-4 word giant thumbnail hook with high curiosity contrast."""
    text = str(topic or (scenes[0].get("title") if scenes else "WAIT WHAT?!"))
    text = re.sub(r"^(how|why|what|the|inside)\s+(a|an|the|your|to)?\s*", "", text, flags=re.IGNORECASE).strip()
    skip = {"that", "this", "with", "from", "into", "actually", "literally", "about", "when", "where"}
    trailing_skip = {"how", "why", "what", "the", "a", "an", "of", "on", "in", "to", "for", "and", "or", "by", "at"}
    words = [w for w in re.split(r"[^A-Za-z0-9%$°\-]+", text) if w and w.lower() not in skip]
    picked: list[str] = []
    for w in words[:4]:
        cand = " ".join(picked + [w])
        if len(cand) > 24 and picked:
            break
        picked.append(w)
    while len(picked) > 2 and picked[-1].lower() in trailing_skip:
        picked.pop()
    return (" ".join(picked) or "WAIT—WHAT?!").upper()[:24]


def score_retention(script_data: dict[str, Any]) -> dict[str, Any]:
    """Audit viral Shorts retention levers: 0-2s hook, mid-video re-hook, ending CTA."""
    scenes = script_data.get("scenes") or []
    if not scenes:
        return {"score": 0, "has_hook": False, "has_rehook": False, "has_cta": False}
    first = str(scenes[0].get("narration") or "").lower()
    mid = " ".join(str(s.get("narration") or "").lower() for s in scenes[1:-1])
    last = str(scenes[-1].get("narration") or "").lower()

    has_hook = bool(re.search(r"\b(wrong|nobody|myth|never|literally|impossible|secret|stop|imagine|second|one hour|two miles|99%|almost)\b|\d", first))
    has_rehook = bool(re.search(r"\b(but|here is|wild part|twist|even weirder|actually|turns out|meanwhile|surprisingly|instead)\b", mid))
    has_cta = bool(re.search(r"\b(subscribe|follow|comment|next|daily)\b", last))

    score = 40 + (25 if has_hook else 0) + (20 if has_rehook else 0) + (15 if has_cta else 0)
    return {
        "score": score,
        "has_hook": has_hook,
        "has_rehook": has_rehook,
        "has_cta": has_cta,
        "notes": [
            "Strong curiosity-gap hook detected" if has_hook else "Add a stronger 0-2s curiosity hook or stat in Scene 1",
            "Mid-video pattern-interrupt/re-hook present" if has_rehook else "Add a mid-video twist phrase ('Here is the wild part')",
            "Subscribe/comment CTA detected in finale" if has_cta else "Add a brief subscribe/comment loop CTA in the final scene",
        ],
    }


def build_growth_package(
    script_data: dict[str, Any],
    existing_seo: dict[str, Any] | None = None,
    aspect: str = "9:16",
    niche_pack: str | None = None,
    lang: str | None = None,
) -> dict[str, Any]:
    """Return a complete, upload-ready viral SEO & growth package (pack- and language-aware)."""
    topic = str(script_data.get("topic") or "Relatable Daily Life Fail").strip()
    category = str(script_data.get("category") or "daily_struggles").strip()
    scenes = script_data.get("scenes") or []
    seo_in = existing_seo if isinstance(existing_seo, dict) else {}
    resolved_pack_id = str(niche_pack or script_data.get("niche_pack") or "").strip()
    resolved_lang = str(lang or script_data.get("lang") or "en").strip().lower()
    if resolved_lang not in ("en", "hi", "hinglish"):
        resolved_lang = "en"

    pack_seo: dict[str, Any] = {}
    if resolved_pack_id:
        try:
            from niche_loader import load_niche_pack
            p = load_niche_pack(resolved_pack_id)
            pack_seo = dict(p.get("seo_policy") or {})
        except Exception:
            pack_seo = {}

    title = optimize_title(str(seo_in.get("title") or topic), topic, is_short=(aspect == "9:16"))

    # Merge pack/language hashtags with topic-specific long-tail tags (strictly 6-8 tags)
    lang_key = f"hashtags_{resolved_lang}"
    pack_htags = list(pack_seo.get(lang_key) or pack_seo.get("hashtags_en") or [])
    if pack_htags:
        hashtags = []
        seen_h: set[str] = set()
        # Packs that define their own hashtags own the broad tier too (no comedy default leaking in)
        for h in pack_htags + build_tiered_hashtags(topic, category, scenes, max_count=7, broad_tag=None):
            hk = h.lower()
            if h.startswith("#") and hk not in seen_h and len(hashtags) < 7:
                seen_h.add(hk)
                hashtags.append(h)
    else:
        hashtags = build_tiered_hashtags(topic, category, scenes, max_count=7)
        if resolved_lang == "hi" and "#hindicomedy" not in {h.lower() for h in hashtags} and len(hashtags) < 8:
            hashtags.append("#hindicomedy")
        elif resolved_lang == "hinglish" and "#hinglish" not in {h.lower() for h in hashtags} and len(hashtags) < 8:
            hashtags.append("#hinglish")

    base_tags = list(pack_seo.get("tags") or []) + build_search_tags(topic, category, scenes)
    tags: list[str] = []
    seen_t: set[str] = set()
    budget = 0
    for item in base_tags:
        t = str(item).strip()
        if not t or t.lower() in seen_t:
            continue
        if budget + len(t) + 2 > 460:
            break
        seen_t.add(t.lower())
        tags.append(t)
        budget += len(t) + 2

    thumbnail_hook = build_thumbnail_hook(topic, scenes)
    pack_pinned = pack_seo.get("pinned_comment")
    if isinstance(pack_pinned, dict) and pack_pinned.get(resolved_lang):
        pinned_comment = str(pack_pinned[resolved_lang])
    elif isinstance(pack_pinned, str) and pack_pinned.strip():
        pinned_comment = pack_pinned.strip()
    else:
        pinned_comment = PINNED_COMMENT_TEMPLATES.get(
            category,
            "What surprising moment should we cover next? Comment below! 👇",
        )
    retention = score_retention(script_data)

    hook_line = str(script_data.get("hook") or (scenes[0].get("narration") if scenes else topic)).strip()
    if len(hook_line) > 165:
        hook_line = hook_line[:162].rsplit(" ", 1)[0] + "..."

    bullets: list[str] = []
    sources: list[str] = []
    seen_src: set[str] = set()
    for sc in scenes[:5]:
        t_lbl = str(sc.get("title") or "").strip()
        if t_lbl:
            bullets.append(f"• {t_lbl}")
        for cit in sc.get("citations") or []:
            if isinstance(cit, dict):
                s_name = str(cit.get("source") or "").strip()
                if s_name and s_name.lower() not in seen_src:
                    seen_src.add(s_name.lower())
                    sources.append(s_name)

    cta_line = (
        "रोज़ाना मज़ेदार स्टिकमैन कॉमेडी के लिए सब्सक्राइब करें!"
        if resolved_lang == "hi"
        else "Daily relatable Hinglish/English stickman comedy ke liye SUBSCRIBE karo!"
        if resolved_lang == "hinglish"
        else f"Subscribe to {pack_seo.get('channel_label') or 'Daily Stickman Comedy'} for daily comedy Shorts!"
    )
    desc_parts = [
        hook_line,
        "",
        *bullets[:3],
        "",
        cta_line,
        "",
        " ".join(hashtags),
    ]
    description = "\n".join(desc_parts).strip()

    category_id = str(
        seo_in.get("categoryId")
        or ("23" if resolved_pack_id else ("28" if category in {"everyday_science", "scientific_facts", "space_facts", "tech_future"} else "25" if category == "geopolitical_facts" else "27"))
    )

    return {
        "title": title,
        "description": description,
        "hashtags": hashtags,
        "tags": tags,
        "categoryId": category_id,
        "pinned_comment": pinned_comment,
        "thumbnail_hook": thumbnail_hook,
        "retention_audit": retention,
        "niche_pack": resolved_pack_id or "daily_life_comedy",
        "lang": resolved_lang,
    }
