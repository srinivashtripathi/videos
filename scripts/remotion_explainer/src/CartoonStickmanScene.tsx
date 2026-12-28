import React, { useEffect, useRef } from 'react';
import {
  WordTiming,
  FaceMood,
  BodyPose,
  buildSceneBeats,
  computeShotCamera,
  getMouthOpenness,
  getSquashStretch,
  isBlinking,
} from './cartoonMotion';
import {
  drawDynamicVfx,
  drawReactionBadge,
  drawRoundedRectPath,
  drawSpeechBubble,
  drawSpeedLines,
} from './cartoonVfx';

export type { FaceMood };

export interface CartoonStickmanSceneProps {
  rigType: string;
  title: string;
  keyLabels: string[];
  metricBadge: string;
  cameraAngle?: string;
  lensMm?: number;
  narration?: string;
  words?: WordTiming[];
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
}

interface StickmanOpts {
  x: number;
  y: number; // feet ground y
  scale?: number;
  facing?: 1 | -1;
  mood: FaceMood;
  pose: BodyPose;
  capColor?: string;
  apronColor?: string;
  tieColor?: string;
  glasses?: boolean;
  holdingCash?: boolean;
  holdingMug?: boolean;
  holdingBottle?: boolean;
  sweat?: boolean;
  tears?: boolean;
  mouthOpen?: number; // 0..1 lip-sync driven by faster-whisper word timings
  blinking?: boolean; // natural 3-frame blink cycle
  squashX?: number;
  squashY?: number;
  t: number;
  lineW?: number;
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function drawCloud(ctx: CanvasRenderingContext2D, cx: number, cy: number, s: number) {
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.ellipse(cx, cy, 42 * s, 14 * s, 0, 0, Math.PI * 2);
  ctx.ellipse(cx - 22 * s, cy - 8 * s, 20 * s, 15 * s, 0, 0, Math.PI * 2);
  ctx.ellipse(cx + 8 * s, cy - 13 * s, 24 * s, 18 * s, 0, 0, Math.PI * 2);
  ctx.ellipse(cx + 28 * s, cy - 6 * s, 16 * s, 12 * s, 0, 0, Math.PI * 2);
  ctx.fill();
}

function drawCactus(ctx: CanvasRenderingContext2D, x: number, y: number, s: number) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
  ctx.fillStyle = '#739f59';
  ctx.strokeStyle = '#3b582b';
  ctx.lineWidth = 2.5;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  drawRoundedRect(ctx, -8, -58, 16, 62, 8);
  ctx.fill();
  ctx.stroke();
  // Left arm
  ctx.beginPath();
  ctx.moveTo(-8, -28);
  ctx.quadraticCurveTo(-24, -28, -24, -44);
  ctx.lineTo(-14, -44);
  ctx.quadraticCurveTo(-14, -36, -8, -36);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Right arm
  ctx.beginPath();
  ctx.moveTo(8, -22);
  ctx.quadraticCurveTo(22, -22, 22, -38);
  ctx.lineTo(12, -38);
  ctx.quadraticCurveTo(12, -30, 8, -30);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function drawWoodPlank(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  baseColor: string,
  grainColor: string,
  outline = '#4a3520',
) {
  ctx.fillStyle = baseColor;
  ctx.strokeStyle = outline;
  ctx.lineWidth = 2.5;
  ctx.fillRect(x, y, w, h);
  ctx.strokeRect(x, y, w, h);
  // Subtle woodgrain lines
  ctx.strokeStyle = grainColor;
  ctx.lineWidth = 1.4;
  for (let i = 1; i <= 3; i++) {
    const ly = y + (h / 4) * i;
    ctx.beginPath();
    ctx.moveTo(x + 6, ly);
    ctx.bezierCurveTo(x + w * 0.3, ly - 3, x + w * 0.65, ly + 3, x + w - 6, ly);
    ctx.stroke();
  }
}

function drawWrappedSignText(
  ctx: CanvasRenderingContext2D,
  text: string,
  cx: number,
  cy: number,
  maxWidth: number,
  fontSize: number,
  color = '#2b1e12',
) {
  ctx.fillStyle = color;
  ctx.font = `800 ${fontSize}px "DejaVu Sans", Arial, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const words = text.trim().split(/\s+/);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const test = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(test).width > maxWidth && cur) {
      lines.push(cur);
      cur = w;
    } else {
      cur = test;
    }
  }
  if (cur) lines.push(cur);
  const limited = lines.slice(0, 2);
  const lh = fontSize * 1.18;
  const startY = cy - ((limited.length - 1) * lh) / 2;
  limited.forEach((line, i) => {
    ctx.fillText(line, cx, startY + i * lh);
  });
}

function drawWaterBottle(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  s = 1,
  rot = 0,
  waterFill = 0.85,
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.scale(s, s);
  ctx.fillStyle = '#e0f4fc';
  ctx.strokeStyle = '#334e5e';
  ctx.lineWidth = 2;
  drawRoundedRect(ctx, -10, -28, 20, 48, 6);
  ctx.fill();
  ctx.stroke();
  // Water inside
  const wh = Math.max(4, 38 * waterFill);
  ctx.fillStyle = '#7dd3fc';
  drawRoundedRect(ctx, -8, 18 - wh, 16, wh, 3);
  ctx.fill();
  // Neck & blue cap
  ctx.fillStyle = '#bae6fd';
  ctx.fillRect(-5, -34, 10, 6);
  ctx.strokeRect(-5, -34, 10, 6);
  ctx.fillStyle = '#0284c7';
  drawRoundedRect(ctx, -6, -39, 12, 6, 2);
  ctx.fill();
  ctx.stroke();
  // Gloss highlight
  ctx.fillStyle = 'rgba(255,255,255,0.65)';
  ctx.fillRect(-6, -20, 3, 30);
  ctx.restore();
}

function drawGlassDispenser(ctx: CanvasRenderingContext2D, x: number, y: number, s = 1, t = 0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
  // Stand
  ctx.strokeStyle = '#57534e';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(-26, 26);
  ctx.lineTo(-22, 8);
  ctx.lineTo(22, 8);
  ctx.lineTo(26, 26);
  ctx.stroke();
  // Jar body
  ctx.fillStyle = 'rgba(224, 242, 254, 0.85)';
  ctx.strokeStyle = '#334155';
  ctx.lineWidth = 2.5;
  drawRoundedRect(ctx, -28, -58, 56, 68, 16);
  ctx.fill();
  ctx.stroke();
  // Water level
  const wave = Math.sin(t * 2.5) * 1.5;
  ctx.fillStyle = '#7dd3fc';
  ctx.beginPath();
  ctx.moveTo(-25, -24 + wave);
  ctx.quadraticCurveTo(0, -28 - wave, 25, -24 + wave);
  ctx.lineTo(25, 2);
  ctx.quadraticCurveTo(25, 8, 16, 8);
  ctx.lineTo(-16, 8);
  ctx.quadraticCurveTo(-25, 8, -25, 2);
  ctx.closePath();
  ctx.fill();
  // Lid
  ctx.fillStyle = '#94a3b8';
  drawRoundedRect(ctx, -22, -66, 44, 10, 4);
  ctx.fill();
  ctx.stroke();
  // Tap
  ctx.fillStyle = '#475569';
  ctx.fillRect(-5, -2, 10, 8);
  ctx.fillRect(-2, 4, 4, 6);
  // Highlight
  ctx.fillStyle = 'rgba(255,255,255,0.65)';
  ctx.fillRect(-20, -48, 6, 44);
  ctx.restore();
}

function drawCashBundle(ctx: CanvasRenderingContext2D, x: number, y: number, s = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
  for (let i = 0; i < 3; i++) {
    ctx.save();
    ctx.rotate(-0.35 + i * 0.35);
    ctx.fillStyle = '#86efac';
    ctx.strokeStyle = '#14532d';
    ctx.lineWidth = 2;
    ctx.fillRect(-16, -9, 32, 18);
    ctx.strokeRect(-16, -9, 32, 18);
    ctx.fillStyle = '#16a34a';
    ctx.beginPath();
    ctx.arc(0, 0, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  ctx.restore();
}

function drawCoffeeMug(ctx: CanvasRenderingContext2D, x: number, y: number, s = 1, t = 0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s, s);
  // Steam
  ctx.strokeStyle = 'rgba(255,255,255,0.75)';
  ctx.lineWidth = 2.2;
  ctx.lineCap = 'round';
  for (let i = -1; i <= 1; i++) {
    ctx.beginPath();
    const ox = i * 6;
    ctx.moveTo(ox, -18);
    ctx.quadraticCurveTo(ox + Math.sin(t * 4 + i) * 5, -28, ox, -38);
    ctx.stroke();
  }
  // Handle
  ctx.strokeStyle = '#1e293b';
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.arc(12, 0, 7, -Math.PI / 2, Math.PI / 2);
  ctx.stroke();
  // Cup body
  ctx.fillStyle = '#f97316';
  ctx.strokeStyle = '#1e293b';
  ctx.lineWidth = 2.5;
  drawRoundedRect(ctx, -12, -14, 24, 28, 5);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function drawCartoonStickman(ctx: CanvasRenderingContext2D, o: StickmanOpts) {
  const s = o.scale ?? 1;
  const f = o.facing ?? 1;
  const t = o.t;
  const lw = (o.lineW ?? 5.5);

  ctx.save();
  ctx.translate(o.x, o.y);
  ctx.scale(s * (o.squashX ?? 1), s * (o.squashY ?? 1));

  const bob = o.pose === 'laugh_hold_cash' || o.pose === 'wipe_tear'
    ? Math.sin(t * 14) * 3.5
    : o.pose === 'run'
      ? Math.abs(Math.sin(t * 12)) * -8
      : Math.sin(t * 2.5) * 1.5;

  // Ground shadow
  ctx.fillStyle = 'rgba(0,0,0,0.16)';
  ctx.beginPath();
  ctx.ellipse(0, 2, 42, 9, 0, 0, Math.PI * 2);
  ctx.fill();

  const hipX = 0;
  const hipY = -108 + bob;
  const shX = (o.pose === 'typing' || o.pose === 'exhausted_point' ? f * 8 : 0);
  const shY = -182 + bob;
  const headX = shX + (o.pose === 'chug_bottle' ? -f * 4 : o.pose === 'exhausted_point' ? f * 6 : 0);
  const headY = shY - 38;
  const headR = 38;

  // Legs
  const stride = o.pose === 'run' ? Math.sin(t * 12) * 28 : 22;
  const footLX = -stride;
  const footRX = stride;
  const footLY = o.pose === 'run' ? -Math.max(0, Math.sin(t * 12) * 14) : 0;
  const footRY = o.pose === 'run' ? -Math.max(0, -Math.sin(t * 12) * 14) : 0;

  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = lw;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  // Left leg
  ctx.beginPath();
  ctx.moveTo(hipX, hipY);
  ctx.lineTo(footLX * 0.55, hipY + 54);
  ctx.lineTo(footLX, footLY);
  ctx.stroke();

  // Right leg
  ctx.beginPath();
  ctx.moveTo(hipX, hipY);
  ctx.lineTo(footRX * 0.55, hipY + 54);
  ctx.lineTo(footRX, footRY);
  ctx.stroke();

  // Brown cartoon shoes (flat bottom, rounded toe)
  const drawShoe = (sx: number, sy: number, dir: 1 | -1) => {
    ctx.fillStyle = '#784824';
    ctx.strokeStyle = '#1c1208';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(sx - 9 * dir, sy + 2);
    ctx.quadraticCurveTo(sx - 9 * dir, sy - 11, sx + 4 * dir, sy - 10);
    ctx.quadraticCurveTo(sx + 18 * dir, sy - 9, sx + 17 * dir, sy + 2);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  };
  drawShoe(footLX, footLY, f);
  drawShoe(footRX, footRY, f);

  // Torso
  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = lw + 0.5;
  ctx.beginPath();
  ctx.moveTo(hipX, hipY);
  ctx.lineTo(shX, shY);
  ctx.stroke();

  // Optional green apron (PlotTwistToonns seller vibe)
  if (o.apronColor) {
    ctx.fillStyle = o.apronColor;
    ctx.strokeStyle = '#11261a';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(shX - 10, shY + 6);
    ctx.lineTo(shX + 10, shY + 6);
    ctx.lineTo(hipX + 20, hipY + 38);
    ctx.lineTo(hipX - 20, hipY + 38);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // Optional crooked office necktie
  if (o.tieColor) {
    ctx.fillStyle = o.tieColor;
    ctx.strokeStyle = '#1e1b4b';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(shX, shY + 4);
    ctx.lineTo(shX + f * 6, shY + 26);
    ctx.lineTo(shX + f * 2, shY + 38);
    ctx.lineTo(shX - f * 4, shY + 26);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // Arms helper
  let lElbow = { x: shX - 22, y: shY + 34 };
  let lHand = { x: shX - 30, y: shY + 66 };
  let rElbow = { x: shX + 24, y: shY + 34 };
  let rHand = { x: shX + 34, y: shY + 66 };

  if (o.pose === 'laugh_hold_cash') {
    lElbow = { x: shX - 20 * f, y: shY + 34 };
    lHand = { x: shX + 18 * f, y: shY + 28 };
    rElbow = { x: shX + 38 * f, y: shY + 12 };
    rHand = { x: shX + 26 * f, y: headY + 4 };
  } else if (o.pose === 'wipe_tear') {
    lElbow = { x: shX - 32 * f, y: shY + 8 };
    lHand = { x: shX - 22 * f, y: headY + 2 };
    rElbow = { x: shX + 20 * f, y: shY + 38 };
    rHand = { x: shX + 28 * f, y: shY + 68 };
  } else if (o.pose === 'chug_bottle') {
    rElbow = { x: shX + 34 * f, y: shY + 18 };
    rHand = { x: headX + 34 * f, y: headY + 2 };
    lElbow = { x: shX - 24 * f, y: shY + 34 };
    lHand = { x: shX - 28 * f, y: shY + 68 };
  } else if (o.pose === 'point_right') {
    rElbow = { x: shX + 36, y: shY + 12 };
    rHand = { x: shX + 74, y: shY + 6 + Math.sin(t * 5) * 4 };
    lElbow = { x: shX - 24, y: shY + 34 };
    lHand = { x: shX - 32, y: shY + 68 };
  } else if (o.pose === 'point_left') {
    lElbow = { x: shX - 36, y: shY + 12 };
    lHand = { x: shX - 74, y: shY + 6 + Math.sin(t * 5) * 4 };
    rElbow = { x: shX + 24, y: shY + 34 };
    rHand = { x: shX + 32, y: shY + 68 };
  } else if (o.pose === 'exhausted_point') {
    rElbow = { x: shX + 34 * f, y: shY + 22 };
    rHand = { x: shX + 68 * f, y: shY + 16 };
    lElbow = { x: shX - 18 * f, y: shY + 36 };
    lHand = { x: shX - 8 * f, y: shY + 68 };
  } else if (o.pose === 'hands_up_shock') {
    lElbow = { x: shX - 38, y: shY + 6 };
    lHand = { x: shX - 46, y: headY - 8 + Math.sin(t * 8) * 3 };
    rElbow = { x: shX + 38, y: shY + 6 };
    rHand = { x: shX + 46, y: headY - 8 + Math.cos(t * 8) * 3 };
  } else if (o.pose === 'typing') {
    lElbow = { x: shX + 20 * f, y: shY + 30 };
    lHand = { x: shX + 52 * f, y: shY + 26 + Math.sin(t * 22) * 5 };
    rElbow = { x: shX + 28 * f, y: shY + 34 };
    rHand = { x: shX + 60 * f, y: shY + 26 + Math.cos(t * 22) * 5 };
  } else if (o.pose === 'scroll_phone') {
    lElbow = { x: shX + 20 * f, y: shY + 26 };
    lHand = { x: shX + 44 * f, y: shY + 10 };
    rElbow = { x: shX + 26 * f, y: shY + 32 };
    rHand = { x: shX + 46 * f, y: shY + 14 + Math.sin(t * 7) * 6 };
  } else if (o.pose === 'run') {
    const sw = Math.cos(t * 12) * 26;
    lElbow = { x: shX - 16 + sw * 0.5, y: shY + 24 };
    lHand = { x: shX - 8 + sw, y: shY + 40 };
    rElbow = { x: shX + 16 - sw * 0.5, y: shY + 24 };
    rHand = { x: shX + 8 - sw, y: shY + 40 };
  }

  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = lw;
  ctx.beginPath();
  ctx.moveTo(shX, shY);
  ctx.lineTo(lElbow.x, lElbow.y);
  ctx.lineTo(lHand.x, lHand.y);
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(shX, shY);
  ctx.lineTo(rElbow.x, rElbow.y);
  ctx.lineTo(rHand.x, rHand.y);
  ctx.stroke();

  // Mitten hands
  const drawHand = (hx: number, hy: number) => {
    ctx.fillStyle = '#0f0f0f';
    ctx.beginPath();
    ctx.arc(hx, hy, 7.5, 0, Math.PI * 2);
    ctx.fill();
  };
  drawHand(lHand.x, lHand.y);
  drawHand(rHand.x, rHand.y);

  // Held props
  if (o.holdingCash) {
    drawCashBundle(ctx, lHand.x + f * 6, lHand.y - 2, 0.9);
  }
  if (o.holdingMug) {
    drawCoffeeMug(ctx, rHand.x + f * 4, rHand.y - 10, 0.72, t);
  }
  if (o.holdingBottle) {
    drawWaterBottle(ctx, rHand.x + f * 6, rHand.y - 4, 0.95, f * -1.2, 0.55);
  }

  // Round white cel-shaded cartoon head
  ctx.save();
  ctx.translate(headX, headY);
  ctx.beginPath();
  ctx.arc(0, 0, headR, 0, Math.PI * 2);
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  // Soft grey crescent cel shadow inside head
  ctx.save();
  ctx.clip();
  ctx.fillStyle = '#dbe4ee';
  ctx.beginPath();
  ctx.arc(-10 * f, 12, headR * 1.05, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(5 * f, -6, headR * 0.92, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  // Crisp black outline
  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.arc(0, 0, headR, 0, Math.PI * 2);
  ctx.stroke();

  // Facial expressions
  const faceX = f * 6;
  ctx.strokeStyle = '#0f0f0f';
  ctx.fillStyle = '#0f0f0f';
  ctx.lineCap = 'round';

  if (o.mood === 'laugh_tears') {
    // Happy curved closed eyes
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.arc(faceX - 11, -8, 7, Math.PI * 1.1, Math.PI * 1.9);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(faceX + 11, -8, 7, Math.PI * 1.1, Math.PI * 1.9);
    ctx.stroke();
    // Wide open laughing mouth
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.arc(faceX, 4, 17, 0, Math.PI);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    // Teeth band
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(faceX - 13, 4, 26, 6);
    // Tongue
    ctx.fillStyle = '#f472b6';
    ctx.beginPath();
    ctx.ellipse(faceX, 16, 9, 5, 0, 0, Math.PI * 2);
    ctx.fill();
    // Cyan tears of joy
    if (o.tears !== false) {
      const drop = Math.sin(t * 10) * 3;
      ctx.fillStyle = '#67e8f9';
      ctx.strokeStyle = '#0284c7';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(faceX - 24, -2 + drop, 8, 5, -0.4, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.ellipse(faceX + 24, -2 - drop, 8, 5, 0.4, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  } else if (o.mood === 'chug') {
    // Squeezed > < eyes
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(faceX - 16, -12);
    ctx.lineTo(faceX - 7, -6);
    ctx.lineTo(faceX - 16, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(faceX + 16, -12);
    ctx.lineTo(faceX + 7, -6);
    ctx.lineTo(faceX + 16, 0);
    ctx.stroke();
    // Pursed drinking mouth
    ctx.beginPath();
    ctx.arc(faceX + 14 * f, 6, 7, 0, Math.PI * 2);
    ctx.stroke();
  } else if (o.mood === 'exhausted') {
    // Half-lidded tired eyes + under-eye bags
    ctx.lineWidth = 2.6;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -8, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Droopy eyelid
      ctx.fillStyle = '#dbe4ee';
      ctx.beginPath();
      ctx.arc(ex, -8, 8, Math.PI, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Pupil
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex + f * 2, -6, 2.5, 0, Math.PI * 2);
      ctx.fill();
      // Under-eye bag
      ctx.strokeStyle = '#64748b';
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(ex, -3, 6, 0.2, Math.PI - 0.2);
      ctx.stroke();
      ctx.strokeStyle = '#0f0f0f';
      ctx.lineWidth = 2.6;
    }
    // Open panting mouth + sticking-out pink tongue
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.arc(faceX, 13, 10, Math.PI, 0);
    ctx.lineTo(faceX + 10, 17);
    ctx.lineTo(faceX - 10, 17);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fb7185';
    ctx.beginPath();
    ctx.ellipse(faceX + 4 * f, 20, 6, 9, 0.2 * f, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (o.mood === 'shock' || o.mood === 'panic') {
    // Wide round eyes
    ctx.lineWidth = 2.5;
    for (const ex of [faceX - 10, faceX + 10]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -8, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex, -8, 3, 0, Math.PI * 2);
      ctx.fill();
    }
    // Screaming O mouth
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.ellipse(faceX, 12, 9, 12, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  } else if (o.mood === 'smug') {
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(faceX - 10, -8, 6, Math.PI, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(faceX + 10, -8, 6, Math.PI, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(faceX + 2, 4, 13, 0.2, Math.PI - 0.2);
    ctx.stroke();
  } else if (o.mood === 'angry_rage') {
    // Furious V-brows, red cheeks, gritted teeth & popping anger vein
    ctx.fillStyle = 'rgba(239, 68, 68, 0.35)';
    ctx.beginPath();
    ctx.arc(faceX - 18, 2, 7, 0, Math.PI * 2);
    ctx.arc(faceX + 18, 2, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(faceX - 18, -16);
    ctx.lineTo(faceX - 4, -8);
    ctx.moveTo(faceX + 18, -16);
    ctx.lineTo(faceX + 4, -8);
    ctx.stroke();
    ctx.fillStyle = '#0f0f0f';
    ctx.beginPath();
    ctx.arc(faceX - 10, -5, 3.2, 0, Math.PI * 2);
    ctx.arc(faceX + 10, -5, 3.2, 0, Math.PI * 2);
    ctx.fill();
    // Gritted teeth rectangle
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 2.5;
    ctx.fillRect(faceX - 14, 7, 28, 12);
    ctx.strokeRect(faceX - 14, 7, 28, 12);
    ctx.beginPath();
    ctx.moveTo(faceX - 14, 13);
    ctx.lineTo(faceX + 14, 13);
    ctx.moveTo(faceX - 5, 7);
    ctx.lineTo(faceX - 5, 19);
    ctx.moveTo(faceX + 5, 7);
    ctx.lineTo(faceX + 5, 19);
    ctx.stroke();
    // Red cartoon anger vein mark
    ctx.strokeStyle = '#dc2626';
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(16, -28); ctx.lineTo(20, -20); ctx.lineTo(28, -22);
    ctx.moveTo(22, -31); ctx.lineTo(22, -24); ctx.lineTo(29, -26);
    ctx.stroke();
  } else if (o.mood === 'crying_sad') {
    // Waterfall crying streams & trembling frown
    ctx.fillStyle = '#38bdf8';
    ctx.fillRect(faceX - 16, -4, 9, 32);
    ctx.fillRect(faceX + 7, -4, 9, 32);
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(faceX - 11, -7, 6, 0.1, Math.PI - 0.1);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(faceX + 11, -7, 6, 0.1, Math.PI - 0.1);
    ctx.stroke();
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.arc(faceX, 18, 11, Math.PI * 1.1, Math.PI * 1.9);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  } else if (o.mood === 'side_eye') {
    // Bombastic suspicious side-eye
    ctx.lineWidth = 2.6;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.ellipse(ex, -7, 8, 6, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex + 4 * f, -7, 3, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 19, -15); ctx.lineTo(faceX - 3, -15);
    ctx.moveTo(faceX + 3, -16); ctx.lineTo(faceX + 19, -14);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(faceX - 6, 12); ctx.lineTo(faceX + 11, 9);
    ctx.stroke();
  } else if (o.mood === 'eyeroll') {
    // Pupils rolled all the way to the top rim
    ctx.lineWidth = 2.5;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -8, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex, -13, 3, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(faceX - 9, 13);
    ctx.quadraticCurveTo(faceX, 17, faceX + 9, 12);
    ctx.stroke();
  } else if (o.mood === 'confused') {
    // One raised brow, one lowered, squiggly mouth & floating '?'
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 18, -19); ctx.quadraticCurveTo(faceX - 11, -24, faceX - 4, -18);
    ctx.moveTo(faceX + 4, -13); ctx.lineTo(faceX + 18, -15);
    ctx.stroke();
    ctx.fillStyle = '#0f0f0f';
    ctx.beginPath();
    ctx.arc(faceX - 11, -7, 3.2, 0, Math.PI * 2);
    ctx.arc(faceX + 11, -7, 2.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(faceX - 12, 12);
    ctx.bezierCurveTo(faceX - 4, 7, faceX + 4, 17, faceX + 12, 10);
    ctx.stroke();
    ctx.fillStyle = '#0284c7';
    ctx.font = '900 22px "DejaVu Sans", Arial, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('?', headR + 10, -24 + Math.sin(t * 5) * 3);
  } else if (o.mood === 'mind_blown') {
    // Starry shock eyes, jaw-drop mouth & exploding spark lines
    ctx.lineWidth = 2.5;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -8, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex, -8, 2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.ellipse(faceX, 14, 10, 14, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 3;
    for (let i = 0; i < 6; i++) {
      const a = -Math.PI + 0.35 + (i * (Math.PI - 0.7)) / 5;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * (headR + 4), Math.sin(a) * (headR + 4));
      ctx.lineTo(Math.cos(a) * (headR + 16), Math.sin(a) * (headR + 16));
      ctx.stroke();
    }
  } else if (o.mood === 'manic_grin') {
    // "This is fine" unhinged wide eyes + huge clenched teeth smile
    ctx.lineWidth = 2.4;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -9, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex, -9, 1.8, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 2.6;
    drawRoundedRect(ctx, faceX - 18, 4, 36, 15, 7);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(faceX - 18, 11.5); ctx.lineTo(faceX + 18, 11.5);
    ctx.stroke();
    for (let tx = -10; tx <= 10; tx += 10) {
      ctx.beginPath();
      ctx.moveTo(faceX + tx, 4); ctx.lineTo(faceX + tx, 19);
      ctx.stroke();
    }
  } else if (o.mood === 'evil_scheme') {
    // Devious angled brows & sharp smirk
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(faceX - 18, -17); ctx.lineTo(faceX - 4, -9);
    ctx.moveTo(faceX + 18, -17); ctx.lineTo(faceX + 4, -9);
    ctx.stroke();
    ctx.fillStyle = '#f59e0b';
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(faceX - 10, -5, 4, 0, Math.PI * 2);
    ctx.arc(faceX + 10, -5, 4, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.moveTo(faceX - 16, 10);
    ctx.quadraticCurveTo(faceX, 20, faceX + 16, 6);
    ctx.stroke();
  } else if (o.mood === 'disgusted') {
    // Greenish cringe tint + wavy mouth + recoil eyes
    ctx.fillStyle = 'rgba(132, 204, 22, 0.28)';
    ctx.beginPath();
    ctx.arc(0, 0, headR - 3, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 17, -11); ctx.lineTo(faceX - 6, -6); ctx.lineTo(faceX - 17, -1);
    ctx.moveTo(faceX + 17, -11); ctx.lineTo(faceX + 6, -6); ctx.lineTo(faceX + 17, -1);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(faceX - 13, 12);
    ctx.quadraticCurveTo(faceX - 6, 7, faceX, 13);
    ctx.quadraticCurveTo(faceX + 6, 19, faceX + 13, 11);
    ctx.stroke();
  } else if (o.mood === 'love_hearts') {
    // Red heart eyes + happy grin
    const drawHeart = (hx: number, hy: number, r: number) => {
      ctx.fillStyle = '#e11d48';
      ctx.beginPath();
      ctx.moveTo(hx, hy + r);
      ctx.bezierCurveTo(hx - r * 1.4, hy, hx - r * 1.2, hy - r * 1.2, hx, hy - r * 0.35);
      ctx.bezierCurveTo(hx + r * 1.2, hy - r * 1.2, hx + r * 1.4, hy, hx, hy + r);
      ctx.fill();
    };
    drawHeart(faceX - 11, -8, 7);
    drawHeart(faceX + 11, -8, 7);
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(faceX, 5, 11, 0.15, Math.PI - 0.15);
    ctx.stroke();
  } else if (o.mood === 'cool_shades') {
    // Dark glossy sunglasses + cool smirk
    ctx.fillStyle = '#0f172a';
    drawRoundedRect(ctx, faceX - 23, -16, 20, 14, 4);
    ctx.fill();
    drawRoundedRect(ctx, faceX + 3, -16, 20, 14, 4);
    ctx.fill();
    ctx.fillRect(faceX - 3, -13, 6, 4);
    ctx.strokeStyle = 'rgba(255,255,255,0.65)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(faceX - 19, -12); ctx.lineTo(faceX - 12, -5);
    ctx.moveTo(faceX + 7, -12); ctx.lineTo(faceX + 14, -5);
    ctx.stroke();
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 8, 12);
    ctx.quadraticCurveTo(faceX + 4, 15, faceX + 12, 8);
    ctx.stroke();
  } else if (o.mood === 'sleepy_yawn') {
    // Heavy closed lids, big yawn O, floating Zzz
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.arc(faceX - 11, -8, 7, 0.15, Math.PI - 0.15);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(faceX + 11, -8, 7, 0.15, Math.PI - 0.15);
    ctx.stroke();
    ctx.fillStyle = '#5c1414';
    ctx.beginPath();
    ctx.ellipse(faceX, 12, 8, 12, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#475569';
    ctx.font = '900 16px "DejaVu Sans", Arial, sans-serif';
    ctx.fillText('Z', headR + 4, -18 - Math.abs(Math.sin(t * 2)) * 8);
  } else if (o.mood === 'facepalm_cringe') {
    // Tight cringe lids + awkward clenched grimace
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 17, -9); ctx.lineTo(faceX - 5, -9);
    ctx.moveTo(faceX + 5, -9); ctx.lineTo(faceX + 17, -9);
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    drawRoundedRect(ctx, faceX - 15, 6, 30, 11, 5);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(faceX - 6, 6); ctx.lineTo(faceX - 6, 17);
    ctx.moveTo(faceX + 6, 6); ctx.lineTo(faceX + 6, 17);
    ctx.stroke();
  } else if (o.mood === 'blank_stare') {
    // 1000-yard dissociating stare
    ctx.lineWidth = 2.4;
    for (const ex of [faceX - 11, faceX + 11]) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(ex, -8, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f0f0f';
      ctx.beginPath();
      ctx.arc(ex, -8, 1.8, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.beginPath();
    ctx.moveTo(faceX - 7, 13); ctx.lineTo(faceX + 7, 13);
    ctx.stroke();
  } else if (o.mood === 'focused') {
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 17, -14); ctx.lineTo(faceX - 5, -10);
    ctx.moveTo(faceX + 17, -14); ctx.lineTo(faceX + 5, -10);
    ctx.stroke();
    ctx.fillStyle = '#0f0f0f';
    ctx.beginPath();
    ctx.arc(faceX - 10, -6, 3.2, 0, Math.PI * 2);
    ctx.arc(faceX + 10, -6, 3.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(faceX - 9, 12); ctx.lineTo(faceX + 9, 11);
    ctx.stroke();
  } else {
    // Classic deadpan Henry Stickmin vertical oval eyes + flat frown
    ctx.fillStyle = '#0f0f0f';
    ctx.beginPath();
    ctx.ellipse(faceX - 8, -8, 3.2, 8, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.ellipse(faceX + 8, -8, 3.2, 8, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.moveTo(faceX - 10, 12);
    ctx.quadraticCurveTo(faceX, 10, faceX + 10, 13);
    ctx.stroke();
  }

  // Natural blinking lid overlay (for open-eye moods)
  const openEyeMoods: FaceMood[] = ['deadpan', 'focused', 'shock', 'panic', 'side_eye', 'eyeroll', 'confused', 'blank_stare', 'exhausted'];
  if (o.blinking && openEyeMoods.includes(o.mood)) {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(faceX - 20, -17, 40, 17);
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(faceX - 17, -7);
    ctx.lineTo(faceX - 4, -7);
    ctx.moveTo(faceX + 4, -7);
    ctx.lineTo(faceX + 17, -7);
    ctx.stroke();
  }

  // Audio-synced lip-sync mouth flap (driven by faster-whisper word timestamps)
  const lipSyncMoods: FaceMood[] = ['deadpan', 'focused', 'blank_stare', 'confused'];
  if ((o.mouthOpen ?? 0) > 0.16 && lipSyncMoods.includes(o.mood)) {
    const openH = 2.6 + Math.min(1, o.mouthOpen ?? 0) * 6.4;
    // Mask static line mouth cleanly before animating open talking mouth
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.ellipse(faceX, 13, 13, 8.5, 0, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = '#5c1414';
    ctx.strokeStyle = '#0f0f0f';
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.ellipse(faceX, 13, 7.5, openH, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (openH > 5.2) {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(faceX - 4.8, 13 - openH + 1.6, 9.6, 2.6);
    }
  }

  // Sweat drops
  if (o.sweat) {
    const sy = Math.sin(t * 7) * 3;
    ctx.fillStyle = '#7dd3fc';
    ctx.strokeStyle = '#0284c7';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(-headR + 4, -22 + sy);
    ctx.quadraticCurveTo(-headR - 8, -10 + sy, -headR + 2, -6 + sy);
    ctx.quadraticCurveTo(-headR + 10, -10 + sy, -headR + 4, -22 + sy);
    ctx.fill();
    ctx.stroke();
  }

  // Optional glasses
  if (o.glasses) {
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2.5;
    ctx.strokeRect(faceX - 18, -15, 14, 12);
    ctx.strokeRect(faceX + 4, -15, 14, 12);
    ctx.beginPath();
    ctx.moveTo(faceX - 4, -9);
    ctx.lineTo(faceX + 4, -9);
    ctx.stroke();
  }

  // Optional red baseball cap
  if (o.capColor) {
    ctx.fillStyle = o.capColor;
    ctx.strokeStyle = '#2b0d0d';
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.arc(0, -12, headR * 0.96, Math.PI * 1.02, Math.PI * 1.98);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    // Brim
    ctx.beginPath();
    ctx.moveTo(f * 10, -16);
    ctx.quadraticCurveTo(f * 50, -18, f * 52, -10);
    ctx.quadraticCurveTo(f * 32, -8, f * 6, -12);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  ctx.restore();
  ctx.restore();
}

export const CartoonStickmanScene: React.FC<CartoonStickmanSceneProps> = ({
  rigType,
  title,
  keyLabels,
  metricBadge,
  cameraAngle = 'wide establishing',
  lensMm = 35,
  narration = '',
  words = [],
  frame,
  fps,
  durationInFrames,
  width,
  height,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const t = frame / Math.max(1, fps);
    const u = Math.min(1, frame / Math.max(1, durationInFrames - 1));
    const beats = buildSceneBeats(rigType, cameraAngle, title, narration, keyLabels, metricBadge, words);
    const activeBeat = beats.find((b) => u >= b.startFrac && u <= b.endFrac) || beats[beats.length - 1];
    const beat: 0 | 1 | 2 = activeBeat.beatIdx;
    const beatStartFrame = Math.floor(activeBeat.startFrac * Math.max(1, durationInFrames - 1));
    const framesSinceCut = Math.max(0, frame - beatStartFrame);
    const beatSpan = Math.max(0.05, activeBeat.endFrac - activeBeat.startFrac);
    const beatProgress = Math.min(1, Math.max(0, (u - activeBeat.startFrac) / beatSpan));

    const cam = computeShotCamera(activeBeat.camera, beatProgress, framesSinceCut, t, lensMm);
    const sq = getSquashStretch(framesSinceCut);
    const blinkL = isBlinking(frame, fps, 0);
    const blinkR = isBlinking(frame, fps, 1.7);
    const mouthL = getMouthOpenness(words, t, activeBeat.speaker === 'left' || activeBeat.speaker === 'center' || activeBeat.speaker === 'both');
    const mouthR = getMouthOpenness(words, t, activeBeat.speaker === 'right' || activeBeat.speaker === 'both');

    const signA = (keyLabels[0] || title || 'BIG IDEA').toUpperCase().slice(0, 22);
    const signB = (metricBadge || keyLabels[1] || 'FREE STRESS').toUpperCase().slice(0, 18);

    // Apply virtual multi-angle camera transform (AnimateDiff + Anime.js easing)
    ctx.save();
    ctx.translate(width / 2 + cam.panX * width, height / 2 + cam.panY * height);
    ctx.rotate(cam.rotRad);
    ctx.scale(cam.zoom, cam.zoom);
    ctx.translate(-width / 2, -height / 2);

    const groundY = height * 0.675;
    const px = cam.parallaxX * width;

    if (rigType === 'stickman_wallet_cry') {
      // 1. Bright daytime desert market stalls (matching reference cartoon comedy look)
      const sky = ctx.createLinearGradient(0, 0, 0, height * 0.56);
      sky.addColorStop(0, '#58b1e6');
      sky.addColorStop(1, '#cfe9f9');
      ctx.fillStyle = sky;
      ctx.fillRect(-140, -140, width + 280, height + 280);

      drawCloud(ctx, width * 0.16 + Math.sin(t * 0.35) * 12 - px * 0.35, height * 0.24, 0.92);
      drawCloud(ctx, width * 0.8 + Math.cos(t * 0.28) * 12 - px * 0.35, height * 0.2, 1.08);
      drawCloud(ctx, width * 0.48 + Math.sin(t * 0.2) * 10 - px * 0.2, height * 0.14, 0.72);

      // Dunes (mid-parallax)
      ctx.fillStyle = '#e7c98e';
      ctx.beginPath();
      ctx.moveTo(-140, height * 0.50);
      ctx.quadraticCurveTo(width * 0.28 - px * 0.2, height * 0.42, width * 0.54 - px * 0.2, height * 0.47);
      ctx.quadraticCurveTo(width * 0.82 - px * 0.2, height * 0.41, width + 140, height * 0.49);
      ctx.lineTo(width + 140, height + 140);
      ctx.lineTo(-140, height + 140);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = '#efcf96';
      ctx.fillRect(-140, height * 0.53, width + 280, height * 0.62);

      drawCactus(ctx, width * 0.08 - px * 0.2, height * 0.46, 0.65);
      drawCactus(ctx, width * 0.91 - px * 0.2, height * 0.47, 0.78);
      drawCactus(ctx, width * 0.48 - px * 0.2, height * 0.46, 0.45);

      const lx = width * 0.03;
      const lwStall = width * 0.43;
      drawWoodPlank(ctx, lx + 14, height * 0.29, 10, height * 0.24, '#a88156', '#7d5a34');
      drawWoodPlank(ctx, lx + lwStall - 22, height * 0.29, 10, height * 0.24, '#a88156', '#7d5a34');
      drawWoodPlank(ctx, lx, height * 0.29, lwStall, height * 0.095, '#ccac82', '#9c7b52');
      drawWrappedSignText(ctx, signA, lx + lwStall / 2, height * 0.338, lwStall - 18, 21);

      const rx = width * 0.54;
      const rwStall = width * 0.43;
      drawWoodPlank(ctx, rx + 12, height * 0.28, 10, height * 0.25, '#9c7b52', '#6e5232');
      drawWoodPlank(ctx, rx + rwStall - 20, height * 0.28, 10, height * 0.25, '#9c7b52', '#6e5232');
      drawWoodPlank(ctx, rx, height * 0.28, rwStall, height * 0.095, '#e8e2d5', '#c8bfa9');
      drawWrappedSignText(ctx, signB, rx + rwStall / 2, height * 0.328, rwStall - 16, 20);

      drawWoodPlank(ctx, lx - 6, height * 0.525, lwStall + 12, height * 0.12, '#b58d61', '#7d5a34');
      drawWoodPlank(ctx, rx - 6, height * 0.525, rwStall + 12, height * 0.12, '#a67f55', '#735330');
      for (let i = 0; i < 4; i++) drawWaterBottle(ctx, lx + 20 + i * 28, height * 0.502, 0.84, 0, 0.8);
      drawGlassDispenser(ctx, rx + rwStall - 46, height * 0.502, 0.88, t);

      // Always render exactly 2 crisp comedy characters (no duplicate clones)
      drawCartoonStickman(ctx, {
        x: width * 0.28, y: groundY + 4, scale: 0.94, facing: 1,
        mood: activeBeat.moodLeft,
        pose: beat === 1 ? 'chug_bottle' : beat === 2 ? 'exhausted_point' : activeBeat.poseLeft,
        capColor: '#dc2626',
        holdingCash: beat === 0,
        holdingBottle: beat === 1,
        tears: activeBeat.moodLeft === 'laugh_tears',
        sweat: beat === 2,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
      drawCartoonStickman(ctx, {
        x: width * 0.72, y: groundY + 4, scale: 0.94, facing: -1,
        mood: activeBeat.moodRight,
        pose: beat === 1 ? 'chug_bottle' : beat === 2 ? 'exhausted_point' : activeBeat.poseRight,
        apronColor: '#2d6a4f',
        holdingBottle: beat === 1,
        tears: activeBeat.moodRight === 'laugh_tears',
        sweat: beat === 2,
        mouthOpen: mouthR, blinking: blinkR, squashX: sq.sx, squashY: sq.sy, t,
      });
    } else if (rigType === 'stickman_meeting_pain' || rigType === 'stickman_desk_burnout') {
      // 2. Bright sunlit cartoon office / burnout cubicle
      ctx.fillStyle = rigType === 'stickman_desk_burnout' ? '#eef2f6' : '#e5eef5';
      ctx.fillRect(-140, -140, width + 280, height + 280);

      // Subtle diagonal daylight window shaft
      ctx.fillStyle = 'rgba(255, 252, 235, 0.35)';
      ctx.beginPath();
      ctx.moveTo(width * 0.09, height * 0.09);
      ctx.lineTo(width * 0.39, height * 0.09);
      ctx.lineTo(width * 0.62, height * 0.72);
      ctx.lineTo(width * 0.14, height * 0.72);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = '#c8a982';
      ctx.fillRect(-140, height * 0.62, width + 280, height * 0.52);
      ctx.strokeStyle = '#785a3a';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-140, height * 0.62);
      ctx.lineTo(width + 140, height * 0.62);
      ctx.stroke();

      // Window clear above whiteboard
      ctx.fillStyle = '#7dd3fc';
      drawRoundedRectPath(ctx, width * 0.09 - px * 0.15, height * 0.09, width * 0.3, height * 0.145, 8);
      ctx.fill();
      ctx.strokeStyle = '#64748b';
      ctx.lineWidth = 5;
      ctx.stroke();
      drawCloud(ctx, width * 0.22 + Math.sin(t * 0.4) * 8 - px * 0.25, height * 0.16, 0.44);

      // Spinning office wall clock
      const clkX = width * 0.82;
      const clkY = height * 0.16;
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#1e293b';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(clkX, clkY, 34, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(clkX, clkY);
      ctx.lineTo(clkX + Math.cos(t * 5) * 22, clkY + Math.sin(t * 5) * 22);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(clkX, clkY);
      ctx.lineTo(clkX + Math.cos(t * 0.8) * 14, clkY + Math.sin(t * 0.8) * 14);
      ctx.stroke();

      // Whiteboard with handwritten sarcasm sign
      drawWoodPlank(ctx, width * 0.1, height * 0.28, width * 0.8, height * 0.17, '#ffffff', '#f1f5f9', '#8b643c');
      drawWrappedSignText(ctx, signA, width * 0.5, height * 0.34, width * 0.72, 24, '#1e293b');
      drawWrappedSignText(ctx, signB, width * 0.5, height * 0.405, width * 0.68, 18, '#dc2626');

      if (rigType === 'stickman_desk_burnout') {
        // Sticky notes wall accents
        const noteColors = ['#fde047', '#f9a8d4', '#86efac', '#7dd3fc'];
        noteColors.forEach((nc, idx) => {
          ctx.fillStyle = nc;
          ctx.strokeStyle = '#475569';
          ctx.lineWidth = 1.5;
          const nx = width * (0.48 + idx * 0.08);
          const ny = height * (0.14 + (idx % 2) * 0.05);
          ctx.save();
          ctx.translate(nx, ny);
          ctx.rotate(-0.12 + idx * 0.08);
          ctx.fillRect(-14, -14, 28, 28);
          ctx.strokeRect(-14, -14, 28, 28);
          ctx.restore();
        });
      }

      drawCartoonStickman(ctx, {
        x: width * 0.29, y: groundY + 4, scale: 0.94, facing: 1,
        mood: activeBeat.moodLeft, pose: activeBeat.poseLeft,
        holdingMug: beat === 0, sweat: beat >= 1, glasses: true,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
      drawCartoonStickman(ctx, {
        x: width * 0.73, y: groundY + 4, scale: 0.94, facing: -1,
        mood: activeBeat.moodRight, pose: activeBeat.poseRight,
        tieColor: '#dc2626', holdingCash: beat === 0, tears: activeBeat.moodRight === 'laugh_tears',
        mouthOpen: mouthR, blinking: blinkR, squashX: sq.sx, squashY: sq.sy, t,
      });

      // Legged wooden desk / conference table
      drawWoodPlank(ctx, width * 0.1, height * 0.595, 14, height * 0.09, '#8b643c', '#5c4024');
      drawWoodPlank(ctx, width * 0.87, height * 0.595, 14, height * 0.09, '#8b643c', '#5c4024');
      drawWoodPlank(ctx, width * 0.06, height * 0.545, width * 0.88, height * 0.052, '#b58d61', '#7d5a34');
      drawCoffeeMug(ctx, width * 0.18, height * 0.532, 0.72, t);
      // Glowing laptop prop on desk
      ctx.fillStyle = '#334155';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 2.5;
      drawRoundedRectPath(ctx, width * 0.39, height * 0.483, 56, 38, 4);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#7dd3fc';
      ctx.fillRect(width * 0.39 + 5, height * 0.483 + 5, 46, 28);
    } else if (rigType === 'stickman_street_commute') {
      // 3. Rainy cartoon bus stop street (for Monday / commute / social irony)
      const sky = ctx.createLinearGradient(0, 0, 0, height * 0.62);
      sky.addColorStop(0, '#5a708c');
      sky.addColorStop(1, '#9ab0c7');
      ctx.fillStyle = sky;
      ctx.fillRect(-140, -140, width + 280, height + 280);

      // Distant city silhouette (parallax)
      ctx.fillStyle = '#6c829e';
      for (let i = 0; i < 6; i++) {
        const bx = i * (width * 0.19) - px * 0.35;
        const bh = 110 + (i % 3) * 48;
        ctx.fillRect(bx, height * 0.54 - bh, width * 0.17, bh + 40);
      }
      // Sidewalk & road & puddle
      ctx.fillStyle = '#cbd5e1';
      ctx.fillRect(-140, height * 0.56, width + 280, height * 0.52);
      ctx.fillStyle = '#64748b';
      ctx.fillRect(-140, height * 0.72, width + 280, height * 0.38);
      ctx.fillStyle = 'rgba(125, 211, 252, 0.55)';
      ctx.beginPath();
      ctx.ellipse(width * 0.44, height * 0.695, 76, 12, 0, 0, Math.PI * 2);
      ctx.fill();

      // Streetlamp + warm glow cone
      ctx.fillStyle = '#334155';
      ctx.fillRect(width * 0.84, height * 0.19, 10, height * 0.44);
      const lg = ctx.createRadialGradient(width * 0.845, height * 0.2, 6, width * 0.845, height * 0.2, 125);
      lg.addColorStop(0, 'rgba(254, 240, 138, 0.78)');
      lg.addColorStop(1, 'rgba(254, 240, 138, 0)');
      ctx.fillStyle = lg;
      ctx.beginPath();
      ctx.arc(width * 0.845, height * 0.2, 125, 0, Math.PI * 2);
      ctx.fill();

      // Bus shelter back glass & roof canopy
      ctx.fillStyle = '#334155';
      ctx.fillRect(width * 0.1, height * 0.36, 9, height * 0.28);
      ctx.fillRect(width * 0.66, height * 0.36, 9, height * 0.28);
      ctx.fillStyle = 'rgba(226, 232, 240, 0.32)';
      ctx.fillRect(width * 0.11, height * 0.37, width * 0.55, height * 0.23);
      ctx.fillStyle = '#475569';
      ctx.fillRect(width * 0.06, height * 0.34, width * 0.65, 14);

      // Bus stop sign positioned cleanly below upper safe band
      drawWoodPlank(ctx, width * 0.08, height * 0.23, width * 0.58, height * 0.11, '#f8fafc', '#e2e8f0', '#334155');
      drawWrappedSignText(ctx, signA, width * 0.37, height * 0.273, width * 0.52, 20, '#0f172a');
      drawWrappedSignText(ctx, signB, width * 0.37, height * 0.313, width * 0.5, 15, '#dc2626');

      // Proper legged wooden bench with backrest (behind characters)
      drawWoodPlank(ctx, width * 0.15, height * 0.535, width * 0.46, 15, '#a87c4f', '#7d5a34');
      ctx.fillStyle = '#334155';
      ctx.fillRect(width * 0.18, height * 0.55, 8, height * 0.095);
      ctx.fillRect(width * 0.56, height * 0.55, 8, height * 0.095);
      drawWoodPlank(ctx, width * 0.14, height * 0.575, width * 0.48, 17, '#b58858', '#7d5a34');

      drawCartoonStickman(ctx, {
        x: width * 0.34, y: groundY + 4, scale: 0.96, facing: 1,
        mood: activeBeat.moodLeft, pose: activeBeat.poseLeft,
        capColor: '#1e293b', holdingMug: true, sweat: beat >= 1,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
      drawCartoonStickman(ctx, {
        x: width * 0.72, y: groundY + 4, scale: 0.96, facing: -1,
        mood: activeBeat.moodRight, pose: activeBeat.poseRight,
        tieColor: '#dc2626', mouthOpen: mouthR, blinking: blinkR, squashX: sq.sx, squashY: sq.sy, t,
      });
    } else if (rigType === 'stickman_bank_chart') {
      // 4. Crisp boardroom / economy crashing chart world
      ctx.fillStyle = '#ecfdf5';
      ctx.fillRect(-140, -140, width + 280, height + 280);
      ctx.fillStyle = '#a7f3d0';
      ctx.fillRect(-140, height * 0.58, width + 280, height * 0.56);

      // Giant crashing chart board clear below upper badge/speech zone (y >= 0.23)
      drawWoodPlank(ctx, width * 0.08, height * 0.235, width * 0.84, height * 0.285, '#ffffff', '#f8fafc', '#0f766e');
      drawWrappedSignText(ctx, signA, width * 0.5, height * 0.282, width * 0.76, 22, '#0f172a');
      drawWrappedSignText(ctx, signB, width * 0.5, height * 0.326, width * 0.72, 17, '#dc2626');
      // Animated crashing line graph
      ctx.strokeStyle = '#dc2626';
      ctx.lineWidth = 6;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      const pts = [
        [width * 0.16, height * 0.405],
        [width * 0.32, height * 0.375],
        [width * 0.48, height * 0.42],
        [width * 0.64, height * 0.38],
        [width * 0.82, height * (0.39 + u * 0.1)],
      ];
      ctx.beginPath();
      pts.forEach(([px0, py0], idx) => (idx === 0 ? ctx.moveTo(px0, py0) : ctx.lineTo(px0, py0)));
      ctx.stroke();

      drawCartoonStickman(ctx, {
        x: width * 0.29, y: groundY + 4, scale: 0.94, facing: 1,
        mood: activeBeat.moodLeft, pose: activeBeat.poseLeft,
        glasses: true, sweat: beat >= 1,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
      drawCartoonStickman(ctx, {
        x: width * 0.73, y: groundY + 4, scale: 0.94, facing: -1,
        mood: activeBeat.moodRight, pose: activeBeat.poseRight,
        tieColor: '#16a34a', holdingCash: true,
        mouthOpen: mouthR, blinking: blinkR, squashX: sq.sx, squashY: sq.sy, t,
      });
    } else if (rigType === 'stickman_brain_overthink') {
      // 5. Cozy evening bedroom with moon window & 03:00 AM clock
      const wall = ctx.createLinearGradient(0, 0, 0, height);
      wall.addColorStop(0, '#1e3a5f');
      wall.addColorStop(1, '#314e72');
      ctx.fillStyle = wall;
      ctx.fillRect(-140, -140, width + 280, height + 280);
      ctx.fillStyle = '#5c4632';
      ctx.fillRect(-140, height * 0.60, width + 280, height * 0.54);

      ctx.fillStyle = '#0f172a';
      drawRoundedRectPath(ctx, width * 0.1 - px * 0.15, height * 0.21, width * 0.3, height * 0.17, 8);
      ctx.fill();
      ctx.strokeStyle = '#cbd5e1';
      ctx.lineWidth = 4;
      ctx.stroke();
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.arc(width * 0.26 - px * 0.18, height * 0.275, 19, 0, Math.PI * 2);
      ctx.fill();

      drawWoodPlank(ctx, width * 0.55, height * 0.23, width * 0.35, height * 0.09, '#1e293b', '#0f172a', '#64748b');
      drawWrappedSignText(ctx, '03:00 AM', width * 0.725, height * 0.275, width * 0.3, 24, '#f43f5e');

      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 3.5;
      drawRoundedRectPath(ctx, width * 0.1, height * 0.38, width * 0.8, height * 0.125, 24);
      ctx.fill();
      ctx.stroke();
      drawWrappedSignText(ctx, signA, width * 0.5, height * 0.425, width * 0.72, 21, '#0f172a');
      drawWrappedSignText(ctx, signB, width * 0.5, height * 0.472, width * 0.68, 17, '#e11d48');

      drawCartoonStickman(ctx, {
        x: width * 0.5, y: groundY + 4, scale: 1.04, facing: 1,
        mood: activeBeat.moodLeft, pose: activeBeat.poseLeft, sweat: beat >= 1,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
    } else if (rigType === 'stickman_phone_doomscroll') {
      // 6. Warm living room + giant scrolling smartphone
      ctx.fillStyle = '#fef3c7';
      ctx.fillRect(-140, -140, width + 280, height + 280);
      ctx.fillStyle = '#d6b48c';
      ctx.fillRect(-140, height * 0.60, width + 280, height * 0.54);

      drawWoodPlank(ctx, width * 0.08, height * 0.225, width * 0.84, height * 0.105, '#ffffff', '#f8fafc', '#334155');
      drawWrappedSignText(ctx, signA, width * 0.5, height * 0.268, width * 0.78, 22, '#0f172a');
      drawWrappedSignText(ctx, signB, width * 0.5, height * 0.308, width * 0.72, 17, '#0284c7');

      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 4;
      drawRoundedRectPath(ctx, width * 0.58, height * 0.36, width * 0.3, height * 0.29, 18);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#e0f2fe';
      drawRoundedRectPath(ctx, width * 0.605, height * 0.382, width * 0.25, height * 0.235, 8);
      ctx.fill();
      for (let i = 0; i < 3; i++) {
        const cy = height * 0.395 + ((t * 48 + i * 70) % 190);
        if (cy < height * 0.575) {
          ctx.fillStyle = i % 2 === 0 ? '#38bdf8' : '#fbbf24';
          drawRoundedRectPath(ctx, width * 0.62, cy, width * 0.22, 30, 6);
          ctx.fill();
        }
      }

      drawCartoonStickman(ctx, {
        x: width * 0.31, y: groundY + 4, scale: 0.98, facing: 1,
        mood: activeBeat.moodLeft, pose: activeBeat.poseLeft,
        sweat: beat === 2, capColor: '#2563eb',
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
    } else {
      // 7. Bright sky track / gym with animated treadmill belt
      const sky = ctx.createLinearGradient(0, 0, 0, height * 0.62);
      sky.addColorStop(0, '#7cc6ee');
      sky.addColorStop(1, '#dcf0fa');
      ctx.fillStyle = sky;
      ctx.fillRect(-140, -140, width + 280, height + 280);
      drawCloud(ctx, width * 0.22 + Math.sin(t * 0.3) * 12 - px * 0.35, height * 0.22, 0.85);
      drawCloud(ctx, width * 0.78 + Math.cos(t * 0.25) * 12 - px * 0.35, height * 0.26, 0.75);

      ctx.fillStyle = '#cbd5e1';
      ctx.fillRect(-140, height * 0.58, width + 280, height * 0.56);

      drawWoodPlank(ctx, width * 0.08, height * 0.225, width * 0.84, height * 0.115, '#fef9c3', '#fde047', '#854d0e');
      drawWrappedSignText(ctx, signA, width * 0.5, height * 0.268, width * 0.78, 22, '#422006');
      drawWrappedSignText(ctx, signB, width * 0.5, height * 0.312, width * 0.72, 17, '#dc2626');

      ctx.fillStyle = '#475569';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 3.5;
      drawRoundedRectPath(ctx, width * 0.16, groundY - 12, width * 0.5, 22, 10);
      ctx.fill();
      ctx.stroke();

      drawCartoonStickman(ctx, {
        x: width * 0.4, y: groundY - 10, scale: 0.94, facing: 1,
        mood: activeBeat.moodLeft, pose: 'run', sweat: beat >= 1,
        mouthOpen: mouthL, blinking: blinkL, squashX: sq.sx, squashY: sq.sy, t,
      });
      drawCartoonStickman(ctx, {
        x: width * 0.78, y: groundY + 4, scale: 0.92, facing: -1,
        mood: activeBeat.moodRight, pose: 'point_left',
        tieColor: '#dc2626', holdingCash: true,
        mouthOpen: mouthR, blinking: blinkR, squashX: sq.sx, squashY: sq.sy, t,
      });
    }

    // Dynamic comic VFX layer (in world space)
    drawDynamicVfx(ctx, activeBeat.vfx, width, height, t, beatProgress);
    ctx.restore();

    // Screen-space whip-pan speed lines & speech/reaction pop-ins (strictly inside upper safe band, never over signs)
    if (cam.speedLineAlpha > 0.02) {
      drawSpeedLines(ctx, width, height, cam.speedLineAlpha, t);
    }

    const isRightSpeaker = activeBeat.speaker === 'right';
    drawReactionBadge(
      ctx,
      isRightSpeaker ? width * 0.78 : width * 0.22,
      height * 0.068,
      activeBeat.reactionTag,
      beatProgress,
      t,
    );
    if (activeBeat.speechText) {
      drawSpeechBubble(
        ctx,
        isRightSpeaker ? width * 0.62 : width * 0.38,
        height * 0.145,
        activeBeat.speechText,
        isRightSpeaker ? 'right' : 'left',
        beatProgress,
      );
    }

    // Brief 2-frame transition flash on intra-scene camera cuts
    if (cam.flashAlpha > 0.01) {
      ctx.fillStyle = `rgba(255, 255, 255, ${cam.flashAlpha})`;
      ctx.fillRect(0, 0, width, height);
    }
  }, [rigType, title, keyLabels, metricBadge, cameraAngle, lensMm, narration, words, frame, fps, durationInFrames, width, height]);

  return <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />;
};
