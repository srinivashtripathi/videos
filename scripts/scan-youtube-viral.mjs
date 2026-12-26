#!/usr/bin/env node
/**
 * Scan YouTube for viral videos, rate the top 10 by velocity, engagement, and
 * A8 stickman storytelling fit, and pick the #1 unused topic.
 *
 * Uses YOUTUBE_API_KEY (YouTube Data API v3) when available, with a graceful
 * fallback to curated top-niche viral seeds if no API key is configured.
 */
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const EPISODES_DIR = path.join(ROOT, 'episodes');
const HISTORY_PATH = path.join(EPISODES_DIR, 'history.json');
const NICHES_PATH = path.join(ROOT, 'niches', 'top-niches.json');

const SEARCH_QUERIES = [
  'marvel anime fight animation',
  'cartoon character anime battle',
  'spider man vs venom anime fight',
  'ben 10 anime battle',
  'marvel vs dc anime fight',
  'samurai jack anime fight',
];

function loadJson(p, fallback = null) {
  if (!fs.existsSync(p)) return fallback;
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[argv[i].slice(2)] = argv[++i];
    } else if (argv[i].startsWith('--')) {
      args[argv[i].slice(2)] = true;
    }
  }
  return args;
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
  const storyKeywords = ['vs', 'fight', 'battle', 'anime', 'marvel', 'spider', 'iron man', 'thor', 'hulk', 'ben 10', 'cartoon', 'power', 'who wins'];
  const adaptabilityBonus = storyKeywords.reduce((acc, kw) => acc + (title.includes(kw) ? 4 : 0), 0);

  // Normalized 0..100 composite viral score
  const velocityScore = Math.min(55, Math.log10(Math.max(10, viewsPerHour)) * 11);
  const engagementScore = Math.min(25, engagementRate * 400);
  const storyScore = Math.min(20, 8 + adaptabilityBonus);
  const totalScore = Math.round((velocityScore + engagementScore + storyScore) * 10) / 10;

  return {
    ...v,
    ageHours: Math.round(ageHours * 10) / 10,
    viewsPerHour: Math.round(viewsPerHour),
    engagementRate: Math.round(engagementRate * 10000) / 100, // percent
    viralScore: totalScore,
  };
}

async function fetchYouTubePopular(apiKey, regionCode = 'US') {
  const url = new URL('https://www.googleapis.com/youtube/v3/videos');
  url.searchParams.set('part', 'snippet,statistics');
  url.searchParams.set('chart', 'mostPopular');
  url.searchParams.set('regionCode', regionCode);
  url.searchParams.set('maxResults', '25');
  url.searchParams.set('key', apiKey);

  const res = await fetch(url, { signal: AbortSignal.timeout(20000) });
  if (!res.ok) throw new Error(`YouTube mostPopular HTTP ${res.status}`);
  const data = await res.json();
  return (data.items || []).map((it) => ({
    videoId: it.id,
    title: it.snippet?.title || '',
    channelTitle: it.snippet?.channelTitle || '',
    publishedAt: it.snippet?.publishedAt || '',
    categoryId: it.snippet?.categoryId || '',
    viewCount: Number(it.statistics?.viewCount || 0),
    likeCount: Number(it.statistics?.likeCount || 0),
    commentCount: Number(it.statistics?.commentCount || 0),
    source: `mostPopular:${regionCode}`,
  }));
}

async function fetchYouTubeNicheSearch(apiKey, query) {
  const publishedAfter = new Date(Date.now() - 7 * 24 * 3600_000).toISOString();
  const sUrl = new URL('https://www.googleapis.com/youtube/v3/search');
  sUrl.searchParams.set('part', 'snippet');
  sUrl.searchParams.set('type', 'video');
  sUrl.searchParams.set('order', 'viewCount');
  sUrl.searchParams.set('publishedAfter', publishedAfter);
  sUrl.searchParams.set('maxResults', '8');
  sUrl.searchParams.set('q', query);
  sUrl.searchParams.set('key', apiKey);

  const sRes = await fetch(sUrl, { signal: AbortSignal.timeout(20000) });
  if (!sRes.ok) return [];
  const sData = await sRes.json();
  const ids = (sData.items || []).map((i) => i.id?.videoId).filter(Boolean);
  if (!ids.length) return [];

  const vUrl = new URL('https://www.googleapis.com/youtube/v3/videos');
  vUrl.searchParams.set('part', 'snippet,statistics');
  vUrl.searchParams.set('id', ids.join(','));
  vUrl.searchParams.set('key', apiKey);

  const vRes = await fetch(vUrl, { signal: AbortSignal.timeout(20000) });
  if (!vRes.ok) return [];
  const vData = await vRes.json();
  return (vData.items || []).map((it) => ({
    videoId: it.id,
    title: it.snippet?.title || '',
    channelTitle: it.snippet?.channelTitle || '',
    publishedAt: it.snippet?.publishedAt || '',
    categoryId: it.snippet?.categoryId || '',
    viewCount: Number(it.statistics?.viewCount || 0),
    likeCount: Number(it.statistics?.likeCount || 0),
    commentCount: Number(it.statistics?.commentCount || 0),
    source: `search:${query}`,
  }));
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const apiKey = process.env.YOUTUBE_API_KEY || '';
  const history = loadJson(HISTORY_PATH, { episodes: [] });
  const usedTopics = new Set(history.episodes.map((e) => (e.topic || '').toLowerCase()));

  let candidates = [];
  let mode = 'youtube_data_api_v3';

  if (apiKey) {
    try {
      const popular = await fetchYouTubePopular(apiKey, args.region || 'US');
      candidates.push(...popular);
      // Scan 2 rotating niche queries per run to keep quota low
      const daySlot = Math.floor(Date.now() / (12 * 3600_000));
      for (let k = 0; k < 2; k++) {
        const q = SEARCH_QUERIES[(daySlot + k) % SEARCH_QUERIES.length];
        const found = await fetchYouTubeNicheSearch(apiKey, q);
        candidates.push(...found);
      }
    } catch (err) {
      mode = `fallback_error:${err.message}`;
    }
  } else {
    mode = 'fallback_no_youtube_api_key';
  }

  // Deduplicate by videoId
  const byId = new Map();
  for (const c of candidates) {
    if (c.videoId && !byId.has(c.videoId)) byId.set(c.videoId, c);
  }

  let ranked = [...byId.values()]
    .map(scoreVideo)
    .sort((a, b) => b.viralScore - a.viralScore)
    .slice(0, 10);

  if (ranked.length === 0) {
    // Fallback to curated top-niches seeds if YOUTUBE_API_KEY is not configured
    const niches = loadJson(NICHES_PATH, { niches: [] }).niches || [];
    const fallbackSeeds = [];
    for (const n of niches) {
      for (const t of n.topicSeeds || []) {
        fallbackSeeds.push({
          videoId: null,
          title: t,
          channelTitle: n.name,
          publishedAt: new Date().toISOString(),
          viewCount: 0,
          likeCount: 0,
          commentCount: 0,
          viralScore: 80.0,
          source: `niche-seed:${n.id}`,
        });
      }
    }
    ranked = fallbackSeeds.slice(0, 10);
  }

  const picked = ranked.find((v) => !usedTopics.has((v.title || '').toLowerCase())) || ranked[0];
  const dateStr = new Date().toISOString().slice(0, 10);
  const reportPath = path.join(EPISODES_DIR, `viral-radar-${dateStr}.json`);
  fs.mkdirSync(EPISODES_DIR, { recursive: true });
  const report = {
    scannedAt: new Date().toISOString(),
    mode,
    top10: ranked,
    selectedTopic: picked?.title || '',
    selectedSourceVideoId: picked?.videoId || null,
    selectedViralScore: picked?.viralScore || 0,
  };
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2) + '\n', 'utf8');

  console.log(JSON.stringify({ reportPath, ...report }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
