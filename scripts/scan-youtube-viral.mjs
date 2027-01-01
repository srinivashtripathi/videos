#!/usr/bin/env node
/**
 * Scan YouTube for viral documentary videos across the 6 permitted channel categories:
 *   - world_facts (World Facts)
 *   - scientific_facts (Scientific Facts)
 *   - space_facts (Space Facts)
 *   - geopolitical_facts (Geopolitical / Political Facts)
 *   - world_history (World History)
 *   - ancient_civilizations (Ancient Civilizations)
 *
 * Uses YOUTUBE_API_KEY (YouTube Data API v3) when configured, and gracefully
 * falls back to curated topics in topics/queue.json when YOUTUBE_API_KEY is absent
 * or an API request fails.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const CONFIG_PATH = path.join(ROOT, 'channel-config.json');
const NICHES_PATH = path.join(ROOT, 'niches', 'top-niches.json');
const QUEUE_PATH = path.join(ROOT, 'topics', 'queue.json');
const EPISODES_DIR = path.join(ROOT, 'episodes');
const HISTORY_PATH = path.join(EPISODES_DIR, 'history.json');

const ALLOWED_CATEGORIES = [
  'morning_chaos',
  'kitchen_fails',
  'commute_struggles',
  'home_chores',
  'shopping_money',
  'work_school_life',
  'hidden_facts',
  'everyday_science',
  'scientific_facts',
  'space_facts',
  'psychology_mind',
  'world_facts',
  'ancient_civilizations',
  'world_history',
  'tech_future',
  'geopolitical_facts',
  'dark_sarcasm',
  'corporate_satire',
  'modern_life_irony',
  'social_absurdity',
  'existential_humor',
];

const CATEGORY_SEARCH_MAP = {
  morning_chaos: {
    label: 'Morning & Alarm Chaos',
    queries: ['stickman comedy morning routine shorts', 'relatable alarm clock animation funny'],
    keywords: ['alarm', 'snooze', 'bed', 'phone', 'shower', 'morning', 'wake up'],
  },
  kitchen_fails: {
    label: 'Kitchen & Cooking Fails',
    queries: ['stickman cooking fail animation shorts', 'dropped toast funny stick figure'],
    keywords: ['toast', 'butter', 'microwave', 'soup', 'coffee', 'spill', 'kitchen', 'spoon'],
  },
  commute_struggles: {
    label: 'Commute & Traffic Comedy',
    queries: ['stickman commute funny animation shorts', 'missing the bus funny stick figure'],
    keywords: ['bus', 'umbrella', 'rain', 'elevator', 'door', 'jog', 'commute'],
  },
  home_chores: {
    label: 'Home Chores & Roommates',
    queries: ['stickman funny chores animation shorts', 'one trip grocery bags stick figure'],
    keywords: ['grocery', 'pinky toe', 'bedsheet', 'sock', 'cables', 'laundry', 'chores'],
  },
  shopping_money: {
    label: 'Shopping & Wallet Comedy',
    queries: ['stickman shopping funny animation shorts', 'self checkout funny animation'],
    keywords: ['checkout', 'banana', 'store', 'milk', 'shipping', 'wallet', 'shopping'],
  },
  work_school_life: {
    label: 'Work, School & Daily Life',
    queries: ['stickman office school funny shorts', 'mute button fail animation funny'],
    keywords: ['mute', 'mic', 'printer', 'usb', 'chair', 'squeak', 'office', 'meeting'],
  },
  hidden_facts: {
    label: 'Unknown & Hidden Facts',
    queries: [
      'unknown facts science explained shorts',
      'mind blowing hidden facts explainer',
      'rare facts nobody knows shorts',
    ],
    keywords: ['hidden', 'unknown', 'nobody knows', 'secret', 'point nemo', 'jellyfish', 'rare', 'weird', 'mystery'],
  },
  everyday_science: {
    label: 'Everyday Science',
    queries: [
      'everyday science explained shorts',
      'why does this happen physics explainer',
      'common science myths debunked shorts',
    ],
    keywords: ['airplane', 'onion', 'sky', 'blue', 'sunset', 'microwave', 'goosebumps', 'mirror', 'everyday', 'why'],
  },
  psychology_mind: {
    label: 'Brain & Psychology',
    queries: [
      'psychology brain facts explained shorts',
      'neuroscience mind tricks explainer',
      'deja vu placebo brain explained',
    ],
    keywords: ['brain', 'deja vu', 'placebo', 'memory', 'psychology', 'neuroscience', 'sleep', 'mind', 'dopamine'],
  },
  tech_future: {
    label: 'Tech & How It Works',
    queries: [
      'how technology works explained shorts',
      'how ai llm internet works animation',
      'subsea internet cables explained',
    ],
    keywords: ['ai', 'llm', 'transformer', 'internet', 'cable', 'fiber', 'laser', 'chip', 'computer', 'tech'],
  },
  dark_sarcasm: {
    label: 'Dark Sarcasm',
    queries: [
      'dark sarcasm stickman animation shorts',
      'dark humor stick figure animation',
      'sarcastic 3d stickman sketch',
    ],
    keywords: ['sarcasm', 'dark humor', 'stickman', 'monday', 'gym', 'caffeine', 'burnout', 'irony'],
  },
  corporate_satire: {
    label: 'Corporate & Work Satire',
    queries: [
      'corporate humor stickman animation shorts',
      'office satire animated sketch',
      'workplace sarcasm animation',
    ],
    keywords: ['sync', 'meeting', 'email', 'office', 'family', 'overtime', 'pto', 'corporate', 'manager'],
  },
  modern_life_irony: {
    label: 'Modern Life & Tech Irony',
    queries: [
      'modern life irony stickman animation shorts',
      'phone addiction sarcasm animation',
      'coffee economy dark humor animation',
    ],
    keywords: ['coffee', 'latte', 'economy', 'app', 'productivity', 'algorithm', 'phone', 'dopamine'],
  },
  social_absurdity: {
    label: 'Social Absurdity',
    queries: [
      'social satire stickman animation shorts',
      'imposter syndrome dark humor animation',
    ],
    keywords: ['no worries', 'imposter', 'social', 'polite', 'synergy', 'awkward'],
  },
  existential_humor: {
    label: 'Existential Dark Humor',
    queries: [
      'existential dark humor stickman animation shorts',
      'overthinking 3am stickman animation',
    ],
    keywords: ['sleep', 'brain', '3am', 'therapist', 'existential', 'overthink', 'anxiety'],
  },
  world_facts: {
    label: 'World Facts',
    queries: [
      'world geography infrastructure facts documentary',
      'deep ocean challenger deep facts documentary',
      'global engineering marvels documentary',
    ],
    keywords: ['ocean', 'trench', 'earth', 'cable', 'arctic', 'seed vault', 'geography', 'planet', 'infrastructure', 'world'],
  },
  scientific_facts: {
    label: 'Scientific Facts',
    queries: [
      'scientific discovery physics biology documentary',
      'how atomic clocks relativity work documentary',
      'extreme biology hydrothermal vents documentary',
    ],
    keywords: ['science', 'physics', 'biology', 'relativity', 'quantum', 'radiation', 'cell', 'chemical', 'experiment', 'scientist'],
  },
  space_facts: {
    label: 'Space Facts',
    queries: [
      'james webb space telescope discovery documentary',
      'voyager interstellar space documentary',
      'saturn titan astronomy documentary',
    ],
    keywords: ['space', 'galaxy', 'jwst', 'webb', 'voyager', 'nasa', 'cosmos', 'planet', 'moon', 'telescope', 'interstellar', 'orbit'],
  },
  geopolitical_facts: {
    label: 'Geopolitical / Political Facts',
    queries: [
      'geopolitics maritime chokepoints trade documentary',
      'international treaties bretton woods documentary',
      'global borders trade routes geopolitics documentary',
    ],
    keywords: ['treaty', 'strait', 'geopolitics', 'maritime', 'trade', 'border', 'currency', 'sovereignty', 'unclos', 'conference'],
  },
  world_history: {
    label: 'World History',
    queries: [
      'world history turning points engineering documentary',
      'industrial revolution infrastructure history documentary',
      'printing press navigation history documentary',
    ],
    keywords: ['century', 'history', 'industrial', 'printing', 'navigation', 'london', 'archive', 'revolution', '1455', '1858', '1759'],
  },
  ancient_civilizations: {
    label: 'Ancient Civilizations',
    queries: [
      'ancient civilizations archaeology engineering documentary',
      'antikythera mechanism ancient technology documentary',
      'indus valley petra ancient cities documentary',
    ],
    keywords: ['ancient', 'bce', 'archaeology', 'bronze', 'antikythera', 'indus', 'mohenjo', 'petra', 'roman', 'mesopotamia', 'egypt'],
  },
};

const EXCLUDED_NOISE_TERMS = [
  'gameplay', 'fortnite', 'minecraft', 'roblox', 'anime', 'cartoon',
  'stickman', 'ghibli', 'reaction', 'prank', 'tiktok compilation', 'shorts challenge',
];

function loadJson(filePath, fallback = null) {
  if (!fs.existsSync(filePath)) return fallback;
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token.startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[token.slice(2)] = argv[++i];
    } else if (token.startsWith('--')) {
      args[token.slice(2)] = true;
    }
  }
  return args;
}

function slugify(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 52);
}

function classifyCategory(title, defaultCategory = 'world_facts') {
  const lower = String(title || '').toLowerCase();
  let bestCat = defaultCategory;
  let bestHits = 0;
  for (const cat of ALLOWED_CATEGORIES) {
    const kws = CATEGORY_SEARCH_MAP[cat].keywords;
    const hits = kws.reduce((sum, kw) => sum + (lower.includes(kw) ? 1 : 0), 0);
    if (hits > bestHits) {
      bestHits = hits;
      bestCat = cat;
    }
  }
  return bestCat;
}

function isDocumentaryCandidate(title) {
  const lower = String(title || '').toLowerCase();
  if (!lower) return false;
  return !EXCLUDED_NOISE_TERMS.some((term) => lower.includes(term));
}

function scoreVideo(v) {
  const views = Number(v.viewCount || 0);
  const likes = Number(v.likeCount || 0);
  const comments = Number(v.commentCount || 0);
  const publishedMs = v.publishedAt ? Date.parse(v.publishedAt) : Date.now() - 24 * 3600_000;
  const ageHours = Math.max(1, (Date.now() - publishedMs) / 3600_000);

  const viewsPerHour = views / ageHours;
  const engagementRate = views > 0 ? (likes + comments * 3) / views : 0;

  const title = (v.title || '').toLowerCase();
  const docKeywords = [
    'documentary', 'explained', 'history', 'science', 'space', 'ancient',
    'universe', 'ocean', 'treaty', 'discovery', 'how', 'inside', 'secret',
  ];
  const categoryFitBonus = docKeywords.reduce((acc, kw) => acc + (title.includes(kw) ? 2.5 : 0), 0);

  const velocityScore = Math.min(55, Math.log10(Math.max(10, viewsPerHour)) * 11);
  const engagementScore = Math.min(25, engagementRate * 400);
  const documentaryScore = Math.min(20, 6 + categoryFitBonus);
  const totalScore = Math.round((velocityScore + engagementScore + documentaryScore) * 10) / 10;

  return {
    ...v,
    category: v.category || classifyCategory(v.title),
    ageHours: Math.round(ageHours * 10) / 10,
    viewsPerHour: Math.round(viewsPerHour),
    engagementRate: Math.round(engagementRate * 10000) / 100,
    viralScore: totalScore,
  };
}

async function fetchYouTubeNicheSearch(apiKey, query, categoryHint) {
  const publishedAfter = new Date(Date.now() - 21 * 24 * 3600_000).toISOString();
  const sUrl = new URL('https://www.googleapis.com/youtube/v3/search');
  sUrl.searchParams.set('part', 'snippet');
  sUrl.searchParams.set('type', 'video');
  sUrl.searchParams.set('order', 'viewCount');
  sUrl.searchParams.set('relevanceLanguage', 'en');
  sUrl.searchParams.set('publishedAfter', publishedAfter);
  sUrl.searchParams.set('maxResults', '6');
  sUrl.searchParams.set('q', query);
  sUrl.searchParams.set('key', apiKey);

  const sRes = await fetch(sUrl, { signal: AbortSignal.timeout(20000) });
  if (!sRes.ok) {
    throw new Error(`YouTube search HTTP ${sRes.status}`);
  }
  const sData = await sRes.json();
  const ids = (sData.items || []).map((i) => i.id?.videoId).filter(Boolean);
  if (!ids.length) return [];

  const vUrl = new URL('https://www.googleapis.com/youtube/v3/videos');
  vUrl.searchParams.set('part', 'snippet,statistics');
  vUrl.searchParams.set('id', ids.join(','));
  vUrl.searchParams.set('key', apiKey);

  const vRes = await fetch(vUrl, { signal: AbortSignal.timeout(20000) });
  if (!vRes.ok) {
    throw new Error(`YouTube videos HTTP ${vRes.status}`);
  }
  const vData = await vRes.json();
  return (vData.items || [])
    .filter((it) => isDocumentaryCandidate(it.snippet?.title))
    .map((it) => {
      const title = it.snippet?.title || '';
      const category = classifyCategory(title, categoryHint);
      return {
        videoId: it.id,
        queueVideoId: `${category.slice(0, 2)}-${slugify(title)}`,
        title,
        category,
        channelTitle: it.snippet?.channelTitle || '',
        publishedAt: it.snippet?.publishedAt || '',
        categoryId: it.snippet?.categoryId || '',
        viewCount: Number(it.statistics?.viewCount || 0),
        likeCount: Number(it.statistics?.likeCount || 0),
        commentCount: Number(it.statistics?.commentCount || 0),
        source: `youtube_search:${categoryHint}`,
      };
    });
}

function buildQueueFallback(filterCategory, usedTopics) {
  const queueData = loadJson(QUEUE_PATH, { topics: [] });
  const topics = Array.isArray(queueData?.topics) ? queueData.topics : [];

  const queued = topics.filter((t) => {
    if (!ALLOWED_CATEGORIES.includes(t.category)) return false;
    if (filterCategory && t.category !== filterCategory) return false;
    if (t.status && t.status !== 'queued') return false;
    return true;
  });

  // Interleave categories so top10 showcases breadth across all 6 documentary categories
  const byCategory = new Map();
  for (const cat of ALLOWED_CATEGORIES) byCategory.set(cat, []);
  for (const item of queued) {
    byCategory.get(item.category)?.push(item);
  }

  const interleaved = [];
  let added = true;
  let round = 0;
  while (added) {
    added = false;
    for (const cat of ALLOWED_CATEGORIES) {
      const bucket = byCategory.get(cat) || [];
      if (round < bucket.length) {
        interleaved.push(bucket[round]);
        added = true;
      }
    }
    round++;
  }

  const mapped = interleaved.map((item, idx) => {
    const alreadyUsed = usedTopics.has((item.topic || '').toLowerCase());
    return {
      videoId: null,
      queueVideoId: item.video_id,
      title: item.topic,
      category: item.category,
      channelTitle: CATEGORY_SEARCH_MAP[item.category]?.label || item.category,
      hook: item.hook || '',
      sourceNotes: item.source_notes || '',
      targetDurationSec: Number(item.target_duration_sec || 300),
      publishedAt: new Date().toISOString(),
      viewCount: 0,
      likeCount: 0,
      commentCount: 0,
      viralScore: Math.round((88 - idx * 0.4 - (alreadyUsed ? 15 : 0)) * 10) / 10,
      source: 'topics/queue.json',
    };
  });

  if (mapped.length > 0) {
    return mapped.slice(0, 10);
  }

  // Secondary fallback to niches/top-niches.json only if topics/queue.json has no matching queued items
  const niches = loadJson(NICHES_PATH, { niches: [] })?.niches || [];
  const seeds = [];
  for (const n of niches) {
    if (!ALLOWED_CATEGORIES.includes(n.id)) continue;
    if (filterCategory && n.id !== filterCategory) continue;
    for (const t of n.topicSeeds || []) {
      seeds.push({
        videoId: null,
        queueVideoId: `${n.id.slice(0, 2)}-${slugify(t)}`,
        title: t,
        category: n.id,
        channelTitle: n.name,
        publishedAt: new Date().toISOString(),
        viewCount: 0,
        likeCount: 0,
        commentCount: 0,
        viralScore: 76.0,
        source: `niche-seed:${n.id}`,
      });
    }
  }
  return seeds.slice(0, 10);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const filterCategory = args.category || null;
  if (filterCategory && !ALLOWED_CATEGORIES.includes(filterCategory)) {
    console.error(`Invalid --category "${filterCategory}". Allowed: ${ALLOWED_CATEGORIES.join(', ')}`);
    process.exit(1);
  }

  const config = loadJson(CONFIG_PATH, {});
  const apiKey = process.env.YOUTUBE_API_KEY || '';
  const history = loadJson(HISTORY_PATH, { episodes: [] });
  const usedTopics = new Set((history.episodes || []).map((e) => String(e.topic || '').toLowerCase()));

  const targetCategories = filterCategory ? [filterCategory] : ALLOWED_CATEGORIES;
  let candidates = [];
  let mode = 'youtube_data_api_v3';

  if (apiKey) {
    try {
      const slot = Math.floor(Date.now() / (12 * 3600_000));
      for (const cat of targetCategories) {
        const queries = CATEGORY_SEARCH_MAP[cat].queries;
        const query = queries[slot % queries.length];
        const found = await fetchYouTubeNicheSearch(apiKey, query, cat);
        candidates.push(...found);
      }
    } catch (err) {
      mode = `fallback_topics_queue_error:${err.message}`;
    }
  } else {
    mode = 'fallback_topics_queue_no_youtube_api_key';
  }

  const byId = new Map();
  for (const c of candidates) {
    if (c.videoId && !byId.has(c.videoId)) byId.set(c.videoId, c);
  }

  let ranked = [...byId.values()]
    .map(scoreVideo)
    .sort((a, b) => b.viralScore - a.viralScore)
    .slice(0, 10);

  if (ranked.length === 0) {
    if (mode === 'youtube_data_api_v3') {
      mode = 'fallback_topics_queue_empty_api_results';
    }
    ranked = buildQueueFallback(filterCategory, usedTopics);
  }

  const picked = ranked.find((v) => !usedTopics.has(String(v.title || '').toLowerCase())) || ranked[0];
  const dateStr = new Date().toISOString().slice(0, 10);
  const reportPath = path.join(EPISODES_DIR, `viral-radar-${dateStr}.json`);

  const report = {
    scannedAt: new Date().toISOString(),
    channelName: config.channelName || 'Chronicle & Cosmos Documentary',
    mode,
    categoriesScanned: targetCategories,
    top10: ranked,
    selectedTopic: picked?.title || '',
    selectedCategory: picked?.category || targetCategories[0],
    selectedVideoId: picked?.queueVideoId || (picked?.title ? slugify(picked.title) : null),
    selectedSourceVideoId: picked?.videoId || null,
    selectedViralScore: picked?.viralScore || 0,
  };

  if (!args['no-report']) {
    fs.mkdirSync(EPISODES_DIR, { recursive: true });
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2) + '\n', 'utf8');
  }

  console.log(JSON.stringify({ reportPath, ...report }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
