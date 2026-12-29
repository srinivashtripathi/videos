#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { bundle } from '@remotion/bundler';
import { ensureBrowser, renderMedia, selectComposition } from '@remotion/renderer';

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[argv[i].slice(2)] = argv[++i];
    }
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const shotPath = path.resolve(args['shot-json']);
  const outMp4 = path.resolve(args['out-mp4']);
  const shot = JSON.parse(fs.readFileSync(shotPath, 'utf8'));

  const bundleDir = path.resolve('/tmp/remotion_explainer_bundle');
  if (!fs.existsSync(path.join(bundleDir, 'index.html'))) {
    await bundle({
      entryPoint: path.resolve(path.dirname(new URL(import.meta.url).pathname), 'src/index.ts'),
      outDir: bundleDir,
    });
  }

  const aspect = shot.aspect_ratio || '9:16';
  const width = aspect === '9:16' ? 540 : 960;
  const height = aspect === '9:16' ? 960 : 540;

  const loadOptionalJson = (inlineVal, pathVal) => {
    if (inlineVal) return inlineVal;
    if (pathVal && fs.existsSync(pathVal)) {
      try {
        return JSON.parse(fs.readFileSync(pathVal, 'utf8'));
      } catch {
        return null;
      }
    }
    return null;
  };

  const physicsTrackDoc = loadOptionalJson(shot.physics_track, shot.physics_track_path);
  const physicsEventsDoc = loadOptionalJson(shot.physics_events, shot.physics_events_path);
  const prosodyDoc = loadOptionalJson(shot.prosody, shot.prosody_path);
  const skillPlanDoc = loadOptionalJson(shot.skill_plan, shot.skill_plan_path);

  const scenePhysicsFrames = Array.isArray(shot.physics_frames)
    ? shot.physics_frames
    : physicsTrackDoc?.scenes?.[shot.scene_id]?.frames || null;
  const scenePhysicsEvents = Array.isArray(physicsEventsDoc)
    ? physicsEventsDoc.filter((e) => !e.scene_id || e.scene_id === shot.scene_id)
    : [];
  const sceneProsodyFrames = Array.isArray(shot.prosody_frames)
    ? shot.prosody_frames
    : prosodyDoc?.scenes?.[shot.scene_id] || null;

  const inputProps = {
    sceneId: shot.scene_id || 'scene_1',
    title: shot.title || 'Documentary Scene',
    categoryLabel: shot.category_label || 'DOCUMENTARY',
    rigType: shot.rig_type || 'science_atom_wave',
    keyLabels: shot.key_labels || ['KEY INSIGHT'],
    cameraAngle: shot.camera_angle || 'wide establishing',
    lensMm: Number(shot.lens_mm || 35),
    durationSec: Number(shot.duration_sec || 6),
    aspectRatio: aspect,
    narration: shot.narration || '',
    citations: Array.isArray(shot.citations) ? shot.citations : [],
    words: Array.isArray(shot.words) ? shot.words : [],
    customSvg: shot.custom_svg || '',
    visualBlueprint: shot.visual_blueprint || null,
    comedyBlueprint: shot.comedy_blueprint || null,
    physicsFrames: scenePhysicsFrames,
    physicsEvents: scenePhysicsEvents,
    prosodyFrames: sceneProsodyFrames,
    skillTokens: shot.skill_tokens || skillPlanDoc?.skill_tokens || null,
    width,
    height,
  };

  const browserExecutable = process.env.REMOTION_CHROME_PATH || undefined;
  if (!browserExecutable) {
    await ensureBrowser();
  }

  const composition = await selectComposition({
    serveUrl: bundleDir,
    id: 'ExplainerScene',
    inputProps,
    browserExecutable,
    chromiumOptions: { gl: 'angle' },
  });

  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  await renderMedia({
    composition,
    serveUrl: bundleDir,
    codec: 'h264',
    outputLocation: outMp4,
    inputProps,
    browserExecutable,
    chromiumOptions: { gl: 'angle' },
    concurrency: 2,
  });

  console.log(JSON.stringify({ rendered: outMp4, backend: 'remotion_threejs_webgl', rig_type: inputProps.rigType }));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
