/**
 * Tiny Node JSON helper mirroring scripts/niche_loader.py for step_a_draft_verify.mjs & physics_bake.mjs.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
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
  if (pack.physics_bank_path) {
    const bankDoc = readJson(path.join(root, String(pack.physics_bank_path)), {}) || {};
    const fables = Array.isArray(bankDoc.fables) ? bankDoc.fables : [];
    pack.physics_fables = fables;
    pack.physics_domains = Array.isArray(bankDoc.domains) ? bankDoc.domains : [];
    pack.rotation_order = Array.isArray(bankDoc.rotation_order) ? bankDoc.rotation_order : [];
    if (!Array.isArray(pack.seed_topics) || pack.seed_topics.length === 0) {
      pack.seed_topics = fables.map((f) => ({
        id: f.id,
        topic_id: f.id,
        category: f.domain,
        domain: f.domain,
        title_en: f.title,
        hook: f.hook_action,
        rival_mockery: f.rival_mockery,
        real_principle: f.real_principle,
        simplified_for_story: f.simplified_for_story,
        sources: f.sources,
        district: f.district,
        time_of_day: f.time_of_day,
        cutaway_mode: f.cutaway_mode,
        cutaway_labels: f.cutaway_labels,
        protagonist_role: f.protagonist_role,
        rival_role: f.rival_role,
        ironic_ending_sign: f.ironic_ending_sign,
        story_beats: f.story_beats,
      }));
    }
  }
  const baseCast = loadCastRegistry(root);
  const mergedCast = mergeCastOverrides(baseCast, pack);
  return {
    ...pack,
    pack_id: pack.pack_id || resolved,
    categories_list: Object.keys(pack.categories || {}),
    resolved_cast: mergedCast,
  };
}
