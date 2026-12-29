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
}

const INK = '#1A1A18';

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

function eggHeadPoints(rx: number, ry: number, seed: number, boilAmp: number): Array<[number, number]> {
  const pts: Array<[number, number]> = [];
  const segs = 22;
  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    // Slight Rico pear/egg taper: slightly wider lower cheeks, subtly domed top
    const pear = 1.0 + Math.sin(a) * 0.08 - Math.cos(a * 2) * 0.03;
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

export const RicoPuppet: React.FC<RicoPuppetProps> = ({
  id,
  x,
  y,
  facing = 1,
  heightScale = 1.0,
  expression = 'neutral_deadpan',
  bodyMorph = 'normal_bean',
  accentColor = '#ef4444',
  accessories = [],
  silhouette = false,
  isSpeaking = false,
  prosodyRms = 0,
  gazeX = 0,
  gazeY = 0,
  action = 'idle',
  frame,
  fps,
}) => {
  // 8fps ink boil seed (updates every 3 frames at 24fps) & 12fps character acting ("on 2s")
  const boilTick = Math.floor((frame * 8) / Math.max(1, fps));
  const actFrame = Math.floor(frame / 2) * 2;
  const t = actFrame / Math.max(1, fps);
  const seedBase = id.split('').reduce((a, c) => a + c.charCodeAt(0) * 17, 0) + boilTick * 31;

  const gradId = `rico-head-${id}`;
  const bodyGradId = `rico-body-${id}`;
  const expr = String(expression || 'neutral_deadpan').toLowerCase();
  const morph = String(bodyMorph || 'normal_bean').toLowerCase();

  // Acting bounce, lean & limb choreography
  const breath = Math.sin(t * 2.8 + (facing === 1 ? 0 : 1.7));
  const actLow = String(action || '').toLowerCase();
  let torsoLean = breath * 2.2;
  let bobY = breath * 2.5;
  let headTilt = -breath * 2.0;
  let armL: [number, number] = [-46, 56 + breath * 4];
  let armR: [number, number] = [48, 52 - breath * 4];
  let legL: [number, number] = [-20, 128];
  let legR: [number, number] = [20, 128];

  if (actLow.includes('carry_heavy')) {
    const tr = Math.sin(t * 22) * 2.2;
    torsoLean = -14 + tr;
    bobY = 5 + Math.abs(tr);
    armL = [-36 + tr, 40];
    armR = [36 - tr, 40];
    legL = [-26, 128];
    legR = [28, 128];
  } else if (actLow.includes('point') || actLow.includes('roast')) {
    armR = [78 + Math.sin(t * 9) * 6, 16];
    armL = [-40, 58];
    torsoLean = 6;
    headTilt = -4;
  } else if (actLow.includes('shock') || actLow.includes('jump') || actLow.includes('panic') || actLow.includes('launch')) {
    bobY = -Math.abs(Math.sin(t * 8.5)) * 18;
    armL = [-66, -12 + Math.sin(t * 14) * 8];
    armR = [68, -14 - Math.sin(t * 14) * 8];
    headTilt = Math.sin(t * 12) * 5;
  } else if (actLow.includes('sneak') || actLow.includes('tiptoe')) {
    const st = Math.sin(t * 5.2);
    torsoLean = 11;
    bobY = -Math.abs(st) * 6;
    legL = [-22 + st * 14, 128 - Math.max(0, st) * 14];
    legR = [22 - st * 14, 128 - Math.max(0, -st) * 14];
    armL = [-34, 34 + st * 6];
    armR = [44, 32 - st * 6];
  } else if (actLow.includes('sprint')) {
    const sp = Math.sin(t * 16);
    torsoLean = 19;
    bobY = -Math.abs(sp) * 12;
    armL = [-54 + sp * 34, 36];
    armR = [54 - sp * 34, 36];
    legL = [-28 - sp * 32, 124];
    legR = [28 + sp * 32, 124];
  } else if (actLow.includes('sprinkle')) {
    armR = [56 + Math.sin(t * 7) * 10, -28];
    armL = [-38, 42];
    headTilt = -8;
  }

  // Continuous bean-to-buff body morph geometry
  const isBuff = morph === 'absurdly_buff_upper';
  const isSkinny = morph === 'skinny_bean';
  const isDeflated = morph === 'deflated_noodle';

  const chestW = isBuff ? 62 : isSkinny ? 20 : isDeflated ? 18 : 30;
  const waistW = isBuff ? 18 : isSkinny ? 17 : isDeflated ? 28 : 26;
  const torsoH = isDeflated ? 58 : 74;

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
  const headPts = eggHeadPoints(headRx, headRy, seedBase + 11, 1.0);
  const headFillD = ptsToClosedD(headPts);
  const headInkD = inkStroke(headPts, 4.8, seedBase + 17, 1.15, true);

  const torsoD = ptsToClosedD(torsoPts.map(([px, py], i) => [jitter(px, seedBase + 40 + i * 3, 1.1), jitter(py, seedBase + 45 + i * 5, 1.1)]));
  const torsoInkD = inkStroke([...torsoPts, torsoPts[0]], 4.4, seedBase + 51, 1.1, true);

  // Curved cubic-Bezier rubber-hose wire limbs
  const armLPath = inkStroke(sampleCubic([-chestW * 0.78, 8], [-chestW - 14, 24], [armL[0] - 8, armL[1] - 10], armL), 6.2, seedBase + 71, 0.8, false);
  const armRPath = inkStroke(sampleCubic([chestW * 0.78, 8], [chestW + 14, 24], [armR[0] + 8, armR[1] - 10], armR), 6.2, seedBase + 83, 0.8, false);
  const legLPath = inkStroke(sampleCubic([-waistW * 0.45, torsoH - 2], [-waistW - 6, torsoH + 28], [legL[0] - 4, legL[1] - 20], legL), 6.6, seedBase + 97, 0.8, false);
  const legRPath = inkStroke(sampleCubic([waistW * 0.45, torsoH - 2], [waistW + 6, torsoH + 28], [legR[0] + 4, legR[1] - 20], legR), 6.6, seedBase + 109, 0.8, false);

  // Facial expression parameters (all 16 Rico expressions!)
  const isShock = expr === 'wide_eyed_shock' || expr === 'dread_horror' || expr === 'flustered_panic';
  const isAngry = expr === 'angry_rage' || expr === 'evil_looming';
  const isSmug = expr === 'smug_scheming' || expr === 'side_eye_suspicious' || expr === 'confused_squint';
  const isLaugh = expr === 'laugh_hard' || expr === 'manic_grin' || expr === 'happy_excited';
  const isSad = expr === 'crying_bawl' || expr === 'embarrassed_sweat';
  const isStare = expr === 'staring_soul' || expr === 'exhausted_blank';
  const blink = (Math.floor(t * 1.1) % 5 === 0) && (t % 1.0 < 0.08) && !isShock && !isStare;

  const eyeRx = isShock ? 18 : isStare ? 19 : 16;
  const eyeRy = blink ? 2 : isShock ? 23 : isStare ? 20 : isSmug ? 12 : isSad ? 16 : 18;
  const pupilR = isShock || isStare ? 3.2 : 4.6;
  const gx = Math.max(-1, Math.min(1, gazeX)) * 5.2;
  const gy = Math.max(-1, Math.min(1, gazeY)) * 4.0 + (expr === 'side_eye_suspicious' ? 0 : 0);
  const pxOff = expr === 'side_eye_suspicious' ? 6 : gx;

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

  return (
    <g transform={`translate(${x.toFixed(1)}, ${(y + bobY).toFixed(1)}) scale(${(facing * heightScale).toFixed(3)}, ${heightScale.toFixed(3)})`}>
      <defs>
        <radialGradient id={gradId} cx="36%" cy="32%" r="72%">
          <stop offset="0%" stopColor="#F5F3E8" />
          <stop offset="68%" stopColor="#DCD9C9" />
          <stop offset="100%" stopColor="#B9B5A1" />
        </radialGradient>
        <radialGradient id={bodyGradId} cx="35%" cy="28%" r="75%">
          <stop offset="0%" stopColor={accentColor} />
          <stop offset="100%" stopColor="#262623" stopOpacity="0.45" />
        </radialGradient>
      </defs>

      {/* Soft grounded elliptical contact shadow */}
      <ellipse cx={0} cy={134 - bobY} rx={isBuff ? 58 : 42} ry={10} fill="rgba(26,26,24,0.28)" />

      {/* Back/front curved cubic-Bezier wire legs */}
      <path d={legLPath} fill={limbColor} />
      <path d={legRPath} fill={limbColor} />

      {/* Filled D-shaped flat-bottomed cartoon shoes */}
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
          <path d="M -7 -2 L 7 -2 L 11 40 L 0 54 L -11 40 Z" fill="#DC2626" stroke={INK} strokeWidth={2.8} strokeLinejoin="round" />
        ) : null}
        {!silhouette && accessories.includes('hoodie_collar') ? (
          <path d="M -24 -4 Q 0 16 24 -4" fill="none" stroke={INK} strokeWidth={4.0} strokeLinecap="round" />
        ) : null}

        {/* Curved rubber-hose wire arms */}
        <path d={armLPath} fill={limbColor} />
        <path d={armRPath} fill={limbColor} />

        {/* 4-finger cartoon hands */}
        {[armL, armR].map(([hx, hy], idx) => (
          <g key={idx} transform={`translate(${hx}, ${hy})`}>
            <circle cx={0} cy={0} r={10} fill={handFill} stroke={INK} strokeWidth={3.2} />
            {[-7, -2, 3, 7].map((fx, fi) => (
              <line key={fi} x1={fx} y1={-4} x2={fx + (fi - 1.5) * 1.4} y2={-13} stroke={INK} strokeWidth={2.6} strokeLinecap="round" />
            ))}
          </g>
        ))}

        {/* Egg/pear head group */}
        <g transform={`rotate(${headTilt.toFixed(1)}, 0, -18)`}>
          {/* Protruding C-ears */}
          <ellipse cx={-headRx + 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />
          <ellipse cx={headRx - 2} cy={-48} rx={9} ry={13} fill={headFill} stroke={INK} strokeWidth={3.8} />

          {/* Airbrushed head interior + charcoal ink outline */}
          <path d={headFillD} fill={headFill} />
          <path d={headInkD} fill={INK} />

          {/* Modular head accessories */}
          {!silhouette && (accessories.includes('backward_cap') || accessories.includes('baseball_cap')) ? (
            <g transform="translate(0, -92)">
              <path d="M -42 12 C -36 -28, 36 -28, 42 12 Z" fill={accentColor} stroke={INK} strokeWidth={3.8} />
              <path d={accessories.includes('backward_cap') ? 'M -40 12 L -68 18 L -34 22 Z' : 'M 38 12 L 70 18 L 32 22 Z'} fill={accentColor} stroke={INK} strokeWidth={3.6} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('chef_hat') ? (
            <path d="M -34 -90 C -50 -122, -16 -140, 0 -126 C 18 -144, 52 -122, 34 -90 Z" fill="#F5F3E8" stroke={INK} strokeWidth={3.8} />
          ) : null}
          {!silhouette && accessories.includes('ponytail_bow') ? (
            <g transform="translate(-38, -86)">
              <path d="M 0 0 L -22 -14 L -16 14 Z" fill="#EC4899" stroke={INK} strokeWidth={3.0} />
              <path d="M 0 0 L 18 -12 L 14 14 Z" fill="#EC4899" stroke={INK} strokeWidth={3.0} />
              <circle cx={0} cy={0} r={6} fill="#FBCFE8" stroke={INK} strokeWidth={2.8} />
            </g>
          ) : null}
          {!silhouette && accessories.includes('crown') ? (
            <path d="M -28 -96 L -34 -128 L -12 -110 L 0 -134 L 12 -110 L 34 -128 L 28 -96 Z" fill="#FACC15" stroke={INK} strokeWidth={3.6} strokeLinejoin="round" />
          ) : null}
          {!silhouette && accessories.includes('laurel_wreath') ? (
            <path d="M -42 -84 Q 0 -106 42 -84" fill="none" stroke="#16A34A" strokeWidth={7} strokeDasharray="8 6" strokeLinecap="round" />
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
                  <circle cx={pxOff - 1.5} cy={gy - 1.5} r={1.6} fill="#FFFFFF" />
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

          {/* Preston Blair viseme mouth */}
          {!silhouette ? (
            isShock || expr === 'dread_horror' ? (
              <g transform="translate(0, -18)">
                <ellipse cx={0} cy={0} rx={15} ry={18 * Math.max(0.65, mouthOpen)} fill="#451A1A" stroke={INK} strokeWidth={3.6} />
                <ellipse cx={0} cy={8} rx={9} ry={5} fill="#DC2626" />
              </g>
            ) : isLaugh || mouthOpen > 0.42 ? (
              <g transform="translate(0, -20)">
                <path d={`M -20 -4 L 20 -4 Q 20 ${16 + mouthOpen * 12} 0 ${16 + mouthOpen * 12} Q -20 ${16 + mouthOpen * 12} -20 -4 Z`} fill="#451A1A" stroke={INK} strokeWidth={3.4} />
                <rect x={-16} y={-3} width={32} height={6} fill="#F5F3E8" />
                <ellipse cx={0} cy={8 + mouthOpen * 5} rx={10} ry={4.5} fill="#DC2626" />
              </g>
            ) : isSmug ? (
              <path d="M -10 -18 Q 6 -12 18 -24" stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />
            ) : isSad ? (
              <path d="M -14 -12 Q 0 -24 14 -12" stroke={INK} strokeWidth={3.6} fill="none" strokeLinecap="round" />
            ) : (
              <line x1={-12} y1={-18} x2={12} y2={-18} stroke={INK} strokeWidth={3.6} strokeLinecap="round" />
            )
          ) : null}

          {/* Embarrassed/dread tears or sweat drop */}
          {!silhouette && expr === 'crying_bawl' ? (
            <>
              <path d="M -22 -36 Q -32 -12 -24 8" stroke="#60A5FA" strokeWidth={5} fill="none" strokeLinecap="round" />
              <path d="M 22 -36 Q 32 -12 24 8" stroke="#60A5FA" strokeWidth={5} fill="none" strokeLinecap="round" />
            </>
          ) : null}
        </g>
      </g>
    </g>
  );
};
