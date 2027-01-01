#!/usr/bin/env node
/**
 * Phase 3: Deterministic 120 Hz Headless 2D Physics Baker (Rapier2D WASM, CPU-Only).
 *
 * Reads:
 *   - shots/{video_id}/shots.json
 *   - audio/{video_id}/prosody.json (optional)
 *
 * Simulates per scene at 120 Hz (5 sub-steps per 24fps frame) with g = 9.81 m/s^2
 * (PX_PER_METER = 195), CCD enabled on fast props, static furniture colliders for all
 * 12 daily-life rooms, active-ragdoll stickmen with PD joint motors (torso/head/limbs),
 * 6-node Verlet chains (tie/cable/curtain), and breakable shatter shards + liquid droplets.
 *
 * Outputs:
 *   - shots/{video_id}/physics_track.json
 *   - shots/{video_id}/physics_events.json
 *
 * CLI:
 *   node scripts/physics_bake.mjs --video-id <id> --aspect <9:16|16:9> --fps 24
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const requireFromRemotion = createRequire(path.join(SCRIPT_DIR, 'remotion_explainer', 'package.json'));
const RAPIER = requireFromRemotion('@dimforge/rapier2d-compat');

const PX_PER_METER = 195;
const GRAVITY_MPS2 = 9.81;
const SIM_HZ = 120;
const SIM_DT = 1 / SIM_HZ;

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[argv[i].slice(2)] = argv[++i];
    }
  }
  return args;
}

const PROP_PHYSICS = {
  phone: { w: 28, h: 48, rest: 0.34, fric: 0.6, density: 1.4, mat: 'glass_phone', sfx: 'bonk', breakable: false, liquid: false },
  toast: { w: 40, h: 28, rest: 0.22, fric: 0.85, density: 0.5, mat: 'buttered_toast', sfx: 'bonk', breakable: false, liquid: false },
  coffee_mug: { w: 30, h: 32, rest: 0.42, fric: 0.5, density: 1.6, mat: 'ceramic_mug', sfx: 'clang', breakable: true, liquid: true },
  grocery_bag: { w: 46, h: 38, rest: 0.28, fric: 0.75, density: 0.9, mat: 'paper_bag', sfx: 'plastic_snap', breakable: false, liquid: false },
  grocery_bag_stack: { w: 54, h: 52, rest: 0.24, fric: 0.78, density: 1.2, mat: 'paper_bag', sfx: 'plastic_snap', breakable: false, liquid: false },
  orange_fruit: { w: 22, h: 22, rest: 0.62, fric: 0.42, density: 1.0, mat: 'orange_fruit', sfx: 'orange_bounce', breakable: false, liquid: false },
  front_stairs: { w: 68, h: 42, rest: 0.2, fric: 0.9, density: 4.0, mat: 'concrete', sfx: 'bonk', breakable: false, liquid: false },
  fries_tray: { w: 48, h: 26, rest: 0.25, fric: 0.7, density: 0.7, mat: 'paper_tray', sfx: 'pop', breakable: false, liquid: false },
  burger_box: { w: 44, h: 28, rest: 0.24, fric: 0.72, density: 0.7, mat: 'cardboard', sfx: 'pop', breakable: false, liquid: false },
  power_drill: { w: 46, h: 34, rest: 0.3, fric: 0.65, density: 2.0, mat: 'metal_tool', sfx: 'clang', breakable: false, liquid: false },
  sofa: { w: 80, h: 48, rest: 0.4, fric: 0.8, density: 3.0, mat: 'fabric', sfx: 'boing', breakable: false, liquid: false },
  frying_pan: { w: 54, h: 20, rest: 0.48, fric: 0.5, density: 2.6, mat: 'cast_iron', sfx: 'clang', breakable: false, liquid: false },
  salt_shaker: { w: 22, h: 32, rest: 0.45, fric: 0.45, density: 1.2, mat: 'glass', sfx: 'clang', breakable: true, liquid: false },
  sandwich: { w: 42, h: 24, rest: 0.22, fric: 0.8, density: 0.5, mat: 'bread', sfx: 'pop', breakable: false, liquid: false },
  hot_sauce: { w: 22, h: 40, rest: 0.42, fric: 0.5, density: 1.3, mat: 'glass_bottle', sfx: 'splash', breakable: true, liquid: true },
  umbrella: { w: 50, h: 36, rest: 0.45, fric: 0.55, density: 0.7, mat: 'fabric_umbrella', sfx: 'whoosh', breakable: false, liquid: true },
  alarm_clock: { w: 44, h: 44, rest: 0.48, fric: 0.5, density: 1.5, mat: 'metal_clock', sfx: 'clang', breakable: false, liquid: false },
  banana: { w: 44, h: 20, rest: 0.32, fric: 0.12, density: 0.6, mat: 'banana_peel', sfx: 'squeak', breakable: false, liquid: false },
  bowl: { w: 48, h: 24, rest: 0.35, fric: 0.5, density: 1.5, mat: 'ceramic_bowl', sfx: 'clang', breakable: true, liquid: true },
  laptop: { w: 52, h: 32, rest: 0.24, fric: 0.65, density: 1.9, mat: 'aluminum_laptop', sfx: 'clang', breakable: false, liquid: false },
  paper: { w: 32, h: 40, rest: 0.1, fric: 0.9, density: 0.2, mat: 'paper_sheet', sfx: 'whoosh', breakable: false, liquid: false },
  usb_cable: { w: 40, h: 18, rest: 0.35, fric: 0.6, density: 0.5, mat: 'rubber_cable', sfx: 'boing', breakable: false, liquid: false },
  coin: { w: 32, h: 32, rest: 0.68, fric: 0.35, density: 3.0, mat: 'metal_coin', sfx: 'clang', breakable: false, liquid: false },
  sock: { w: 30, h: 32, rest: 0.18, fric: 0.85, density: 0.3, mat: 'cloth_sock', sfx: 'pop', breakable: false, liquid: false },
  chair: { w: 48, h: 52, rest: 0.25, fric: 0.7, density: 2.2, mat: 'wood_chair', sfx: 'bonk', breakable: false, liquid: false },
  // Finance Satire props
  wallet: { w: 40, h: 28, rest: 0.22, fric: 0.8, density: 0.6, mat: 'leather_wallet', sfx: 'bonk', breakable: false, liquid: false },
  credit_card: { w: 44, h: 28, rest: 0.38, fric: 0.45, density: 0.4, mat: 'plastic_card', sfx: 'pop', breakable: false, liquid: false },
  chart_monitor: { w: 58, h: 42, rest: 0.28, fric: 0.65, density: 2.4, mat: 'glass_monitor', sfx: 'clang', breakable: true, liquid: false },
  briefcase: { w: 50, h: 38, rest: 0.24, fric: 0.7, density: 2.1, mat: 'leather_case', sfx: 'bonk', breakable: false, liquid: false },
  // History Roasts props
  scroll: { w: 44, h: 22, rest: 0.16, fric: 0.85, density: 0.35, mat: 'parchment_scroll', sfx: 'whoosh', breakable: false, liquid: false },
  wooden_horse: { w: 58, h: 52, rest: 0.22, fric: 0.75, density: 2.5, mat: 'wood_prop', sfx: 'bonk', breakable: false, liquid: false },
  crown: { w: 42, h: 28, rest: 0.52, fric: 0.4, density: 2.2, mat: 'metal_crown', sfx: 'clang', breakable: false, liquid: false },
  spear: { w: 62, h: 14, rest: 0.3, fric: 0.6, density: 1.4, mat: 'wood_spear', sfx: 'whoosh', breakable: false, liquid: false },
  stick: { w: 56, h: 12, rest: 0.28, fric: 0.7, density: 0.7, mat: 'wood_stick', sfx: 'bonk', breakable: false, liquid: false },
  coin_pouch: { w: 36, h: 38, rest: 0.34, fric: 0.65, density: 2.6, mat: 'metal_coins', sfx: 'clang', breakable: false, liquid: false },
  // Tech Comedy props
  server_rack: { w: 48, h: 64, rest: 0.18, fric: 0.8, density: 3.2, mat: 'metal_server', sfx: 'clang', breakable: false, liquid: false },
  fire_extinguisher: { w: 30, h: 52, rest: 0.36, fric: 0.55, density: 2.5, mat: 'metal_tank', sfx: 'clang', breakable: false, liquid: true },
};

const ROOM_FLOOR_MAT = {
  bedroom_morning: 'wood_floor',
  laundry_bedroom: 'wood_floor',
  kitchen_chaos: 'tile_floor',
  bathroom_mirror: 'wet_tile_floor',
  bus_stop_rain: 'wet_asphalt',
  street_sidewalk: 'concrete_sidewalk',
  living_room_couch: 'wood_floor',
  grocery_store: 'linoleum_floor',
  office_cubicle: 'office_carpet',
  elevator_interior: 'metal_floor',
  staircase_hall: 'stair_wood',
  coffee_shop: 'cafe_wood',
  trading_desk: 'office_carpet',
  bank_counter: 'marble_floor',
  startup_stage: 'stage_wood',
  ancient_colosseum: 'stone_arena',
  royal_throne_room: 'royal_marble',
  medieval_gate: 'cobblestone',
  observatory_hill: 'grass_stone',
  server_room: 'raised_metal_floor',
};

/** Build static furniture colliders (px coords) matching all 20 rooms in dailyComedyRooms.ts */
function getRoomFurnitureColliders(room, w, h, floorY) {
  const boxes = []; // { x, y, bw, bh, mat } center-origin
  switch (room) {
    case 'bedroom_morning':
    case 'laundry_bedroom':
      boxes.push({ x: w * 0.09 + 37, y: floorY - 36, bw: 74, bh: 72, mat: 'wood_nightstand' });
      boxes.push({ x: w * 0.56 + 114, y: floorY - 41, bw: 228, bh: 82, mat: 'soft_bed' });
      break;
    case 'kitchen_chaos':
      boxes.push({ x: w * 0.04 + w * 0.325, y: floorY - 44, bw: w * 0.65, bh: 88, mat: 'kitchen_counter' });
      boxes.push({ x: w * 0.72 + 64, y: floorY - 128, bw: 128, bh: 256, mat: 'metal_fridge' });
      break;
    case 'bathroom_mirror':
      boxes.push({ x: w * 0.22, y: floorY - 52, bw: 112, bh: 104, mat: 'porcelain_sink' });
      break;
    case 'bus_stop_rain':
      boxes.push({ x: w * 0.14 + w * 0.22, y: floorY - 54, bw: w * 0.44, bh: 16, mat: 'wood_bench' });
      break;
    case 'street_sidewalk':
      boxes.push({ x: w * 0.88, y: floorY - 26, bw: 62, bh: 52, mat: 'concrete_curb' });
      break;
    case 'living_room_couch':
      boxes.push({ x: w * 0.18 + 130, y: floorY - 38, bw: 260, bh: 76, mat: 'soft_couch' });
      boxes.push({ x: w * 0.72, y: floorY - 24, bw: 96, bh: 48, mat: 'coffee_table' });
      break;
    case 'grocery_store':
      boxes.push({ x: w * 0.72 + 50, y: floorY - 73, bw: 100, bh: 146, mat: 'checkout_kiosk' });
      break;
    case 'office_cubicle':
      boxes.push({ x: w * 0.5, y: floorY - 70, bw: w * 0.84, bh: 24, mat: 'office_desk' });
      break;
    case 'elevator_interior':
      boxes.push({ x: w * 0.14, y: floorY - 145, bw: 12, bh: 290, mat: 'elevator_wall' });
      boxes.push({ x: w * 0.86, y: floorY - 145, bw: 12, bh: 290, mat: 'elevator_wall' });
      break;
    case 'staircase_hall':
      for (let s = 0; s < 3; s++) {
        boxes.push({ x: w * 0.62 + s * 46, y: floorY - 18 - s * 22, bw: 54, bh: 24, mat: 'stair_step' });
      }
      break;
    case 'coffee_shop':
      boxes.push({ x: w * 0.18 + 130, y: floorY - 48, bw: 260, bh: 96, mat: 'cafe_counter' });
      break;
    case 'trading_desk':
      boxes.push({ x: w * 0.5, y: floorY - 68, bw: w * 0.78, bh: 22, mat: 'trading_desk' });
      break;
    case 'bank_counter':
      boxes.push({ x: w * 0.5, y: floorY - 56, bw: w * 0.74, bh: 112, mat: 'marble_counter' });
      break;
    case 'startup_stage':
      boxes.push({ x: w * 0.2, y: floorY - 42, bw: 86, bh: 84, mat: 'stage_podium' });
      break;
    case 'ancient_colosseum':
      boxes.push({ x: w * 0.14, y: floorY - 48, bw: 62, bh: 96, mat: 'stone_pillar' });
      boxes.push({ x: w * 0.86, y: floorY - 48, bw: 62, bh: 96, mat: 'stone_pillar' });
      break;
    case 'royal_throne_room':
      boxes.push({ x: w * 0.76, y: floorY - 66, bw: 110, bh: 132, mat: 'royal_throne' });
      break;
    case 'medieval_gate':
      boxes.push({ x: w * 0.12, y: floorY - 110, bw: 60, bh: 220, mat: 'stone_wall' });
      boxes.push({ x: w * 0.88, y: floorY - 110, bw: 60, bh: 220, mat: 'stone_wall' });
      break;
    case 'observatory_hill':
      boxes.push({ x: w * 0.72, y: floorY - 22, bw: 120, bh: 44, mat: 'stone_mound' });
      break;
    case 'server_room':
      boxes.push({ x: w * 0.16, y: floorY - 120, bw: 76, bh: 240, mat: 'server_rack' });
      boxes.push({ x: w * 0.84, y: floorY - 120, bw: 76, bh: 240, mat: 'server_rack' });
      break;
    default:
      break;
  }
  return boxes;
}

/** Deterministic PRNG (Mulberry32) */
function makeRng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hashSeed(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** 6-node Verlet chain simulation pinned at (ax, ay) */
function createVerletChain(ax, ay, segLen, count = 6) {
  const nodes = [];
  for (let i = 0; i < count; i++) {
    nodes.push({ x: ax, y: ay + i * segLen, ox: ax, oy: ay + i * segLen });
  }
  return { nodes, segLen };
}

function stepVerletChain(chain, ax, ay, windX, dt, floorY) {
  const { nodes, segLen } = chain;
  const g = GRAVITY_MPS2 * PX_PER_METER;
  nodes[0].x = ax;
  nodes[0].y = ay;
  for (let i = 1; i < nodes.length; i++) {
    const n = nodes[i];
    const vx = (n.x - n.ox) * 0.96;
    const vy = (n.y - n.oy) * 0.96;
    n.ox = n.x;
    n.oy = n.y;
    n.x += vx + windX * dt * dt;
    n.y += vy + g * dt * dt;
    if (n.y > floorY) n.y = floorY;
  }
  // Distance constraint relaxation (3 iterations)
  for (let it = 0; it < 3; it++) {
    nodes[0].x = ax;
    nodes[0].y = ay;
    for (let i = 0; i < nodes.length - 1; i++) {
      const a = nodes[i];
      const b = nodes[i + 1];
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const d = Math.hypot(dx, dy) || 0.001;
      const diff = (d - segLen) / d;
      if (i === 0) {
        b.x -= dx * diff;
        b.y -= dy * diff;
      } else {
        a.x += dx * diff * 0.5;
        a.y += dy * diff * 0.5;
        b.x -= dx * diff * 0.5;
        b.y -= dy * diff * 0.5;
      }
    }
  }
}

/** PD joint motor step for active-ragdoll stickman limb/torso tracking */
function pdTorque(curAngle, targetAngle, angVel, stiffness, damping) {
  let err = targetAngle - curAngle;
  while (err > Math.PI) err -= Math.PI * 2;
  while (err < -Math.PI) err += Math.PI * 2;
  return err * stiffness - angVel * damping;
}

function createActiveRagdoll(world, baseX, floorY, facing) {
  const toM = (v) => v / PX_PER_METER;
  const hipBody = world.createRigidBody(
    RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(toM(baseX), toM(floorY - 76))
      .setLinearDamping(3.8)
      .setAngularDamping(5.0),
  );
  world.createCollider(RAPIER.ColliderDesc.ball(toM(10)).setDensity(1.5).setCollisionGroups(0x00020000), hipBody);

  const torsoBody = world.createRigidBody(
    RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(toM(baseX), toM(floorY - 122))
      .setLinearDamping(3.2)
      .setAngularDamping(5.5),
  );
  world.createCollider(RAPIER.ColliderDesc.capsule(toM(24), toM(8)).setDensity(1.8).setCollisionGroups(0x00020000), torsoBody);

  const headBody = world.createRigidBody(
    RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(toM(baseX), toM(floorY - 172))
      .setLinearDamping(3.0)
      .setAngularDamping(5.5),
  );
  world.createCollider(RAPIER.ColliderDesc.ball(toM(22)).setDensity(0.8).setCollisionGroups(0x00020000), headBody);

  const hipJoint = world.createImpulseJoint(
    RAPIER.JointData.revolute({ x: 0, y: toM(-8) }, { x: 0, y: toM(34) }),
    hipBody,
    torsoBody,
    true,
  );
  const neckJoint = world.createImpulseJoint(
    RAPIER.JointData.revolute({ x: 0, y: toM(-34) }, { x: 0, y: toM(20) }),
    torsoBody,
    headBody,
    true,
  );
  return { hipBody, torsoBody, headBody, hipJoint, neckJoint, baseX, floorY, facing, staggerTimer: 0 };
}

function stepActiveRagdoll(rig, action, t, rms, isPause, dt) {
  const toM = (v) => v / PX_PER_METER;
  const isImpacted = rig.staggerTimer > 0;
  if (isImpacted) rig.staggerTimer = Math.max(0, rig.staggerTimer - dt);

  const stiffMul = isImpacted ? 0.35 : 1.0;
  let targetHipY = rig.floorY - 76 - Math.sin(t * 3.2) * 2.5;
  let targetTorsoAng = 0;

  if (action === 'sprint_miss' || action === 'awkward_jog') {
    const ph = t * (action === 'sprint_miss' ? 14 : 9);
    targetHipY = rig.floorY - 76 - Math.abs(Math.sin(ph)) * (action === 'sprint_miss' ? 18 : 9);
    targetTorsoAng = rig.facing * (action === 'sprint_miss' ? 0.24 : 0.11);
  } else if (action === 'jump_shock') {
    targetHipY = rig.floorY - 76 - Math.max(0, Math.sin(t * 4.5)) * 46;
    targetTorsoAng = -rig.facing * 0.12;
  } else if (action === 'trip_slip') {
    targetHipY = rig.floorY - 60;
    targetTorsoAng = -rig.facing * 0.42;
  } else if (action === 'facepalm_slump' || action === 'sit_scroll') {
    targetHipY = rig.floorY - 66;
    targetTorsoAng = rig.facing * 0.15;
  } else if (action === 'smash_desk' || action === 'carry_heavy_snap') {
    targetTorsoAng = rig.facing * Math.sin(t * 9) * 0.14;
  } else if (!isPause) {
    targetTorsoAng = rig.facing * rms * 0.11 * Math.sin(t * 6);
  }

  // Soft spring anchoring hip X/Y toward target stance while allowing physical recoil
  const hp = rig.hipBody.translation();
  const hv = rig.hipBody.linvel();
  const fx = (toM(rig.baseX) - hp.x) * (28 * stiffMul) - hv.x * 6.0;
  const fy = (toM(targetHipY) - hp.y) * (32 * stiffMul) - hv.y * 6.5 + 0.92 * GRAVITY_MPS2;
  rig.hipBody.applyImpulse({ x: fx * rig.hipBody.mass() * dt, y: fy * rig.hipBody.mass() * dt }, true);

  // Upright PD motor on torso + head
  const tAng = rig.torsoBody.rotation();
  const tVel = rig.torsoBody.angvel();
  const torsoTau = pdTorque(tAng, targetTorsoAng, tVel, 2.6 * stiffMul, 0.42);
  rig.torsoBody.applyTorqueImpulse(torsoTau * dt * 6, true);

  const hAng = rig.headBody.rotation();
  const hVel = rig.headBody.angvel();
  const headTarget = targetTorsoAng * 0.6 + (isPause ? 0 : rms * 0.08 * Math.sin(t * 8));
  rig.headBody.applyTorqueImpulse(pdTorque(hAng, headTarget, hVel, 1.6 * stiffMul, 0.34) * dt * 5, true);
}

function readRagdollSnapshot(rig) {
  const hp = rig.hipBody.translation();
  const tp = rig.torsoBody.translation();
  const hd = rig.headBody.translation();
  const clampedHipX = Math.max(rig.baseX - 85, Math.min(rig.baseX + 85, hp.x * PX_PER_METER));
  const clampedHipY = Math.max(rig.floorY - 190, Math.min(rig.floorY - 35, hp.y * PX_PER_METER));
  return {
    hipX: Math.round(clampedHipX * 10) / 10,
    hipY: Math.round(clampedHipY * 10) / 10,
    torsoX: Math.round(tp.x * PX_PER_METER * 10) / 10,
    torsoY: Math.round(tp.y * PX_PER_METER * 10) / 10,
    torsoAngle: Math.round(Math.max(-0.8, Math.min(0.8, rig.torsoBody.rotation())) * 1000) / 1000,
    headX: Math.round(hd.x * PX_PER_METER * 10) / 10,
    headY: Math.round(hd.y * PX_PER_METER * 10) / 10,
    headAngle: Math.round(Math.max(-0.7, Math.min(0.7, rig.headBody.rotation())) * 1000) / 1000,
    staggered: rig.staggerTimer > 0,
  };
}

function bakeScenePhysics(shot, aspect, fps, prosodySceneFrames, globalFrameOffset, rng) {
  const width = aspect === '9:16' ? 540 : 960;
  const height = aspect === '9:16' ? 960 : 540;
  const floorY = height * 0.68;
  const durationSec = Math.max(1.0, Number(shot.duration_sec || 6.0));
  const totalFrames = Math.max(1, Math.round(durationSec * fps));
  const subSteps = Math.max(1, Math.round(SIM_HZ / fps));
  const toM = (v) => v / PX_PER_METER;

  const cb = shot.comedy_blueprint || {};
  const beats = Array.isArray(cb.beats) && cb.beats.length > 0
    ? cb.beats
    : [{ beat_idx: 0, start_frac: 0, end_frac: 1, room: 'bedroom_morning', prop: 'phone', action: 'drop_bounce', has_second_char: false }];

  const framesOut = [];
  const eventsOut = [];

  let world = null;
  let eventQueue = null;
  let colliderMats = new Map();
  let propBody = null;
  let propCollider = null;
  let propMeta = PROP_PHYSICS.phone;
  let leftRig = null;
  let rightRig = null;
  let tieChain = null;
  let activeBeatIdx = -1;
  let activeRoom = '';
  let activePropName = '';
  let lastImpactFrame = -999;
  let hitstopRemain = 0;
  let shards = [];
  let droplets = [];
  let shatterDone = false;

  const buildWorldForBeat = (beat) => {
    world = new RAPIER.World({ x: 0.0, y: GRAVITY_MPS2 });
    eventQueue = new RAPIER.EventQueue(true);
    colliderMats = new Map();
    const room = beat.room || cb.primary_room || 'bedroom_morning';
    const propName = beat.prop || cb.primary_prop || 'phone';
    activeRoom = room;
    activePropName = propName;
    propMeta = PROP_PHYSICS[propName] || PROP_PHYSICS.phone;
    shards = [];
    droplets = [];
    shatterDone = false;

    // Static floor & side walls (group 1 collides ONLY with prop group 4)
    const floorBody = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(toM(width / 2), toM(floorY + 10)));
    const fc = world.createCollider(
      RAPIER.ColliderDesc.cuboid(toM(width), toM(10)).setFriction(0.7).setRestitution(0.42).setCollisionGroups(0x00010004),
      floorBody,
    );
    colliderMats.set(fc.handle, ROOM_FLOOR_MAT[room] || 'wood_floor');

    const lWall = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(toM(-10), toM(height / 2)));
    const lc = world.createCollider(RAPIER.ColliderDesc.cuboid(toM(10), toM(height)).setRestitution(0.45).setCollisionGroups(0x00010004), lWall);
    colliderMats.set(lc.handle, 'wall');
    const rWall = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(toM(width + 10), toM(height / 2)));
    const rc = world.createCollider(RAPIER.ColliderDesc.cuboid(toM(10), toM(height)).setRestitution(0.45).setCollisionGroups(0x00010004), rWall);
    colliderMats.set(rc.handle, 'wall');

    // Furniture colliders for this room
    const furn = getRoomFurnitureColliders(room, width, height, floorY);
    for (const f of furn) {
      const fb = world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(toM(f.x), toM(f.y)));
      const col = world.createCollider(
        RAPIER.ColliderDesc.cuboid(toM(f.bw / 2), toM(f.bh / 2)).setFriction(0.6).setRestitution(0.36).setCollisionGroups(0x00010004),
        fb,
      );
      colliderMats.set(col.handle, f.mat);
    }

    // Active-ragdoll actors
    const leftX = beat.has_second_char ? width * 0.28 : width * 0.42;
    const rightX = width * 0.72;
    leftRig = createActiveRagdoll(world, leftX, floorY, 1);
    rightRig = beat.has_second_char ? createActiveRagdoll(world, rightX, floorY, -1) : null;
    tieChain = createVerletChain(leftX, floorY - 140, 7, 6);

    // Dynamic rigid-body prop with CCD enabled (group 4 collides ONLY with static env group 1)
    const startX = beat.has_second_char
      ? width * 0.46
      : beat.action === 'scroll_drop_on_face'
        ? leftX + 28
        : width * 0.56;
    const startY = beat.action === 'scroll_drop_on_face' ? floorY - 295 : floorY - 245;
    const vx0 = beat.action === 'drop_bounce' ? 1.15 : beat.action === 'carry_heavy_snap' ? -0.85 : 0.45;
    const vy0 = beat.action === 'wave_panic' ? -2.1 : -0.9;

    propBody = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic()
        .setTranslation(toM(startX), toM(startY))
        .setLinvel(vx0, vy0)
        .setAngvel((rng() - 0.5) * 8.5)
        .setCcdEnabled(true),
    );
    propCollider = world.createCollider(
      RAPIER.ColliderDesc.cuboid(toM(propMeta.w / 2), toM(propMeta.h / 2))
        .setRestitution(Math.max(0.32, propMeta.rest))
        .setFriction(propMeta.fric)
        .setDensity(propMeta.density)
        .setCollisionGroups(0x00040001)
        .setActiveEvents(RAPIER.ActiveEvents.COLLISION_EVENTS),
      propBody,
    );
    colliderMats.set(propCollider.handle, propMeta.mat);
  };

  for (let f = 0; f < totalFrames; f++) {
    const u = f / Math.max(1, totalFrames - 1);
    let bIdx = 0;
    for (let i = 0; i < beats.length; i++) {
      if (u >= Number(beats[i].start_frac || 0)) bIdx = i;
    }
    const beat = beats[bIdx];
    if (bIdx !== activeBeatIdx) {
      activeBeatIdx = bIdx;
      buildWorldForBeat(beat);
    }

    const pFrame = prosodySceneFrames[f] || { rms: 0.3, pitch_norm: 0.5, is_pause: false, is_emphasis: false };
    const tLocal = f / fps;

    if (hitstopRemain > 0) {
      hitstopRemain--;
    } else {
      let prevVy = propBody.linvel().y;
      for (let s = 0; s < subSteps; s++) {
        stepActiveRagdoll(leftRig, beat.action || 'drop_bounce', tLocal + s * SIM_DT, pFrame.rms, pFrame.is_pause, SIM_DT);
        if (rightRig) {
          stepActiveRagdoll(rightRig, beat.mood_right === 'laugh_tears' ? 'point_laugh' : 'stare_silent', tLocal + s * SIM_DT, pFrame.rms * 0.4, pFrame.is_pause, SIM_DT);
        }
        world.step(eventQueue);

        let contactMatB = '';
        eventQueue.drainCollisionEvents((h1, h2, started) => {
          if (!started) return;
          if (h1 === propCollider.handle || h2 === propCollider.handle) {
            const other = h1 === propCollider.handle ? h2 : h1;
            contactMatB = colliderMats.get(other) || (ROOM_FLOOR_MAT[activeRoom] || 'wood_floor');
          }
        });

        // Safety velocity clamp so no prop can ever tunnel/explode off-stage
        const pvNow = propBody.linvel();
        const spd = Math.hypot(pvNow.x, pvNow.y);
        if (spd > 11.5) {
          const k = 11.5 / spd;
          propBody.setLinvel({ x: pvNow.x * k, y: pvNow.y * k }, true);
        }

        const curPos = propBody.translation();
        const curVy = propBody.linvel().y;
        const dv = Math.abs(curVy - prevVy);
        const isHit = Boolean(contactMatB) || (dv > 1.2 && curPos.y * PX_PER_METER >= floorY - 120);
        if (isHit && f - lastImpactFrame >= 5) {
          lastImpactFrame = f;
          const impactMag = Math.max(dv, 1.8);
          const impulse = Math.round((impactMag * propBody.mass() * 2.1 + 1.4) * 100) / 100;
          const intensity = Math.max(0.32, Math.min(1.0, impactMag / 5.5));
          const xPx = Math.max(20, Math.min(width - 20, curPos.x * PX_PER_METER));
          const yPx = Math.max(20, Math.min(floorY - 6, curPos.y * PX_PER_METER));
          const shouldShatter = Boolean(propMeta.breakable && !shatterDone && intensity >= 0.42);
          const hitstopFrames = intensity >= 0.55 ? 2 : 0;
          if (hitstopFrames > 0) hitstopRemain = hitstopFrames;
          if (intensity >= 0.42) leftRig.staggerTimer = 0.28;

          eventsOut.push({
            scene_id: shot.scene_id,
            frame: globalFrameOffset + f,
            local_frame: f,
            time_s: Math.round(((globalFrameOffset + f) / fps) * 1000) / 1000,
            local_time_s: Math.round((f / fps) * 1000) / 1000,
            event_type: 'prop_impact',
            room: activeRoom,
            material_a: propMeta.mat,
            material_b: contactMatB || ROOM_FLOOR_MAT[activeRoom] || 'wood_floor',
            sfx_hint: beat.sfx || propMeta.sfx,
            impulse,
            intensity: Math.round(intensity * 100) / 100,
            x_norm: Math.round(Math.max(0.05, Math.min(0.95, xPx / width)) * 1000) / 1000,
            y_norm: Math.round(Math.max(0.05, Math.min(0.95, yPx / height)) * 1000) / 1000,
            trigger_hitstop_frames: hitstopFrames,
            trigger_shatter: shouldShatter,
          });

          if (shouldShatter) {
            shatterDone = true;
            for (let k = 0; k < 7; k++) {
              shards.push({
                x: xPx,
                y: Math.min(floorY - 6, yPx),
                vx: (rng() - 0.5) * 260,
                vy: -(120 + rng() * 190),
                ang: rng() * Math.PI * 2,
                va: (rng() - 0.5) * 16,
                sz: 6 + rng() * 7,
              });
            }
          }
          if (propMeta.liquid && droplets.length < 18) {
            for (let k = 0; k < 10; k++) {
              droplets.push({
                x: xPx,
                y: Math.min(floorY - 4, yPx),
                vx: (rng() - 0.5) * 220,
                vy: -(90 + rng() * 160),
                r: 3 + rng() * 3.5,
              });
            }
          }
        }
        prevVy = curVy;
      }

      // Step secondary Verlet chain anchored at character collar
      const lSnap = readRagdollSnapshot(leftRig);
      const windX = activeRoom === 'bus_stop_rain' ? -180 + Math.sin(tLocal * 7) * 90 : Math.sin(tLocal * 3) * 22;
      stepVerletChain(tieChain, lSnap.torsoX, lSnap.torsoY - 18, windX, 1 / fps, floorY);

      // Step shards & liquid droplets under gravity with floor bounce
      const gPx = GRAVITY_MPS2 * PX_PER_METER;
      const dtF = 1 / fps;
      for (const sh of shards) {
        sh.vy += gPx * dtF;
        sh.x += sh.vx * dtF;
        sh.y += sh.vy * dtF;
        sh.ang += sh.va * dtF;
        if (sh.y >= floorY - 3) {
          sh.y = floorY - 3;
          sh.vy *= -0.35;
          sh.vx *= 0.72;
          sh.va *= 0.65;
        }
      }
      for (const dr of droplets) {
        dr.vy += gPx * dtF;
        dr.x += dr.vx * dtF;
        dr.y += dr.vy * dtF;
        if (dr.y >= floorY - 2) {
          dr.y = floorY - 2;
          dr.vy *= -0.22;
          dr.vx *= 0.6;
        }
      }
    }

    const pt = propBody.translation();
    const pv = propBody.linvel();
    const speedNorm = Math.min(1, Math.hypot(pv.x, pv.y) / 8);
    const propSquash = hitstopRemain > 0 ? 0.78 : (1 + speedNorm * 0.14);

    framesOut.push({
      f,
      gf: globalFrameOffset + f,
      beat_idx: bIdx,
      hitstop: hitstopRemain > 0,
      prop: {
        name: activePropName,
        x: Math.round(pt.x * PX_PER_METER * 10) / 10,
        y: Math.round(pt.y * PX_PER_METER * 10) / 10,
        vx: Math.round(pv.x * PX_PER_METER * 10) / 10,
        vy: Math.round(pv.y * PX_PER_METER * 10) / 10,
        angle: Math.round(propBody.rotation() * 1000) / 1000,
        squashK: Math.round(propSquash * 100) / 100,
        shattered: shatterDone,
      },
      left: readRagdollSnapshot(leftRig),
      right: rightRig ? readRagdollSnapshot(rightRig) : null,
      verlet: tieChain.nodes.map((n) => [Math.round(n.x * 10) / 10, Math.round(n.y * 10) / 10]),
      shards: shards.map((s) => [Math.round(s.x), Math.round(s.y), Math.round(s.ang * 100) / 100, Math.round(s.sz)]),
      droplets: droplets.map((d) => [Math.round(d.x), Math.round(d.y), Math.round(d.r * 10) / 10]),
    });
  }

  return { frames: framesOut, events: eventsOut, totalFrames };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const videoId = args['video-id'];
  if (!videoId) {
    console.error('Usage: node scripts/physics_bake.mjs --video-id <id> [--aspect 9:16|16:9] [--fps 24]');
    process.exit(1);
  }
  const aspect = args.aspect || '9:16';
  const fps = Math.max(12, Math.min(60, Number(args.fps || 24)));
  const root = path.resolve(args.root || REPO_ROOT);

  const shotsPath = path.join(root, 'shots', videoId, 'shots.json');
  if (!fs.existsSync(shotsPath)) {
    console.error(`Missing shots.json at ${shotsPath}`);
    process.exit(1);
  }
  const shotsDoc = JSON.parse(fs.readFileSync(shotsPath, 'utf8'));
  const shots = Array.isArray(shotsDoc.shots) ? shotsDoc.shots : [];

  // Mechanism motion graphics animate analytically inside Remotion; no rigid-body bake needed.
  if (shotsDoc.style_profile === 'mechanism_motion' || shotsDoc.renderer_backend === 'remotion_mechanism') {
    const outDir = path.join(root, 'shots', videoId);
    fs.mkdirSync(outDir, { recursive: true });
    const trackPath = path.join(outDir, 'physics_track.json');
    const eventsPath = path.join(outDir, 'physics_events.json');
    fs.writeFileSync(trackPath, JSON.stringify({ video_id: videoId, engine: 'none_mechanism_motion', fps, aspect_ratio: aspect, total_frames: 0, scenes: {} }));
    fs.writeFileSync(eventsPath, '[]\n');
    console.log(JSON.stringify({ video_id: videoId, engine: 'none_mechanism_motion', scenes_baked: 0, total_frames: 0, physics_events_count: 0, physics_track_path: trackPath, physics_events_path: eventsPath }, null, 2));
    return;
  }

  const prosodyPath = path.join(root, 'audio', videoId, 'prosody.json');
  let prosodyScenes = {};
  if (fs.existsSync(prosodyPath)) {
    try {
      const pDoc = JSON.parse(fs.readFileSync(prosodyPath, 'utf8'));
      prosodyScenes = pDoc.scenes || {};
    } catch {
      prosodyScenes = {};
    }
  }

  await RAPIER.init();
  const rng = makeRng(hashSeed(videoId));

  const scenesTrack = {};
  const allEvents = [];
  let globalOffset = 0;

  for (const shot of shots) {
    const sid = shot.scene_id || `scene_${Object.keys(scenesTrack).length + 1}`;
    const pFrames = prosodyScenes[sid] || [];
    const baked = bakeScenePhysics(shot, aspect, fps, pFrames, globalOffset, rng);
    scenesTrack[sid] = {
      scene_id: sid,
      fps,
      frame_count: baked.totalFrames,
      global_frame_offset: globalOffset,
      frames: baked.frames,
    };
    allEvents.push(...baked.events);
    globalOffset += baked.totalFrames;
  }

  const outDir = path.join(root, 'shots', videoId);
  fs.mkdirSync(outDir, { recursive: true });
  const trackPath = path.join(outDir, 'physics_track.json');
  const eventsPath = path.join(outDir, 'physics_events.json');

  fs.writeFileSync(
    trackPath,
    JSON.stringify({
      video_id: videoId,
      engine: 'rapier2d-compat-120hz',
      sim_hz: SIM_HZ,
      fps,
      aspect_ratio: aspect,
      px_per_meter: PX_PER_METER,
      gravity_mps2: GRAVITY_MPS2,
      total_frames: globalOffset,
      scenes: scenesTrack,
    }),
  );
  fs.writeFileSync(eventsPath, JSON.stringify(allEvents, null, 2) + '\n');

  console.log(JSON.stringify({
    video_id: videoId,
    engine: 'rapier2d-compat-120hz',
    scenes_baked: Object.keys(scenesTrack).length,
    total_frames: globalOffset,
    physics_events_count: allEvents.length,
    physics_track_path: trackPath,
    physics_events_path: eventsPath,
  }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
