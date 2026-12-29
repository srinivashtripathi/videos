import React, { useEffect, useRef } from 'react';
import { eases } from 'animejs/easings/eases';
import {
  drawContactDustPuffs,
  getVisemeFromWords,
  isBlinkingAtFrame,
  simulateGravityProp,
  solveTwoBoneIK,
  volumePreservingSquash,
  WordTimingLite,
} from './stickmanPhysics';
import { ComedyBeat, ComedyBlueprint, drawDailyRoom, drawPhysicsProp, SkillTokens } from './dailyComedyRooms';
import { drawImpactStarburst, drawSpeedLines } from './cartoonVfx';

const INK = '#111111';

export interface BakedPhysicsFrame {
  f: number;
  hitstop?: boolean;
  prop?: { name: string; x: number; y: number; vx: number; vy: number; angle: number; squashK: number; shattered?: boolean };
  left?: { hipX: number; hipY: number; torsoAngle: number; headAngle: number; staggered?: boolean } | null;
  right?: { hipX: number; hipY: number; torsoAngle: number; headAngle: number; staggered?: boolean } | null;
  verlet?: Array<[number, number]>;
  shards?: Array<[number, number, number, number]>;
  droplets?: Array<[number, number, number]>;
}

export interface BakedPhysicsEvent {
  frame?: number;
  local_frame?: number;
  time_s?: number;
  local_time_s?: number;
  intensity?: number;
  x_norm?: number;
  y_norm?: number;
  sfx_hint?: string;
  trigger_hitstop_frames?: number;
  trigger_shatter?: boolean;
}

export interface ProsodyFrame {
  local_frame?: number;
  rms?: number;
  pitch_norm?: number;
  is_emphasis?: boolean;
  is_pause?: boolean;
}

interface DailyComedySceneProps {
  title: string;
  blueprint: ComedyBlueprint;
  words: WordTimingLite[];
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
  physicsFrames?: BakedPhysicsFrame[];
  physicsEvents?: BakedPhysicsEvent[];
  prosodyFrames?: ProsodyFrame[];
  skillTokens?: SkillTokens;
}

/**
 * Huge, hilarious, full-head FlipaClip reaction expressions inspired by @ricoanimations0.
 * Fills the entire white head sphere cleanly so reactions read IMMEDIATELY in close-ups!
 */
function drawRicoFace(
  ctx: CanvasRenderingContext2D,
  mood: string,
  gazeX: number,
  gazeY: number,
  blinking: boolean,
  viseme: string,
  t: number,
  headR: number,
) {
  ctx.save();
  ctx.strokeStyle = INK;
  ctx.fillStyle = INK;
  ctx.lineWidth = 3.8;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  const lx = -headR * 0.36 + gazeX * 5;
  const rx = headR * 0.36 + gazeX * 5;
  const ey = -headR * 0.14 + gazeY * 4;
  const my = headR * 0.38;

  // --- EYES ---
  if (blinking) {
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.moveTo(lx - 10, ey); ctx.lineTo(lx + 10, ey);
    ctx.moveTo(rx - 10, ey); ctx.lineTo(rx + 10, ey);
    ctx.stroke();
  } else if (mood === 'panic' || mood === 'shock' || mood === 'mind_blown') {
    // Giant bulging saucer eyes with tiny shaking pupils!
    const jigX = Math.sin(t * 48) * 2.2;
    const jigY = Math.cos(t * 41) * 1.8;
    ctx.fillStyle = '#FFFFFF';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.ellipse(lx, ey - 2, 13.5, 16, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(rx, ey - 2, 13.5, 16, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (mood === 'mind_blown') {
      // Spiral eyes
      ctx.lineWidth = 2.6;
      for (const cx of [lx, rx]) {
        ctx.beginPath();
        for (let a = 0; a < Math.PI * 4; a += 0.35) {
          const rad = a * 0.72;
          const sx = cx + Math.cos(a + t * 8) * rad;
          const sy = ey - 2 + Math.sin(a + t * 8) * rad;
          if (a === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        }
        ctx.stroke();
      }
    } else {
      ctx.fillStyle = INK;
      ctx.beginPath();
      ctx.arc(lx + gazeX * 3 + jigX, ey - 2 + gazeY * 3 + jigY, 3.6, 0, Math.PI * 2);
      ctx.arc(rx + gazeX * 3 + jigX, ey - 2 + gazeY * 3 + jigY, 3.6, 0, Math.PI * 2);
      ctx.fill();
    }
    // High panicked brows
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.moveTo(lx - 13, ey - 22); ctx.quadraticCurveTo(lx, ey - 28, lx + 10, ey - 20);
    ctx.moveTo(rx - 10, ey - 20); ctx.quadraticCurveTo(rx, ey - 28, rx + 13, ey - 22);
    ctx.stroke();
  } else if (mood === 'laugh_tears') {
    // Scrunched > < laugh eyes + twin blue waterfall tear jets!
    ctx.lineWidth = 4.8;
    ctx.beginPath();
    ctx.moveTo(lx - 10, ey - 7); ctx.lineTo(lx + 7, ey + 1); ctx.lineTo(lx - 10, ey + 8);
    ctx.moveTo(rx + 10, ey - 7); ctx.lineTo(rx - 7, ey + 1); ctx.lineTo(rx + 10, ey + 8);
    ctx.stroke();
    ctx.fillStyle = '#38BDF8';
    ctx.strokeStyle = INK;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.ellipse(lx - 19, ey + 6 + Math.sin(t * 24) * 2, 12, 6, -0.35, 0, Math.PI * 2);
    ctx.ellipse(rx + 19, ey + 6 + Math.cos(t * 24) * 2, 12, 6, 0.35, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (mood === 'crying_sad') {
    // Pouring vertical waterfall cartoon tears!
    ctx.fillStyle = '#38BDF8';
    ctx.fillRect(lx - 7, ey + 2, 14, headR * 0.92);
    ctx.fillRect(rx - 7, ey + 2, 14, headR * 0.92);
    ctx.strokeStyle = '#0284C7';
    ctx.lineWidth = 2.5;
    for (let d = 0; d < 2; d++) {
      const yy = ey + 8 + ((t * 50 + d * 18) % 28);
      ctx.beginPath();
      ctx.moveTo(lx - 2 + d * 4, yy); ctx.lineTo(lx - 2 + d * 4, yy + 9);
      ctx.moveTo(rx - 2 + d * 4, yy); ctx.lineTo(rx - 2 + d * 4, yy + 9);
      ctx.stroke();
    }
    ctx.strokeStyle = INK;
    ctx.lineWidth = 4.6;
    ctx.beginPath();
    ctx.moveTo(lx - 10, ey); ctx.lineTo(lx + 10, ey + 3);
    ctx.moveTo(rx - 10, ey + 3); ctx.lineTo(rx + 10, ey);
    ctx.stroke();
  } else if (mood === 'angry_rage') {
    // Furious tiny pinpoint pupils + slanted thick brows + anime red anger vein!
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.arc(lx, ey + 3, 4.2, 0, Math.PI * 2);
    ctx.arc(rx, ey + 3, 4.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 5.4;
    ctx.beginPath();
    ctx.moveTo(lx - 14, ey - 14); ctx.lineTo(lx + 11, ey - 1);
    ctx.moveTo(rx + 14, ey - 14); ctx.lineTo(rx - 11, ey - 1);
    ctx.stroke();
    // Red anger cross-mark on forehead
    const vx = headR * 0.44;
    const vy = -headR * 0.54;
    ctx.strokeStyle = '#EF4444';
    ctx.lineWidth = 4.2;
    const p = 1 + Math.sin(t * 22) * 0.14;
    ctx.beginPath();
    ctx.moveTo(vx - 8 * p, vy - 2); ctx.quadraticCurveTo(vx - 2, vy - 2, vx - 2, vy - 8 * p);
    ctx.moveTo(vx + 8 * p, vy - 2); ctx.quadraticCurveTo(vx + 2, vy - 2, vx + 2, vy - 8 * p);
    ctx.moveTo(vx - 8 * p, vy + 2); ctx.quadraticCurveTo(vx - 2, vy + 2, vx - 2, vy + 8 * p);
    ctx.moveTo(vx + 8 * p, vy + 2); ctx.quadraticCurveTo(vx + 2, vy + 2, vx + 2, vy + 8 * p);
    ctx.stroke();
    ctx.strokeStyle = INK;
  } else if (mood === 'smug' || mood === 'evil_scheme' || mood === 'manic_grin') {
    // Heavy-lidded mischievous eyes + slanted raised brow
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.arc(lx, ey + 2, 5.2, 0, Math.PI * 2);
    ctx.arc(rx, ey + 2, 5.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(lx - 12, ey - 12, 24, 11);
    ctx.fillRect(rx - 12, ey - 12, 24, 11);
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.moveTo(lx - 12, ey - 2); ctx.lineTo(lx + 11, ey - 5);
    ctx.moveTo(rx - 11, ey - 5); ctx.lineTo(rx + 12, ey - 2);
    ctx.stroke();
  } else if (mood === 'cool_shades') {
    // Bold black deal-with-it sunglasses + white shine glint
    ctx.fillStyle = INK;
    ctx.fillRect(lx - 15, ey - 8, 28, 16);
    ctx.fillRect(rx - 13, ey - 8, 28, 16);
    ctx.fillRect(lx + 11, ey - 6, rx - lx - 22, 6);
    ctx.strokeStyle = '#FFFFFF';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(lx - 7, ey + 4); ctx.lineTo(lx - 1, ey - 4);
    ctx.moveTo(rx - 5, ey + 4); ctx.lineTo(rx + 1, ey - 4);
    ctx.stroke();
    ctx.strokeStyle = INK;
  } else if (mood === 'love_hearts') {
    ctx.fillStyle = '#EF4444';
    for (const cx of [lx, rx]) {
      const hs = 1 + Math.sin(t * 14) * 0.12;
      ctx.save();
      ctx.translate(cx, ey);
      ctx.scale(hs, hs);
      ctx.beginPath();
      ctx.moveTo(0, 8);
      ctx.bezierCurveTo(-15, -2, -12, -15, 0, -5);
      ctx.bezierCurveTo(12, -15, 15, -2, 0, 8);
      ctx.fill();
      ctx.restore();
    }
  } else if (mood === 'deadpan' || mood === 'blank_stare' || mood === 'side_eye' || mood === 'eyeroll') {
    // Classic flat Rico unbothered stare!
    ctx.lineWidth = 4.4;
    ctx.beginPath();
    ctx.moveTo(lx - 11, ey); ctx.lineTo(lx + 11, ey);
    ctx.moveTo(rx - 11, ey); ctx.lineTo(rx + 11, ey);
    ctx.stroke();
    const ox = mood === 'side_eye' ? 5 : 0;
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.arc(lx + ox, ey + 4, 3.6, 0, Math.PI * 2);
    ctx.arc(rx + ox, ey + 4, 3.6, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === 'exhausted' || mood === 'sleepy_yawn') {
    // Heavy eye bags + drooping half-moons
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.arc(lx, ey, 9, 0, Math.PI);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(rx, ey, 9, 0, Math.PI);
    ctx.stroke();
    ctx.strokeStyle = 'rgba(71, 85, 105, 0.55)';
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.arc(lx, ey + 8, 9, 0.25, Math.PI - 0.25);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(rx, ey + 8, 9, 0.25, Math.PI - 0.25);
    ctx.stroke();
    ctx.strokeStyle = INK;
  } else {
    // Bold clean expressive black ovals + brows
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.ellipse(lx, ey, 5.4, 8.2, 0, 0, Math.PI * 2);
    ctx.ellipse(rx, ey, 5.4, 8.2, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 4;
    if (mood === 'confused') {
      ctx.beginPath();
      ctx.moveTo(lx - 10, ey - 14); ctx.lineTo(lx + 10, ey - 18);
      ctx.moveTo(rx - 10, ey - 11); ctx.lineTo(rx + 10, ey - 11);
      ctx.stroke();
    }
  }

  // --- MOUTH (Huge meme reactions OR crisp lip-sync!) ---
  ctx.lineWidth = 4;
  ctx.strokeStyle = INK;
  if (mood === 'panic' || mood === 'shock' || mood === 'mind_blown') {
    // Giant open screaming mouth with pink tongue!
    const mh = 18 + Math.sin(t * 28) * 2.5;
    ctx.fillStyle = '#5C1111';
    ctx.beginPath();
    ctx.ellipse(0, my, 17, mh, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // White top teeth strip
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(-11, my - mh + 3, 22, 6);
    // Pink tongue
    ctx.fillStyle = '#FB7185';
    ctx.beginPath();
    ctx.ellipse(0, my + mh * 0.45, 10, 6, 0, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === 'laugh_tears') {
    ctx.fillStyle = '#5C1111';
    ctx.beginPath();
    ctx.arc(0, my - 6, 20, 0, Math.PI);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#FB7185';
    ctx.beginPath();
    ctx.ellipse(0, my + 7, 11, 6, 0, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === 'angry_rage') {
    // Gritted toothy rage box!
    ctx.fillStyle = '#FFFFFF';
    ctx.beginPath();
    ctx.rect(-19, my - 9, 38, 18);
    ctx.fill();
    ctx.stroke();
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(-19, my); ctx.lineTo(19, my);
    for (let tx = -10; tx <= 10; tx += 10) {
      ctx.moveTo(tx, my - 9); ctx.lineTo(tx, my + 9);
    }
    ctx.stroke();
  } else if (mood === 'smug' || mood === 'evil_scheme' || mood === 'manic_grin' || mood === 'cool_shades') {
    // Wide cocky troll grin stretching across the face!
    ctx.beginPath();
    ctx.moveTo(-18, my - 2);
    ctx.quadraticCurveTo(3, my + 16, 20, my - 6);
    ctx.stroke();
  } else if (mood === 'crying_sad' || mood === 'disgusted' || mood === 'facepalm_cringe') {
    const wob = Math.sin(t * 22) * 2;
    ctx.beginPath();
    ctx.moveTo(-16, my + 8 + wob);
    ctx.quadraticCurveTo(0, my - 10, 16, my + 8 - wob);
    ctx.stroke();
  } else if (viseme !== 'rest') {
    if (viseme === 'closed') {
      ctx.beginPath(); ctx.moveTo(-12, my); ctx.lineTo(12, my); ctx.stroke();
    } else if (viseme === 'teeth') {
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(-11, my - 5, 22, 10);
      ctx.strokeRect(-11, my - 5, 22, 10);
    } else if (viseme === 'round') {
      ctx.fillStyle = '#5C1111';
      ctx.beginPath(); ctx.ellipse(0, my, 9, 10.5, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    } else {
      ctx.fillStyle = '#5C1111';
      ctx.beginPath(); ctx.ellipse(0, my, 13, viseme === 'open' ? 11 : 6.5, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
  } else {
    ctx.beginPath();
    ctx.moveTo(-11, my);
    ctx.lineTo(11, my - (mood === 'confused' ? 4 : 0));
    ctx.stroke();
  }

  // Sweat drop for stressed moods
  if (['panic', 'shock', 'exhausted', 'facepalm_cringe', 'angry_rage'].includes(mood)) {
    const sy = Math.sin(t * 12) * 3;
    ctx.fillStyle = '#38BDF8';
    ctx.strokeStyle = INK;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(headR * 0.78, -headR * 0.65 + sy);
    ctx.quadraticCurveTo(headR * 1.05, -headR * 0.25 + sy, headR * 0.78, -headR * 0.14 + sy);
    ctx.quadraticCurveTo(headR * 0.52, -headR * 0.25 + sy, headR * 0.78, -headR * 0.65 + sy);
    ctx.fill();
    ctx.stroke();
  }

  ctx.restore();
}

interface StickmanActorOpts {
  baseX: number;
  floorY: number;
  facing: 1 | -1;
  mood: string;
  action: string;
  propPos: { x: number; y: number };
  capColor?: string;
  tieColor?: string;
  glasses?: boolean;
  accessories?: string[];
  blinking: boolean;
  viseme: string;
  t: number;
  beatProgress: number;
  isSecond?: boolean;
  isSpeaking?: boolean;
}

/** Smooth chunky FlipaClip rounded stickman limb stroke. */
function drawChunkyLimb(ctx: CanvasRenderingContext2D, pts: Array<[number, number]>, width = 12) {
  ctx.save();
  ctx.strokeStyle = INK;
  ctx.lineWidth = width;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.stroke();
  ctx.restore();
}

interface HeadAnchor {
  headX: number;
  headY: number;
  headR: number;
}

function drawRicoStickman(ctx: CanvasRenderingContext2D, o: StickmanActorOpts): HeadAnchor {
  const { baseX, floorY, facing, mood, action, propPos, t, beatProgress, isSpeaking } = o;

  let hipY = floorY - 82;
  let torsoTilt = 0;
  let jumpH = 0;
  let squashK = 1.0;
  let walkPhase = 0;

  // Talking bounce makes speakers feel alive like FlipaClip keyframe acting!
  const talkBounce = isSpeaking ? Math.abs(Math.sin(t * 16)) * 5 : 0;

  if (action === 'sprint_miss' || action === 'awkward_jog') {
    walkPhase = t * (action === 'sprint_miss' ? 15 : 9);
    jumpH = Math.abs(Math.sin(walkPhase)) * (action === 'sprint_miss' ? 22 : 11);
    torsoTilt = facing * (action === 'sprint_miss' ? 0.28 : 0.14);
    squashK = 1 + Math.sin(walkPhase * 2) * 0.07;
  } else if (action === 'jump_shock') {
    const jp = Math.min(1, beatProgress * 2.2);
    jumpH = Math.sin(jp * Math.PI) * 62;
    squashK = jp < 0.18 ? 0.82 : jp > 0.82 ? 0.85 : 1.14;
  } else if (action === 'trip_slip') {
    const slip = Math.min(1, beatProgress * 1.9);
    torsoTilt = -facing * slip * 0.58;
    hipY = floorY - 82 + slip * 26;
    squashK = 0.88;
  } else if (action === 'facepalm_slump' || action === 'sit_scroll') {
    hipY = floorY - 72;
    torsoTilt = facing * 0.15;
    squashK = 0.94;
  } else if (action === 'smash_desk' || action === 'carry_heavy_snap') {
    torsoTilt = facing * Math.sin(t * 11) * 0.16;
    squashK = 1 - Math.abs(Math.sin(t * 9)) * 0.09;
  } else {
    hipY = floorY - 82 - Math.sin(t * 3.8) * 3 - talkBounce;
  }

  const sq = volumePreservingSquash(squashK);
  const hipX = baseX;
  const actualHipY = hipY - jumpH;

  // Simple flat grounded oval shadow directly on white paper
  ctx.save();
  const sScale = Math.max(0.45, 1 - jumpH / 180);
  ctx.fillStyle = 'rgba(17, 17, 17, 0.14)';
  ctx.beginPath();
  ctx.ellipse(baseX, floorY + 3, 38 * sScale, 9 * sScale, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  const torsoLen = 78 * sq.sy;
  const shoulderX = hipX + Math.sin(torsoTilt) * torsoLen;
  const shoulderY = actualHipY - Math.cos(torsoTilt) * torsoLen;
  const headR = 44; // BIG expressive Rico head!
  const headX = shoulderX + Math.sin(torsoTilt) * (headR + 4);
  const headY = shoulderY - Math.cos(torsoTilt) * (headR + 4);

  const gdx = propPos.x - headX;
  const gdy = propPos.y - headY;
  const gdist = Math.hypot(gdx, gdy) || 1;
  const gazeX = Math.max(-1, Math.min(1, gdx / gdist));
  const gazeY = Math.max(-1, Math.min(1, gdy / gdist));

  // Two-bone IK chunky legs
  const footLX = walkPhase ? hipX + Math.sin(walkPhase) * 28 : hipX - 20;
  const footLY = walkPhase ? floorY - Math.max(0, Math.cos(walkPhase)) * 18 : floorY;
  const footRX = walkPhase ? hipX - Math.sin(walkPhase) * 28 : hipX + 20;
  const footRY = walkPhase ? floorY - Math.max(0, -Math.cos(walkPhase)) * 18 : floorY;
  const legBend = (-facing) as 1 | -1;
  const legL = solveTwoBoneIK(hipX, actualHipY, footLX, footLY, 46, 46, legBend);
  const legR = solveTwoBoneIK(hipX, actualHipY, footRX, footRY, 46, 46, legBend);

  // Expressive two-bone IK arms
  let handLX = shoulderX - facing * 18;
  let handLY = shoulderY + 52;
  let handRX = shoulderX + facing * 30;
  let handRY = shoulderY + 42;
  if (action === 'wave_panic' || action === 'jump_shock' || mood === 'panic') {
    handLX = shoulderX - 44 + Math.sin(t * 20) * 14;
    handLY = shoulderY - 46;
    handRX = shoulderX + 44 + Math.cos(t * 20) * 14;
    handRY = shoulderY - 46;
  } else if (action === 'facepalm_slump' || mood === 'facepalm_cringe') {
    handRX = headX + facing * 6;
    handRY = headY + 2;
    handLX = shoulderX - facing * 18;
    handLY = shoulderY + 52;
  } else if (action === 'point_laugh' || mood === 'laugh_tears') {
    handRX = shoulderX + facing * 58;
    handRY = shoulderY - 6 + Math.sin(t * 14) * 10;
    handLX = shoulderX - facing * 22;
    handLY = shoulderY + 28;
  } else if (action === 'smash_desk') {
    const slam = Math.abs(Math.sin(t * 12));
    handRX = shoulderX + facing * 46;
    handRY = shoulderY - 30 + slam * 68;
    handLX = shoulderX - facing * 20;
    handLY = shoulderY - 24 + slam * 62;
  } else if (isSpeaking) {
    handRX = shoulderX + facing * (34 + Math.sin(t * 14) * 14);
    handRY = shoulderY + 8 + Math.cos(t * 14) * 14;
  }

  const armL = solveTwoBoneIK(shoulderX, shoulderY + 8, handLX, handLY, 34, 32, facing);
  const armR = solveTwoBoneIK(shoulderX, shoulderY + 8, handRX, handRY, 34, 32, facing);

  // Legs + simple rounded black cartoon feet (NO brown boots!)
  for (const leg of [legL, legR]) {
    drawChunkyLimb(ctx, [[hipX, actualHipY], [leg.joint.x, leg.joint.y], [leg.end.x, leg.end.y]], 12.5);
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.ellipse(leg.end.x + facing * 6, leg.end.y - 3, 13, 6.5, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Thick spine
  drawChunkyLimb(ctx, [[hipX, actualHipY], [shoulderX, shoulderY]], 13.5);

  const acc = new Set(o.accessories || []);

  // Minimalist flat torso accessories
  if (acc.has('suit_jacket')) {
    ctx.save();
    ctx.fillStyle = '#1E293B';
    ctx.strokeStyle = INK;
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(shoulderX - 20, shoulderY + 4);
    ctx.lineTo(shoulderX + 20, shoulderY + 4);
    ctx.lineTo(hipX + 16, actualHipY - 6);
    ctx.lineTo(hipX - 16, actualHipY - 6);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#FFFFFF';
    ctx.beginPath();
    ctx.moveTo(shoulderX - 7, shoulderY + 4);
    ctx.lineTo(shoulderX + 7, shoulderY + 4);
    ctx.lineTo(shoulderX, shoulderY + 28);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  } else if (o.tieColor) {
    ctx.save();
    ctx.translate(shoulderX, shoulderY + 8);
    ctx.rotate(Math.sin(t * 7 + (o.isSecond ? 1.5 : 0)) * 0.16);
    ctx.fillStyle = o.tieColor;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(0, 0); ctx.lineTo(-7, 18); ctx.lineTo(0, 30); ctx.lineTo(7, 18);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  if (acc.has('gold_chain')) {
    ctx.save();
    ctx.strokeStyle = '#FFE135';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.arc(shoulderX, shoulderY + 14, 15, 0.15 * Math.PI, 0.85 * Math.PI);
    ctx.stroke();
    ctx.restore();
  }

  // Arms + round black hands
  for (const arm of [armL, armR]) {
    drawChunkyLimb(ctx, [[shoulderX, shoulderY + 8], [arm.joint.x, arm.joint.y], [arm.end.x, arm.end.y]], 11.5);
    ctx.fillStyle = INK;
    ctx.beginPath();
    ctx.arc(arm.end.x, arm.end.y, 7.5, 0, Math.PI * 2);
    ctx.fill();
  }

  // BIG pure-white round FlipaClip head with crisp thick black outline!
  ctx.save();
  ctx.translate(headX, headY);
  ctx.scale(sq.sx, sq.sy);
  ctx.fillStyle = '#FFFFFF';
  ctx.strokeStyle = INK;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.arc(0, 0, headR, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  drawRicoFace(ctx, mood, gazeX, gazeY, o.blinking, o.viseme, t, headR);

  // Clean minimalist character accessories (never hide huge reaction eyes!)
  const isExtremeEyes = ['panic', 'shock', 'mind_blown', 'angry_rage', 'crying_sad', 'laugh_tears', 'cool_shades'].includes(mood);
  if ((acc.has('glasses') || (o.glasses && acc.size === 0)) && !isExtremeEyes) {
    ctx.strokeStyle = INK;
    ctx.lineWidth = 3.2;
    ctx.strokeRect(-26, -13, 20, 14);
    ctx.strokeRect(6, -13, 20, 14);
    ctx.beginPath(); ctx.moveTo(-6, -7); ctx.lineTo(6, -7); ctx.stroke();
  }
  if (acc.has('vr_headset')) {
    // Sit visor cleanly up on forehead when eyes are reacting wildly so meme expression shines!
    const vy = isExtremeEyes ? -42 : -18;
    ctx.fillStyle = '#1E293B';
    ctx.strokeStyle = INK;
    ctx.lineWidth = 3.5;
    ctx.fillRect(-33, vy, 66, 20);
    ctx.strokeRect(-33, vy, 66, 20);
    ctx.fillStyle = '#38BDF8';
    ctx.fillRect(-23, vy + 5, 16, 10);
    ctx.fillRect(7, vy + 5, 16, 10);
  }
  if (acc.has('laurel_wreath')) {
    ctx.strokeStyle = '#16A34A';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.arc(0, -18, headR - 4, Math.PI * 1.12, Math.PI * 1.88);
    ctx.stroke();
  }
  if (acc.has('crown')) {
    ctx.fillStyle = '#FFE135';
    ctx.strokeStyle = INK;
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(-26, -34); ctx.lineTo(-28, -60); ctx.lineTo(-11, -46);
    ctx.lineTo(0, -68); ctx.lineTo(11, -46); ctx.lineTo(28, -60); ctx.lineTo(26, -34);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (o.capColor && (acc.size === 0 || acc.has('baseball_cap'))) {
    // Raise cap cleanly above brow line so giant bulging eyes are 100% visible!
    ctx.fillStyle = o.capColor;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(0, -24, headR * 0.92, Math.PI, 0);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(facing * 26, -24, 22, 6, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();

  return { headX, headY, headR };
}

export const DailyComedyScene: React.FC<DailyComedySceneProps> = ({
  title,
  blueprint,
  words,
  frame,
  fps,
  durationInFrames,
  width,
  height,
  physicsFrames,
  physicsEvents,
  prosodyFrames,
  skillTokens,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const beats: ComedyBeat[] =
    Array.isArray(blueprint?.beats) && blueprint.beats.length > 0
      ? blueprint.beats
      : [
          {
            beat_idx: 0,
            line_text: title,
            start_frac: 0,
            end_frac: 1,
            room: blueprint?.primary_room || 'bedroom_morning',
            lighting: 'morning_gold',
            prop: blueprint?.primary_prop || 'phone',
            action: 'drop_bounce',
            mood_left: 'shock',
            mood_right: 'laugh_tears',
            camera_mode: 'wide',
            sfx: 'bonk',
            has_second_char: false,
            speaker: 'left',
            speech_text: '',
            reaction_tag: '',
          },
        ];

  const u = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  const t = frame / fps;
  // Classic FlipaClip on-2s (12fps) snappy acting timing!
  const tPose = (Math.floor(frame / 2) * 2) / fps;

  let activeIdx = 0;
  for (let i = 0; i < beats.length; i++) {
    if (u >= beats[i].start_frac) activeIdx = i;
  }
  const activeBeat = beats[activeIdx];
  const beatSpan = Math.max(0.05, activeBeat.end_frac - activeBeat.start_frac);
  const beatProgress = Math.max(0, Math.min(1, (u - activeBeat.start_frac) / beatSpan));
  const beatStartFrame = Math.floor(activeBeat.start_frac * durationInFrames);
  const framesSinceCut = Math.max(0, frame - beatStartFrame);
  const tBeat = framesSinceCut / fps;

  const remainingSec = (durationInFrames - frame) / fps;
  const showSubPill = Boolean(blueprint?.is_last_scene) && remainingSec < 2.6;
  const subPop = showSubPill ? eases.outBack()(Math.max(0, Math.min(1, (2.6 - remainingSec) / 0.3))) : 0;

  const bakedFrame = Array.isArray(physicsFrames) && physicsFrames.length > 0
    ? physicsFrames[Math.min(physicsFrames.length - 1, Math.max(0, frame))]
    : null;
  const prosodyNow = Array.isArray(prosodyFrames) && prosodyFrames.length > 0
    ? prosodyFrames[Math.min(prosodyFrames.length - 1, Math.max(0, frame))]
    : null;
  const tokens = skillTokens || blueprint?.skill_tokens || {};

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const floorY = height * 0.72;
    const cutEase = eases.outExpo(Math.min(1, framesSinceCut / 6));

    // Strict horizontal spacing so actors NEVER overlap!
    const leftX = activeBeat.has_second_char ? width * 0.25 : width * 0.48;
    const rightX = width * 0.75;

    // Physics impact shake & starburst
    const recentEvt = (Array.isArray(physicsEvents) ? physicsEvents : []).find((ev) => {
      const ef = Number(ev.local_frame ?? -999);
      return frame >= ef && frame - ef <= 5;
    });
    const isHitstop = Boolean(bakedFrame?.hitstop) || (recentEvt ? frame - Number(recentEvt.local_frame ?? -999) < Number(recentEvt.trigger_hitstop_frames || 0) : false);
    const shakeAmp = recentEvt ? (Number(recentEvt.intensity || 0.7) * 12) * (1 - (frame - Number(recentEvt.local_frame ?? frame)) / 6) : 0;
    const shakeX = shakeAmp > 0 ? Math.sin(frame * 41.3) * shakeAmp : 0;
    const shakeY = shakeAmp > 0 ? Math.cos(frame * 37.7) * shakeAmp : 0;

    // Prop physics (baked Rapier2D when available, fallback analytical)
    const propStartX = activeBeat.has_second_char ? width * 0.5 : width * 0.62;
    const propStartY = floorY - 245;
    const fallbackBody = simulateGravityProp(tBeat, propStartX, propStartY, 34, -120, floorY - 14, 0.52, 0.65, 6.2);
    const propX = bakedFrame?.prop ? bakedFrame.prop.x : fallbackBody.x;
    const propY = bakedFrame?.prop ? bakedFrame.prop.y : fallbackBody.y;
    const propAngle = bakedFrame?.prop ? bakedFrame.prop.angle : fallbackBody.angle;
    const propSquash = bakedFrame?.prop ? bakedFrame.prop.squashK : 1.0;
    const propShattered = Boolean(bakedFrame?.prop?.shattered);

    // Keep baked horizontal recoil tightly bounded around separated home positions (prevents crowding!)
    const rawLX = bakedFrame?.left ? bakedFrame.left.hipX : leftX;
    const actorLeftX = leftX + Math.max(-28, Math.min(28, rawLX - leftX));
    const rawRX = bakedFrame?.right ? bakedFrame.right.hipX : rightX;
    const actorRightX = rightX + Math.max(-28, Math.min(28, rawRX - rightX));

    // Estimate face centers for SNAP CLOSE-UP Rico reaction cuts!
    const leftHeadEst = { x: actorLeftX, y: floorY - 208 };
    const rightHeadEst = { x: activeBeat.has_second_char ? actorRightX : actorLeftX, y: floorY - 208 };

    // Fast Rico-style snap camera cuts (wide <-> massive 2.25x face close-up <-> tilted extreme reaction!)
    let zoom = 1.0 + beatProgress * 0.03;
    let focusX = width * 0.5;
    let focusY = height * 0.52;
    let rot = 0;
    const cam = activeBeat.camera_mode || 'wide';
    const isReactionCloseup = ['close_left', 'close_right', 'closeup_left', 'closeup_right', 'dutch_shock', 'extreme_reaction'].includes(cam);

    switch (cam) {
      case 'close_left':
      case 'closeup_left':
        zoom = 2.15 + beatProgress * 0.14;
        focusX = leftHeadEst.x;
        focusY = leftHeadEst.y + 34;
        break;
      case 'close_right':
      case 'closeup_right':
        zoom = 2.15 + beatProgress * 0.14;
        focusX = rightHeadEst.x;
        focusY = rightHeadEst.y + 34;
        break;
      case 'dutch_shock':
      case 'extreme_reaction': {
        const tgt = activeBeat.speaker === 'right' && activeBeat.has_second_char ? rightHeadEst : leftHeadEst;
        zoom = 2.3 + beatProgress * 0.16;
        focusX = tgt.x;
        focusY = tgt.y + 36;
        rot = (activeIdx % 2 === 0 ? -1 : 1) * 0.055;
        break;
      }
      case 'ots_left':
        zoom = 1.48;
        focusX = width * 0.36;
        focusY = height * 0.54;
        break;
      case 'ots_right':
        zoom = 1.48;
        focusX = width * 0.64;
        focusY = height * 0.54;
        break;
      case 'macro_prop':
        zoom = 1.75;
        focusX = propX;
        focusY = Math.min(floorY - 40, propY + 20);
        break;
      case 'low_heroic':
        zoom = 1.24 + beatProgress * 0.08;
        focusX = width * 0.5;
        focusY = floorY - 120;
        break;
      default:
        zoom = 1.0 + beatProgress * 0.04;
        focusX = width * 0.5;
        focusY = height * 0.52;
    }

    const cutPop = framesSinceCut < 4 ? (1 - cutEase) * 0.08 : 0;

    ctx.clearRect(0, 0, width, height);
    ctx.save();
    ctx.translate(width / 2 + shakeX, height / 2 + shakeY);
    ctx.rotate(rot);
    ctx.scale(zoom + cutPop, zoom + cutPop);
    ctx.translate(-focusX, -focusY);

    // 1. Clean bright minimalist FlipaClip room
    drawDailyRoom(ctx, activeBeat.room, activeBeat.lighting, width, height, floorY, t, 0);

    // 2. Chunky bold-ink stickmen with huge exaggerated faces (clean solo focus on tight close-ups!)
    const viseme = getVisemeFromWords(words, t);
    const isPauseHold = Boolean(prosodyNow?.is_pause);
    const isSoloLeft = cam === 'close_left' || cam === 'closeup_left' || ((cam === 'dutch_shock' || cam === 'extreme_reaction') && activeBeat.speaker !== 'right');
    const isSoloRight = cam === 'close_right' || cam === 'closeup_right' || ((cam === 'dutch_shock' || cam === 'extreme_reaction') && activeBeat.speaker === 'right' && activeBeat.has_second_char);

    if (!isSoloRight) {
      drawRicoStickman(ctx, {
        baseX: actorLeftX,
        floorY,
        facing: 1,
        mood: bakedFrame?.left?.staggered ? 'panic' : activeBeat.mood_left,
        action: isHitstop ? 'jump_shock' : activeBeat.action,
        propPos: { x: propX, y: propY },
        capColor: activeBeat.left_color || '#EF4444',
        tieColor: activeBeat.left_tie || undefined,
        glasses: activeBeat.room === 'office_cubicle' && !(activeBeat.left_accessories && activeBeat.left_accessories.length > 0),
        accessories: activeBeat.left_accessories,
        blinking: isPauseHold || isBlinkingAtFrame(frame, 1),
        viseme: activeBeat.speaker === 'left' ? viseme : 'rest',
        t: tPose,
        beatProgress,
        isSpeaking: activeBeat.speaker === 'left' && !isPauseHold,
      });
    }

    if (activeBeat.has_second_char && !isSoloLeft) {
      drawRicoStickman(ctx, {
        baseX: actorRightX,
        floorY,
        facing: -1,
        mood: bakedFrame?.right?.staggered ? 'shock' : activeBeat.mood_right,
        action: activeBeat.mood_right === 'laugh_tears' ? 'point_laugh' : 'stare_silent',
        propPos: { x: propX, y: propY },
        capColor: activeBeat.right_color || undefined,
        tieColor: activeBeat.right_tie === null ? undefined : (activeBeat.right_tie || '#EF4444'),
        accessories: activeBeat.right_accessories,
        blinking: isPauseHold || isBlinkingAtFrame(frame, 2),
        viseme: activeBeat.speaker === 'right' ? viseme : 'rest',
        t: tPose,
        beatProgress,
        isSecond: true,
        isSpeaking: activeBeat.speaker === 'right' && !isPauseHold,
      });
    }

    // 3. Bouncing bold-ink prop + dust + starburst on impact
    if (recentEvt) {
      const impactAge = Math.max(0, (frame - Number(recentEvt.local_frame ?? frame)) / fps);
      drawContactDustPuffs(ctx, Number(recentEvt.x_norm ?? 0.5) * width, floorY, impactAge, Number(recentEvt.intensity ?? 0.7));
    }
    if (!propShattered) {
      const sq = volumePreservingSquash(propSquash);
      ctx.save();
      ctx.translate(propX, propY);
      ctx.rotate(propAngle);
      ctx.scale(sq.sx, sq.sy);
      drawPhysicsProp(ctx, activeBeat.prop);
      ctx.restore();
    }

    if (recentEvt) {
      const age = (frame - Number(recentEvt.local_frame ?? frame)) / 5;
      const fade = Math.max(0, 1 - age);
      ctx.save();
      ctx.globalAlpha = fade;
      drawImpactStarburst(ctx, Number(recentEvt.x_norm ?? 0.5) * width, floorY - 18, 18 * fade, 54 * fade, 9, '#FFE135', '#EF4444', t * 8);
      ctx.restore();
    }

    ctx.restore();

    // 4. Crisp comic radial speed lines ONLY on shock/extreme close-up reaction cuts!
    if (
      (isReactionCloseup && ['panic', 'shock', 'angry_rage', 'mind_blown'].includes(activeBeat.speaker === 'right' ? activeBeat.mood_right : activeBeat.mood_left)) ||
      (framesSinceCut < 4 && Boolean(tokens.enable_speed_lines))
    ) {
      drawSpeedLines(ctx, width, height, isReactionCloseup ? 0.36 : 0.25, t);
    }
  }, [activeBeat, words, frame, fps, beatProgress, framesSinceCut, t, tBeat, tPose, width, height, bakedFrame, physicsEvents, prosodyNow, tokens, activeIdx]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden', backgroundColor: '#FFFDF7' }}>
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />

      {/* Minimalist Subscribe CTA Pill only in final 2.6s */}
      {showSubPill ? (
        <div
          style={{
            position: 'absolute',
            top: Math.round(height * 0.72),
            left: Math.round(width * 0.1),
            right: Math.round(width * 0.1),
            display: 'flex',
            justifyContent: 'center',
            pointerEvents: 'none',
            transform: `scale(${(0.65 + subPop * 0.35).toFixed(3)})`,
          }}
        >
          <div
            style={{
              backgroundColor: '#EF4444',
              color: '#FFFFFF',
              border: '4px solid #111111',
              fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif",
              fontSize: 15,
              fontWeight: 900,
              padding: '8px 20px',
              borderRadius: 999,
              boxShadow: '0 4px 0 #111111',
              textTransform: blueprint?.lang === 'hi' ? 'none' : 'uppercase',
            }}
          >
            {blueprint?.lang === 'hi' ? '▶ SUBSCRIBE · डेली कॉमेडी' : '▶ SUBSCRIBE · DAILY COMEDY'}
          </div>
        </div>
      ) : null}
    </div>
  );
};
