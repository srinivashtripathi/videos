import React, { useEffect, useRef } from 'react';
import { eases } from 'animejs/easings/eases';
import {
  drawContactDustPuffs,
  drawGroundedShadow,
  getVisemeFromWords,
  isBlinkingAtFrame,
  simulateGravityProp,
  solveTwoBoneIK,
  springDamper,
  volumePreservingSquash,
  WordTimingLite,
} from './stickmanPhysics';
import { ComedyBeat, ComedyBlueprint, drawDailyRoom, drawPhysicsProp } from './dailyComedyRooms';
import { drawImpactStarburst, drawReactionBadge, drawSpeedLines } from './cartoonVfx';

/** Seamless single-outline comic speech bubble (no gap between tail and bottom stroke). */
function drawCleanSpeechBubble(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  text: string,
  side: 'left' | 'right',
  beatProgress: number,
) {
  const pop = eases.outBack(Math.min(1, beatProgress / 0.16));
  const label = String(text || '').trim().toUpperCase();
  if (!label) return;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(Math.max(0.01, pop), Math.max(0.01, pop));
  ctx.font = '900 18px "DejaVu Sans", sans-serif';
  const maxW = 250;
  const words = label.split(/\s+/);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(next).width > maxW && cur) {
      lines.push(cur);
      cur = w;
    } else {
      cur = next;
    }
  }
  if (cur) lines.push(cur);

  let widest = 0;
  for (const l of lines) widest = Math.max(widest, ctx.measureText(l).width);
  const bw = Math.max(126, widest + 38);
  const lineH = 23;
  const bh = Math.max(46, lines.length * lineH + 22);
  const x0 = -bw / 2;
  const y0 = -bh / 2;
  const r = 14;
  const tx = side === 'right' ? bw * 0.18 : -bw * 0.18;
  const tDir = side === 'right' ? 12 : -12;

  // Hard comic drop shadow
  ctx.fillStyle = '#0f172a';
  ctx.beginPath();
  ctx.moveTo(x0 + r + 3, y0 + 4);
  ctx.lineTo(x0 + bw - r + 3, y0 + 4);
  ctx.quadraticCurveTo(x0 + bw + 3, y0 + 4, x0 + bw + 3, y0 + r + 4);
  ctx.lineTo(x0 + bw + 3, y0 + bh - r + 4);
  ctx.quadraticCurveTo(x0 + bw + 3, y0 + bh + 4, x0 + bw - r + 3, y0 + bh + 4);
  ctx.lineTo(tx + 12 + 3, y0 + bh + 4);
  ctx.lineTo(tx + tDir + 3, y0 + bh + 21);
  ctx.lineTo(tx - 6 + 3, y0 + bh + 4);
  ctx.lineTo(x0 + r + 3, y0 + bh + 4);
  ctx.quadraticCurveTo(x0 + 3, y0 + bh + 4, x0 + 3, y0 + bh - r + 4);
  ctx.lineTo(x0 + 3, y0 + r + 4);
  ctx.quadraticCurveTo(x0 + 3, y0 + 4, x0 + r + 3, y0 + 4);
  ctx.closePath();
  ctx.fill();

  // Single unified closed bubble + tail outline
  ctx.fillStyle = '#ffffff';
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 3.2;
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(x0 + r, y0);
  ctx.lineTo(x0 + bw - r, y0);
  ctx.quadraticCurveTo(x0 + bw, y0, x0 + bw, y0 + r);
  ctx.lineTo(x0 + bw, y0 + bh - r);
  ctx.quadraticCurveTo(x0 + bw, y0 + bh, x0 + bw - r, y0 + bh);
  ctx.lineTo(tx + 12, y0 + bh);
  ctx.lineTo(tx + tDir, y0 + bh + 17);
  ctx.lineTo(tx - 6, y0 + bh);
  ctx.lineTo(x0 + r, y0 + bh);
  ctx.quadraticCurveTo(x0, y0 + bh, x0, y0 + bh - r);
  ctx.lineTo(x0, y0 + r);
  ctx.quadraticCurveTo(x0, y0, x0 + r, y0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#0f172a';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const startY = -((lines.length - 1) * lineH) / 2;
  lines.forEach((l, i) => ctx.fillText(l, 0, startY + i * lineH));
  ctx.restore();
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
}

function drawFace(
  ctx: CanvasRenderingContext2D,
  mood: string,
  gazeX: number,
  gazeY: number,
  blinking: boolean,
  viseme: string,
  t: number,
) {
  ctx.save();
  ctx.strokeStyle = '#0f172a';
  ctx.fillStyle = '#0f172a';
  ctx.lineWidth = 2.8;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  const lx = -11 + gazeX * 3.5;
  const rx = 11 + gazeX * 3.5;
  const ey = -5 + gazeY * 3.0;

  // Eyes (gaze-first tracking + Bloodshot blink close/reopen)
  if (blinking) {
    ctx.beginPath();
    ctx.moveTo(lx - 6, ey);
    ctx.lineTo(lx + 6, ey);
    ctx.moveTo(rx - 6, ey);
    ctx.lineTo(rx + 6, ey);
    ctx.stroke();
  } else if (mood === 'laugh_tears') {
    ctx.beginPath();
    ctx.arc(lx, ey + 2, 6, Math.PI, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(rx, ey + 2, 6, Math.PI, 0);
    ctx.stroke();
    // Tears bursting out
    ctx.fillStyle = '#38bdf8';
    ctx.beginPath();
    ctx.ellipse(lx - 11, ey + 6, 7, 4, -0.4, 0, Math.PI * 2);
    ctx.ellipse(rx + 11, ey + 6, 7, 4, 0.4, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === 'cool_shades') {
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(lx - 10, ey - 5, 19, 11);
    ctx.fillRect(rx - 9, ey - 5, 19, 11);
    ctx.beginPath();
    ctx.moveTo(lx + 9, ey);
    ctx.lineTo(rx - 9, ey);
    ctx.stroke();
  } else if (mood === 'shock' || mood === 'panic' || mood === 'mind_blown') {
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(lx, ey, 7.5, 0, Math.PI * 2);
    ctx.arc(rx, ey, 7.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#0f172a';
    ctx.beginPath();
    ctx.arc(lx + gazeX * 2, ey + gazeY * 2, 2.8, 0, Math.PI * 2);
    ctx.arc(rx + gazeX * 2, ey + gazeY * 2, 2.8, 0, Math.PI * 2);
    ctx.fill();
  } else if (mood === 'angry_rage' || mood === 'evil_scheme') {
    ctx.beginPath();
    ctx.arc(lx, ey + 2, 4, 0, Math.PI * 2);
    ctx.arc(rx, ey + 2, 4, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(lx - 8, ey - 8);
    ctx.lineTo(lx + 6, ey - 2);
    ctx.moveTo(rx + 8, ey - 8);
    ctx.lineTo(rx - 6, ey - 2);
    ctx.stroke();
  } else if (mood === 'sleepy_yawn' || mood === 'exhausted') {
    ctx.beginPath();
    ctx.moveTo(lx - 6, ey);
    ctx.lineTo(lx + 6, ey + 2);
    ctx.moveTo(rx - 6, ey + 2);
    ctx.lineTo(rx + 6, ey);
    ctx.stroke();
    ctx.strokeStyle = 'rgba(100,116,139,0.55)';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(lx, ey + 5, 5, 0.2, Math.PI - 0.2);
    ctx.arc(rx, ey + 5, 5, 0.2, Math.PI - 0.2);
    ctx.stroke();
  } else if (mood === 'love_hearts') {
    ctx.fillStyle = '#f43f5e';
    ctx.beginPath();
    ctx.arc(lx, ey, 6, 0, Math.PI * 2);
    ctx.arc(rx, ey, 6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.beginPath();
    ctx.ellipse(lx, ey, 3.6, 5.2, 0, 0, Math.PI * 2);
    ctx.ellipse(rx, ey, 3.6, 5.2, 0, 0, Math.PI * 2);
    ctx.fill();
    if (mood === 'side_eye' || mood === 'eyeroll') {
      ctx.strokeStyle = '#0f172a';
      ctx.beginPath();
      ctx.moveTo(lx - 6, ey - 7);
      ctx.lineTo(lx + 6, ey - 6);
      ctx.moveTo(rx - 6, ey - 6);
      ctx.lineTo(rx + 6, ey - 7);
      ctx.stroke();
    }
  }

  // Mouth (mood shape OR Bloodshot viseme lip-sync during talking neutral moods)
  const my = 14;
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 2.6;
  if (mood === 'laugh_tears') {
    ctx.fillStyle = '#7f1d1d';
    ctx.beginPath();
    ctx.arc(0, my - 3, 12, 0, Math.PI);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (mood === 'panic' || mood === 'shock' || mood === 'angry_rage' || mood === 'mind_blown') {
    ctx.fillStyle = '#7f1d1d';
    ctx.beginPath();
    ctx.ellipse(0, my, 9, 10 + Math.sin(t * 20) * 1.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (mood === 'smug' || mood === 'evil_scheme' || mood === 'cool_shades' || mood === 'manic_grin') {
    ctx.beginPath();
    ctx.moveTo(-10, my);
    ctx.quadraticCurveTo(2, my + 8, 12, my - 2);
    ctx.stroke();
  } else if (mood === 'crying_sad' || mood === 'disgusted' || mood === 'facepalm_cringe') {
    ctx.beginPath();
    ctx.moveTo(-10, my + 5);
    ctx.quadraticCurveTo(0, my - 5, 10, my + 5);
    ctx.stroke();
  } else if (viseme !== 'rest') {
    // Bloodshot viseme lip-sync (closed M/B/P, teeth F/V, round O/U, open A, wide E/I)
    if (viseme === 'closed') {
      ctx.beginPath();
      ctx.moveTo(-8, my);
      ctx.lineTo(8, my);
      ctx.stroke();
    } else if (viseme === 'teeth') {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(-7, my - 3, 14, 6);
      ctx.strokeRect(-7, my - 3, 14, 6);
    } else if (viseme === 'round') {
      ctx.fillStyle = '#5c1414';
      ctx.beginPath();
      ctx.ellipse(0, my, 5.5, 6.5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.fillStyle = '#5c1414';
      ctx.beginPath();
      ctx.ellipse(0, my, 8.5, viseme === 'open' ? 7 : 4.5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  } else {
    ctx.beginPath();
    ctx.moveTo(-8, my);
    ctx.lineTo(8, my - (mood === 'confused' ? 3 : 0));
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
  blinking: boolean;
  viseme: string;
  t: number;
  beatProgress: number;
  framesSinceCut: number;
  isSecond?: boolean;
}

/**
 * Fully articulated Bloodshot two-bone IK stickman actor with:
 * - Center-of-mass lean & balance shift
 * - Volume-preserving squash & stretch at jumps/slams/impacts
 * - Two-bone IK arms reaching props / reacting with elbow lag
 * - Grounded soles planted cleanly on floorY during stance
 * - Spring-damper secondary tie/cap wobble
 */
function drawPhysicsStickman(ctx: CanvasRenderingContext2D, o: StickmanActorOpts) {
  const { baseX, floorY, facing, mood, action, propPos, t, beatProgress, framesSinceCut } = o;

  let hipY = floorY - 76;
  let torsoTilt = 0;
  let jumpH = 0;
  let squashK = 1.0;
  let walkPhase = 0;

  if (action === 'sprint_miss' || action === 'awkward_jog') {
    walkPhase = t * (action === 'sprint_miss' ? 14 : 9);
    jumpH = Math.abs(Math.sin(walkPhase)) * (action === 'sprint_miss' ? 18 : 9);
    torsoTilt = facing * (action === 'sprint_miss' ? 0.26 : 0.12);
    squashK = 1 + Math.sin(walkPhase * 2) * 0.06;
  } else if (action === 'jump_shock') {
    const jp = Math.min(1, beatProgress * 2.1);
    jumpH = Math.sin(jp * Math.PI) * 58;
    squashK = jp < 0.18 ? 0.84 : jp > 0.82 ? 0.86 : 1.12;
  } else if (action === 'trip_slip') {
    const slip = Math.min(1, beatProgress * 1.8);
    torsoTilt = -facing * slip * 0.55;
    hipY = floorY - 76 + slip * 22;
    squashK = slip > 0.7 ? 0.82 : 1.04;
  } else if (action === 'facepalm_slump' || action === 'sit_scroll') {
    hipY = floorY - 64;
    torsoTilt = facing * 0.16;
    squashK = 0.94;
  } else if (action === 'smash_desk' || action === 'carry_heavy_snap') {
    torsoTilt = facing * Math.sin(t * 10) * 0.14;
    squashK = 1 - Math.abs(Math.sin(t * 8)) * 0.08;
  } else {
    // Living breathing idle + spring recoil on beat cut
    const settle = springDamper(framesSinceCut / 24, 16, 0.35);
    hipY = floorY - 76 - Math.sin(t * 3.2) * 2.5 + (1 - settle) * 14;
    squashK = 0.96 + settle * 0.04;
  }

  const sq = volumePreservingSquash(squashK);
  const hipX = baseX;
  const actualHipY = hipY - jumpH;

  // Grounded contact shadow shrinking accurately with jump height
  drawGroundedShadow(ctx, baseX, floorY, 38, jumpH);

  // Scale actor up ~1.18x from grounded floor contact so characters own the 9:16 frame
  ctx.save();
  ctx.translate(baseX, floorY);
  ctx.scale(1.18, 1.18);
  ctx.translate(-baseX, -floorY);

  // Compute shoulder & head from COM torso tilt
  const torsoLen = 68 * sq.sy;
  const shoulderX = hipX + Math.sin(torsoTilt) * torsoLen;
  const shoulderY = actualHipY - Math.cos(torsoTilt) * torsoLen;
  const headR = 31;
  const headX = shoulderX + Math.sin(torsoTilt) * (headR + 4);
  const headY = shoulderY - Math.cos(torsoTilt) * (headR + 4);

  // Gaze-first vector pointing toward the active physics prop!
  const gdx = propPos.x - headX;
  const gdy = propPos.y - headY;
  const gdist = Math.hypot(gdx, gdy) || 1;
  const gazeX = Math.max(-1, Math.min(1, gdx / gdist));
  const gazeY = Math.max(-1, Math.min(1, gdy / gdist));

  // Two-bone IK legs (planted soles when standing! -facing bends knees naturally FORWARD)
  const footLX = walkPhase ? hipX + Math.sin(walkPhase) * 26 : hipX - 18;
  const footLY = walkPhase ? floorY - Math.max(0, Math.cos(walkPhase)) * 16 : floorY;
  const footRX = walkPhase ? hipX - Math.sin(walkPhase) * 26 : hipX + 18;
  const footRY = walkPhase ? floorY - Math.max(0, -Math.cos(walkPhase)) * 16 : floorY;

  const legBend = (-facing) as 1 | -1;
  const legL = solveTwoBoneIK(hipX, actualHipY, footLX, footLY, 42, 42, legBend);
  const legR = solveTwoBoneIK(hipX, actualHipY, footRX, footRY, 42, 42, legBend);

  // Natural asymmetric resting & expressive two-bone IK arms (no stiff cowboy elbows)
  let handLX = shoulderX - facing * 14;
  let handLY = shoulderY + 46;
  let handRX = shoulderX + facing * 24;
  let handRY = shoulderY + 40;
  if (action === 'wave_panic' || action === 'jump_shock') {
    handLX = shoulderX - 36 + Math.sin(t * 18) * 10;
    handLY = shoulderY - 36;
    handRX = shoulderX + 36 + Math.cos(t * 18) * 10;
    handRY = shoulderY - 36;
  } else if (action === 'facepalm_slump') {
    handRX = headX + facing * 8;
    handRY = headY + 4;
    handLX = shoulderX - facing * 14;
    handLY = shoulderY + 46;
  } else if (action === 'chug_coffee' || action === 'sit_scroll' || action === 'scroll_drop_on_face') {
    handRX = headX + facing * 28;
    handRY = headY + 18;
    handLX = headX + facing * 16;
    handLY = headY + 26;
  } else if (action === 'point_laugh' || action === 'carry_heavy_snap' || action === 'drop_bounce') {
    handRX = shoulderX + facing * 46;
    handRY = shoulderY + 2 + Math.sin(t * 6) * 8;
    handLX = shoulderX - facing * 16;
    handLY = shoulderY + 42;
  } else if (action === 'smash_desk') {
    const slam = Math.abs(Math.sin(t * 10));
    handRX = shoulderX + facing * 38;
    handRY = shoulderY - 22 + slam * 56;
    handLX = shoulderX - facing * 18;
    handLY = shoulderY - 18 + slam * 52;
  } else if (action === 'sprint_miss' || action === 'awkward_jog') {
    handLX = shoulderX - Math.sin(walkPhase) * 32;
    handLY = shoulderY + 22;
    handRX = shoulderX + Math.sin(walkPhase) * 32;
    handRY = shoulderY + 22;
  }

  const armL = solveTwoBoneIK(shoulderX, shoulderY + 6, handLX, handLY, 30, 28, facing);
  const armR = solveTwoBoneIK(shoulderX, shoulderY + 6, handRX, handRY, 30, 28, facing);

  ctx.save();
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 6.2;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  // Legs
  for (const leg of [legL, legR]) {
    ctx.beginPath();
    ctx.moveTo(hipX, actualHipY);
    ctx.lineTo(leg.joint.x, leg.joint.y);
    ctx.lineTo(leg.end.x, leg.end.y);
    ctx.stroke();
    // Classic brown cartoon shoes planted flat
    ctx.fillStyle = '#7c4724';
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.ellipse(leg.end.x + facing * 5, leg.end.y - 2, 12, 6, 0, Math.PI, 0);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.lineWidth = 6.2;
  }

  // Spine/torso
  ctx.beginPath();
  ctx.moveTo(hipX, actualHipY);
  ctx.lineTo(shoulderX, shoulderY);
  ctx.stroke();

  // Secondary spring-damper tie swinging realistically with motion
  if (o.tieColor) {
    const tieSwing = Math.sin(t * 7 + (o.isSecond ? 1.5 : 0)) * 0.22 - torsoTilt * 0.6;
    ctx.save();
    ctx.translate(shoulderX, shoulderY + 8);
    ctx.rotate(tieSwing);
    ctx.fillStyle = o.tieColor;
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(-5, 16);
    ctx.lineTo(0, 26);
    ctx.lineTo(5, 16);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  // Arms + mitten hands
  for (const arm of [armL, armR]) {
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 5.4;
    ctx.beginPath();
    ctx.moveTo(shoulderX, shoulderY + 6);
    ctx.lineTo(arm.joint.x, arm.joint.y);
    ctx.lineTo(arm.end.x, arm.end.y);
    ctx.stroke();
    ctx.fillStyle = '#0f172a';
    ctx.beginPath();
    ctx.arc(arm.end.x, arm.end.y, 5.5, 0, Math.PI * 2);
    ctx.fill();
  }

  // Cel-shaded round cartoon head with Bloodshot volume-preserving squash!
  ctx.save();
  ctx.translate(headX, headY);
  ctx.scale(sq.sx, sq.sy);
  const hg = ctx.createRadialGradient(-9, -11, 5, 0, 0, headR);
  hg.addColorStop(0, '#ffffff');
  hg.addColorStop(0.75, '#f8fafc');
  hg.addColorStop(1, '#cbd5e1');
  ctx.fillStyle = hg;
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(0, 0, headR, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  drawFace(ctx, mood, gazeX, gazeY, o.blinking, o.viseme, t);

  if (o.glasses) {
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2.6;
    ctx.strokeRect(-20, -13, 16, 13);
    ctx.strokeRect(4, -13, 16, 13);
    ctx.beginPath();
    ctx.moveTo(-4, -7);
    ctx.lineTo(4, -7);
    ctx.stroke();
  }

  if (o.capColor) {
    ctx.fillStyle = o.capColor;
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(0, -11, headR - 1, Math.PI, 0);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(facing * 20, -10, 18, 5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();

  // Sweat drop on stressed/panic/embarrassed moods
  if (['panic', 'shock', 'exhausted', 'angry_rage', 'facepalm_cringe'].includes(mood)) {
    const sy = Math.sin(t * 9) * 3;
    ctx.fillStyle = '#38bdf8';
    ctx.strokeStyle = '#0284c7';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(headX - headR + 2, headY - 22 + sy);
    ctx.quadraticCurveTo(headX - headR - 8, headY - 8 + sy, headX - headR + 2, headY - 4 + sy);
    ctx.quadraticCurveTo(headX - headR + 10, headY - 8 + sy, headX - headR + 2, headY - 22 + sy);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
  ctx.restore();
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
            speech_text: 'UH OH!',
            reaction_tag: 'BONK!',
          },
        ];

  const u = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  const t = frame / fps;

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

  const sceneIdx = Number(blueprint?.scene_index ?? 0);
  const totalScenes = Math.max(1, Number(blueprint?.total_scenes ?? 1));
  const globalProg = Math.max(0.02, Math.min(1, (sceneIdx + u) / totalScenes));

  const remainingSec = (durationInFrames - frame) / fps;
  const showSubPill = Boolean(blueprint?.is_last_scene) && remainingSec < 3.0;
  const subPop = showSubPill ? eases.outBack(Math.min(1, (3.0 - remainingSec) / 0.35)) : 0;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const floorY = height * 0.68;
    const cutEase = eases.outExpo(Math.min(1, framesSinceCut / 7));

    // Camera choreography rotating per line
    let zoom = 1.0 + beatProgress * 0.04;
    let panX = 0;
    let panY = 0;
    let rot = 0;
    switch (activeBeat.camera_mode) {
      case 'close_left': zoom = 1.15 + beatProgress * 0.04; panX = 0.06; break;
      case 'close_right': zoom = 1.15 + beatProgress * 0.04; panX = -0.06; break;
      case 'dutch_shock': zoom = 1.14 + beatProgress * 0.05; rot = -0.04; break;
      case 'low_heroic': zoom = 1.1 + beatProgress * 0.05; panY = 0.02; break;
      case 'macro_prop': zoom = 1.16 + beatProgress * 0.04; panY = -0.01; break;
      case 'pan_lr': zoom = 1.08; panX = 0.05 - beatProgress * 0.1; break;
      case 'ots_left': zoom = 1.12; panX = -0.04; break;
      case 'ots_right': zoom = 1.12; panX = 0.04; break;
      default: zoom = 1.0 + beatProgress * 0.03;
    }
    const punch = framesSinceCut < 6 ? (1 - cutEase) * 0.09 : 0;
    const flash = framesSinceCut < 2 ? 0.28 * (1 - framesSinceCut / 2) : 0;

    // Simulate real-gravity bouncing prop synced to the spoken line!
    const leftX = activeBeat.has_second_char ? width * 0.28 : width * 0.42;
    const propStartX = activeBeat.has_second_char
      ? width * 0.46
      : activeBeat.action === 'scroll_drop_on_face'
        ? leftX + 26
        : width * 0.56;
    const propStartY = activeBeat.action === 'scroll_drop_on_face' ? floorY - 300 : floorY - 245;
    const vx0 = activeBeat.action === 'drop_bounce' ? 58 : activeBeat.action === 'carry_heavy_snap' ? -45 : 14;
    const vy0 = activeBeat.action === 'wave_panic' ? -240 : -95;
    const body = simulateGravityProp(tBeat, propStartX, propStartY, vx0, vy0, floorY - 14, 0.52, 0.65, 6.2);

    ctx.clearRect(0, 0, width, height);
    ctx.save();
    ctx.translate(width / 2 + panX * width, height / 2 + panY * height);
    ctx.rotate(rot);
    ctx.scale(zoom + punch, zoom + punch);
    ctx.translate(-width / 2, -height / 2);

    // 1. Line-matched daily-life room with 3-point lighting shaft
    drawDailyRoom(ctx, activeBeat.room, activeBeat.lighting, width, height, floorY, t, panX);

    // 2. Full-frame diagonal rain streaks on rainy bus stop scenes
    if (activeBeat.room === 'bus_stop_rain') {
      ctx.strokeStyle = 'rgba(186,230,253,0.48)';
      ctx.lineWidth = 2;
      for (let i = 0; i < 64; i++) {
        const seed = (i * 197.3) % 1;
        const rx = (((i * 89.7 + seed * 140) - t * (105 + (i % 3) * 18)) % (width + 160) + (width + 160)) % (width + 160) - 80;
        const ry = (((i * 131.1 + t * (540 + (i % 4) * 55)) % (height + 120))) - 60;
        ctx.beginPath();
        ctx.moveTo(rx, ry);
        ctx.lineTo(rx - 9, ry + 26);
        ctx.stroke();
      }
    }

    // 3. Grounded contact shadow + Bloodshot two-bone IK actors
    const viseme = getVisemeFromWords(words, t);
    const rightX = width * 0.72;

    drawPhysicsStickman(ctx, {
      baseX: leftX,
      floorY,
      facing: 1,
      mood: activeBeat.mood_left,
      action: activeBeat.action,
      propPos: { x: body.x, y: body.y },
      capColor: '#ef4444',
      glasses: activeBeat.room === 'office_cubicle',
      blinking: isBlinkingAtFrame(frame, 1),
      viseme: activeBeat.speaker === 'left' ? viseme : 'rest',
      t,
      beatProgress,
      framesSinceCut,
    });

    if (activeBeat.has_second_char) {
      drawPhysicsStickman(ctx, {
        baseX: rightX,
        floorY,
        facing: -1,
        mood: activeBeat.mood_right,
        action: activeBeat.mood_right === 'laugh_tears' ? 'point_laugh' : 'stare_silent',
        propPos: { x: body.x, y: body.y },
        tieColor: '#dc2626',
        blinking: isBlinkingAtFrame(frame, 2),
        viseme: activeBeat.speaker === 'right' ? viseme : 'rest',
        t,
        beatProgress,
        framesSinceCut,
        isSecond: true,
      });
    }

    // 4. Real-physics prop shadow + spinning/bouncing prop + Bloodshot contact dust puffs!
    drawGroundedShadow(ctx, body.x, floorY, 24, body.heightAboveFloor);
    drawContactDustPuffs(ctx, body.impactX, floorY, body.impactAge, body.impactStrength);

    ctx.save();
    ctx.translate(body.x, body.y);
    ctx.rotate(body.angle);
    drawPhysicsProp(ctx, activeBeat.prop);
    ctx.restore();

    // Comic impact starburst right on the exact frame the prop bounces!
    if (body.justImpacted && body.impactAge < 0.2) {
      const fade = 1 - body.impactAge / 0.2;
      ctx.save();
      ctx.globalAlpha = fade;
      drawImpactStarburst(ctx, body.impactX, floorY - 18, 16 * fade, 46 * fade, 8, '#fde047', '#f97316', t * 6);
      ctx.restore();
    }

    ctx.restore();

    // Screen-space whip speed lines + upper-band comic badges & seamless speech bubbles
    if (framesSinceCut < 5) {
      drawSpeedLines(ctx, width, height, (1 - cutEase) * 0.45, t);
    }

    const isR = activeBeat.speaker === 'right';
    drawReactionBadge(ctx, isR ? width * 0.78 : width * 0.22, height * 0.056, activeBeat.reaction_tag, beatProgress, t);
    if (activeBeat.speech_text) {
      drawCleanSpeechBubble(ctx, isR ? width * 0.62 : width * 0.40, height * 0.132, activeBeat.speech_text, isR ? 'right' : 'left', beatProgress);
    }

    if (flash > 0.01) {
      ctx.fillStyle = `rgba(255,255,255,${flash.toFixed(3)})`;
      ctx.fillRect(0, 0, width, height);
    }
  }, [activeBeat, words, frame, fps, beatProgress, framesSinceCut, t, tBeat, width, height]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />

      {/* Top retention progress bar */}
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: 6, backgroundColor: 'rgba(15,23,42,0.2)' }}>
        <div
          style={{
            height: '100%',
            width: `${(globalProg * 100).toFixed(2)}%`,
            background: 'linear-gradient(90deg, #ef4444, #fde047)',
          }}
        />
      </div>

      {/* Subtle Subscribe CTA End Pill in final 3s */}
      {showSubPill ? (
        <div
          style={{
            position: 'absolute',
            top: Math.round(height * 0.73),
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
              backgroundColor: '#ef4444',
              color: '#ffffff',
              border: '3px solid #ffffff',
              fontSize: 14,
              fontWeight: 900,
              padding: '7px 18px',
              borderRadius: 999,
              boxShadow: '0 6px 18px rgba(0,0,0,0.4)',
              textTransform: 'uppercase',
            }}
          >
            ▶ SUBSCRIBE · DAILY COMEDY
          </div>
        </div>
      ) : null}
    </div>
  );
};
