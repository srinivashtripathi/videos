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

export type RicoViewAngle = 'front' | 'three_quarter' | 'side_profile' | 'back_ots';

export type RicoExtremePose =
  | 'none'
  | 'looming_hand_into_lens'
  | 'hyper_detailed_shock_face'
  | 'collapsed_limb_pile'
  | 'puffy_cheek_snatch'
  | 'tiny_tremble_shadow';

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
  mouthShape?: string;
  gazeX?: number;
  gazeY?: number;
  action?: string;
  frame: number;
  fps: number;
  layerMode?: RicoLayerMode;
  forceBlink?: boolean;
  cheekPuff?: boolean;
  viewAngle?: RicoViewAngle | string;
  extremePose?: RicoExtremePose | string;
  foreheadBump?: number;
  dizzyStars?: boolean;
  bodyRotationDeg?: number;
  poseOverride?: Partial<RicoPoseMetrics>;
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
  scaleXMult: number;
  scaleYMult: number;
  rotOffsetDeg: number;
  moveOffsetX: number;
}

const INK = '#1A1A18';

// Clean opaque muted/pastel cartoon shirt tones (never hollow brown potatoes or neon voids)
export const RICO_MUTED_PALETTE = {
  cream: '#D9D5C3',
  taupe: '#B8B49E',
  slate: '#64748B',
  brick: '#7C6F64',
  sage: '#5B6E5C',
  shadeWarm: '#9E9B87',
  shadeCool: '#475569',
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

  const chestW = isBuff ? 60 : isSkinny ? 24 : isDeflated ? 20 : 28;
  const waistW = isBuff ? 22 : isSkinny ? 22 : isDeflated ? 28 : 26;
  const torsoH = isDeflated ? 58 : 74;

  // Asymmetric 3/4 default stance — NO symmetrical jazz hands!
  let torsoLean = opts.isSpeaking ? 4 + breath * 2.0 : -2 + breath * 1.5;
  let bobY = breath * 2.2;
  let headTilt = opts.isSpeaking ? -3 + breath * 1.8 : 2 - breath * 1.2;
  let scaleMult = 1.0;
  let scaleXMult = 1.0;
  let scaleYMult = 1.0;
  let rotOffsetDeg = 0;
  let moveOffsetX = 0;
  let armL: [number, number] = [-26, 66 + breath * 2];
  let armR: [number, number] = opts.isSpeaking ? [58 + Math.sin(t * 7.5) * 6, 36 + Math.cos(t * 7.5) * 4] : [30, 62 - breath * 2];
  let legL: [number, number] = [-18, 128];
  let legR: [number, number] = [20, 128];
  let reachArmOverTable = false;
  let cheekPuff = Boolean(opts.cheekPuffProp);
  let lookDown = false;

  if (actLow.includes('sleep_in_bed')) {
    // Lying horizontally in bed while long arm snakes out to smack snooze button!
    rotOffsetDeg = -84;
    bobY = 26 + breath * 2.0;
    torsoLean = 6;
    headTilt = 14 + Math.sin(t * 4) * 3;
    const reachPulse = Math.max(0, Math.sin(t * 3.8));
    armL = [-20, 56];
    armR = [68 + reachPulse * 48, -10 - reachPulse * 18];
    legL = [-14, 118];
    legR = [14, 118];
  } else if (actLow.includes('spring_out_of_bed')) {
    // Explosive upward squash-and-stretch jump (0.72 -> 1.32 -> 1.0)!
    const uJump = Math.max(0, Math.min(1, (opts.frame % 36) / 18));
    if (uJump < 0.22) {
      scaleYMult = 0.72;
      scaleXMult = 1 / Math.sqrt(0.72);
      bobY = 22;
    } else if (uJump < 0.65) {
      scaleYMult = 1.32;
      scaleXMult = 1 / Math.sqrt(1.32);
      bobY = -68 * Math.sin(((uJump - 0.22) / 0.43) * Math.PI);
    } else {
      scaleYMult = 1.0;
      scaleXMult = 1.0;
      bobY = Math.sin(t * 9) * 5;
    }
    torsoLean = -10;
    headTilt = -6;
    armL = [-54, -18];
    armR = [58, -28];
    legL = [-26, 120];
    legR = [28, 110];
  } else if (actLow.includes('slam_prop')) {
    // 3-frame wind-up anticipation back -> fast downward slam onto nightstand/table
    const slamPhase = Math.max(0, Math.min(1, (opts.frame % 24) / 12));
    if (slamPhase < 0.25) {
      torsoLean = -16;
      armR = [-22, -46];
      headTilt = -8;
    } else if (slamPhase < 0.5) {
      torsoLean = 22;
      armR = [110, 48];
      headTilt = 10;
      scaleYMult = 0.90;
      scaleXMult = 1 / Math.sqrt(0.90);
    } else {
      torsoLean = 12;
      armR = [98, 44];
      headTilt = 4;
    }
    armL = [-28, 60];
    reachArmOverTable = true;
  } else if (actLow.includes('stumble_recoil')) {
    // Physical knockback sliding feet backward with lean
    const rec = Math.min(1, Math.max(0, (opts.frame % 36) / 16));
    moveOffsetX = -38 * Math.sin(rec * Math.PI * 0.5);
    torsoLean = -20 + Math.sin(t * 14) * 4;
    bobY = 6 + Math.abs(Math.sin(t * 12)) * 5;
    armL = [-58, 18];
    armR = [44, 6];
    legL = [-34, 126];
    legR = [16, 128];
  } else if (actLow.includes('sneak_grab_across')) {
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
    scaleXMult,
    scaleYMult,
    rotOffsetDeg,
    moveOffsetX,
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
  mouthShape,
  gazeX = 0,
  gazeY = 0,
  action = 'idle',
  frame,
  fps,
  layerMode = 'full',
  forceBlink = false,
  cheekPuff: cheekPuffProp = false,
  viewAngle = 'front',
  extremePose = 'none',
  foreheadBump = 0,
  dizzyStars = false,
  bodyRotationDeg,
  poseOverride,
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
  const view = String(viewAngle || 'front').toLowerCase() as RicoViewAngle;
  const exPose = String(extremePose || 'none').toLowerCase() as RicoExtremePose;
  const muted = normalizeRicoColor(accentColor);

  const effectiveAction = exPose === 'puffy_cheek_snatch' ? 'sneak_grab_across' : action;
  const basePose = computeRicoPose({
    action: effectiveAction,
    expression: expr,
    bodyMorph: morph,
    isSpeaking,
    facing,
    frame,
    fps,
    cheekPuffProp: cheekPuffProp || exPose === 'puffy_cheek_snatch',
  });
  const pose: RicoPoseMetrics = {
    ...basePose,
    ...(poseOverride || {}),
    rotOffsetDeg: bodyRotationDeg !== undefined ? bodyRotationDeg : (poseOverride?.rotOffsetDeg ?? basePose.rotOffsetDeg),
  };

  const { torsoLean, bobY, headTilt, scaleMult, chestW, waistW, torsoH, armL, armR, legL, legR, reachArmOverTable, cheekPuff, lookDown, scaleXMult, scaleYMult, rotOffsetDeg, moveOffsetX } = pose;
  const isBuff = morph === 'absurdly_buff_upper';
  const isBackOts = view === 'back_ots';
  const isSide = view === 'side_profile';
  const is3Q = view === 'three_quarter';
  const isHyperShock = exPose === 'hyper_detailed_shock_face';
  const trembleX = exPose === 'tiny_tremble_shadow' ? Math.sin(t * 46) * 5.0 : 0;
  const tinyScale = exPose === 'tiny_tremble_shadow' ? 0.68 : 1.0;

  // Special full-body gag override: post-brawl / post-trip tangled rubber-hose noodle pile
  if (exPose === 'collapsed_limb_pile' && layerMode !== 'reaching_arm_only') {
    return (
      <g transform={`translate(${x.toFixed(1)}, ${(y + 92).toFixed(1)}) scale(${(facing * heightScale).toFixed(3)}, ${heightScale.toFixed(3)})`}>
        <ellipse cx={0} cy={42} rx={92} ry={16} fill="rgba(26,26,24,0.32)" />
        {/* Tangled rubber-hose limbs */}
        <path d="M -78 24 C -40 -26, 22 46, 74 10" fill="none" stroke={INK} strokeWidth={8} strokeLinecap="round" />
        <path d="M -62 34 C -10 -34, 46 -18, 66 32" fill="none" stroke={INK} strokeWidth={8} strokeLinecap="round" />
        {/* Slumped bean torso */}
        <ellipse cx={-6} cy={18} rx={48} ry={24} fill={muted.base} stroke={INK} strokeWidth={4.4} />
        {/* Egg head tilted flat with spinning spiral eyes */}
        <g transform="translate(26, -6) rotate(26)">
          <ellipse cx={0} cy={0} rx={42} ry={38} fill="#EFECE0" stroke={INK} strokeWidth={4.6} />
          {[-14, 14].map((ex, ei) => (
            <g key={ei} transform={`translate(${ex}, -4)`}>
              <circle cx={0} cy={0} r={12} fill="#FBFBF4" stroke={INK} strokeWidth={2.8} />
              <path
                d="M 0 0 m -6 0 a 6 6 0 1 0 12 0 a 3 3 0 1 0 -6 0"
                fill="none"
                stroke={INK}
                strokeWidth={2.2}
                transform={`rotate(${(t * 240 + ei * 90).toFixed(0)})`}
              />
            </g>
          ))}
          <path d="M -12 16 Q 0 24 12 16" fill="none" stroke={INK} strokeWidth={3.2} strokeLinecap="round" />
        </g>
        {/* Detached D-shoe resting comically on top */}
        <path d="M -46 -6 L -12 -6 C -10 -24, -44 -24, -46 -6 Z" fill="#262623" stroke={INK} strokeWidth={3.4} transform="rotate(-14, -28, -6)" />
      </g>
    );
  }

  const torsoPts: Array<[number, number]> = isBuff
    ? [
        [-chestW, -6],
        [-chestW * 0.65, -24],
        [0, -22],
        [chestW * 0.65, -24],
        [chestW, -6],
        [chestW * 0.72, 26],
        [waistW * 1.10, torsoH],
        [0, torsoH + 10],
        [-waistW * 1.10, torsoH],
        [-chestW * 0.72, 26],
      ]
    : [
        [-chestW * 0.90, -4],
        [0, -9],
        [chestW * 0.90, -4],
        [waistW * 1.12, torsoH * 0.50],
        [waistW * 1.14, torsoH],
        [0, torsoH + 7],
        [-waistW * 1.14, torsoH],
        [-waistW * 1.12, torsoH * 0.50],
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
  const s = heightScale * scaleMult * tinyScale;
  const sx = facing * s * scaleXMult;
  const sy = s * scaleYMult;
  const footCenter = (legL[0] + legR[0]) * 0.5;
  const footY = Math.max(legL[1], legR[1]) + 4;

  // Smooth curved cartoon mitten/4-finger palm (replaces spiky cactus-glove fingers!)
  const renderHand = (hx: number, hy: number, keyName: string) => (
    <g key={keyName} transform={`translate(${hx}, ${hy})`}>
      {/* Rounded palm mitten */}
      <path
        d="M -9 4 C -12 -6, -7 -13, 0 -13 C 8 -13, 12 -6, 10 4 C 8 10, -7 10, -9 4 Z"
        fill={handFill}
        stroke={INK}
        strokeWidth={3.1}
        strokeLinejoin="round"
      />
      {/* Natural soft thumb curve */}
      <path
        d="M -8 2 C -15 0, -16 -6, -10 -7"
        fill={handFill}
        stroke={INK}
        strokeWidth={2.7}
        strokeLinecap="round"
      />
      {/* Subtle inner finger-crease lines (clean, never spiky) */}
      {!silhouette ? (
        <>
          <line x1={-3} y1={-11} x2={-2.5} y2={-4} stroke={INK} strokeWidth={1.8} strokeLinecap="round" opacity={0.62} />
          <line x1={2.5} y1={-11} x2={2.5} y2={-4} stroke={INK} strokeWidth={1.8} strokeLinecap="round" opacity={0.62} />
        </>
      ) : null}
    </g>
  );

  // Sub-layer 2C pass: render ONLY the reaching foreground arm + hand (and optional held prop) over tabletop!
  if (layerMode === 'reaching_arm_only') {
    if (!reachArmOverTable && exPose !== 'looming_hand_into_lens') return null;
    return (
      <g transform={`translate(${(x + trembleX + moveOffsetX * facing).toFixed(1)}, ${(y + bobY).toFixed(1)}) rotate(${rotOffsetDeg.toFixed(1)}, 0, 62) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`}>
        {exPose === 'looming_hand_into_lens' ? (
          <g transform={`translate(${(armR[0] * 0.4 + 28).toFixed(1)}, 22) scale(2.65)`}>
            <path
              d="M -12 8 C -16 -8, -10 -18, 0 -18 C 12 -18, 17 -8, 13 8 C 10 15, -10 15, -12 8 Z"
              fill={handFill}
              stroke={INK}
              strokeWidth={3.0}
              strokeLinejoin="round"
            />
            <path d="M -11 4 C -20 2, -22 -8, -14 -10" fill={handFill} stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
            <line x1={-4} y1={-15} x2={-3} y2={-5} stroke={INK} strokeWidth={1.9} strokeLinecap="round" opacity={0.65} />
            <line x1={3.5} y1={-15} x2={3.5} y2={-5} stroke={INK} strokeWidth={1.9} strokeLinecap="round" opacity={0.65} />
          </g>
        ) : (
          <g transform={`rotate(${torsoLean.toFixed(1)}, 0, 62)`}>
            <path d={armRPath} fill={limbColor} />
            {heldPropRenderer ? heldPropRenderer(armR[0], armR[1]) : null}
            {renderHand(armR[0], armR[1], 'reach-r')}
          </g>
        )}
      </g>
    );
  }

  const drawRightArmHere = layerMode === 'full' || !reachArmOverTable;

  return (
    <g transform={`translate(${(x + trembleX + moveOffsetX * facing).toFixed(1)}, ${(y + bobY).toFixed(1)}) rotate(${rotOffsetDeg.toFixed(1)}, 0, 62) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`}>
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

      {/* Giant looming shadow cone cast over character on tiny_tremble_shadow */}
      {exPose === 'tiny_tremble_shadow' ? (
        <polygon points="-220,136 160,136 90,-190 -40,-190" fill="rgba(26,26,24,0.34)" />
      ) : null}

      {/* Soft grounded elliptical contact shadow anchored directly under both shoes */}
      {rotOffsetDeg === 0 ? (
        <ellipse cx={footCenter} cy={footY + 2} rx={isBuff ? 58 : 44} ry={9.5} fill="rgba(26,26,24,0.28)" />
      ) : null}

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

        {/* Subtle crisp shirt neckline & hem so body reads as a clean shirt, never a hollow potato */}
        {!silhouette ? (
          <>
            <path d={`M ${(-chestW * 0.42).toFixed(1)} -7 Q 0 6 ${(chestW * 0.42).toFixed(1)} -7`} fill="none" stroke={INK} strokeWidth={2.8} strokeLinecap="round" opacity={0.85} />
            <path d={`M ${(-waistW * 1.06).toFixed(1)} ${(torsoH - 3).toFixed(1)} Q 0 ${(torsoH + 4).toFixed(1)} ${(waistW * 1.06).toFixed(1)} ${(torsoH - 3).toFixed(1)}`} fill="none" stroke={INK} strokeWidth={2.2} strokeLinecap="round" opacity={0.45} />
          </>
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

        {/* Egg/pear head group — 4-angle turn rig (front / three_quarter / side_profile / back_ots) */}
        <g transform={`rotate(${headTilt.toFixed(1)}, 0, -18)`}>
          {/* Protruding C-ears by viewAngle */}
          {isSide ? (
            <ellipse cx={-12} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />
          ) : is3Q ? (
            <>
              {/* Far ear tucked behind contour; near ear prominent */}
              <ellipse cx={-headRx + 6} cy={-48} rx={8} ry={12} fill={headFill} stroke={INK} strokeWidth={3.6} />
              <ellipse cx={headRx - 8} cy={-48} rx={6} ry={11} fill={headFill} stroke={INK} strokeWidth={3.2} opacity={0.9} />
            </>
          ) : (
            <>
              <ellipse cx={-headRx + 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />
              <ellipse cx={headRx - 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />
            </>
          )}

          {/* Airbrushed head interior (100% opaque) + charcoal ink outline */}
          <path d={headFillD} fill={isBackOts ? '#32322D' : headFill} />
          <path d={headInkD} fill={INK} />

          {/* Back OTS subtle rim shading */}
          {isBackOts ? (
            <path d="M -38 -78 Q 0 -100 38 -78" fill="none" stroke="rgba(245,243,232,0.28)" strokeWidth={4} strokeLinecap="round" />
          ) : null}

          {/* Hyper-detailed dread forehead cross-hatch shadow gag (drawn UNDER hats/caps!) */}
          {!isBackOts && !silhouette && isHyperShock ? (
            <g opacity={0.72}>
              <path d="M -44 -68 Q 0 -104 44 -68 L 40 -48 Q 0 -66 -40 -48 Z" fill="rgba(26,26,24,0.22)" />
              {[-32, -24, -16, -8, 0, 8, 16, 24, 32].map((hx, hi) => (
                <line key={hi} x1={hx} y1={-96} x2={hx - 4} y2={-62} stroke={INK} strokeWidth={2.0} />
              ))}
              {[-28, -18, -8, 2, 12, 22].map((hx, hi) => (
                <line key={`c-${hi}`} x1={hx} y1={-88} x2={hx + 10} y2={-68} stroke={INK} strokeWidth={1.6} />
              ))}
            </g>
          ) : null}

          {/* Modular head accessories (muted Rico tones) */}
          {!silhouette && (accessories.includes('backward_cap') || accessories.includes('baseball_cap')) ? (
            <g transform={`translate(${is3Q ? 4 : 0}, -92)`}>
              <path d="M -42 12 C -36 -28, 36 -28, 42 12 Z" fill={muted.base} stroke={INK} strokeWidth={3.8} />
              <path d={accessories.includes('backward_cap') ? 'M -40 12 L -68 18 L -34 22 Z' : 'M 38 12 L 70 18 L 32 22 Z'} fill={muted.shade} stroke={INK} strokeWidth={3.6} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('chef_hat') ? (
            <path d="M -34 -90 C -50 -122, -16 -140, 0 -126 C 18 -144, 52 -122, 34 -90 Z" fill="#F5F3E8" stroke={INK} strokeWidth={3.8} />
          ) : null}
          {!silhouette && accessories.includes('ponytail_bow') ? (
            <g transform={`translate(${is3Q ? -42 : -38}, -86)`}>
              <path d="M 0 0 L -22 -14 L -16 14 Z" fill="#8E6B6B" stroke={INK} strokeWidth={3.0} />
              <path d="M 0 0 L 18 -12 L 14 14 Z" fill="#8E6B6B" stroke={INK} strokeWidth={3.0} />
              <circle cx={0} cy={0} r={6} fill="#D8C2B8" stroke={INK} strokeWidth={2.8} />
            </g>
          ) : null}
          {!isBackOts && !silhouette && accessories.includes('glasses') ? (
            <g transform={`translate(${isSide ? 22 : is3Q ? 8 : 0}, -56)`}>
              {isSide ? (
                <rect x={-12} y={-11} width={28} height={22} rx={6} fill="none" stroke={INK} strokeWidth={3.2} />
              ) : (
                <>
                  <rect x={-36} y={-11} width={30} height={22} rx={6} fill="none" stroke={INK} strokeWidth={3.2} />
                  <rect x={6} y={-11} width={is3Q ? 25 : 30} height={22} rx={6} fill="none" stroke={INK} strokeWidth={3.2} />
                  <line x1={-6} y1={-3} x2={6} y2={-3} stroke={INK} strokeWidth={3.0} />
                </>
              )}
            </g>
          ) : null}
          {!silhouette && accessories.includes('crown') ? (
            <path d="M -28 -96 L -34 -128 L -12 -110 L 0 -134 L 12 -110 L 34 -128 L 28 -96 Z" fill="#C9A84C" stroke={INK} strokeWidth={3.6} strokeLinejoin="round" />
          ) : null}
          {!silhouette && accessories.includes('laurel_wreath') ? (
            <path d="M -42 -84 Q 0 -106 42 -84" fill="none" stroke="#5C6F5B" strokeWidth={7} strokeDasharray="8 6" strokeLinecap="round" />
          ) : null}

          {/* Face features skipped completely in back_ots view */}
          {!isBackOts ? (
            <>

              {/* Giant almond eyes + curved lower cheek creases + darting pinpoint pupils */}
              {(isSide ? [{ ex: 22, rxMult: 0.92 }] : is3Q ? [{ ex: -8, rxMult: 1.0 }, { ex: 24, rxMult: 0.85 }] : [{ ex: -17, rxMult: 1.0 }, { ex: 17, rxMult: 1.0 }]).map(({ ex, rxMult }, ei) => (
                <g key={ei} transform={`translate(${ex}, -56)`}>
                  <ellipse cx={0} cy={0} rx={eyeRx * rxMult} ry={isHyperShock ? 23 : eyeRy} fill={silhouette ? '#F5F3E8' : '#FBFBF4'} stroke={INK} strokeWidth={silhouette ? 0 : 3.6} />
                  {!silhouette && !blink ? (
                    <>
                      {isSmug && !isHyperShock ? (
                        <path d={`M ${-eyeRx * rxMult + 1} -3 L ${eyeRx * rxMult - 1} -3`} stroke={INK} strokeWidth={3.6} />
                      ) : null}
                      {isHyperShock ? (
                        <>
                          <path d="M -14 -4 L -6 -1 M 14 2 L 7 1 M -10 11 L -4 6 M 11 -10 L 5 -4" stroke="#8E3838" strokeWidth={1.6} strokeLinecap="round" />
                        </>
                      ) : null}
                      <circle cx={pxOff} cy={gy} r={isHyperShock ? 1.9 : pupilR} fill={INK} />
                      <circle cx={pxOff - 1.1} cy={gy - 1.1} r={isHyperShock ? 0.9 : 1.4} fill="#FFFFFF" />
                      {/* Curved lower cheek crease (signature Rico detail!) */}
                      <path d={`M ${-eyeRx * 0.55 * rxMult} ${eyeRy + 6} Q 0 ${eyeRy + 10} ${eyeRx * 0.55 * rxMult} ${eyeRy + 6}`} fill="none" stroke={INK} strokeWidth={2.2} strokeLinecap="round" opacity={0.68} />
                    </>
                  ) : null}
                </g>
              ))}

              {/* Sunglasses accessory */}
              {!silhouette && accessories.includes('sunglasses') ? (
                <g transform={`translate(${isSide ? 22 : is3Q ? 8 : 0}, -56)`}>
                  {isSide ? (
                    <rect x={-12} y={-10} width={28} height={20} rx={5} fill="#1A1A18" stroke={INK} strokeWidth={2.6} />
                  ) : (
                    <>
                      <rect x={-36} y={-10} width={30} height={20} rx={5} fill="#1A1A18" stroke={INK} strokeWidth={2.6} />
                      <rect x={6} y={-10} width={is3Q ? 25 : 30} height={20} rx={5} fill="#1A1A18" stroke={INK} strokeWidth={2.6} />
                      <line x1={-6} y1={-3} x2={6} y2={-3} stroke={INK} strokeWidth={3.4} />
                    </>
                  )}
                </g>
              ) : null}

              {/* Expressive floating eyebrows */}
              {!silhouette ? (
                <>
                  {!isSide ? (
                    <path
                      d={
                        isAngry
                          ? `M ${is3Q ? -24 : -34} -80 L ${is3Q ? 4 : -6} -70`
                          : isShock || isHyperShock
                            ? `M ${is3Q ? -24 : -32} -98 Q ${is3Q ? -10 : -18} -112 ${is3Q ? 4 : -4} -96`
                            : isSad
                              ? `M ${is3Q ? -24 : -32} -76 L ${is3Q ? 4 : -6} -86`
                              : `M ${is3Q ? -24 : -32} -82 Q ${is3Q ? -10 : -18} -88 ${is3Q ? 4 : -4} -80`
                      }
                      stroke={INK}
                      strokeWidth={4.6}
                      fill="none"
                      strokeLinecap="round"
                    />
                  ) : null}
                  <path
                    d={
                      isSide
                        ? (isShock || isHyperShock ? 'M 8 -96 Q 22 -110 38 -94' : 'M 10 -82 Q 22 -90 36 -80')
                        : isAngry
                          ? `M ${is3Q ? 12 : 6} -70 L ${is3Q ? 38 : 34} -80`
                          : isShock || isHyperShock
                            ? `M ${is3Q ? 10 : 4} -96 Q ${is3Q ? 24 : 18} -112 ${is3Q ? 38 : 32} -98`
                            : isSmug
                              ? `M ${is3Q ? 10 : 4} -82 Q ${is3Q ? 24 : 18} -96 ${is3Q ? 38 : 34} -84`
                              : isSad
                                ? `M ${is3Q ? 12 : 6} -86 L ${is3Q ? 36 : 32} -76`
                                : `M ${is3Q ? 10 : 4} -80 Q ${is3Q ? 24 : 18} -88 ${is3Q ? 38 : 32} -82`
                    }
                    stroke={INK}
                    strokeWidth={4.6}
                    fill="none"
                    strokeLinecap="round"
                  />
                </>
              ) : null}

              {/* Swelling red cartoon forehead bump (throbbing after impact!) */}
              {!silhouette && foreheadBump > 0.02 ? (
                <g transform={`translate(0, -96) scale(${(Math.min(1.2, foreheadBump) * (1 + Math.sin(t * 14) * 0.08)).toFixed(3)})`}>
                  <ellipse cx={0} cy={-6} rx={15} ry={12} fill="#C94F48" stroke={INK} strokeWidth={3.0} />
                  <ellipse cx={-5} cy={-10} rx={4.5} ry={2.8} fill="#EB9C96" opacity={0.85} />
                </g>
              ) : null}

              {/* Swirling dizzy stars above head after phone drop / bonk */}
              {!silhouette && dizzyStars ? (
                <g transform="translate(0, -118)">
                  {[0, 1, 2].map((si) => {
                    const ang = t * 5.2 + (si * Math.PI * 2) / 3;
                    return (
                      <polygon
                        key={si}
                        points="0,-9 3,-3 9,-3 4,1 6,7 0,3.5 -6,7 -4,1 -9,-3 -3,-3"
                        transform={`translate(${(Math.cos(ang) * 44).toFixed(1)}, ${(Math.sin(ang) * 11).toFixed(1)})`}
                        fill="#E5C054"
                        stroke={INK}
                        strokeWidth={2.0}
                      />
                    );
                  })}
                </g>
              ) : null}

              {/* Compact 3-bump nose lifted higher & 30% narrower so it never reads as a mustache! */}
              {!silhouette ? (
                isSide ? (
                  <path d={`M ${headRx - 4} -49 C ${headRx + 11} -47, ${headRx + 12} -37, ${headRx - 3} -36`} fill="#EAE6D5" stroke={INK} strokeWidth={2.9} strokeLinecap="round" />
                ) : (
                  <path
                    d={`M ${-5.4 + (is3Q ? 9 : 0)} -46 C ${-6.5 + (is3Q ? 9 : 0)} -40, ${-2.8 + (is3Q ? 9 : 0)} -39, ${0 + (is3Q ? 9 : 0)} -41.5 C ${2.8 + (is3Q ? 9 : 0)} -39, ${6.5 + (is3Q ? 9 : 0)} -40, ${5.4 + (is3Q ? 9 : 0)} -46`}
                    fill="#EAE6D5"
                    stroke={INK}
                    strokeWidth={2.6}
                    strokeLinecap="round"
                  />
                )
              ) : null}

              {/* Puffed-cheek arcs when stuffing fries/food */}
              {!silhouette && cheekPuff ? (
                <>
                  <path d="M -38 -32 Q -50 -20 -36 -10" fill="#F0ECDA" stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
                  <path d="M 38 -32 Q 50 -20 36 -10" fill="#F0ECDA" stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
                  <path d="M -18 -18 Q 0 -12 18 -18" stroke={INK} strokeWidth={3.4} fill="none" strokeLinecap="round" />
                </>
              ) : !silhouette ? (
                /* 9-shape Rhubarb lip-sync mouth controller (with fallback to expression/RMS when mouthShape omitted) */
                (() => {
                  const mx = isSide ? 18 : is3Q ? 8 : 0;
                  const ms = String(mouthShape || '').toUpperCase();
                  if (isHyperShock) {
                    return (
                      <g transform={`translate(${mx + Math.sin(t * 48) * 2.2}, -16)`}>
                        <ellipse cx={0} cy={0} rx={17} ry={21} fill="#361414" stroke={INK} strokeWidth={4.2} />
                        <ellipse cx={0} cy={0} rx={21} ry={25} fill="none" stroke={INK} strokeWidth={2.0} opacity={0.65} />
                        <rect x={-11} y={-17} width={22} height={6} fill="#F5F3E8" />
                        <ellipse cx={0} cy={10} rx={10} ry={5} fill="#A34040" />
                      </g>
                    );
                  }
                  if (ms && ms !== 'X') {
                    if (ms === 'A') {
                      return <line x1={mx - 15} y1={-18} x2={mx + 15} y2={-18} stroke={INK} strokeWidth={4.6} strokeLinecap="round" />;
                    }
                    if (ms === 'B') {
                      return (
                        <g transform={`translate(${mx}, -19)`}>
                          <rect x={-18} y={-6} width={36} height={12} rx={5} fill="#451A1A" stroke={INK} strokeWidth={3.2} />
                          <rect x={-15} y={-4.5} width={30} height={5} rx={1} fill="#F5F3E8" />
                        </g>
                      );
                    }
                    if (ms === 'C') {
                      return (
                        <g transform={`translate(${mx}, -18)`}>
                          <ellipse cx={0} cy={0} rx={17} ry={11} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                          <rect x={-13} y={-9} width={26} height={5} rx={1} fill="#F5F3E8" />
                          <ellipse cx={0} cy={6} rx={9} ry={4} fill="#A34040" />
                        </g>
                      );
                    }
                    if (ms === 'D') {
                      return (
                        <g transform={`translate(${mx}, -17)`}>
                          <ellipse cx={0} cy={0} rx={19} ry={17} fill="#451A1A" stroke={INK} strokeWidth={3.6} />
                          <rect x={-14} y={-14} width={28} height={6} rx={1} fill="#F5F3E8" />
                          <ellipse cx={0} cy={9} rx={11} ry={5.5} fill="#A34040" />
                        </g>
                      );
                    }
                    if (ms === 'E') {
                      return (
                        <g transform={`translate(${mx}, -18)`}>
                          <ellipse cx={0} cy={0} rx={12} ry={13} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                          <ellipse cx={0} cy={7} rx={7} ry={4} fill="#A34040" />
                        </g>
                      );
                    }
                    if (ms === 'F') {
                      return (
                        <g transform={`translate(${mx}, -18)`}>
                          <ellipse cx={0} cy={0} rx={7.5} ry={9.5} fill="#451A1A" stroke={INK} strokeWidth={3.3} />
                        </g>
                      );
                    }
                    if (ms === 'G') {
                      return (
                        <g transform={`translate(${mx}, -18)`}>
                          <path d="M -16 -5 L 16 -5 Q 16 7 0 7 Q -16 7 -16 -5 Z" fill="#451A1A" stroke={INK} strokeWidth={3.2} />
                          <rect x={-13} y={-4} width={26} height={6} rx={1} fill="#F5F3E8" />
                          <line x1={-15} y1={4} x2={15} y2={4} stroke="#E4B8A8" strokeWidth={2.6} strokeLinecap="round" />
                        </g>
                      );
                    }
                    if (ms === 'H') {
                      return (
                        <g transform={`translate(${mx}, -18)`}>
                          <ellipse cx={0} cy={0} rx={16} ry={12} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                          <rect x={-12} y={-10} width={24} height={5} rx={1} fill="#F5F3E8" />
                          <path d="M -7 7 Q 0 -3 8 6 Z" fill="#C96464" stroke={INK} strokeWidth={1.6} />
                        </g>
                      );
                    }
                  }
                  if (isShock || expr === 'dread_horror') {
                    return (
                      <g transform={`translate(${mx}, -18)`}>
                        <ellipse cx={0} cy={0} rx={15} ry={18 * Math.max(0.65, ms === 'X' && !isSpeaking ? 0.85 : mouthOpen)} fill="#451A1A" stroke={INK} strokeWidth={3.6} />
                        <ellipse cx={0} cy={8} rx={9} ry={5} fill="#A34040" />
                      </g>
                    );
                  }
                  if (isLaugh || (!ms && mouthOpen > 0.42)) {
                    return (
                      <g transform={`translate(${mx}, -20)`}>
                        <path d={`M -20 -4 L 20 -4 Q 20 ${16 + mouthOpen * 12} 0 ${16 + mouthOpen * 12} Q -20 ${16 + mouthOpen * 12} -20 -4 Z`} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                        <rect x={-16} y={-3} width={32} height={6} fill="#F5F3E8" />
                        <ellipse cx={0} cy={8 + mouthOpen * 5} rx={10} ry={4.5} fill="#A34040" />
                      </g>
                    );
                  }
                  if (isSmug) {
                    return <path d={`M ${-10 + mx} -18 Q ${6 + mx} -12 ${18 + mx} -24`} stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />;
                  }
                  if (isSad) {
                    return <path d={`M ${-14 + mx} -12 Q ${mx} -24 ${14 + mx} -12`} stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />;
                  }
                  return <line x1={-12 + mx} y1={-18} x2={12 + mx} y2={-18} stroke={INK} strokeWidth={3.6} strokeLinecap="round" />;
                })()
              ) : null}

              {/* Tears on crying_bawl only */}
              {!silhouette && expr === 'crying_bawl' ? (
                <>
                  <path d="M -22 -36 Q -32 -12 -24 8" stroke="#6B8EAE" strokeWidth={5} fill="none" strokeLinecap="round" />
                  <path d="M 22 -36 Q 32 -12 24 8" stroke="#6B8EAE" strokeWidth={5} fill="none" strokeLinecap="round" />
                </>
              ) : null}
            </>
          ) : null}
        </g>
      </g>
    </g>
  );
};
