import React from 'react';
import { interpolate, spring } from 'remotion';

export type FableCutawayMode =
  | 'fluid_pressure'
  | 'thermal_transfer'
  | 'torque_lever'
  | 'wave_resonance'
  | 'optics_ray'
  | 'buoyancy_density'
  | 'inertia_friction';

export interface FableCutawayStageProps {
  mode: FableCutawayMode | string;
  title: string;
  principle: string;
  labels: string[];
  simplifiedNote?: string;
  watermarkText?: string;
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
}

const INK = '#141414';
const GOLD = '#FACC15';
const WARM_BG_TOP = '#F5EBD0';
const WARM_BG_BOT = '#E4D3AE';
const BLUE = '#2C6F9E';
const RED = '#C94432';
const ICE_BLUE = '#A7DDF0';

function LabelPill({ x, y, text, accent = '#141414' }: { x: number; y: number; text: string; accent?: string }) {
  const w = Math.max(92, text.length * 10.5 + 28);
  return (
    <g transform={`translate(${x}, ${y})`}>
      <rect x={-w / 2} y={-18} width={w} height={36} rx={10} fill="#FFFDF4" stroke={INK} strokeWidth={3.2} />
      <rect x={-w / 2} y={-18} width={10} height={36} rx={4} fill={accent} stroke={INK} strokeWidth={2} />
      <text x={5} y={6} textAnchor="middle" fill={INK} fontSize={16} fontWeight={800} fontFamily="'Inter', sans-serif">
        {text}
      </text>
    </g>
  );
}

function ThermalTransferDiagram({ t, labels }: { t: number; labels: string[] }) {
  const bounce = Math.sin(t * 5.2) * 14;
  return (
    <g transform="translate(270, 480)">
      {/* Ambient hot July air tint */}
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#F8E2BE" stroke={INK} strokeWidth={4} />
      {/* Thick insulating wool blanket shell */}
      <rect x={-128} y={-105} width={256} height={240} rx={36} fill="#C6A979" stroke={INK} strokeWidth={4.5} />
      {/* Air pocket stipples inside wool */}
      {[-95, -55, 55, 95].map((px) =>
        [-65, -10, 45, 95].map((py) => (
          <circle key={`${px}_${py}`} cx={px} cy={py} r={8} fill="#EFE2C4" stroke={INK} strokeWidth={1.8} opacity={0.85} />
        )),
      )}
      {/* Gleaming cold ice block protected inside */}
      <rect x={-72} y={-48} width={144} height={134} rx={14} fill={ICE_BLUE} stroke={INK} strokeWidth={4} />
      <line x1={-48} y1={-32} x2={-18} y2={4} stroke="#FFFFFF" strokeWidth={5} strokeLinecap="round" opacity={0.85} />
      <line x1={-34} y1={-34} x2={2} y2={2} stroke="#FFFFFF" strokeWidth={3} strokeLinecap="round" opacity={0.75} />

      {/* Animated wavy red/gold heat arrows bouncing OFF the wool insulation! */}
      {[-155, 0, 155].map((ax, i) => {
        const yOff = Math.sin(t * 4.5 + i) * 9;
        const baseY = i === 1 ? -156 : -174;
        return (
          <g key={ax} transform={`translate(${ax}, ${baseY + yOff})`}>
            <path d="M 0 -22 Q -10 -10 0 2 Q 10 14 0 26" fill="none" stroke={RED} strokeWidth={5.5} strokeLinecap="round" />
            <polygon points="0,40 -11,20 11,20" fill={GOLD} stroke={INK} strokeWidth={2.5} />
          </g>
        );
      })}
      {/* Side deflected heat bounce arcs */}
      <path d={`M ${-190 - bounce * 0.4} -10 Q -150 -40 -132 -10`} fill="none" stroke={RED} strokeWidth={5} strokeLinecap="round" />
      <polygon points={`${-194 - bounce * 0.4},-6 -178,-22 -176,2`} fill={RED} />
      <path d={`M ${190 + bounce * 0.4} -10 Q 150 -40 132 -10`} fill="none" stroke={RED} strokeWidth={5} strokeLinecap="round" />
      <polygon points={`${194 + bounce * 0.4},-6 178,-22 176,2`} fill={RED} />

      <LabelPill x={0} y={-205} text={labels[0] || 'Hot Air'} accent={RED} />
      <LabelPill x={-110} y={168} text={labels[1] || 'Trapped Wool'} accent="#B99052" />
      <LabelPill x={112} y={168} text={labels[2] || 'Heat Blocked'} accent={GOLD} />
      <LabelPill x={0} y={24} text={labels[3] || 'Solid Ice'} accent={BLUE} />
    </g>
  );
}

function wrapLines(text: string, maxChars: number, maxLines = 3): string[] {
  const words = String(text || '').trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (next.length <= maxChars) {
      cur = next;
    } else if (lines.length < maxLines - 1) {
      if (cur) lines.push(cur);
      cur = w;
    } else {
      cur = next;
    }
  }
  if (cur) lines.push(cur);
  return lines;
}

function FluidPressureDiagram({ t, labels }: { t: number; labels: string[] }) {
  const pulse = 1 + 0.14 * Math.sin(t * 5.0);
  return (
    <g transform="translate(270, 480)">
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#E4EEF4" stroke={INK} strokeWidth={4} />
      {/* Thin tall column */}
      <rect x={-24} y={-195} width={48} height={195} fill={BLUE} stroke={INK} strokeWidth={3.8} />
      {/* Reinforced barrel below */}
      <rect x={-126} y={-8} width={252} height={176} rx={22} fill="#8F633F" stroke={INK} strokeWidth={4.5} />
      <rect x={-112} y={6} width={224} height={148} rx={16} fill={BLUE} stroke={INK} strokeWidth={3} />
      {/* Animated depth pressure arrows P = rho g h */}
      {[36, 80, 124].map((py, i) => {
        const w = (48 + i * 28) * pulse;
        return (
          <g key={py}>
            <line x1={-w} y1={py} x2={w} y2={py} stroke={GOLD} strokeWidth={5} strokeLinecap="round" />
            <polygon points={`${-w - 10},${py} ${-w + 8},${py - 9} ${-w + 8},${py + 9}`} fill={GOLD} stroke={INK} strokeWidth={2} />
            <polygon points={`${w + 10},${py} ${w - 8},${py - 9} ${w - 8},${py + 9}`} fill={GOLD} stroke={INK} strokeWidth={2} />
          </g>
        );
      })}
      {/* Falling water droplets inside pipe */}
      {[0, 1, 2, 3].map((di) => {
        const dy = -180 + ((t * 140 + di * 48) % 175);
        return <circle key={di} cx={0} cy={dy} r={6} fill="#CDEBF9" />;
      })}
      <LabelPill x={125} y={-148} text={labels[0] || 'Thin Pipe'} accent={BLUE} />
      <LabelPill x={-122} y={-84} text={labels[1] || 'Tall Height'} accent={GOLD} />
      <LabelPill x={0} y={205} text={labels[2] || 'Huge Pressure'} accent={RED} />
      <LabelPill x={0} y={-24} text="P = ρ · g · h" accent={BLUE} />
    </g>
  );
}

function TorqueLeverDiagram({ t, labels }: { t: number; labels: string[] }) {
  const tilt = -8 + Math.sin(t * 2.6) * 9;
  return (
    <g transform="translate(270, 490)">
      <rect x={-230} y={-240} width={460} height={460} rx={24} fill="#F2EAD5" stroke={INK} strokeWidth={4} />
      <line x1={-210} y1={130} x2={210} y2={130} stroke={INK} strokeWidth={5} />
      {/* Fulcrum stone triangle */}
      <polygon points="-60,55 -102,130 -18,130" fill="#8B8D86" stroke={INK} strokeWidth={4.2} />
      {/* Tilting lever beam */}
      <g transform={`translate(-60, 55) rotate(${tilt})`}>
        <rect x={-110} y={-16} width={330} height={30} rx={8} fill="#9A683F" stroke={INK} strokeWidth={4} />
        {/* Heavy boulder on short left arm */}
        <rect x={-96} y={-82} width={78} height={66} rx={12} fill="#6C7278" stroke={INK} strokeWidth={4} />
        {/* Small force arrow pushing down on far right arm */}
        <line x1={182} y1={-96} x2={182} y2={-22} stroke={GOLD} strokeWidth={7} strokeLinecap="round" />
        <polygon points="182,-12 168,-34 196,-34" fill={GOLD} stroke={INK} strokeWidth={2.5} />
      </g>
      <LabelPill x={128} y={-105} text={labels[0] || 'Small Push'} accent={GOLD} />
      <LabelPill x={78} y={175} text={labels[1] || 'Long Lever'} accent="#9A683F" />
      <LabelPill x={-82} y={175} text={labels[2] || 'Fulcrum'} accent="#6C7278" />
      <LabelPill x={-130} y={-105} text={labels[3] || 'Cart Lifts'} accent={BLUE} />
    </g>
  );
}

function WaveResonanceDiagram({ t, labels }: { t: number; labels: string[] }) {
  const amp = 22 + 38 * (0.5 + 0.5 * Math.sin(t * 2.2));
  const makeWave = (yMid: number, a: number, freq: number, ph: number) => {
    const pts: string[] = [];
    for (let x = -195; x <= 195; x += 10) {
      const y = yMid + Math.sin(x * freq + ph) * a;
      pts.push(`${x === -195 ? 'M' : 'L'} ${x} ${y.toFixed(1)}`);
    }
    return pts.join(' ');
  };
  return (
    <g transform="translate(270, 480)">
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#1E2B38" stroke={INK} strokeWidth={4} />
      {/* Amplified in-phase wave */}
      <path d={makeWave(-65, amp, 0.045, t * 7.5)} fill="none" stroke={GOLD} strokeWidth={6} strokeLinecap="round" />
      {/* Damped off-phase wave */}
      <path d={makeWave(95, 11, 0.09, t * 4.2 + 1.1)} fill="none" stroke="#6BD5A8" strokeWidth={5} strokeLinecap="round" />
      <line x1={-205} y1={14} x2={205} y2={14} stroke="#63788C" strokeWidth={2.5} strokeDasharray="8 6" />
      <LabelPill x={-95} y={-168} text={labels[0] || 'In-Step'} accent={RED} />
      <LabelPill x={105} y={-168} text={labels[1] || 'Wave Builds'} accent={GOLD} />
      <LabelPill x={-95} y={176} text={labels[2] || 'Break Step'} accent="#6BD5A8" />
      <LabelPill x={105} y={176} text={labels[3] || 'Calm'} accent={BLUE} />
    </g>
  );
}

function OpticsRayDiagram({ t, labels }: { t: number; labels: string[] }) {
  const glow = 0.8 + 0.2 * Math.sin(t * 6.0);
  return (
    <g transform="translate(270, 480)">
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#EAF3F8" stroke={INK} strokeWidth={4} />
      {/* Water zone */}
      <rect x={-226} y={0} width={452} height={226} rx={0} fill="#76B4D1" stroke="none" />
      <line x1={-226} y1={0} x2={226} y2={0} stroke={INK} strokeWidth={4} />
      {/* Normal line */}
      <line x1={0} y1={-175} x2={0} y2={185} stroke="#3B5160" strokeWidth={2.5} strokeDasharray="8 6" />
      {/* Apparent line (dashed straight back) */}
      <line x1={-140} y1={-140} x2={140} y2={140} stroke={RED} strokeWidth={4} strokeDasharray="10 8" />
      {/* Real bent Snell's law ray */}
      <path d="M -140 -140 L 0 0 L 92 156" fill="none" stroke={GOLD} strokeWidth={7} opacity={glow} strokeLinecap="round" strokeLinejoin="round" />
      {/* Apparent fish (faded) */}
      <ellipse cx={116} cy={104} rx={28} ry={14} fill="#F5E1B8" stroke={RED} strokeWidth={3} strokeDasharray="6 4" opacity={0.85} />
      {/* True fish (lower & deeper) */}
      <ellipse cx={96} cy={158} rx={30} ry={15} fill="#E68A3E" stroke={INK} strokeWidth={3.5} />
      <LabelPill x={112} y={-155} text={labels[0] || 'Apparent'} accent={RED} />
      <LabelPill x={-112} y={-155} text={labels[1] || 'Light Bends'} accent={GOLD} />
      <LabelPill x={-118} y={18} text={labels[2] || 'Air / Water'} accent={BLUE} />
      <LabelPill x={96} y={200} text={labels[3] || 'True Depth'} accent="#E68A3E" />
    </g>
  );
}

function BuoyancyDiagram({ t, labels }: { t: number; labels: string[] }) {
  const lift = -Math.sin(t * 2.2) * 16;
  return (
    <g transform="translate(270, 480)">
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#D9EFF8" stroke={INK} strokeWidth={4} />
      <rect x={-226} y={-70} width={452} height={296} fill="#5C9EC2" />
      <g transform={`translate(0, ${lift})`}>
        {/* Wreck hull + tied air barrels */}
        <path d="M -125 -10 L 125 -10 L 92 52 L -92 52 Z" fill="#6F4C33" stroke={INK} strokeWidth={4} />
        <ellipse cx={-66} cy={62} rx={32} ry={22} fill="#C29B63" stroke={INK} strokeWidth={3.5} />
        <ellipse cx={66} cy={62} rx={32} ry={22} fill="#C29B63" stroke={INK} strokeWidth={3.5} />
        {/* Growing upward buoyant lift arrows */}
        <line x1={-66} y1={135} x2={-66} y2={84} stroke={GOLD} strokeWidth={7} strokeLinecap="round" />
        <polygon points="-66,74 -80,96 -52,96" fill={GOLD} stroke={INK} strokeWidth={2} />
        <line x1={66} y1={135} x2={66} y2={84} stroke={GOLD} strokeWidth={7} strokeLinecap="round" />
        <polygon points="66,74 52,96 80,96" fill={GOLD} stroke={INK} strokeWidth={2} />
        {/* Smaller downward gravity arrow */}
        <line x1={0} y1={-64} x2={0} y2={-24} stroke={RED} strokeWidth={6} strokeLinecap="round" />
        <polygon points="0,-14 -12,-34 12,-34" fill={RED} stroke={INK} strokeWidth={2} />
      </g>
      <LabelPill x={0} y={-165} text={labels[0] || 'Gravity'} accent={RED} />
      <LabelPill x={-110} y={175} text={labels[1] || 'Air Barrels'} accent="#C29B63" />
      <LabelPill x={112} y={175} text={labels[2] || 'Buoyant Lift'} accent={GOLD} />
    </g>
  );
}

function InertiaFrictionDiagram({ t, labels }: { t: number; labels: string[] }) {
  const slideX = ((t * 60) % 100) - 50;
  return (
    <g transform="translate(270, 480)">
      <rect x={-230} y={-230} width={460} height={460} rx={24} fill="#F2EAD5" stroke={INK} strokeWidth={4} />
      {/* Top: Sliding drag + red sparks */}
      <line x1={-195} y1={-32} x2={195} y2={-32} stroke={INK} strokeWidth={5} />
      <rect x={slideX - 42} y={-112} width={84} height={78} rx={10} fill="#7B7E84" stroke={INK} strokeWidth={4} />
      <polygon points={`${slideX - 48},-32 ${slideX - 66},-46 ${slideX - 54},-22`} fill={RED} />
      <polygon points={`${slideX - 30},-32 ${slideX - 48},-52 ${slideX - 40},-24`} fill={GOLD} />
      {/* Bottom: Smooth rolling logs */}
      <line x1={-195} y1={132} x2={195} y2={132} stroke={INK} strokeWidth={5} />
      <rect x={-48} y={32} width={96} height={74} rx={10} fill="#8C9985" stroke={INK} strokeWidth={4} />
      {[-34, 0, 34].map((lx) => (
        <circle key={lx} cx={lx} cy={118} r={14} fill="#8D5D38" stroke={INK} strokeWidth={3.5} />
      ))}
      <LabelPill x={-102} y={-168} text={labels[0] || 'Sliding Drag'} accent={RED} />
      <LabelPill x={108} y={-168} text={labels[1] || 'Sparks'} accent={GOLD} />
      <LabelPill x={-102} y={178} text={labels[2] || 'Rolling Logs'} accent="#8D5D38" />
      <LabelPill x={108} y={178} text={labels[3] || 'Easy Glide'} accent="#4C8E60" />
    </g>
  );
}

export const FableCutawayStage: React.FC<FableCutawayStageProps> = ({
  mode,
  title,
  principle,
  labels,
  simplifiedNote,
  watermarkText = '@sri1994-x5r',
  frame,
  fps,
  durationInFrames,
  width,
  height,
}) => {
  const t = frame / Math.max(1, fps);
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 120 } });
  const fadeOut = interpolate(frame, [Math.max(0, durationInFrames - 10), durationInFrames], [1, 0.92], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const sx = width / 540;
  const sy = height / 960;
  const normLabels = (labels || []).slice(0, 4);
  const cleanMode = String(mode || 'thermal_transfer').toLowerCase();
  const titleLines = wrapLines(title, 36, 2);
  const principleLines = wrapLines(principle, 54, 2);
  const noteLines = simplifiedNote ? wrapLines(simplifiedNote, 62, 2) : [];

  let diagram: React.ReactNode;
  if (cleanMode === 'fluid_pressure') diagram = <FluidPressureDiagram t={t} labels={normLabels} />;
  else if (cleanMode === 'torque_lever') diagram = <TorqueLeverDiagram t={t} labels={normLabels} />;
  else if (cleanMode === 'wave_resonance') diagram = <WaveResonanceDiagram t={t} labels={normLabels} />;
  else if (cleanMode === 'optics_ray') diagram = <OpticsRayDiagram t={t} labels={normLabels} />;
  else if (cleanMode === 'buoyancy_density') diagram = <BuoyancyDiagram t={t} labels={normLabels} />;
  else if (cleanMode === 'inertia_friction') diagram = <InertiaFrictionDiagram t={t} labels={normLabels} />;
  else diagram = <ThermalTransferDiagram t={t} labels={normLabels} />;

  return (
    <div style={{ width, height, background: `linear-gradient(180deg, ${WARM_BG_TOP}, ${WARM_BG_BOT})`, opacity: fadeOut, overflow: 'hidden', position: 'relative' }}>
      <svg viewBox="0 0 540 960" width={width} height={height} style={{ transform: `scale(${0.92 + 0.08 * enter})` }}>
        {/* Header badge */}
        <rect x={34} y={62} width={472} height={134} rx={20} fill="#FFFDF5" stroke={INK} strokeWidth={4.5} />
        <rect x={34} y={62} width={472} height={36} rx={16} fill={GOLD} stroke={INK} strokeWidth={3.5} />
        <text x={270} y={86} textAnchor="middle" fill={INK} fontSize={17} fontWeight={900} fontFamily="'Inter', sans-serif" letterSpacing={1.5}>
          REAL PHYSICS CROSS-SECTION
        </text>
        {titleLines.map((ln, idx) => (
          <text key={idx} x={270} y={titleLines.length === 1 ? 150 : 136 + idx * 28} textAnchor="middle" fill={INK} fontSize={18.5} fontWeight={800} fontFamily="'Inter', sans-serif">
            {ln}
          </text>
        ))}

        {/* Animated physics cutaway diagram */}
        {diagram}

        {/* Principle takeaway card */}
        <rect x={34} y={736} width={472} height={140} rx={18} fill="#1E2B38" stroke={INK} strokeWidth={4} />
        <text x={270} y={770} textAnchor="middle" fill={GOLD} fontSize={16} fontWeight={900} fontFamily="'Inter', sans-serif">
          WHY IT WORKED
        </text>
        {principleLines.map((ln, idx) => (
          <text key={idx} x={270} y={796 + idx * 20} textAnchor="middle" fill="#FAF8F0" fontSize={13.5} fontWeight={700} fontFamily="'Inter', sans-serif">
            {ln}
          </text>
        ))}
        {noteLines.map((ln, idx) => (
          <text key={idx} x={270} y={840 + idx * 16} textAnchor="middle" fill="#C4D4DE" fontSize={11.5} fontFamily="'Inter', sans-serif">
            {ln}
          </text>
        ))}

        {/* Subtle brand watermark */}
        {watermarkText ? (
          <text x={270} y={916} textAnchor="middle" fill={INK} opacity={0.35} fontSize={16} fontWeight={700} fontFamily="'Inter', sans-serif">
            {watermarkText}
          </text>
        ) : null}
      </svg>
      <span style={{ display: 'none' }}>{sx}:{sy}</span>
    </div>
  );
};
