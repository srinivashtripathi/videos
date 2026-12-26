#!/usr/bin/env python3
"""
YouTube Trend Scanning Swarm — watches viral documentary videos and learns
what makes them dynamic and engaging.

Scans YouTube Data API v3 for trending/upcoming documentary content across the
six channel categories, analyzes titles, descriptions, tags, and engagement
signals, then emits a `trend_insights.json` that Step C and Step D consume to
make videos more dynamic (camera movement, particle systems, lighting
dynamics, pacing).

Falls back to curated topics/queue.json when YOUTUBE_API_KEY is absent or the
API fails.

Outputs:
  - scripts/trend_insights.json   (learned engagement patterns + visual style cues)
  - episodes/youtube-trend-swarm-<date>.json  (full scan report)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "channel-config.json"
QUEUE_PATH = REPO_ROOT / "topics" / "queue.json"
EPISODES_DIR = REPO_ROOT / "episodes"
INSIGHTS_PATH = REPO_ROOT / "scripts" / "trend_insights.json"

ALLOWED_CATEGORIES = [
    "world_facts",
    "scientific_facts",
    "space_facts",
    "geopolitical_facts",
    "world_history",
    "ancient_civilizations",
]

CATEGORY_SEARCH_MAP: dict[str, dict[str, Any]] = {
    "world_facts": {
        "label": "World Facts",
        "queries": [
            "world geography documentary",
            "deep ocean documentary",
            "global infrastructure documentary",
            "natural wonders documentary",
        ],
        "keywords": ["ocean", "trench", "earth", "geography", "planet", "world", "natural"],
    },
    "scientific_facts": {
        "label": "Scientific Facts",
        "queries": [
            "scientific discovery documentary",
            "physics documentary explained",
            "biology extreme life documentary",
        ],
        "keywords": ["science", "physics", "biology", "discovery", "experiment", "scientist"],
    },
    "space_facts": {
        "label": "Space Facts",
        "queries": [
            "space exploration documentary",
            "james webb telescope discovery",
            "voyager interstellar documentary",
        ],
        "keywords": ["space", "galaxy", "nasa", "cosmos", "planet", "telescope", "orbit"],
    },
    "geopolitical_facts": {
        "label": "Geopolitical Facts",
        "queries": [
            "geopolitics maritime trade documentary",
            "international treaties documentary",
            "global borders documentary",
        ],
        "keywords": ["treaty", "strait", "geopolitics", "maritime", "trade", "border"],
    },
    "world_history": {
        "label": "World History",
        "queries": [
            "world history engineering documentary",
            "industrial revolution documentary",
            "ancient history documentary",
        ],
        "keywords": ["history", "century", "ancient", "revolution", "archive", "engineering"],
    },
    "ancient_civilizations": {
        "label": "Ancient Civilizations",
        "queries": [
            "ancient civilizations archaeology documentary",
            "ancient technology mechanism documentary",
            "lost cities documentary",
        ],
        "keywords": ["ancient", "archaeology", "civilization", "ruins", "bronze", "artifact"],
    },
}

# Visual/dynamic style patterns commonly found in high-retention documentary videos.
DYNAMIC_STYLE_KEYWORDS = [
    "cinematic", "drone", "aerial", "time-lapse", "timelapse", "slow motion",
    "4k", "8k", "close-up", "macro", "panning", "tracking", "dolly", "zoom",
    "atmospheric", "moody", "dramatic lighting", "volumetric", "particles",
    "dust", "fog", "mist", "rain", "snow", "embbers", "sparkle", "glow",
    "handheld", "gimbal", "stabilized", "crane", "jib", "steadicam",
]

ENGAGEMENT_TITLE_PATTERNS = [
    r"\b(secret|hidden|forgotten|lost|unknown|mystery|truth|real)\b",
    r"\b(how|why|what if|inside|behind|beyond)\b",
    r"\b(deepest|tallest|oldest|first|only|largest|smallest)\b",
    r"\b(explained|decoded|revealed|uncovered|exposed)\b",
]

EXCLUDED_NOISE_TERMS = [
    "gameplay", "fortnite", "minecraft", "roblox", "anime", "cartoon",
    "stickman", "reaction", "prank", "tiktok compilation", "shorts challenge",
    "music video", "dance", "challenge",
]


def load_json(path: Path, fallback: Any = None) -> Any:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:52]


def classify_category(title: str, default_category: str = "world_facts") -> str:
    lower = str(title or "").lower()
    best_cat = default_category
    best_hits = 0
    for cat in ALLOWED_CATEGORIES:
        hits = sum(1 for kw in CATEGORY_SEARCH_MAP[cat]["keywords"] if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def is_documentary_candidate(title: str) -> bool:
    lower = str(title or "").lower()
    if not lower:
        return False
    return not any(term in lower for term in EXCLUDED_NOISE_TERMS)


def score_video(video: dict[str, Any]) -> dict[str, Any]:
    views = int(video.get("viewCount", 0) or 0)
    likes = int(video.get("likeCount", 0) or 0)
    comments = int(video.get("commentCount", 0) or 0)
    published_at = video.get("publishedAt", "")
    try:
        published_ms = dt.datetime.fromisoformat(
            published_at.replace("Z", "+00:00")
        ).timestamp() * 1000
    except Exception:
        published_ms = dt.datetime.now(dt.timezone.utc).timestamp() * 1000 - 24 * 3600_000
    age_hours = max(1.0, (dt.datetime.now(dt.timezone.utc).timestamp() * 1000 - published_ms) / 3600_000)

    views_per_hour = views / age_hours
    engagement_rate = (likes + comments * 3) / views if views > 0 else 0.0

    title = str(video.get("title", "")).lower()
    desc = str(video.get("description", "")).lower()

    dynamic_style_hits = sum(1 for kw in DYNAMIC_STYLE_KEYWORDS if kw in title or kw in desc)
    title_pattern_hits = sum(1 for pat in ENGAGEMENT_TITLE_PATTERNS if re.search(pat, title))

    doc_keywords = [
        "documentary", "explained", "history", "science", "space", "ancient",
        "universe", "ocean", "treaty", "discovery", "how", "inside", "secret",
    ]
    category_fit = sum(1 for kw in doc_keywords if kw in title)

    velocity_score = min(55, (0 if views_per_hour <= 0 else __import__("math").log10(max(10, views_per_hour))) * 11)
    engagement_score = min(25, engagement_rate * 400)
    documentary_score = min(20, 6 + category_fit * 2.5)
    style_score = min(15, dynamic_style_hits * 2 + title_pattern_hits * 2)

    total = round((velocity_score + engagement_score + documentary_score + style_score) * 10) / 10

    return {
        **video,
        "category": video.get("category") or classify_category(video.get("title", "")),
        "ageHours": round(age_hours, 1),
        "viewsPerHour": round(views_per_hour),
        "engagementRate": round(engagement_rate * 10000) / 100,
        "dynamicStyleHits": dynamic_style_hits,
        "titlePatternHits": title_pattern_hits,
        "viralScore": total,
    }


def fetch_youtube_search(api_key: str, query: str, category_hint: str) -> list[dict[str, Any]]:
    published_after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)).isoformat()
    search_url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "part": "snippet",
        "type": "video",
        "order": "viewCount",
        "relevanceLanguage": "en",
        "publishedAfter": published_after,
        "maxResults": "8",
        "q": query,
        "key": api_key,
    }
    url = f"{search_url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    ids = [item.get("id", {}).get("videoId") for item in (data.get("items") or []) if item.get("id", {}).get("videoId")]
    if not ids:
        return []

    videos_url = "https://www.googleapis.com/youtube/v3/videos"
    v_params = {
        "part": "snippet,statistics",
        "id": ",".join(ids),
        "key": api_key,
    }
    v_url = f"{videos_url}?{urllib.parse.urlencode(v_params)}"
    v_req = urllib.request.Request(v_url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(v_req, timeout=25) as resp:
        v_data = json.loads(resp.read().decode("utf-8"))

    results: list[dict[str, Any]] = []
    for item in v_data.get("items", []):
        snippet = item.get("snippet", {})
        title = snippet.get("title", "")
        if not is_documentary_candidate(title):
            continue
        stats = item.get("statistics", {})
        results.append({
            "videoId": item.get("id"),
            "queueVideoId": f"{category_hint[:2]}-{slugify(title)}",
            "title": title,
            "category": classify_category(title, category_hint),
            "channelTitle": snippet.get("channelTitle", ""),
            "publishedAt": snippet.get("publishedAt", ""),
            "categoryId": snippet.get("categoryId", ""),
            "viewCount": int(stats.get("viewCount", 0) or 0),
            "likeCount": int(stats.get("likeCount", 0) or 0),
            "commentCount": int(stats.get("commentCount", 0) or 0),
            "description": snippet.get("description", ""),
            "tags": snippet.get("tags", []),
            "source": f"youtube_search:{category_hint}",
        })
    return results


def build_queue_fallback(filter_category: str | None, used_topics: set[str]) -> list[dict[str, Any]]:
    queue_data = load_json(QUEUE_PATH, {"topics": []})
    topics = queue_data.get("topics") if isinstance(queue_data, dict) else []
    if not isinstance(topics, list):
        topics = []

    queued = [
        t for t in topics
        if isinstance(t, dict)
        and t.get("category") in ALLOWED_CATEGORIES
        and (not filter_category or t.get("category") == filter_category)
        and (t.get("status") in (None, "", "queued"))
    ]

    by_category: dict[str, list[dict[str, Any]]] = {cat: [] for cat in ALLOWED_CATEGORIES}
    for item in queued:
        by_category[item.get("category", "world_facts")].append(item)

    interleaved: list[dict[str, Any]] = []
    round_idx = 0
    added = True
    while added:
        added = False
        for cat in ALLOWED_CATEGORIES:
            bucket = by_category.get(cat, [])
            if round_idx < len(bucket):
                interleaved.append(bucket[round_idx])
                added = True
        round_idx += 1

    mapped: list[dict[str, Any]] = []
    for idx, item in enumerate(interleaved):
        title = str(item.get("topic", ""))
        already_used = title.lower() in used_topics
        mapped.append({
            "videoId": None,
            "queueVideoId": str(item.get("video_id", slugify(title))),
            "title": title,
            "category": item.get("category", "world_facts"),
            "channelTitle": CATEGORY_SEARCH_MAP[item.get("category", "world_facts")]["label"],
            "hook": item.get("hook", ""),
            "sourceNotes": item.get("source_notes", ""),
            "targetDurationSec": int(item.get("target_duration_sec", 300)),
            "publishedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
            "viewCount": 0,
            "likeCount": 0,
            "commentCount": 0,
            "dynamicStyleHits": 0,
            "titlePatternHits": 0,
            "viralScore": round((88 - idx * 0.4 - (15 if already_used else 0)) * 10) / 10,
            "source": "topics/queue.json",
        })

    return mapped[:10] if mapped else []


def extract_style_insights(ranked: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive dynamic visual-style recommendations from top-ranked videos."""
    dynamic_hits = 0
    style_keyword_freq: dict[str, int] = {}
    camera_techniques: dict[str, int] = {}
    atmosphere_terms: dict[str, int] = {}
    pacing_terms: dict[str, int] = {}

    technique_map = {
        "drone": "aerial_drone", "aerial": "aerial_drone",
        "panning": "camera_pan", "pan": "camera_pan",
        "tracking": "camera_tracking", "track": "camera_tracking",
        "dolly": "camera_dolly", "dolly": "camera_dolly",
        "zoom": "camera_zoom", "zoom": "camera_zoom",
        "handheld": "camera_handheld", "gimbal": "camera_gimbal",
        "steadicam": "camera_steadicam", "crane": "camera_crane",
    }
    atmosphere_map = {
        "fog": "fog_mist", "mist": "fog_mist", "rain": "rain_weather",
        "snow": "snow_weather", "dust": "dust_particles", "embers": "embers_particles",
        "volumetric": "volumetric_lighting", "dramatic lighting": "dramatic_lighting",
        "glow": "practical_glow", "moody": "moody_atmosphere",
    }
    pacing_map = {
        "time-lapse": "time_lapse", "timelapse": "time_lapse",
        "slow motion": "slow_motion", "slow-motion": "slow_motion",
        "close-up": "close_up", "macro": "macro_detail",
    }

    for video in ranked:
        text = f"{video.get('title', '')} {video.get('description', '')} {' '.join(video.get('tags') or [])}".lower()
        for kw in DYNAMIC_STYLE_KEYWORDS:
            if kw in text:
                dynamic_hits += 1
                style_keyword_freq[kw] = style_keyword_freq.get(kw, 0) + 1
        for k, v in technique_map.items():
            if k in text:
                camera_techniques[v] = camera_techniques.get(v, 0) + 1
        for k, v in atmosphere_map.items():
            if k in text:
                atmosphere_terms[v] = atmosphere_terms.get(v, 0) + 1
        for k, v in pacing_map.items():
            if k in text:
                pacing_terms[v] = pacing_terms.get(v, 0) + 1

    total = max(1, len(ranked))
    return {
        "totalScanned": total,
        "dynamicStyleHitRate": round(dynamic_hits / total, 3),
        "topStyleKeywords": dict(sorted(style_keyword_freq.items(), key=lambda x: -x[1])[:12]),
        "recommendedCameraTechniques": dict(sorted(camera_techniques.items(), key=lambda x: -x[1])[:8]),
        "recommendedAtmosphere": dict(sorted(atmosphere_terms.items(), key=lambda x: -x[1])[:8]),
        "recommendedPacing": dict(sorted(pacing_terms.items(), key=lambda x: -x[1])[:8]),
        "engagementTitlePatterns": [
            "secret/unknown/truth/mystery framing",
            "how/why/what-if question framing",
            "superlatives (deepest/oldest/first/only)",
            "revealed/decoded/uncovered payoff framing",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="YouTube Trend Scanning Swarm — learn dynamic video styles from viral documentaries."
    )
    parser.add_argument("--category", help="Filter to one category (default: all six)")
    parser.add_argument("--no-report", action="store_true", help="Do not write the full scan report JSON")
    parser.add_argument("--root", default=str(REPO_ROOT), help="Workspace root directory")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    config = load_json(root / "channel-config.json", {})
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    history = load_json(root / "episodes" / "history.json", {"episodes": []})
    used_topics = {str(e.get("topic", "")).lower() for e in (history.get("episodes") or [])}

    target_categories = [args.category] if args.category else ALLOWED_CATEGORIES
    if args.category and args.category not in ALLOWED_CATEGORIES:
        print(f"Invalid --category {args.category}. Allowed: {', '.join(ALLOWED_CATEGORIES)}", flush=True)
        return 1

    candidates: list[dict[str, Any]] = []
    mode = "youtube_data_api_v3"

    if api_key:
        try:
            slot = int(dt.datetime.now(dt.timezone.utc).timestamp() // (12 * 3600))
            for cat in target_categories:
                queries = CATEGORY_SEARCH_MAP[cat]["queries"]
                query = queries[slot % len(queries)]
                found = fetch_youtube_search(api_key, query, cat)
                candidates.extend(found)
        except Exception as exc:  # noqa: BLE001
            mode = f"fallback_topics_queue_error:{exc}"
    else:
        mode = "fallback_topics_queue_no_youtube_api_key"

    by_id: dict[str, dict[str, Any]] = {}
    for c in candidates:
        vid = c.get("videoId")
        if vid and vid not in by_id:
            by_id[vid] = c

    ranked = [score_video(v) for v in by_id.values()]
    ranked.sort(key=lambda x: x.get("viralScore", 0), reverse=True)
    ranked = ranked[:10]

    if not ranked:
        if mode == "youtube_data_api_v3":
            mode = "fallback_topics_queue_empty_api_results"
        ranked = build_queue_fallback(args.category, used_topics)

    picked = next((v for v in ranked if str(v.get("title", "")).lower() not in used_topics), ranked[0] if ranked else None)
    date_str = dt.datetime.now(dt.timezone.utc).date().isoformat()
    report_path = root / "episodes" / f"youtube-trend-swarm-{date_str}.json"

    style_insights = extract_style_insights(ranked)

    report = {
        "scannedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "channelName": config.get("channelName", "Chronicle & Cosmos Documentary"),
        "mode": mode,
        "categoriesScanned": target_categories,
        "top10": ranked,
        "selectedTopic": picked.get("title", "") if picked else "",
        "selectedCategory": picked.get("category", target_categories[0]) if picked else target_categories[0],
        "selectedVideoId": picked.get("queueVideoId", "") if picked else "",
        "selectedSourceVideoId": picked.get("videoId", None) if picked else None,
        "selectedViralScore": picked.get("viralScore", 0) if picked else 0,
        "styleInsights": style_insights,
    }

    if not args.no_report:
        root.joinpath("episodes").mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Write the lightweight insights that Step C / Step D consume for dynamic rendering.
    insights = {
        "updatedAt": report["scannedAt"],
        "mode": mode,
        "styleInsights": style_insights,
        "recommendedTopic": picked.get("title", "") if picked else "",
        "recommendedCategory": picked.get("category", target_categories[0]) if picked else target_categories[0],
    }
    INSIGHTS_PATH.write_text(json.dumps(insights, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"reportPath": str(report_path) if not args.no_report else None, **insights}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
