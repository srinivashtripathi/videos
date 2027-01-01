// Shared types + Canvas2D primitives for the "mechanics of everything" rig library.
// Every rig draws in a local box of roughly [-440, 440] x [-440, 440] centred on the origin.

export type Vec = { x: number; y: number };

export type Palette = {
  id: string;
  accent: string;
  accent2: string;
  metal: string;
  metalDark: string;
  metalLight: string;
  ink: string;
  paper: string;
};

export const PALETTES: Record<string, Palette> = {
  amber: { id: 'amber', accent: '#F59E0B', accent2: '#22D3EE', metal: '#8A94A6', metalDark: '#3B4353', metalLight: '#CAD1DC', ink: '#0B1020', paper: '#F8FAFC' },
  cyan: { id: 'cyan', accent: '#22D3EE', accent2: '#F59E0B', metal: '#8794A8', metalDark: '#394357', metalLight: '#C8D0DC', ink: '#0B1020', paper: '#F8FAFC' },
  mint: { id: 'mint', accent: '#34D399', accent2: '#F472B6', metal: '#8C96A4', metalDark: '#3C4452', metalLight: '#CBD2DA', ink: '#0B1020', paper: '#F8FAFC' },
  rose: { id: 'rose', accent: '#FB7185', accent2: '#FBBF24', metal: '#8F96A6', metalDark: '#3E4454', metalLight: '#CDD2DC', ink: '#0B1020', paper: '#F8FAFC' },
};

export type RigCtx = {
  ctx: CanvasRenderingContext2D;
  t: number; // continuous mechanism time in seconds (scene_start + local) so motion never resets on cuts
  explode: number; // 0..1 exploded-view amount
  xray: boolean; // cross-section draw style (translucent fills + hatching)
  highlight: string | null;
  focus?: string | null; // part-focus scenes: this part is drawn at full strength, everything else ghosted
  focusLift?: number; // 0..1 how far the focused part is lifted out toward the camera
  palette: Palette;
  mode: string;
  anchors: Record<string, Vec>;
  offsets: Record<string, Vec>; // per-part exploded offsets
};

export type RigFn = (rc: RigCtx) => void;

export const TAU = Math.PI * 2;
export const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (t: number) => { const c = clamp(t, 0, 1); return c * c * (3 - 2 * c); };
export const pulse = (t: number, hz = 1) => 0.5 + 0.5 * Math.sin(t * TAU * hz);
export const tri = (p: number) => 1 - Math.abs(((p % 1) + 1) % 1 * 2 - 1); // 0→1→0 triangle wave over one period

export function ex(rc: RigCtx, id: string): Vec {
  const o = rc.offsets[id];
  if (!o) return { x: 0, y: 0 };
  const e = smooth(rc.explode);
  return { x: o.x * e, y: o.y * e };
}

export function hexA(hex: string, a: number): string {
  const h = hex.replace('#', '');
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}

export function fillFor(rc: RigCtx, color: string): string {
  return rc.xray ? hexA(rc.palette.accent2, 0.14) : color;
}

export function strokeFor(rc: RigCtx, color: string): string {
  return rc.xray ? rc.palette.accent2 : color;
}

// Registers a part anchor and wraps its drawing in highlight glow / xray styling.
export function part(rc: RigCtx, id: string, anchor: Vec, draw: () => void): void {
  const off = ex(rc, id);
  rc.anchors[id] = { x: anchor.x + off.x, y: anchor.y + off.y };
  const { ctx } = rc;
  const isFocus = !!rc.focus && rc.focus === id;
  ctx.save();
  ctx.translate(off.x, off.y);
  if (rc.focus) {
    // Ghost every non-focused part; the focused part pops forward at full strength with a scale lift.
    if (isFocus) {
      ctx.globalAlpha = 1;
      const lift = 1 + 0.12 * (rc.focusLift ?? 1);
      ctx.translate(anchor.x, anchor.y);
      ctx.scale(lift, lift);
      ctx.translate(-anchor.x, -anchor.y);
      ctx.shadowColor = rc.palette.accent;
      ctx.shadowBlur = 34 + 16 * pulse(rc.t, 1.2);
    } else {
      ctx.globalAlpha = Math.min(ctx.globalAlpha, 0.22);
    }
  } else if (rc.highlight === id) {
    ctx.shadowColor = rc.palette.accent;
    ctx.shadowBlur = 26 + 14 * pulse(rc.t, 1.4);
  }
  if (rc.xray) ctx.lineWidth = 2.5;
  draw();
  ctx.restore();
  if (isFocus && !rc.xray) {
    ctx.save();
    ctx.globalAlpha = 1;
    ctx.strokeStyle = hexA(rc.palette.accent, 0.5 + 0.4 * pulse(rc.t, 1.2));
    ctx.lineWidth = 4;
    ctx.setLineDash([14, 10]);
    ctx.lineDashOffset = -rc.t * 50;
    ctx.beginPath();
    ctx.arc(rc.anchors[id].x, rc.anchors[id].y, 74, 0, TAU);
    ctx.stroke();
    ctx.restore();
    return;
  }
  if (rc.highlight === id && !rc.xray) {
    // second pass: crisp accent outline ring around the anchor
    ctx.save();
    ctx.strokeStyle = hexA(rc.palette.accent, 0.55 + 0.35 * pulse(rc.t, 1.4));
    ctx.lineWidth = 3;
    ctx.setLineDash([10, 8]);
    ctx.lineDashOffset = -rc.t * 40;
    ctx.beginPath();
    ctx.arc(rc.anchors[id].x, rc.anchors[id].y, 58, 0, TAU);
    ctx.stroke();
    ctx.restore();
  }
}

export function hatch(rc: RigCtx, pathFn: () => void, spacing = 14): void {
  if (!rc.xray) return;
  const { ctx } = rc;
  ctx.save();
  ctx.beginPath();
  pathFn();
  ctx.clip();
  ctx.strokeStyle = hexA(rc.palette.accent2, 0.35);
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  for (let d = -1600; d < 1600; d += spacing) {
    ctx.moveTo(d, -800);
    ctx.lineTo(d + 800, 800);
  }
  ctx.stroke();
  ctx.restore();
}

export function fillStroke(rc: RigCtx, color: string, lineWidth = 4, strokeColor?: string): void {
  const { ctx } = rc;
  ctx.fillStyle = fillFor(rc, color);
  ctx.fill();
  ctx.lineWidth = rc.xray ? 2.5 : lineWidth;
  ctx.strokeStyle = strokeFor(rc, strokeColor || rc.palette.metalDark);
  ctx.stroke();
}

export function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rr = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.lineTo(x + w - rr, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
  ctx.lineTo(x + w, y + h - rr);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  ctx.lineTo(x + rr, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
  ctx.lineTo(x, y + rr);
  ctx.quadraticCurveTo(x, y, x + rr, y);
  ctx.closePath();
}

export function box(rc: RigCtx, x: number, y: number, w: number, h: number, color: string, r = 8, lw = 4): void {
  roundRect(rc.ctx, x, y, w, h, r);
  fillStroke(rc, color, lw);
  hatch(rc, () => roundRect(rc.ctx, x, y, w, h, r));
}

export function disc(rc: RigCtx, cx: number, cy: number, r: number, color: string, lw = 4): void {
  const { ctx } = rc;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, TAU);
  fillStroke(rc, color, lw);
  hatch(rc, () => { ctx.beginPath(); ctx.arc(cx, cy, r, 0, TAU); });
}

export function rod(rc: RigCtx, x1: number, y1: number, x2: number, y2: number, w: number, color: string): void {
  const { ctx } = rc;
  const a = Math.atan2(y2 - y1, x2 - x1);
  const len = Math.hypot(x2 - x1, y2 - y1);
  ctx.save();
  ctx.translate(x1, y1);
  ctx.rotate(a);
  roundRect(ctx, 0, -w / 2, len, w, w / 2);
  fillStroke(rc, color, 3.5);
  hatch(rc, () => roundRect(ctx, 0, -w / 2, len, w, w / 2));
  ctx.restore();
}

export function pin(rc: RigCtx, x: number, y: number, r = 9): void {
  const { ctx } = rc;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, TAU);
  ctx.fillStyle = rc.xray ? hexA(rc.palette.accent2, 0.5) : rc.palette.metalDark;
  ctx.fill();
  ctx.beginPath();
  ctx.arc(x, y, r * 0.45, 0, TAU);
  ctx.fillStyle = rc.xray ? rc.palette.accent2 : rc.palette.metalLight;
  ctx.fill();
}

export function gearPath(ctx: CanvasRenderingContext2D, cx: number, cy: number, r: number, teeth: number, angle: number, depth = 0.16): void {
  const ro = r * (1 + depth * 0.5);
  const ri = r * (1 - depth * 0.5);
  const n = Math.max(6, Math.round(teeth));
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const a0 = angle + (i / n) * TAU;
    const a1 = a0 + (0.22 / n) * TAU;
    const a2 = a0 + (0.5 / n) * TAU;
    const a3 = a0 + (0.72 / n) * TAU;
    const pts: Array<[number, number]> = [
      [cx + ri * Math.cos(a0), cy + ri * Math.sin(a0)],
      [cx + ro * Math.cos(a1), cy + ro * Math.sin(a1)],
      [cx + ro * Math.cos(a2), cy + ro * Math.sin(a2)],
      [cx + ri * Math.cos(a3), cy + ri * Math.sin(a3)],
    ];
    for (const [px, py] of pts) {
      if (i === 0 && px === pts[0][0] && py === pts[0][1]) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
  }
  ctx.closePath();
}

export function gear(rc: RigCtx, cx: number, cy: number, r: number, teeth: number, angle: number, color: string, spokes = 4): void {
  const { ctx } = rc;
  gearPath(ctx, cx, cy, r, teeth, angle);
  fillStroke(rc, color, 4);
  hatch(rc, () => gearPath(ctx, cx, cy, r, teeth, angle));
  // web + spokes
  if (r > 60) {
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.66, 0, TAU);
    ctx.fillStyle = rc.xray ? 'rgba(0,0,0,0)' : rc.palette.metalDark;
    ctx.fill();
    for (let i = 0; i < spokes; i++) {
      const a = angle + (i / spokes) * TAU;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(a);
      roundRect(ctx, -r * 0.09, -r * 0.62, r * 0.18, r * 1.24, 6);
      ctx.fillStyle = fillFor(rc, color);
      ctx.fill();
      ctx.restore();
    }
  }
  ctx.beginPath();
  ctx.arc(cx, cy, Math.max(10, r * 0.2), 0, TAU);
  fillStroke(rc, rc.palette.metalLight, 3);
  pin(rc, cx, cy, Math.max(6, r * 0.07));
}

export function sawGearPath(ctx: CanvasRenderingContext2D, cx: number, cy: number, r: number, teeth: number, angle: number, depth = 0.18): void {
  const ro = r;
  const ri = r * (1 - depth);
  ctx.beginPath();
  for (let i = 0; i < teeth; i++) {
    const a0 = angle + (i / teeth) * TAU;
    const a1 = angle + ((i + 0.85) / teeth) * TAU;
    const p0: [number, number] = [cx + ro * Math.cos(a0), cy + ro * Math.sin(a0)];
    const p1: [number, number] = [cx + ri * Math.cos(a1), cy + ri * Math.sin(a1)];
    if (i === 0) ctx.moveTo(p0[0], p0[1]);
    else ctx.lineTo(p0[0], p0[1]);
    ctx.lineTo(p1[0], p1[1]);
  }
  ctx.closePath();
}

export function spring(rc: RigCtx, x1: number, y1: number, x2: number, y2: number, coils: number, amp: number, color: string, lw = 4): void {
  const { ctx } = rc;
  const a = Math.atan2(y2 - y1, x2 - x1);
  const len = Math.hypot(x2 - x1, y2 - y1);
  ctx.save();
  ctx.translate(x1, y1);
  ctx.rotate(a);
  ctx.beginPath();
  ctx.moveTo(0, 0);
  const segs = coils * 2;
  for (let i = 1; i <= segs; i++) {
    const px = (i / segs) * len;
    const py = i === segs ? 0 : (i % 2 ? amp : -amp);
    ctx.lineTo(px, py);
  }
  ctx.lineTo(len, 0);
  ctx.strokeStyle = strokeFor(rc, color);
  ctx.lineWidth = lw;
  ctx.lineJoin = 'round';
  ctx.stroke();
  ctx.restore();
}

export function arrow(ctx: CanvasRenderingContext2D, x1: number, y1: number, x2: number, y2: number, color: string, w = 6, head = 18): void {
  const a = Math.atan2(y2 - y1, x2 - x1);
  ctx.save();
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = w;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2 - Math.cos(a) * head * 0.6, y2 - Math.sin(a) * head * 0.6);
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(x2, y2);
  ctx.lineTo(x2 - Math.cos(a - 0.5) * head, y2 - Math.sin(a - 0.5) * head);
  ctx.lineTo(x2 - Math.cos(a + 0.5) * head, y2 - Math.sin(a + 0.5) * head);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

export function curvedArrow(ctx: CanvasRenderingContext2D, cx: number, cy: number, r: number, a0: number, a1: number, color: string, w = 6): void {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = w;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.arc(cx, cy, r, a0, a1, a1 < a0);
  ctx.stroke();
  const dir = a1 < a0 ? -1 : 1;
  const tx = cx + r * Math.cos(a1);
  const ty = cy + r * Math.sin(a1);
  const ta = a1 + (Math.PI / 2) * dir;
  ctx.beginPath();
  ctx.moveTo(tx + Math.cos(ta) * 16, ty + Math.sin(ta) * 16);
  ctx.lineTo(tx + Math.cos(ta + 2.5) * 16, ty + Math.sin(ta + 2.5) * 16);
  ctx.lineTo(tx + Math.cos(ta - 2.5) * 16, ty + Math.sin(ta - 2.5) * 16);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

// Deterministic pseudo-random for particles (no Math.random → frame-stable renders).
export function hash01(i: number, salt = 0): number {
  const x = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
  return x - Math.floor(x);
}

export function glowDot(ctx: CanvasRenderingContext2D, x: number, y: number, r: number, color: string, alpha = 1): void {
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.shadowColor = color;
  ctx.shadowBlur = r * 3;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, TAU);
  ctx.fill();
  ctx.restore();
}

// Flow particles along a polyline (used for air/oil/water streams).
export function flowParticles(ctx: CanvasRenderingContext2D, pts: Vec[], t: number, count: number, speed: number, color: string, size = 5, salt = 0): void {
  if (pts.length < 2) return;
  const segLens: number[] = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    const l = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    segLens.push(l);
    total += l;
  }
  for (let i = 0; i < count; i++) {
    const u = ((t * speed) / total + hash01(i, salt)) % 1;
    let d = u * total;
    let seg = 0;
    while (seg < segLens.length - 1 && d > segLens[seg]) {
      d -= segLens[seg];
      seg++;
    }
    const f = segLens[seg] > 0 ? d / segLens[seg] : 0;
    const x = lerp(pts[seg].x, pts[seg + 1].x, f);
    const y = lerp(pts[seg].y, pts[seg + 1].y, f);
    const fade = Math.sin(u * Math.PI);
    glowDot(ctx, x, y, size * (0.6 + 0.4 * hash01(i, salt + 9)), color, 0.35 + 0.65 * fade);
  }
}

export function label(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, color: string, size = 22, align: CanvasTextAlign = 'center'): void {
  ctx.save();
  ctx.font = `700 ${size}px Inter, 'Segoe UI', Arial, sans-serif`;
  ctx.textAlign = align;
  ctx.textBaseline = 'middle';
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
  ctx.restore();
}
