#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execSync } from 'node:child_process';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const CONFIG_PATH = path.join(ROOT, 'channel-config.json');
const NICHES_PATH = path.join(ROOT, 'niches', 'top-niches.json');
const EPISODES_DIR = path.join(ROOT, 'episodes');
const HISTORY_PATH = path.join(EPISODES_DIR, 'history.json');

function loadJson(filePath, fallback = null) {
  if (!fs.existsSync(filePath)) return fallback;
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function saveJson(filePath, data) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2) + '\n', 'utf8');
}

function slugify(text) {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48);
}

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token.startsWith('--')) {
      const key = token.slice(2);
      const next = argv[i + 1];
      if (!next || next.startsWith('--')) {
        args[key] = true;
      } else {
        args[key] = next;
        i++;
      }
    } else {
      args._.push(token);
    }
  }
  return args;
}

function cmdStatus() {
  const config = loadJson(CONFIG_PATH);
  const niches = loadJson(NICHES_PATH)?.niches || [];
  const history = loadJson(HISTORY_PATH, { episodes: [] });

  let doctor = null;
  try {
    const out = execSync('npm run --silent doctor', {
      cwd: config.skillRuntimePath,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    doctor = JSON.parse(out);
  } catch (err) {
    doctor = { error: err.message };
  }

  console.log(JSON.stringify({
    channelName: config.channelName,
    nichesConfigured: niches.length,
    totalEpisodes: history.episodes.length,
    episodesByStatus: history.episodes.reduce((acc, ep) => {
      acc[ep.status] = (acc[ep.status] || 0) + 1;
      return acc;
    }, {}),
    runtimeDoctor: doctor,
  }, null, 2));
}

function cmdNextTopic(args) {
  const config = loadJson(CONFIG_PATH);
  const niches = loadJson(NICHES_PATH)?.niches || [];
  const history = loadJson(HISTORY_PATH, { episodes: [] });
  const usedTopics = new Set(history.episodes.map((e) => e.topic));

  let niche = args.niche
    ? niches.find((n) => n.id === args.niche)
    : null;

  if (args.niche && !niche) {
    console.error(`Unknown niche "${args.niche}". Available: ${niches.map((n) => n.id).join(', ')}`);
    process.exit(1);
  }

  if (!niche) {
    // Rotate across niches based on total episode count
    const idx = history.episodes.length % niches.length;
    niche = niches[idx];
  }

  const customTopic = typeof args.topic === 'string' ? args.topic : null;
  const topic = customTopic || niche.topicSeeds.find((t) => !usedTopics.has(t)) || niche.topicSeeds[0];
  const style = typeof args.style === 'string' ? args.style : niche.defaultStyle;
  const ratio = typeof args.ratio === 'string' ? args.ratio : config.formats.longForm.ratio;
  const isShort = ratio === '9:16';
  const durationSec = Number(args.duration) || (isShort ? config.formats.shorts.targetDurationSec : config.formats.longForm.targetDurationSec);
  const dateStr = new Date().toISOString().slice(0, 10);
  const slug = `${dateStr}_${slugify(topic)}`;
  const epDir = path.join(EPISODES_DIR, slug);

  fs.mkdirSync(epDir, { recursive: true });

  const brief = {
    id: slug,
    createdAt: new Date().toISOString(),
    nicheId: niche.id,
    nicheName: niche.name,
    topic,
    style,
    ratio,
    targetDurationSec: durationSec,
    hookFormula: niche.hookFormula,
    language: config.defaultLanguage,
    status: 'planned',
    paths: {
      episodeDir: epDir,
      rendersDir: path.join(epDir, 'renders'),
      thumbnailsDir: path.join(epDir, 'thumbnails'),
    },
  };

  fs.mkdirSync(brief.paths.rendersDir, { recursive: true });
  fs.mkdirSync(brief.paths.thumbnailsDir, { recursive: true });
  saveJson(path.join(epDir, 'brief.json'), brief);

  const promptMd = `# Daily Stickman Episode Brief: ${topic}

- **Episode ID:** \`${slug}\`
- **Niche:** ${niche.name} (\`${niche.id}\`)
- **Style:** \`${style}\`
- **Aspect Ratio:** \`${ratio}\`
- **Target Duration:** ~${durationSec}s
- **Language:** ${config.defaultLanguage}
- **Output Directory:** \`${epDir}\`

## Agent Prompt (Paste to Antigravity)

Use the \`directing-stickman-videos\` skill to produce this episode in \`${epDir}\`:
- **Topic:** ${topic}
- **Style:** ${style}
- **Ratio:** ${ratio}
- **Duration:** ~${durationSec} seconds
- **Hook idea:** ${niche.hookFormula}
- **Deliverables:**
  1. Run style/reference check for \`${style}\` at \`${ratio}\`
  2. Write the script, scene plan, and voice/sound plan
  3. Generate and verify a ~20s preview sample first
  4. Render the full MP4 with synchronized captions & SFX into \`${brief.paths.rendersDir}\`
  5. Generate a matching YouTube thumbnail (from T01-T20) + title/description/pinned-comment into \`${brief.paths.thumbnailsDir}\`
`;
  fs.writeFileSync(path.join(epDir, 'production-prompt.md'), promptMd, 'utf8');

  history.episodes.push({
    id: slug,
    createdAt: brief.createdAt,
    nicheId: niche.id,
    topic,
    style,
    ratio,
    status: 'planned',
  });
  saveJson(HISTORY_PATH, history);

  console.log(JSON.stringify({
    message: 'Created next daily episode brief',
    episodeDir: epDir,
    promptFile: path.join(epDir, 'production-prompt.md'),
    brief,
  }, null, 2));
}

function cmdList() {
  const history = loadJson(HISTORY_PATH, { episodes: [] });
  console.log(JSON.stringify(history.episodes, null, 2));
}

function cmdMark(args) {
  const history = loadJson(HISTORY_PATH, { episodes: [] });
  const ep = history.episodes.find((e) => e.id === args.episode);
  if (!ep) {
    console.error(`Episode "${args.episode}" not found.`);
    process.exit(1);
  }
  ep.status = args.status;
  ep.updatedAt = new Date().toISOString();
  saveJson(HISTORY_PATH, history);

  const briefPath = path.join(EPISODES_DIR, ep.id, 'brief.json');
  const brief = loadJson(briefPath);
  if (brief) {
    brief.status = args.status;
    brief.updatedAt = ep.updatedAt;
    saveJson(briefPath, brief);
  }
  console.log(JSON.stringify(ep, null, 2));
}

const args = parseArgs(process.argv.slice(2));
const cmd = args._[0] || 'status';

switch (cmd) {
  case 'status':
    cmdStatus();
    break;
  case 'next-topic':
    cmdNextTopic(args);
    break;
  case 'list':
    cmdList();
    break;
  case 'mark':
    cmdMark(args);
    break;
  default:
    console.error(`Unknown command: ${cmd}. Use: status | next-topic | list | mark`);
    process.exit(1);
}
