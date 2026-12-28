import { VfxType, easeOutBack } from './cartoonMotion';

export function drawRoundedRectPath(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.lineTo(x + w - rad, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
  ctx.lineTo(x + w, y + h - rad);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  ctx.lineTo(x + rad, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
  ctx.lineTo(x, y + rad);
  ctx.quadraticCurveTo(x, y, x + rad, y);
  ctx.closePath();
}

export function drawImpactStarburst(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  rInner: number,
  rOuter: number,
  spikes: number,
  fill: string,
  stroke = '#0f0f0f',
  rot = 0,
) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.beginPath();
  for (let i = 0; i < spikes * 2; i++) {
    const r = i % 2 === 0 ? rOuter : rInner;
    const a = (i * Math.PI) / spikes;
    const x = Math.cos(a) * r;
    const y = Math.sin(a) * r;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = stroke;
  ctx.stroke();
  ctx.restore();
}

export function drawSpeechBubble(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  tailDir: 'left' | 'right' | 'down',
  progress: number, // 0..1 since beat start
  bgColor = '#ffffff',
  textColor = '#0f0f0f',
) {
  const clean = (text || '').trim();
  if (!clean) return;
  const pop = easeOutBack(Math.min(1, progress / 0.25));
  if (pop <= 0.02) return;

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(pop, pop);

  ctx.font = '900 16px "DejaVu Sans", Arial, sans-serif';
  const words = clean.split(/\s+/);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const test = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(test).width > 152 && cur) {
      lines.push(cur);
      cur = w;
    } else {
      cur = test;
    }
  }
  if (cur) lines.push(cur);
  const shown = lines.slice(0, 2);
  const maxW = Math.max(70, ...shown.map((l) => ctx.measureText(l).width));
  const bw = maxW + 24;
  const bh = shown.length * 19 + 15;

  // Hard cartoon drop shadow
  ctx.fillStyle = 'rgba(15, 15, 15, 0.25)';
  drawRoundedRectPath(ctx, -bw / 2 + 4, -bh / 2 + 4, bw, bh, 14);
  ctx.fill();

  // Main bubble
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = 3;
  drawRoundedRectPath(ctx, -bw / 2, -bh / 2, bw, bh, 14);
  ctx.fill();
  ctx.stroke();

  // Tail triangle
  ctx.beginPath();
  if (tailDir === 'left') {
    ctx.moveTo(-bw * 0.28, bh / 2 - 2);
    ctx.lineTo(-bw * 0.4, bh / 2 + 16);
    ctx.lineTo(-bw * 0.08, bh / 2 - 2);
  } else if (tailDir === 'right') {
    ctx.moveTo(bw * 0.08, bh / 2 - 2);
    ctx.lineTo(bw * 0.4, bh / 2 + 16);
    ctx.lineTo(bw * 0.28, bh / 2 - 2);
  } else {
    ctx.moveTo(-10, bh / 2 - 2);
    ctx.lineTo(0, bh / 2 + 16);
    ctx.lineTo(10, bh / 2 - 2);
  }
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Cover seam inside bubble
  ctx.fillStyle = bgColor;
  ctx.fillRect(-bw * 0.35, bh / 2 - 6, bw * 0.7, 7);

  ctx.fillStyle = textColor;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const startY = -((shown.length - 1) * 21) / 2;
  shown.forEach((l, i) => ctx.fillText(l, 0, startY + i * 21));

  ctx.restore();
}

export function drawReactionBadge(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  label: string,
  progress: number,
  t: number,
) {
  if (!label) return;
  const pop = easeOutBack(Math.min(1, progress / 0.2));
  if (pop <= 0.02) return;
  ctx.save();
  ctx.translate(x, y + Math.sin(t * 7) * 3);
  ctx.rotate(-0.08 + Math.sin(t * 4) * 0.03);
  ctx.scale(pop, pop);

  ctx.font = '900 17px "DejaVu Sans", Arial, sans-serif';
  const tw = ctx.measureText(label).width;
  const bw = tw + 24;
  const bh = 32;

  ctx.fillStyle = '#0f0f0f';
  drawRoundedRectPath(ctx, -bw / 2 + 3, -bh / 2 + 3, bw, bh, 8);
  ctx.fill();

  ctx.fillStyle = '#fde047';
  ctx.strokeStyle = '#0f0f0f';
  ctx.lineWidth = 3;
  drawRoundedRectPath(ctx, -bw / 2, -bh / 2, bw, bh, 8);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#0f0f0f';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(label, 0, 1);
  ctx.restore();
}

export function drawSpeedLines(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  alpha: number,
  t: number,
) {
  if (alpha <= 0.02) return;
  ctx.save();
  ctx.globalAlpha = Math.min(1, alpha);
  const cx = width * 0.5;
  const cy = height * 0.48;
  ctx.strokeStyle = '#ffffff';
  ctx.lineCap = 'round';
  for (let i = 0; i < 20; i++) {
    const a = (i / 20) * Math.PI * 2 + Math.sin(t * 25 + i) * 0.05;
    const r0 = Math.min(width, height) * (0.36 + (i % 3) * 0.06);
    const r1 = Math.max(width, height) * 0.85;
    ctx.lineWidth = i % 2 === 0 ? 4 : 2;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
    ctx.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
    ctx.stroke();
  }
  ctx.restore();
}

export function drawDynamicVfx(
  ctx: CanvasRenderingContext2D,
  vfx: VfxType,
  width: number,
  height: number,
  t: number,
  beatProgress: number,
) {
  if (vfx === 'none') return;

  if (vfx === 'speed_lines') {
    drawSpeedLines(ctx, width, height, 0.35 * (0.6 + 0.4 * Math.sin(t * 20)), t);
  } else if (vfx === 'impact_burst') {
    drawImpactStarburst(
      ctx,
      width * 0.5,
      height * 0.44,
      width * 0.22,
      width * 0.38,
      14,
      'rgba(253, 224, 71, 0.24)',
      'rgba(234, 88, 12, 0.38)',
      t * 0.6,
    );
    drawSpeedLines(ctx, width, height, 0.22, t);
  } else if (vfx === 'rain') {
    ctx.save();
    ctx.strokeStyle = 'rgba(186, 230, 253, 0.68)';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    for (let i = 0; i < 38; i++) {
      const rx = ((i * 73 + t * -180) % (width + 120) + (width + 120)) % (width + 120) - 60;
      const ry = ((i * 97 + t * 620) % (height + 80)) - 40;
      ctx.beginPath();
      ctx.moveTo(rx, ry);
      ctx.lineTo(rx - 12, ry + 34);
      ctx.stroke();
    }
    ctx.restore();
  } else if (vfx === 'cash_rain') {
    for (let i = 0; i < 8; i++) {
      const x = ((i * 89 + Math.sin(t * 2.4 + i) * 35) % (width - 40)) + 20;
      const y = ((t * 110 + i * 130) % (height * 0.88)) - 20;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.sin(t * 3 + i) * 0.55);
      ctx.fillStyle = '#86efac';
      ctx.strokeStyle = '#14532d';
      ctx.lineWidth = 2;
      ctx.fillRect(-14, -8, 28, 16);
      ctx.strokeRect(-14, -8, 28, 16);
      ctx.fillStyle = '#15803d';
      ctx.font = '900 11px "DejaVu Sans", Arial, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('$', 0, 1);
      ctx.restore();
    }
  } else if (vfx === 'email_storm') {
    for (let i = 0; i < 6; i++) {
      const x = ((i * 97 + Math.cos(t * 2 + i) * 28) % (width - 60)) + 30;
      const y = ((t * 95 + i * 140) % (height * 0.8)) - 20;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.sin(t * 3.5 + i) * 0.35);
      ctx.fillStyle = '#fef2f2';
      ctx.strokeStyle = '#dc2626';
      ctx.lineWidth = 2.4;
      drawRoundedRectPath(ctx, -16, -11, 32, 22, 3);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-16, -11);
      ctx.lineTo(0, 2);
      ctx.lineTo(16, -11);
      ctx.stroke();
      // Notification dot
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(14, -10, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  } else if (vfx === 'heart_float') {
    for (let i = 0; i < 6; i++) {
      const x = width * (0.14 + (i * 0.14)) + Math.sin(t * 3 + i) * 14;
      const y = height * 0.65 - ((t * 60 + i * 90) % (height * 0.48));
      const r = 8 + (i % 2) * 3;
      ctx.fillStyle = i % 2 === 0 ? '#f43f5e' : '#fb7185';
      ctx.beginPath();
      ctx.moveTo(x, y + r);
      ctx.bezierCurveTo(x - r * 1.4, y, x - r * 1.2, y - r * 1.2, x, y - r * 0.35);
      ctx.bezierCurveTo(x + r * 1.2, y - r * 1.2, x + r * 1.4, y, x, y + r);
      ctx.fill();
    }
  } else if (vfx === 'angry_steam') {
    for (let i = 0; i < 4; i++) {
      const life = ((t * 1.4 + i * 0.25) % 1);
      const sx = width * (i % 2 === 0 ? 0.22 : 0.78) + (i % 2 === 0 ? -1 : 1) * life * 32;
      const sy = height * 0.42 - life * 58;
      ctx.fillStyle = `rgba(255, 255, 255, ${(1 - life) * 0.85})`;
      ctx.strokeStyle = `rgba(220, 38, 38, ${(1 - life) * 0.6})`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(sx, sy, 8 + life * 12, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  } else if (vfx === 'zzz_float') {
    for (let i = 0; i < 3; i++) {
      const life = ((t * 0.65 + i * 0.33) % 1);
      ctx.fillStyle = `rgba(226, 232, 240, ${1 - life})`;
      ctx.font = `900 ${Math.round(18 + life * 16)}px "DejaVu Sans", Arial, sans-serif`;
      ctx.fillText('Z', width * 0.58 + life * 28, height * 0.45 - life * 85);
    }
  } else if (vfx === 'question_burst') {
    for (let i = 0; i < 4; i++) {
      const pop = easeOutBack(Math.min(1, beatProgress / 0.3));
      const qx = width * (i % 2 === 0 ? 0.2 : 0.8) + Math.sin(t * 4 + i) * 6;
      const qy = height * (0.28 + i * 0.08);
      ctx.save();
      ctx.translate(qx, qy);
      ctx.scale(pop, pop);
      ctx.fillStyle = '#0284c7';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.font = '900 32px "DejaVu Sans", Arial, sans-serif';
      ctx.textAlign = 'center';
      ctx.strokeText('?', 0, 0);
      ctx.fillText('?', 0, 0);
      ctx.restore();
    }
  } else if (vfx === 'sweat_storm') {
    for (let i = 0; i < 6; i++) {
      const life = ((t * 1.6 + i * 0.16) % 1);
      const sx = width * (0.22 + (i % 3) * 0.26) + (i % 2 === 0 ? -1 : 1) * life * 20;
      const sy = height * 0.44 + life * 45;
      ctx.fillStyle = `rgba(125, 211, 252, ${1 - life})`;
      ctx.beginPath();
      ctx.ellipse(sx, sy, 4, 8, (i % 2 === 0 ? 0.35 : -0.35), 0, Math.PI * 2);
      ctx.fill();
    }
  }
}
