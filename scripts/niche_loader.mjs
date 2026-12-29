/**
 * Tiny Node JSON helper mirroring scripts/niche_loader.py for step_a_draft_verify.mjs & physics_bake.mjs.
 */
import fs from 'node:fs';
import path from 'node:path';

const SCRIPT_DIR = path.dirname(new URL(import.meta.url).pathname);
export const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');

function readJson(filePath, fallback = null) {
  if (!fs.existsSync(filePath)) return fallback;
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

export function resolvePackId(packId, root = REPO_ROOT) {
  if (packId && String(packId).trim()) return String(packId).trim();
  const cfg = readJson(path.join(root, 'channel-config.json'), {}) || {};
  return String(cfg.active_niche_pack || 'daily_life_comedy').trim() || 'daily_life_comedy';
}

export function listNichePacks(root = REPO_ROOT) {
  const dir = path.join(root, 'niches', 'packs');
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith('.json'))
    .map((f) => f.replace(/\.json$/i, ''))
    .sort();
}

export function loadCastRegistry(root = REPO_ROOT) {
  return readJson(path.join(root, 'cast', 'characters.json'), { characters: {}, speaker_aliases: {} });
}

export function mergeCastOverrides(baseRegistry, pack) {
  const chars = JSON.parse(JSON.stringify(baseRegistry?.characters || {}));
  const overrides = pack?.cast_overrides || {};
  for (const [cid, ov] of Object.entries(overrides)) {
    if (!ov || typeof ov !== 'object') continue;
    if (!chars[cid]) {
      chars[cid] = JSON.parse(JSON.stringify(ov));
      continue;
    }
    for (const [k, v] of Object.entries(ov)) {
      if (k === 'accessories' && Array.isArray(v)) {
        const cur = Array.isArray(chars[cid].accessories) ? [...chars[cid].accessories] : [];
        for (const a of v) if (!cur.includes(a)) cur.push(a);
        chars[cid].accessories = cur;
      } else if (k === 'colors' && v && typeof v === 'object') {
        chars[cid].colors = { ...(chars[cid].colors || {}), ...v };
      } else {
        chars[cid][k] = JSON.parse(JSON.stringify(v));
      }
    }
  }
  return {
    characters: chars,
    speaker_aliases: JSON.parse(JSON.stringify(baseRegistry?.speaker_aliases || {})),
  };
}

export function loadNichePack(packId, root = REPO_ROOT) {
  const resolved = resolvePackId(packId, root);
  const packPath = path.join(root, 'niches', 'packs', `${resolved}.json`);
  if (!fs.existsSync(packPath)) {
    throw new Error(`Unknown niche pack "${resolved}". Available: ${listNichePacks(root).join(', ')}`);
  }
  const pack = readJson(packPath, {});
  const baseCast = loadCastRegistry(root);
  const mergedCast = mergeCastOverrides(baseCast, pack);
  return {
    ...pack,
    pack_id: pack.pack_id || resolved,
    categories_list: Object.keys(pack.categories || {}),
    resolved_cast: mergedCast,
  };
}
