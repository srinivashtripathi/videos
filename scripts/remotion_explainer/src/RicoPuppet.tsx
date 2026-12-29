import React from 'react';
import { getStroke } from 'perfect-freehand';

export type RicoExpression =
  | 'neutral_deadpan'
  | 'smug_scheming'
  | 'side_eye_suspicious'
  | 'happy_excited'
  | 'wide_eyed_shock'
  | 'dread_horror'
  | 'angry_rage'
  | 'crying_bawl'
  | 'manic_grin'
  | 'exhausted_blank'
  | 'embarrassed_sweat'
  | 'confused_squint'
  | 'evil_looming'
  | 'laugh_hard'
  | 'flustered_panic'
  | 'staring_soul';

export type RicoBodyMorph =
  | 'skinny_bean'
  | 'normal_bean'
  | 'absurdly_buff_upper'
  | 'deflated_noodle';

export type RicoLayerMode = 'full' | 'behind_table' | 'reaching_arm_only';

export interface RicoPuppetProps {
  id: string;
  x: number;
  y: number;
  facing?: 1 | -1;
  heightScale?: number;
  expression?: RicoExpression | string;
  bodyMorph?: RicoBodyMorph | string;
  accentColor?: string;
  accessories?: string[];
  silhouette?: boolean;
  isSpeaking?: boolean;
  prosodyRms?: number;
  gazeX?: number;
  gazeY?: number;
  action?: string;
  frame: number;
  fps: number;
  layerMode?: RicoLayerMode;
  forceBlink?: boolean;
  cheekPuff?: boolean;
  heldPropRenderer?: (handX: number, handY: number) => React.ReactNode;
}

export interface RicoPoseMetrics {
  torsoLean: number;
  bobY: number;
  headTilt: number;
  scaleMult: number;
  chestW: number;
  waistW: number;
  torsoH: number;
  armL: [number, number];
  armR: [number, number];
  legL: [number, number];
  legR: [number, number];
  reachArmOverTable: boolean;
  cheekPuff: boolean;
  lookDown: boolean;
}

const INK = '#1A1A18';

// Muted cohesive Rico tones (ban bright neon blues / oranges / glowing reds)
export const RICO_MUTED_PALETTE = {
  cream: '#E8E4D3',
  taupe: '#B8B49E',
  slate: '#58636D',
  brick: '#8E6B6B',
  sage: '#5C6F5B',
  shadeWarm: '#9E9B87',
  shadeCool: '#3E464D',
};

export function normalizeRicoColor(raw?: string): { base: string; shade: string } {
  const hex = String(raw || '').trim().toLowerCase();
  // Already muted Rico tones pass straight through
  if (hex === '#e8e4d3' || hex === '#b8b49e' || hex === '#5c6f5b') {
    return { base: hex.toUpperCase(), shade: RICO_MUTED_PALETTE.shadeWarm };
  }
  if (hex === '#58636d') {
    return { base: RICO_MUTED_PALETTE.slate, shade: RICO_MUTED_PALETTE.shadeCool };
  }
  if (hex === '#8e6b6b') {
    return { base: RICO_MUTED_PALETTE.brick, shade: '#6A4E4E' };
  }
  const m = /^#?([0-9a-f]{6})$/.exec(hex);
  if (!m) return { base: RICO_MUTED_PALETTE.taupe, shade: RICO_MUTED_PALETTE.shadeWarm };
  const n = parseInt(m[1], 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  // Detect hue family and clamp into authentic muted Rico tones
  if (r > g + 35 && r > b + 20) {
    return { base: RICO_MUTED_PALETTE.brick, shade: '#6A4E4E' };
  }
  if (b > r + 25 && b >= g) {
    return { base: RICO_MUTED_PALETTE.slate, shade: RICO_MUTED_PALETTE.shadeCool };
  }
  if (g > r + 20 && g > b + 20) {
    return { base: RICO_MUTED_PALETTE.sage, shade: '#425241' };
  }
  if (r > 190 && g > 165 && b < 130) {
    return { base: RICO_MUTED_PALETTE.taupe, shade: RICO_MUTED_PALETTE.shadeWarm };
  }
  if ((r + g + b) / 3 > 195) {
    return { base: RICO_MUTED_PALETTE.cream, shade: RICO_MUTED_PALETTE.shadeWarm };
  }
  return { base: RICO_MUTED_PALETTE.slate, shade: RICO_MUTED_PALETTE.shadeCool };
}

function hash01(seed: number): number {
  const s = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
  return s - Math.floor(s);
}

function jitter(val: number, seed: number, amp = 1.6): number {
  return val + (hash01(seed) - 0.5) * 2 * amp;
}

function strokeToSvgPath(pts: number[][], closed = true): string {
  if (!pts.length) return '';
  const d = pts.reduce((acc, [x0, y0], i, arr) => {
    const [x1, y1] = arr[(i + 1) % arr.length];
    if (i === 0) return `M ${x0.toFixed(1)} ${y0.toFixed(1)} Q ${x0.toFixed(1)} ${y0.toFixed(1)} ${((x0 + x1) / 2).toFixed(1)} ${((y0 + y1) / 2).toFixed(1)}`;
    return `${acc} T ${((x0 + x1) / 2).toFixed(1)} ${((y0 + y1) / 2).toFixed(1)}`;
  }, '');
  return closed ? `${d} Z` : d;
}

function inkStroke(rawPts: Array<[number, number]>, size = 4.2, seed = 1, boilAmp = 1.1, closed = false): string {
  const jPts = rawPts.map(([px, py], i) => [
    jitter(px, seed + i * 7.1, boilAmp),
    jitter(py, seed + i * 13.7 + 3.2, boilAmp),
    0.55,
  ]);
  const outline = getStroke(jPts, {
    size,
    thinning: 0.28,
    smoothing: 0.65,
    streamline: 0.45,
    simulatePressure: !closed,
    last: !closed,
  });
  return strokeToSvgPath(outline, true);
}

function eggHeadPoints(rx: number, ry: number, seed: number, boilAmp: number, cheekPuff = false): Array<[number, number]> {
  const pts: Array<[number, number]> = [];
  const segs = 24;
  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    // Slight Rico pear/egg taper + puffed cheeks when stuffing fries
    const lowerCheek = Math.max(0, Math.sin(a));
    const puff = cheekPuff ? Math.pow(lowerCheek, 2) * Math.abs(Math.cos(a)) * 0.24 : 0;
    const pear = 1.0 + Math.sin(a) * 0.08 - Math.cos(a * 2) * 0.03 + puff;
    const x = Math.cos(a) * rx * pear;
    const y = Math.sin(a) * ry - 52;
    pts.push([jitter(x, seed + i * 3.1, boilAmp), jitter(y, seed + i * 5.7 + 9.0, boilAmp)]);
  }
  return pts;
}

function ptsToClosedD(pts: Array<[number, number]>): string {
  if (!pts.length) return '';
  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 1; i < pts.length; i++) {
    d += ` L ${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)}`;
  }
  return `${d} Z`;
}

function sampleCubic(
  p0: [number, number],
  p1: [number, number],
  p2: [number, number],
  p3: [number, number],
  steps = 8,
): Array<[number, number]> {
  const out: Array<[number, number]> = [];
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const mt = 1 - t;
    const x = mt * mt * mt * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t * t * t * p3[0];
    const y = mt * mt * mt * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t * t * t * p3[1];
    out.push([x, y]);
  }
  return out;
}

function rotPt(px: number, py: number, ox: number, oy: number, deg: number): [number, number] {
  const rad = (deg * Math.PI) / 180;
  const c = Math.cos(rad);
  const s = Math.sin(rad);
  const dx = px - ox;
  const dy = py - oy;
  return [ox + dx * c - dy * s, oy + dx * s + dy * c];
}

export function computeRicoPose(opts: {
  action?: string;
  expression?: string;
  bodyMorph?: string;
  isSpeaking?: boolean;
  facing?: 1 | -1;
  frame: number;
  fps: number;
  cheekPuffProp?: boolean;
}): RicoPoseMetrics {
  const actFrame = Math.floor(opts.frame / 2) * 2;
  const t = actFrame / Math.max(1, opts.fps);
  const breath = Math.sin(t * 2.6 + (opts.facing === 1 ? 0 : 1.7));
  const actLow = String(opts.action || '').toLowerCase();
  const expr = String(opts.expression || 'neutral_deadpan').toLowerCase();
  const morph = String(opts.bodyMorph || 'skinny_bean').toLowerCase();

  const isBuff = morph === 'absurdly_buff_upper';
  const isSkinny = morph === 'skinny_bean';
  const isDeflated = morph === 'deflated_noodle';

  const chestW = isBuff ? 60 : isSkinny ? 20 : isDeflated ? 18 : 26;
  const waistW = isBuff ? 18 : isSkinny ? 17 : isDeflated ? 27 : 24;
  const torsoH = isDeflated ? 58 : 74;

  // Asymmetric 3/4 default stance — NO symmetrical jazz hands!
  let torsoLean = opts.isSpeaking ? 4 + breath * 2.0 : -2 + breath * 1.5;
  let bobY = breath * 2.2;
  let headTilt = opts.isSpeaking ? -3 + breath * 1.8 : 2 - breath * 1.2;
  let scaleMult = 1.0;
  let armL: [number, number] = [-26, 66 + breath * 2];
  let armR: [number, number] = opts.isSpeaking ? [58 + Math.sin(t * 7.5) * 6, 36 + Math.cos(t * 7.5) * 4] : [30, 62 - breath * 2];
  let legL: [number, number] = [-18, 128];
  let legR: [number, number] = [20, 128];
  let reachArmOverTable = false;
  let cheekPuff = Boolean(opts.cheekPuffProp);
  let lookDown = false;

  if (actLow.includes('sneak_grab_across')) {
    const reachWave = Math.sin(t * 7.0) * 6;
    torsoLean = 14;
    bobY = 3 + Math.abs(breath) * 1.5;
    headTilt = -7;
    armL = [-28, 66];
    armR = [235 + reachWave, -14 + Math.cos(t * 6) * 3];
    reachArmOverTable = true;
  } else if (actLow.includes('stuff_cheeks_smug')) {
    cheekPuff = true;
    torsoLean = -5;
    headTilt = -7 + Math.sin(t * 5) * 2.5;
    armL = [-30, 68];
    armR = [28, -14 + Math.sin(t * 8) * 3];
    reachArmOverTable = true;
  } else if (actLow.includes('look_down_shock')) {
    lookDown = true;
    torsoLean = 9;
    bobY = 4;
    headTilt = 14;
    armL = [-34, 48];
    armR = [44, 52];
  } else if (actLow.includes('lean_into_lens')) {
    scaleMult = 1.24;
    torsoLean = 10;
    bobY = 6 + breath * 2;
    headTilt = -6;
    armL = [-46, 38];
    armR = [56, 28 + Math.sin(t * 6) * 4];
    reachArmOverTable = true;
  } else if (actLow.includes('carry_heavy')) {
    const tr = Math.sin(t * 22) * 2.2;
    torsoLean = -14 + tr;
    bobY = 5 + Math.abs(tr);
    armL = [-34 + tr, 44];
    armR = [36 - tr, 42];
    legL = [-26, 128];
    legR = [28, 128];
  } else if (actLow.includes('point') || actLow.includes('roast')) {
    armR = [78 + Math.sin(t * 9) * 5, 18];
    armL = [-28, 66];
    torsoLean = 7;
    headTilt = -5;
    reachArmOverTable = true;
  } else if (actLow.includes('shock') || actLow.includes('jump') || actLow.includes('panic') || actLow.includes('launch')) {
    // Asymmetric startled recoil (not mirrored jazz hands)
    bobY = -Math.abs(Math.sin(t * 8.5)) * 12;
    torsoLean = -8;
    armL = [-54, 16 + Math.sin(t * 14) * 5];
    armR = [48, -4 - Math.sin(t * 14) * 6];
    headTilt = 5;
  } else if (actLow.includes('sneak') || actLow.includes('tiptoe')) {
    const st = Math.sin(t * 5.2);
    torsoLean = 13;
    bobY = -Math.abs(st) * 5;
    legL = [-22 + st * 14, 128 - Math.max(0, st) * 12];
    legR = [22 - st * 14, 128 - Math.max(0, -st) * 12];
    armL = [-26, 56 + st * 5];
    armR = [56, 30 - st * 5];
    reachArmOverTable = true;
  } else if (actLow.includes('sprint')) {
    const sp = Math.sin(t * 16);
    torsoLean = 19;
    bobY = -Math.abs(sp) * 11;
    armL = [-50 + sp * 32, 38];
    armR = [52 - sp * 32, 34];
    legL = [-28 - sp * 30, 124];
    legR = [28 + sp * 30, 124];
  } else if (actLow.includes('sprinkle')) {
    armR = [56 + Math.sin(t * 7) * 8, -22];
    armL = [-28, 62];
    headTilt = -7;
    reachArmOverTable = true;
  } else if (!opts.isSpeaking && (expr === 'smug_scheming' || expr === 'evil_looming')) {
    // Active smug listener leans back subtly with asymmetric arm resting
    torsoLean = -6;
    headTilt = -5;
    armL = [-26, 68];
    armR = [36, 48];
  } else if (!opts.isSpeaking && (expr === 'wide_eyed_shock' || expr === 'dread_horror')) {
    lookDown = expr === 'wide_eyed_shock';
    torsoLean = 5;
    headTilt = 8;
    armL = [-30, 56];
    armR = [36, 48];
  }

  return {
    torsoLean,
    bobY,
    headTilt,
    scaleMult,
    chestW,
    waistW,
    torsoH,
    armL,
    armR,
    legL,
    legR,
    reachArmOverTable,
    cheekPuff,
    lookDown,
  };
}

export function getRicoAnchorWorld(opts: {
  x: number;
  y: number;
  facing: 1 | -1;
  heightScale: number;
  pose: RicoPoseMetrics;
}): {
  headX: number;
  headY: number;
  leftHandX: number;
  leftHandY: number;
  rightHandX: number;
  rightHandY: number;
} {
  const s = opts.heightScale * opts.pose.scaleMult;
  const toWorld = (lx: number, ly: number): [number, number] => [
    opts.x + lx * opts.facing * s,
    opts.y + opts.pose.bobY + ly * s,
  ];
  // Head center in torso space is (0, -52), rotated by headTilt around (0, -18), then torsoLean around (0, 62)
  const h1 = rotPt(0, -52, 0, -18, opts.pose.headTilt);
  const h2 = rotPt(h1[0], h1[1], 0, 62, opts.pose.torsoLean);
  const l1 = rotPt(opts.pose.armL[0], opts.pose.armL[1], 0, 62, opts.pose.torsoLean);
  const r1 = rotPt(opts.pose.armR[0], opts.pose.armR[1], 0, 62, opts.pose.torsoLean);
  const [headX, headY] = toWorld(h2[0], h2[1]);
  const [leftHandX, leftHandY] = toWorld(l1[0], l1[1]);
  const [rightHandX, rightHandY] = toWorld(r1[0], r1[1]);
  return { headX, headY, leftHandX, leftHandY, rightHandX, rightHandY };
}

export const RicoPuppet: React.FC<RicoPuppetProps> = ({
  id,
  x,
  y,
  facing = 1,
  heightScale = 1.0,
  expression = 'neutral_deadpan',
  bodyMorph = 'skinny_bean',
  accentColor = '#B8B49E',
  accessories = [],
  silhouette = false,
  isSpeaking = false,
  prosodyRms = 0,
  gazeX = 0,
  gazeY = 0,
  action = 'idle',
  frame,
  fps,
  layerMode = 'full',
  forceBlink = false,
  cheekPuff: cheekPuffProp = false,
  heldPropRenderer,
}) => {
  // 8fps ink boil seed (updates every 3 frames at 24fps) & 12fps character acting ("on 2s")
  const boilTick = Math.floor((frame * 8) / Math.max(1, fps));
  const actFrame = Math.floor(frame / 2) * 2;
  const t = actFrame / Math.max(1, fps);
  const seedBase = id.split('').reduce((a, c) => a + c.charCodeAt(0) * 17, 0) + boilTick * 31;

  const gradId = `rico-head-${id}-${layerMode}`;
  const bodyGradId = `rico-body-${id}-${layerMode}`;
  const expr = String(expression || 'neutral_deadpan').toLowerCase();
  const morph = String(bodyMorph || 'skinny_bean').toLowerCase();
  const muted = normalizeRicoColor(accentColor);

  const pose = computeRicoPose({
    action,
    expression: expr,
    bodyMorph: morph,
    isSpeaking,
    facing,
    frame,
    fps,
    cheekPuffProp,
  });

  const { torsoLean, bobY, headTilt, scaleMult, chestW, waistW, torsoH, armL, armR, legL, legR, reachArmOverTable, cheekPuff, lookDown } = pose;
  const isBuff = morph === 'absurdly_buff_upper';

  const torsoPts: Array<[number, number]> = isBuff
    ? [
        [-chestW, -6],
        [-chestW * 0.65, -24],
        [0, -22],
        [chestW * 0.65, -24],
        [chestW, -6],
        [chestW * 0.72, 26],
        [waistW, torsoH],
        [0, torsoH + 10],
        [-waistW, torsoH],
        [-chestW * 0.72, 26],
      ]
    : [
        [-chestW * 0.85, -4],
        [0, -10],
        [chestW * 0.85, -4],
        [waistW, torsoH * 0.55],
        [waistW * 0.78, torsoH],
        [0, torsoH + 9],
        [-waistW * 0.78, torsoH],
        [-waistW, torsoH * 0.55],
      ];

  const headRx = isBuff ? 46 : 48;
  const headRy = isBuff ? 48 : 50;
  const headPts = eggHeadPoints(headRx, headRy, seedBase + 11, 0.95, cheekPuff);
  const headFillD = ptsToClosedD(headPts);
  const headInkD = inkStroke(headPts, 4.8, seedBase + 17, 1.05, true);

  const torsoD = ptsToClosedD(torsoPts.map(([px, py], i) => [jitter(px, seedBase + 40 + i * 3, 1.0), jitter(py, seedBase + 45 + i * 5, 1.0)]));
  const torsoInkD = inkStroke([...torsoPts, torsoPts[0]], 4.4, seedBase + 51, 1.0, true);

  // Curved cubic-Bezier rubber-hose wire limbs
  const armLPath = inkStroke(sampleCubic([-chestW * 0.78, 8], [-chestW - 14, 24], [armL[0] - 8, armL[1] - 10], armL), 6.2, seedBase + 71, 0.75, false);
  const armRCtrl1: [number, number] = reachArmOverTable ? [chestW + 34, 10] : [chestW + 14, 24];
  const armRCtrl2: [number, number] = reachArmOverTable ? [(chestW + armR[0]) * 0.52, armR[1] - 26] : [armR[0] + 8, armR[1] - 10];
  const armRPath = inkStroke(sampleCubic([chestW * 0.78, 8], armRCtrl1, armRCtrl2, armR, 12), 6.4, seedBase + 83, 0.75, false);
  const legLPath = inkStroke(sampleCubic([-waistW * 0.45, torsoH - 2], [-waistW - 6, torsoH + 28], [legL[0] - 4, legL[1] - 20], legL), 6.6, seedBase + 97, 0.75, false);
  const legRPath = inkStroke(sampleCubic([waistW * 0.45, torsoH - 2], [waistW + 6, torsoH + 28], [legR[0] + 4, legR[1] - 20], legR), 6.6, seedBase + 109, 0.75, false);

  // Facial expression parameters (all 16 Rico expressions!)
  const isShock = expr === 'wide_eyed_shock' || expr === 'dread_horror' || expr === 'flustered_panic';
  const isAngry = expr === 'angry_rage' || expr === 'evil_looming';
  const isSmug = expr === 'smug_scheming' || expr === 'side_eye_suspicious' || expr === 'confused_squint';
  const isLaugh = expr === 'laugh_hard' || expr === 'manic_grin' || expr === 'happy_excited';
  const isSad = expr === 'crying_bawl' || expr === 'embarrassed_sweat';
  const isStare = expr === 'staring_soul' || expr === 'exhausted_blank';
  const autoBlink = (Math.floor(t * 1.1) % 5 === 0) && (t % 1.0 < 0.09) && !isShock && !isStare;
  const blink = Boolean(forceBlink || autoBlink);

  const eyeRx = isShock ? 18 : isStare ? 19 : 16;
  const eyeRy = blink ? 2.5 : isShock ? 23 : isStare ? 20 : isSmug ? 12 : isSad ? 16 : 18;
  const pupilR = isShock || isStare ? 2.8 : 4.4;
  const gx = Math.max(-1, Math.min(1, gazeX)) * 5.2;
  const gy = lookDown ? 6.0 : Math.max(-1, Math.min(1, gazeY)) * 4.2;
  const pxOff = expr === 'side_eye_suspicious' ? 6.5 : gx;

  const mouthOpen = isSpeaking
    ? Math.max(0.28, Math.min(1.0, prosodyRms * 1.25 + Math.abs(Math.sin(t * 14)) * 0.35))
    : isShock || isLaugh
      ? 0.9
      : 0.05;

  const headFill = silhouette ? '#191A18' : `url(#${gradId})`;
  const torsoFill = silhouette ? '#191A18' : `url(#${bodyGradId})`;
  const limbColor = silhouette ? '#191A18' : INK;
  const handFill = silhouette ? '#191A18' : '#F5F3E8';
  const shoeFill = silhouette ? '#191A18' : '#262623';
  const s = heightScale * scaleMult;

  const renderHand = (hx: number, hy: number, keyName: string) => (
    <g key={keyName} transform={`translate(${hx}, ${hy})`}>
      <circle cx={0} cy={0} r={10} fill={handFill} stroke={INK} strokeWidth={3.2} />
      {[-7, -2, 3, 7].map((fx, fi) => (
        <line key={fi} x1={fx} y1={-4} x2={fx + (fi - 1.5) * 1.4} y2={-13} stroke={INK} strokeWidth={2.6} strokeLinecap="round" />
      ))}
    </g>
  );

  // Sub-layer 2C pass: render ONLY the reaching foreground arm + hand (and optional held prop) over tabletop!
  if (layerMode === 'reaching_arm_only') {
    if (!reachArmOverTable) return null;
    return (
      <g transform={`translate(${x.toFixed(1)}, ${(y + bobY).toFixed(1)}) scale(${(facing * s).toFixed(3)}, ${s.toFixed(3)})`}>
        <g transform={`rotate(${torsoLean.toFixed(1)}, 0, 62)`}>
          <path d={armRPath} fill={limbColor} />
          {heldPropRenderer ? heldPropRenderer(armR[0], armR[1]) : null}
          {renderHand(armR[0], armR[1], 'reach-r')}
        </g>
      </g>
    );
  }

  const drawRightArmHere = layerMode === 'full' || !reachArmOverTable;

  return (
    <g transform={`translate(${x.toFixed(1)}, ${(y + bobY).toFixed(1)}) scale(${(facing * s).toFixed(3)}, ${s.toFixed(3)})`}>
      <defs>
        {/* 100% opaque radial airbrush shading */}
        <radialGradient id={gradId} cx="36%" cy="32%" r="72%">
          <stop offset="0%" stopColor="#F5F3E8" stopOpacity={1} />
          <stop offset="68%" stopColor="#E4E0CE" stopOpacity={1} />
          <stop offset="100%" stopColor="#B9B5A1" stopOpacity={1} />
        </radialGradient>
        <radialGradient id={bodyGradId} cx="34%" cy="28%" r="78%">
          <stop offset="0%" stopColor={muted.base} stopOpacity={1} />
          <stop offset="100%" stopColor={muted.shade} stopOpacity={1} />
        </radialGradient>
      </defs>

      {/* Soft grounded elliptical contact shadow */}
      <ellipse cx={0} cy={134 - bobY} rx={isBuff ? 58 : 42} ry={10} fill="rgba(26,26,24,0.28)" />

      {/* Back/front curved cubic-Bezier wire legs */}
      <path d={legLPath} fill={limbColor} />
      <path d={legRPath} fill={limbColor} />

      {/* Filled D-shaped flat-bottomed cartoon shoes (100% opaque) */}
      {[legL, legR].map(([sx, sy], idx) => (
        <path
          key={idx}
          d={`M ${sx - 12} ${sy + 4} L ${sx + 20} ${sy + 4} C ${sx + 22} ${sy - 14}, ${sx - 10} ${sy - 14}, ${sx - 12} ${sy + 4} Z`}
          fill={shoeFill}
          stroke={INK}
          strokeWidth={3.4}
          strokeLinejoin="round"
        />
      ))}

      {/* Torso group with bean-to-buff morph */}
      <g transform={`rotate(${torsoLean.toFixed(1)}, 0, 62)`}>
        <path d={torsoD} fill={torsoFill} />
        <path d={torsoInkD} fill={INK} />

        {/* Subtle chest line on absurdly buff morph */}
        {isBuff && !silhouette ? (
          <path d="M -38 14 Q -18 28 0 18 Q 18 28 38 14 M 0 18 L 0 46" stroke={INK} strokeWidth={3.2} fill="none" strokeLinecap="round" />
        ) : null}

        {/* Torso accessories: necktie / hoodie collar */}
        {!silhouette && accessories.includes('necktie') ? (
          <path d="M -7 -2 L 7 -2 L 11 40 L 0 54 L -11 40 Z" fill="#8E4B4B" stroke={INK} strokeWidth={2.8} strokeLinejoin="round" />
        ) : null}
        {!silhouette && accessories.includes('hoodie_collar') ? (
          <path d="M -22 -4 Q 0 14 22 -4" fill="none" stroke={INK} strokeWidth={3.8} strokeLinecap="round" />
        ) : null}

        {/* Left (back) arm */}
        <path d={armLPath} fill={limbColor} />
        {renderHand(armL[0], armL[1], 'hand-l')}

        {/* Right (front) arm — skipped in behind_table mode when reaching over table */}
        {drawRightArmHere ? (
          <>
            <path d={armRPath} fill={limbColor} />
            {heldPropRenderer ? heldPropRenderer(armR[0], armR[1]) : null}
            {renderHand(armR[0], armR[1], 'hand-r')}
          </>
        ) : null}

        {/* Egg/pear head group */}
        <g transform={`rotate(${headTilt.toFixed(1)}, 0, -18)`}>
          {/* Protruding C-ears */}
          <ellipse cx={-headRx + 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />
          <ellipse cx={headRx - 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />

          {/* Airbrushed head interior (100% opaque) + charcoal ink outline */}
          <path d={headFillD} fill={headFill} />
          <path d={headInkD} fill={INK} />

          {/* Modular head accessories (muted Rico tones) */}
          {!silhouette && (accessories.includes('backward_cap') || accessories.includes('baseball_cap')) ? (
            <g transform="translate(0, -92)">
              <path d="M -42 12 C -36 -28, 36 -28, 42 12 Z" fill={muted.base} stroke={INK} strokeWidth={3.8} />
              <path d={accessories.includes('backward_cap') ? 'M -40 12 L -68 18 L -34 22 Z' : 'M 38 12 L 70 18 L 32 22 Z'} fill={muted.shade} stroke={INK} strokeWidth={3.6} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('chef_hat') ? (
            <path d="M -34 -90 C -50 -122, -16 -140, 0 -126 C 18 -144, 52 -122, 34 -90 Z" fill="#F5F3E8" stroke={INK} strokeWidth={3.8} />
          ) : null}
          {!silhouette && accessories.includes('ponytail_bow') ? (
            <g transform="translate(-38, -86)">
              <path d="M 0 0 L -22 -14 L -16 14 Z" fill="#8E6B6B" stroke={INK} strokeWidth={3.0} />
              <path d="M 0 0 L 18 -12 L 14 14 Z" fill="#8E6B6B" stroke={INK} strokeWidth={3.0} />
              <circle cx={0} cy={0} r={6} fill="#D8C2B8" stroke={INK} strokeWidth={2.8} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('glasses') ? (
            <g transform="translate(0, -56)">
              <rect x={-36} y={-11} width={30} height={22} rx={6} fill="none" stroke={INK} strokeWidth={3.2} />
              <rect x={6} y={-11} width={30} height={22} rx={6} fill="none" stroke={INK} strokeWidth={3.2} />
              <line x1={-6} y1={-3} x2={6} y2={-3} stroke={INK} strokeWidth={3.0} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('crown') ? (
            <path d="M -28 -96 L -34 -128 L -12 -110 L 0 -134 L 12 -110 L 34 -128 L 28 -96 Z" fill="#C9A84C" stroke={INK} strokeWidth={3.6} strokeLinejoin="round" />
          ) : null}
          {!silhouette && accessories.includes('laurel_wreath') ? (
            <path d="M -42 -84 Q 0 -106 42 -84" fill="none" stroke="#5C6F5B" strokeWidth={7} strokeDasharray="8 6" strokeLinecap="round" />
          ) : null}

          {/* Giant almond eyes + curved lower cheek creases + darting pinpoint pupils */}
          {[-17, 17].map((ex, ei) => (
            <g key={ei} transform={`translate(${ex}, -56)`}>
              <ellipse cx={0} cy={0} rx={eyeRx} ry={eyeRy} fill={silhouette ? '#F5F3E8' : '#FBFBF4'} stroke={INK} strokeWidth={silhouette ? 0 : 3.6} />
              {!silhouette && !blink ? (
                <>
                  {isSmug ? (
                    <path d={`M ${-eyeRx + 1} -3 L ${eyeRx - 1} -3`} stroke={INK} strokeWidth={3.6} />
                  ) : null}
                  <circle cx={pxOff} cy={gy} r={pupilR} fill={INK} />
                  <circle cx={pxOff - 1.3} cy={gy - 1.3} r={1.4} fill="#FFFFFF" />
                  {/* Curved lower cheek crease (signature Rico detail!) */}
                  <path d={`M ${-eyeRx * 0.55} ${eyeRy + 6} Q 0 ${eyeRy + 10} ${eyeRx * 0.55} ${eyeRy + 6}`} fill="none" stroke={INK} strokeWidth={2.2} strokeLinecap="round" opacity={0.68} />
                </>
              ) : null}
            </g>
          ))}

          {/* Sunglasses accessory */}
          {!silhouette && accessories.includes('sunglasses') ? (
            <g transform="translate(0, -56)">
              <rect x={-36} y={-10} width={30} height={20} rx={5} fill="#1A1A18" stroke={INK} strokeWidth={2.6} />
              <rect x={6} y={-10} width={30} height={20} rx={5} fill="#1A1A18" stroke={INK} strokeWidth={2.6} />
              <line x1={-6} y1={-3} x2={6} y2={-3} stroke={INK} strokeWidth={3.4} />
            </g>
          ) : null}

          {/* Expressive floating eyebrows */}
          {!silhouette ? (
            <>
              <path
                d={
                  isAngry
                    ? 'M -34 -80 L -6 -70'
                    : isShock
                      ? 'M -32 -96 Q -18 -108 -4 -94'
                      : isSad
                        ? 'M -32 -76 L -6 -86'
                        : 'M -32 -82 Q -18 -88 -4 -80'
                }
                stroke={INK}
                strokeWidth={4.6}
                fill="none"
                strokeLinecap="round"
              />
              <path
                d={
                  isAngry
                    ? 'M 6 -70 L 34 -80'
                    : isShock
                      ? 'M 4 -94 Q 18 -108 32 -96'
                      : isSmug
                        ? 'M 4 -82 Q 18 -96 34 -84'
                        : isSad
                          ? 'M 6 -86 L 32 -76'
                          : 'M 4 -80 Q 18 -88 32 -82'
                }
                stroke={INK}
                strokeWidth={4.6}
                fill="none"
                strokeLinecap="round"
              />
            </>
          ) : null}

          {/* Signature 3-bump bulbous Rico nose */}
          {!silhouette ? (
            <path d="M -8 -38 C -10 -31, -4 -29, 0 -32 C 4 -29, 10 -31, 8 -38" fill="#EAE6D5" stroke={INK} strokeWidth={3.0} strokeLinecap="round" />
          ) : null}

          {/* Puffed-cheek arcs when stuffing fries/food */}
          {!silhouette && cheekPuff ? (
            <>
              <path d="M -38 -26 Q -48 -14 -34 -4" fill="#F0ECDA" stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
              <path d="M 38 -26 Q 48 -14 34 -4" fill="#F0ECDA" stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
              <path d="M -20 -16 Q 0 -10 20 -16" stroke={INK} strokeWidth={3.4} fill="none" strokeLinecap="round" />
            </>
          ) : !silhouette ? (
            /* Preston Blair viseme mouth */
            isShock || expr === 'dread_horror' ? (
              <g transform="translate(0, -18)">
                <ellipse cx={0} cy={0} rx={15} ry={18 * Math.max(0.65, mouthOpen)} fill="#451A1A" stroke={INK} strokeWidth={3.6} />
                <ellipse cx={0} cy={8} rx={9} ry={5} fill="#A34040" />
              </g>
            ) : isLaugh || mouthOpen > 0.42 ? (
              <g transform="translate(0, -20)">
                <path d={`M -20 -4 L 20 -4 Q 20 ${16 + mouthOpen * 12} 0 ${16 + mouthOpen * 12} Q -20 ${16 + mouthOpen * 12} -20 -4 Z`} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                <rect x={-16} y={-3} width={32} height={6} fill="#F5F3E8" />
                <ellipse cx={0} cy={8 + mouthOpen * 5} rx={10} ry={4.5} fill="#A34040" />
              </g>
            ) : isSmug ? (
              <path d="M -10 -18 Q 6 -12 18 -24" stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />
            ) : isSad ? (
              <path d="M -14 -12 Q 0 -24 14 -12" stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />
            ) : (
              <line x1={-12} y1={-18} x2={12} y2={-18} stroke={INK} strokeWidth={3.6} strokeLinecap="round" />
            )
          ) : null}

          {/* Tears on crying_bawl only */}
          {!silhouette && expr === 'crying_bawl' ? (
            <>
              <path d="M -22 -36 Q -32 -12 -24 8" stroke="#6B8EAE" strokeWidth={5} fill="none" strokeLinecap="round" />
              <path d="M 22 -36 Q 32 -12 24 8" stroke="#6B8EAE" strokeWidth={5} fill="none" strokeLinecap="round" />
            </>
          ) : null}
        </g>
      </g>
    </g>
  );
};
