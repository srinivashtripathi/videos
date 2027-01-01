#!/usr/bin/env node
/**
 * Domain-Rotating Endless Topic Generator for Millbrook Real-World Physics Fables.
 *
 * Tracks used IDs, domains, and principles in .cache/used_physics_principles.json
 * and strictly rotates across:
 *   thermodynamics -> fluids -> mechanics -> optics_waves -> materials_inertia
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const BANK_PATH = path.join(REPO_ROOT, 'niches', 'packs', 'physics_fable_bank.json');
const USED_PATH = path.join(REPO_ROOT, '.cache', 'used_physics_principles.json');
const QUEUE_PATH = path.join(REPO_ROOT, 'topics', 'queue.json');

const ROTATION = ['thermodynamics', 'fluids', 'mechanics', 'optics_waves', 'materials_inertia'];

function readJson(p, fallback) {
  if (!fs.existsSync(p)) return fallback;
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

function writeJson(p, data) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(data, null, 2) + '\n', 'utf8');
}

function loadUsed() {
  return readJson(USED_PATH, { last_domain: '', used_ids: [], used_principles: [], history: [] });
}

export function pickNextRotatedFable(preferredDomain = '') {
  const bank = readJson(BANK_PATH, { fables: [] });
  const fables = Array.isArray(bank.fables) ? bank.fables : [];
  const used = loadUsed();
  const usedSet = new Set(used.used_ids || []);

  const lastIdx = ROTATION.indexOf(String(used.last_domain || ''));
  const orderedDomains = preferredDomain && ROTATION.includes(preferredDomain)
    ? [preferredDomain, ...ROTATION.filter((d) => d !== preferredDomain)]
    : Array.from({ length: ROTATION.length }, (_, i) => ROTATION[(lastIdx + 1 + i) % ROTATION.length]);

  for (const dom of orderedDomains) {
    const unused = fables.filter((f) => f.domain === dom && !usedSet.has(f.id));
    if (unused.length > 0) return unused[0];
  }
  // If all 30 have been used, restart cleanly on the next rotated domain!
  const nextDom = orderedDomains[0];
  return fables.find((f) => f.domain === nextDom) || fables[0] || null;
}

export function recordUsedFable(fable) {
  if (!fable?.id) return;
  const used = loadUsed();
  const ids = new Set(used.used_ids || []);
  ids.add(fable.id);
  const principles = new Set(used.used_principles || []);
  if (fable.real_principle) principles.add(fable.real_principle);
  const nextDoc = {
    last_domain: fable.domain || used.last_domain || '',
    used_ids: [...ids],
    used_principles: [...principles],
    history: [
      ...(used.history || []).slice(-60),
      { id: fable.id, domain: fable.domain, title: fable.title, used_at: new Date().toISOString() },
    ],
  };
  writeJson(USED_PATH, nextDoc);
}

function main() {
  const args = process.argv.slice(2);
  const bank = readJson(BANK_PATH, { fables: [] });
  const fables = Array.isArray(bank.fables) ? bank.fables : [];

  if (args.includes('--list')) {
    console.log(JSON.stringify({ total: fables.length, domains: ROTATION, items: fables.map((f) => ({ id: f.id, domain: f.domain, title: f.title, district: f.district, cutaway_mode: f.cutaway_mode })) }, null, 2));
    return;
  }

  const markIdx = args.indexOf('--mark-used');
  if (markIdx >= 0 && args[markIdx + 1]) {
    const targetId = args[markIdx + 1];
    const match = fables.find((f) => f.id === targetId);
    if (!match) {
      console.error(`Unknown fable id: ${targetId}`);
      process.exit(1);
    }
    recordUsedFable(match);
    console.log(JSON.stringify({ marked_used: match.id, domain: match.domain }));
    return;
  }

  if (args.includes('--refill')) {
    const qdoc = readJson(QUEUE_PATH, { topics: [] });
    const existing = new Set((qdoc.topics || []).map((t) => String(t.topic_id || t.video_id || '')));
    let added = 0;
    for (const f of fables) {
      if (existing.has(f.id)) continue;
      qdoc.topics.push({
        video_id: f.id,
        topic_id: f.id,
        topic: f.title,
        category: f.domain,
        physics_domain: f.domain,
        niche_pack: 'fable_twist_50s',
        style_profile: 'fable_3d_diorama',
        lang: 'en',
        hook: f.hook_action,
        source_notes: (f.sources || []).join('; '),
        real_principle: f.real_principle,
        district: f.district,
        cutaway_mode: f.cutaway_mode,
        status: 'queued',
        target_duration_sec: 50,
      });
      added++;
    }
    writeJson(QUEUE_PATH, qdoc);
    console.log(JSON.stringify({ refilled: added, total_queue: (qdoc.topics || []).length }));
    return;
  }

  const next = pickNextRotatedFable();
  console.log(JSON.stringify(next, null, 2));
}

main();
