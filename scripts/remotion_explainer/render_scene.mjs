#!/usr/bin/env node
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { ensureBrowser, renderMedia, selectComposition } from '@remotion/renderer';

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) {
      const key = argv[i].slice(2);
      if (argv[i + 1] && !argv[i + 1].startsWith('--')) {
        args[key] = argv[++i];
      } else {
        args[key] = true;
      }
    }
  }
  return args;
}

function computeBundleFingerprint(remotionRoot) {
  const hash = crypto.createHash('sha256');
  const pkgPath = path.join(remotionRoot, 'package.json');
  if (fs.existsSync(pkgPath)) {
    hash.update(fs.readFileSync(pkgPath));
  }
  const srcDir = path.join(remotionRoot, 'src');
  if (fs.existsSync(srcDir)) {
    const files = fs.readdirSync(srcDir).sort();
    for (const f of files) {
      const fp = path.join(srcDir, f);
      if (fs.statSync(fp).isFile()) {
        hash.update(f);
        hash.update(fs.readFileSync(fp));
      }
    }
  }
  return hash.digest('hex').slice(0, 16);
}

function loadOptionalJson(inlineVal, pathVal) {
  if (inlineVal) return inlineVal;
  if (pathVal && fs.existsSync(pathVal)) {
    try {
      return JSON.parse(fs.readFileSync(pathVal, 'utf8'));
    } catch {
      return null;
    }
  }
  return null;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const scriptDir = path.dirname(fileURLToPath(import.meta.url));
  const repoRoot = path.resolve(scriptDir, '..', '..');
  const shotPath = path.resolve(args['shot-json']);
  const outMp4 = path.resolve(args['out-mp4']);
  const shot = JSON.parse(fs.readFileSync(shotPath, 'utf8'));

  const bundleDir = path.join(os.tmpdir(), 'remotion_explainer_bundle');
  const fpFile = path.join(bundleDir, '.src_fingerprint');
  const curFp = computeBundleFingerprint(scriptDir);
  const cachedFp = fs.existsSync(fpFile) ? fs.readFileSync(fpFile, 'utf8').trim() : '';
  if (!fs.existsSync(path.join(bundleDir, 'index.html')) || cachedFp !== curFp) {
    if (fs.existsSync(bundleDir)) {
      fs.rmSync(bundleDir, { recursive: true, force: true });
    }
    await bundle({
      entryPoint: path.resolve(scriptDir, 'src/index.ts'),
      outDir: bundleDir,
    });
    fs.writeFileSync(fpFile, curFp, 'utf8');
  }

  const aspect = shot.aspect_ratio || '9:16';
  const isMechanism = shot.style_profile === 'mechanism_motion' || shot.renderer_backend === 'remotion_mechanism' || Boolean(shot.mechanism);
  const fullRes = Boolean(shot.render_full_res) || isMechanism;
  const width = aspect === '9:16' ? (fullRes ? 1080 : 540) : (fullRes ? 1920 : 960);
  const height = aspect === '9:16' ? (fullRes ? 1920 : 960) : (fullRes ? 1080 : 540);
  const fps = 24;
  const durationS = Number(shot.duration_sec || 6);
  const durationInFrames = Math.max(24, Math.ceil(durationS * fps));

  const channelCfg = loadOptionalJson(null, path.join(repoRoot, 'channel-config.json')) || {};
  const castDoc = loadOptionalJson(null, path.join(repoRoot, 'cast', 'characters.json')) || {};
  const physicsTrackDoc = loadOptionalJson(shot.physics_track, shot.physics_track_path);
  const physicsEventsDoc = loadOptionalJson(shot.physics_events, shot.physics_events_path);
  const prosodyDoc = loadOptionalJson(shot.prosody, shot.prosody_path);
  const skillPlanDoc = loadOptionalJson(shot.skill_plan, shot.skill_plan_path);
  const lipsyncDoc = loadOptionalJson(shot.lipsync_tracks, shot.lipsync_tracks_path);

  const sceneStartFrameOffset = Math.max(0, Math.round(Number(shot.scene_start_sec || 0) * fps));
  let sceneLipsyncTracks = null;
  if (lipsyncDoc?.characters && typeof lipsyncDoc.characters === 'object') {
    sceneLipsyncTracks = {};
    for (const [cid, rows] of Object.entries(lipsyncDoc.characters)) {
      if (!Array.isArray(rows)) continue;
      let initialShape = 'X';
      const localRows = [];
      for (const r of rows) {
        const gf = Number(r?.frame ?? 0);
        const lf = gf - sceneStartFrameOffset;
        if (lf <= 0) {
          initialShape = String(r?.shape || 'X').toUpperCase();
        } else if (lf < durationInFrames) {
          localRows.push({ frame: lf, shape: String(r?.shape || 'X').toUpperCase(), open: Number(r?.open ?? 0) });
        }
      }
      sceneLipsyncTracks[String(cid).toLowerCase()] = [
        { frame: 0, shape: initialShape, open: initialShape === 'X' ? 0 : 0.4 },
        ...localRows,
      ];
    }
  }

  const scenePhysicsFrames = Array.isArray(shot.physics_frames)
    ? shot.physics_frames
    : physicsTrackDoc?.scenes?.[shot.scene_id]?.frames || null;
  const scenePhysicsEvents = Array.isArray(physicsEventsDoc)
    ? physicsEventsDoc.filter((e) => !e.scene_id || e.scene_id === shot.scene_id)
    : [];
  const sceneProsodyFrames = Array.isArray(shot.prosody_frames)
    ? shot.prosody_frames
    : prosodyDoc?.scenes?.[shot.scene_id] || null;

  const force2d = Boolean(shot.force_2d || args['force-2d']);
  const styleProfile = isMechanism
    ? 'mechanism_motion'
    : String(shot.style_profile || shot.comedy_blueprint?.style_profile || channelCfg.style_profile || 'rico_authentic_25d');
  const isRico25d = Boolean(shot.comedy_blueprint?.beats?.length) && (styleProfile === 'rico_authentic_25d' || shot.renderer_backend === 'rico_25d_puppet');
  const glMode = process.env.REMOTION_GL || (process.platform === 'linux' ? 'swangle' : 'angle');
  const concurrency = Math.max(1, Number(process.env.REMOTION_CONCURRENCY || 0) || Math.min(4, Math.max(1, os.cpus().length)));

  const inputProps = {
    sceneId: shot.scene_id || 'scene_1',
    title: shot.title || 'Comedy Scene',
    categoryLabel: shot.category_label || 'COMEDY',
    rigType: shot.rig_type || 'stickman_comedy',
    keyLabels: shot.key_labels || ['COMEDY'],
    cameraAngle: shot.camera_angle || 'wide_tiny_stage',
    lensMm: Number(shot.lens_mm || 35),
    durationSec: durationInFrames / fps,
    aspectRatio: aspect,
    narration: shot.narration || '',
    citations: Array.isArray(shot.citations) ? shot.citations : [],
    words: Array.isArray(shot.words) ? shot.words : [],
    customSvg: shot.custom_svg || '',
    visualBlueprint: shot.visual_blueprint || null,
    comedyBlueprint: shot.comedy_blueprint || null,
    fableCutaway: shot.fable_cutaway || null,
    mechanism: isMechanism ? (shot.mechanism || null) : null,
    physicsFrames: scenePhysicsFrames,
    physicsEvents: scenePhysicsEvents,
    prosodyFrames: sceneProsodyFrames,
    lipsyncTracks: sceneLipsyncTracks,
    skillTokens: shot.skill_tokens || skillPlanDoc?.skill_tokens || null,
    styleProfile,
    rendererBackend: isMechanism ? 'remotion_mechanism' : (styleProfile === 'fable_cutaway_2d' ? 'fable_cutaway_2d' : (isRico25d ? 'rico_25d_puppet' : (shot.renderer_backend || 'three_3d_toon'))),
    burnCaptions: Boolean(shot.burn_captions ?? channelCfg.burn_captions ?? false),
    showSubscribePill: Boolean(shot.show_subscribe_pill ?? channelCfg.show_subscribe_pill ?? false),
    watermarkText: (channelCfg.show_watermark === false || shot.show_watermark === false)
      ? ''
      : String(shot.watermark_text || channelCfg.diegetic_watermark || channelCfg.channel_handle || channelCfg.handle || '@sri1994-x5r'),
    castRegistry: castDoc.characters || null,
    force2d,
    isFinalScene: Boolean(shot.is_final_scene || shot.comedy_blueprint?.is_last_scene),
    lang: String(shot.lang || shot.comedy_blueprint?.lang || 'en'),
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
    chromiumOptions: { gl: glMode },
  });

  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  await renderMedia({
    composition,
    serveUrl: bundleDir,
    codec: 'h264',
    outputLocation: outMp4,
    inputProps,
    browserExecutable,
    chromiumOptions: { gl: glMode },
    concurrency,
  });

  const reportedBackend = isMechanism
    ? 'remotion_mechanism'
    : styleProfile === 'fable_cutaway_2d'
    ? 'fable_cutaway_2d'
    : (isRico25d ? 'rico_25d_puppet' : (shot.comedy_blueprint?.beats?.length && !force2d ? 'three_3d_toon' : (force2d ? 'canvas2d_forced' : 'remotion_threejs_webgl')));
  const meta = {
    rendered: outMp4,
    backend: reportedBackend,
    renderer_backend: reportedBackend,
    style_profile: styleProfile,
    gl: glMode,
    duration_s: Number((durationInFrames / fps).toFixed(3)),
    duration_in_frames: durationInFrames,
    beats_count: Array.isArray(shot.comedy_blueprint?.beats) ? shot.comedy_blueprint.beats.length : 0,
    physics_events_count: scenePhysicsEvents.length,
    rig_type: inputProps.rigType,
  };
  if (args['meta-out']) {
    const mp = path.resolve(args['meta-out']);
    fs.mkdirSync(path.dirname(mp), { recursive: true });
    fs.writeFileSync(mp, JSON.stringify(meta, null, 2) + '\n', 'utf8');
  }
  console.log(JSON.stringify(meta));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
