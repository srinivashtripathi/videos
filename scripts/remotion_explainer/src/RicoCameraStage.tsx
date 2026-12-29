import React from 'react';
import type { ComedyBeat, ComedyBlueprint } from './dailyComedyRooms';
import type { WordTiming } from './ExplainerComposition';
import { RicoPuppet } from './RicoPuppet';
import { RicoSlapstickOverlay } from './RicoSlapstickOverlay';

export interface RicoCameraStageProps {
  title: string;
  blueprint: ComedyBlueprint;
  words?: WordTiming[];
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
  physicsEvents?: any[];
  prosodyFrames?: any[];
  burnCaptions?: boolean;
  showSubscribePill?: boolean;
  watermarkText?: string;
  castRegistry?: Record<string, any> | null;
  isFinalScene?: boolean;
  lang?: string;
}

const INK = '#1A1A18';

interface PaletteCfg {
  bgTop: string;
  bgBot: string;
  ground: string;
  accent: string;
  vignette: string;
  sil: string;
}

const PALETTES: Record<string, PaletteCfg> = {
  outdoor_parchment: {
    bgTop: '#F4F2DC',
    bgBot: '#E6E2C3',
    ground: '#D4CFA8',
    accent: '#C9C29B',
    vignette: 'rgba(26,26,24,0.22)',
    sil: '#23231F',
  },
  interior_olive: {
    bgTop: '#9B9E89',
    bgBot: '#7E826E',
    ground: '#6B6E5C',
    accent: '#B0B39E',
    vignette: 'rgba(20,22,18,0.32)',
    sil: '#1E201C',
  },
  night_dread: {
    bgTop: '#4B525A',
    bgBot: '#2E3339',
    ground: '#25292E',
    accent: '#646D77',
    vignette: 'rgba(10,12,15,0.48)',
    sil: '#121417',
  },
  gym_muted: {
    bgTop: '#C8C7B6',
    bgBot: '#A7A696',
    ground: '#8E8D7E',
    accent: '#D8D7C8',
    vignette: 'rgba(26,26,22,0.28)',
    sil: '#21211D',
  },
};

function renderHandInkedProp(propName: string, cx: number, cy: number, scale = 1.0): React.ReactNode {
  const k = String(propName || '').toLowerCase();
  return (
    <g transform={`translate(${cx}, ${cy}) scale(${scale})`}>
      {k === 'fries_tray' ? (
        <>
          <rect x={-38} y={4} width={76} height={18} rx={4} fill="#DC2626" stroke={INK} strokeWidth={3.6} />
          {[-26, -12, 2, 16, 26].map((fx, i) => (
            <rect key={i} x={fx - 4} y={-28 + (i % 2) * 6} width={8} height={34} rx={2} fill="#FACC15" stroke={INK} strokeWidth={2.8} transform={`rotate(${(i - 2) * 5}, ${fx}, 4)`} />
          ))}
        </>
      ) : k === 'burger_box' ? (
        <>
          <rect x={-34} y={-6} width={68} height={26} rx={4} fill="#F59E0B" stroke={INK} strokeWidth={3.6} />
          <path d="M -34 -6 L -28 -28 L 30 -28 L 34 -6 Z" fill="#FBBF24" stroke={INK} strokeWidth={3.4} />
          <ellipse cx={0} cy={2} rx={22} ry={8} fill="#7C2D12" stroke={INK} strokeWidth={2.6} />
        </>
      ) : k === 'hot_sauce' ? (
        <>
          <rect x={-10} y={-26} width={20} height={42} rx={5} fill="#DC2626" stroke={INK} strokeWidth={3.2} />
          <rect x={-5} y={-40} width={10} height={16} rx={2} fill="#B91C1C" stroke={INK} strokeWidth={2.8} />
          <rect x={-10} y={-10} width={20} height={14} fill="#FEF08A" stroke={INK} strokeWidth={2.2} />
        </>
      ) : k === 'grocery_bag_stack' || k === 'grocery_bag' ? (
        <>
          {[-24, 0, 24].map((bx, i) => (
            <g key={i} transform={`translate(${bx}, ${i === 1 ? -18 : 0})`}>
              <rect x={-18} y={-22} width={36} height={40} rx={3} fill={i === 0 ? '#EF4444' : i === 1 ? '#3B82F6' : '#22C55E'} stroke={INK} strokeWidth={3.2} />
              <path d="M -10 -22 C -10 -36, 10 -36, 10 -22" fill="none" stroke="#F5F3E8" strokeWidth={3.4} />
            </g>
          ))}
        </>
      ) : k === 'orange_fruit' ? (
        <>
          <circle cx={0} cy={0} r={18} fill="#F97316" stroke={INK} strokeWidth={3.2} />
          <path d="M 0 -18 Q 10 -28 16 -20 Q 8 -14 0 -18 Z" fill="#16A34A" stroke={INK} strokeWidth={2.2} />
        </>
      ) : k === 'alarm_clock' ? (
        <>
          <circle cx={0} cy={-4} r={24} fill="#EF4444" stroke={INK} strokeWidth={3.4} />
          <circle cx={0} cy={-4} r={18} fill="#F5F3E8" stroke={INK} strokeWidth={2.6} />
          <line x1={0} y1={-4} x2={0} y2={-16} stroke={INK} strokeWidth={3.2} strokeLinecap="round" />
          <line x1={0} y1={-4} x2={10} y2={-2} stroke={INK} strokeWidth={3.0} strokeLinecap="round" />
        </>
      ) : k === 'coffee_mug' ? (
        <>
          <rect x={-16} y={-22} width={32} height={36} rx={4} fill="#38BDF8" stroke={INK} strokeWidth={3.4} />
          <path d="M 16 -14 C 28 -14, 28 6, 16 6" fill="none" stroke="#38BDF8" strokeWidth={6} />
          <path d="M 16 -14 C 28 -14, 28 6, 16 6" fill="none" stroke={INK} strokeWidth={2.8} />
        </>
      ) : k === 'phone' ? (
        <>
          <rect x={-14} y={-26} width={28} height={52} rx={5} fill="#262623" stroke={INK} strokeWidth={3.2} />
          <rect x={-10} y={-20} width={20} height={38} rx={2} fill="#7DD3FC" />
        </>
      ) : (
        <rect x={-18} y={-18} width={36} height={36} rx={6} fill="#EAB308" stroke={INK} strokeWidth={3.4} />
      )}
    </g>
  );
}

export const RicoCameraStage: React.FC<RicoCameraStageProps> = ({
  blueprint,
  words = [],
  frame,
  fps,
  durationInFrames,
  width,
  height,
  physicsEvents = [],
  prosodyFrames = [],
  burnCaptions = false,
  showSubscribePill = false,
  watermarkText = '@dailyrico2d',
  castRegistry = null,
  isFinalScene = false,
  lang = 'en',
}) => {
  const beats = blueprint.beats || [];
  if (beats.length === 0) {
    throw new Error('RicoCameraStage received empty beats — refusing silent white-void fallback.');
  }

  const uScene = frame / Math.max(1, durationInFrames - 1);
  let activeIdx = 0;
  for (let i = 0; i < beats.length; i++) {
    if (uScene >= beats[i].start_frac && uScene <= beats[i].end_frac) {
      activeIdx = i;
      break;
    }
  }
  const activeBeat: ComedyBeat & Record<string, any> = beats[activeIdx] as any;
  const beatSpan = Math.max(0.05, (activeBeat.end_frac || 1) - (activeBeat.start_frac || 0));
  const beatU = Math.max(0, Math.min(1, (uScene - (activeBeat.start_frac || 0)) / beatSpan));

  const palKey = String(activeBeat.palette || (blueprint as any).palette || 'outdoor_parchment');
  const pal = PALETTES[palKey] || PALETTES.outdoor_parchment;
  const camMode = String(activeBeat.rico_camera_mode || activeBeat.camera_mode || 'wide_tiny_stage');
  const speaker = activeBeat.speaker === 'right' ? 'right' : 'left';
  const room = String(activeBeat.room || blueprint.primary_room || 'living_room_couch');

  // Physics hitstop (2-frame freeze) + damped impact camera shake
  let shakeX = 0;
  let shakeY = 0;
  for (const ev of physicsEvents || []) {
    const df = frame - Number(ev.frame ?? -999);
    if (df >= 0 && df <= 8) {
      const amp = Number(ev.intensity || 0.7) * (1 - df / 8) * 14;
      shakeX += Math.sin(frame * 3.9) * amp;
      shakeY += Math.cos(frame * 4.7) * amp * 0.7;
    }
  }

  const prosIdx = Math.min(Math.max(0, prosodyFrames.length - 1), frame + 1);
  const prosRms = prosodyFrames[prosIdx] ? Number(prosodyFrames[prosIdx].rms || 0) : (0.3 + 0.35 * Math.abs(Math.sin(frame * 0.35)));

  // Look up character height_scale & visibility from castRegistry
  const leftId = String(activeBeat.speaker_id === activeBeat.listener_id ? 'sam_sarcastic' : (activeBeat.speaker === 'left' ? activeBeat.speaker_id : activeBeat.listener_id) || 'sam_sarcastic');
  const rightId = String((activeBeat.speaker === 'right' ? activeBeat.speaker_id : activeBeat.listener_id) || 'maya_spouse');
  const leftMeta = castRegistry?.[leftId] || {};
  const rightMeta = castRegistry?.[rightId] || {};
  const leftScale = Number(leftMeta.height_scale || 1.0);
  const rightScale = Number(rightMeta.height_scale || 0.96);
  const showRight = (rightMeta.visible_on_stage !== false) && (Boolean(activeBeat.has_second_char) || camMode === 'wide_tiny_stage' || camMode === 'crowd_silhouette_ots' || camMode === 'worms_eye_looming');

  const floorY = height * 0.66;
  const baseLeftX = width * 0.34;
  const baseRightX = width * 0.68;

  // 6 Signature Rico Camera Transforms + CSS Rack-Focus DoF!
  let camScale = 1.0;
  let camTx = 0;
  let camTy = 0;
  let camRot = 0;
  let bgBlur = 0;
  let fgBlur = 0;
  let stageBlur = 0;

  switch (camMode) {
    case 'wide_tiny_stage':
      camScale = 1.04 + beatU * 0.06;
      camTy = 12;
      bgBlur = 0;
      fgBlur = 3.5;
      break;
    case 'rack_focus_prop_to_face': {
      // Animated CSS rack-focus pull from foreground prop -> puppet face!
      const pull = Math.max(0, Math.min(1, (beatU - 0.18) / 0.55));
      camScale = 1.18 + pull * 0.24;
      camTx = speaker === 'left' ? width * 0.10 : -width * 0.10;
      camTy = 0;
      fgBlur = pull * 6.5;
      stageBlur = (1 - pull) * 5.0;
      bgBlur = 2.0 + pull * 2.5;
      break;
    }
    case 'crowd_silhouette_ots':
      camScale = 1.24 + beatU * 0.08;
      camTx = speaker === 'left' ? width * 0.08 : -width * 0.08;
      bgBlur = 2.2;
      fgBlur = 5.0;
      break;
    case 'overhead_pov':
      camScale = 1.12;
      camRot = -4 + beatU * 8;
      camTy = -height * 0.06;
      bgBlur = 1.5;
      fgBlur = 0;
      break;
    case 'worms_eye_looming':
      camScale = 1.38 + beatU * 0.12;
      camTx = speaker === 'left' ? width * 0.10 : -width * 0.10;
      camTy = height * 0.12;
      camRot = speaker === 'left' ? -5.5 : 5.5;
      bgBlur = 3.0;
      fgBlur = 4.0;
      break;
    case 'staring_cu_hold':
      camScale = 1.92 + beatU * 0.08;
      camTx = speaker === 'left' ? width * 0.16 : -width * 0.18;
      camTy = height * 0.06;
      bgBlur = 4.5;
      fgBlur = 6.0;
      break;
  }

  const exprL = String(activeBeat.expression_left || activeBeat.mood_left || 'neutral_deadpan');
  const exprR = String(activeBeat.expression_right || activeBeat.mood_right || 'smug_scheming');
  const morphL = String(activeBeat.body_morph_left || 'normal_bean');
  const morphR = String(activeBeat.body_morph_right || 'normal_bean');
  const vfx = String(activeBeat.slapstick_vfx || 'none');
  const allowedProps: string[] = Array.isArray(activeBeat.exact_props) && activeBeat.exact_props.length > 0
    ? activeBeat.exact_props
    : [activeBeat.prop || blueprint.primary_prop || 'fries_tray'];

  const isOutdoor = palKey === 'outdoor_parchment';
  const showTable = room === 'dining_table' || room === 'kitchen_chaos' || room === 'coffee_shop' || room === 'office_cubicle';

  // Opt-in caption word window (OFF by default!)
  let captionWords: Array<{ text: string; active: boolean }> = [];
  if (burnCaptions && Array.isArray(words) && words.length > 0) {
    const curS = frame / Math.max(1, fps);
    let ai = words.findIndex((w) => curS >= w.start && curS <= w.end);
    if (ai < 0) ai = Math.max(0, words.length - 1);
    const cs = Math.floor(ai / 2) * 2;
    captionWords = words.slice(cs, cs + 2).map((w, i) => ({ text: w.word, active: cs + i === ai }));
  }
  const remainingS = (durationInFrames - frame) / Math.max(1, fps);
  const renderSub = Boolean(showSubscribePill) && Boolean(isFinalScene) && remainingS <= 2.5;

  return (
    <div style={{ position: 'relative', width, height, overflow: 'hidden', background: `linear-gradient(180deg, ${pal.bgTop} 0%, ${pal.bgBot} 100%)` }}>
      {/* PLANE 0: Airbrushed sky/wall gradient + subtle grain/vignette */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `radial-gradient(circle at 50% 42%, rgba(255,255,255,0) 44%, ${pal.vignette} 100%)`,
          filter: bgBlur > 0 ? `blur(${bgBlur.toFixed(1)}px)` : undefined,
        }}
      />

      {/* Camera world container */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          transformOrigin: '50% 52%',
          transform: `translate(${(camTx + shakeX).toFixed(1)}px, ${(camTy + shakeY).toFixed(1)}px) scale(${camScale.toFixed(3)}) rotate(${camRot.toFixed(2)}deg)`,
        }}
      >
        {/* PLANE 1: Modular illustrated set + 22%-opacity diegetic background watermark */}
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, filter: bgBlur > 0 ? `blur(${bgBlur.toFixed(1)}px)` : undefined }}>
          {/* Ground plane */}
          <rect x={-120} y={floorY} width={width + 240} height={height - floorY + 200} fill={pal.ground} />
          <line x1={-120} y1={floorY} x2={width + 120} y2={floorY} stroke={INK} strokeWidth={4} />

          {/* Architectural details */}
          {isOutdoor ? (
            <>
              <ellipse cx={width * 0.22} cy={floorY} rx={170} ry={66} fill={pal.accent} stroke={INK} strokeWidth={3.2} opacity={0.7} />
              <ellipse cx={width * 0.78} cy={floorY} rx={190} ry={74} fill={pal.accent} stroke={INK} strokeWidth={3.2} opacity={0.7} />
              {room === 'front_door_porch' ? (
                <g transform={`translate(${width * 0.5}, ${floorY})`}>
                  <rect x={-70} y={-220} width={140} height={220} fill="#9A3412" stroke={INK} strokeWidth={4} />
                  <rect x={-95} y={-22} width={190} height={22} fill="#CBD5E1" stroke={INK} strokeWidth={3.4} />
                  <rect x={-110} y={0} width={220} height={20} fill="#B8C4D4" stroke={INK} strokeWidth={3.4} />
                </g>
              ) : null}
            </>
          ) : (
            <>
              {/* Interior window & subtle framed art */}
              <rect x={width * 0.14} y={height * 0.24} width={width * 0.34} height={height * 0.17} fill="#BFD7E8" stroke={INK} strokeWidth={4} opacity={0.85} />
              <line x1={width * 0.31} y1={height * 0.24} x2={width * 0.31} y2={height * 0.41} stroke={INK} strokeWidth={3} />
              <rect x={width * 0.62} y={height * 0.26} width={width * 0.22} height={height * 0.12} fill={pal.accent} stroke={INK} strokeWidth={3.8} />
              {showTable ? (
                <g>
                  <rect x={width * 0.12} y={floorY - 94} width={width * 0.76} height={22} rx={4} fill="#8C5A3C" stroke={INK} strokeWidth={3.8} />
                  <rect x={width * 0.18} y={floorY - 72} width={18} height={74} fill="#6B4229" stroke={INK} strokeWidth={3.4} />
                  <rect x={width * 0.79} y={floorY - 72} width={18} height={74} fill="#6B4229" stroke={INK} strokeWidth={3.4} />
                </g>
              ) : null}
            </>
          )}

          {/* 22%-opacity diegetic background watermark */}
          <text
            x={width * 0.5}
            y={height * 0.48}
            textAnchor="middle"
            fontSize={26}
            fontWeight={800}
            letterSpacing={2}
            fill={INK}
            opacity={0.22}
            fontFamily="'Inter', sans-serif"
          >
            {watermarkText}
          </text>
        </svg>

        {/* PLANE 2: Hand-inked Rico puppets + strictly whitelisted props + slapstick VFX */}
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, filter: stageBlur > 0 ? `blur(${stageBlur.toFixed(1)}px)` : undefined }}>
          {/* Whitelisted scene props seated cleanly on table or floor */}
          {allowedProps.map((pName, idx) => {
            if (pName === 'front_stairs') return null;
            const px = showTable
              ? width * (0.34 + idx * 0.16)
              : width * (0.48 + (idx - 0.5) * 0.14);
            const py = showTable ? floorY - 108 : floorY - 22;
            return <React.Fragment key={`${pName}-${idx}`}>{renderHandInkedProp(pName, px, py, 0.95)}</React.Fragment>;
          })}

          <RicoPuppet
            id="left_puppet"
            x={baseLeftX}
            y={floorY - 134}
            facing={1}
            heightScale={leftScale}
            expression={exprL}
            bodyMorph={morphL}
            accentColor={String(activeBeat.left_color || '#ef4444')}
            accessories={activeBeat.left_accessories || ['backward_cap', 'hoodie_collar']}
            silhouette={Boolean(activeBeat.silhouette) && speaker === 'left'}
            isSpeaking={speaker === 'left'}
            prosodyRms={speaker === 'left' ? prosRms : 0}
            gazeX={speaker === 'left' ? 0.65 : 0.8}
            gazeY={camMode === 'worms_eye_looming' ? -0.35 : 0.05}
            action={activeBeat.action_choreography || activeBeat.action}
            frame={frame}
            fps={fps}
          />

          {showRight ? (
            <RicoPuppet
              id="right_puppet"
              x={baseRightX}
              y={floorY - 134}
              facing={-1}
              heightScale={rightScale}
              expression={exprR}
              bodyMorph={morphR}
              accentColor={String(activeBeat.right_color || '#2563eb')}
              accessories={activeBeat.right_accessories || ['ponytail_bow']}
              silhouette={false}
              isSpeaking={speaker === 'right'}
              prosodyRms={speaker === 'right' ? prosRms : 0}
              gazeX={speaker === 'right' ? -0.65 : -0.8}
              gazeY={camMode === 'worms_eye_looming' ? 0.35 : 0.05}
              action={activeBeat.action_choreography || activeBeat.action}
              frame={frame}
              fps={fps}
            />
          ) : null}

          <RicoSlapstickOverlay
            vfx={vfx}
            x={vfx === 'brawl_dust_cloud' ? width * 0.5 : (speaker === 'left' ? baseLeftX : baseRightX)}
            y={floorY - 82}
            frame={frame}
            fps={fps}
            width={width}
            height={height}
          />
        </svg>
      </div>

      {/* PLANE 3: Dark charcoal foreground silhouette framing + rack-focus prop */}
      <svg
        width={width}
        height={height}
        style={{ position: 'absolute', inset: 0, pointerEvents: 'none', filter: fgBlur > 0 ? `blur(${fgBlur.toFixed(1)}px)` : undefined }}
      >
        {camMode === 'crowd_silhouette_ots' ? (
          <>
            <ellipse cx={width * 0.10} cy={height * 0.96} rx={78} ry={110} fill={pal.sil} />
            <ellipse cx={width * 0.90} cy={height * 0.98} rx={84} ry={118} fill={pal.sil} />
          </>
        ) : (
          <>
            <ellipse cx={-12} cy={height * 0.92} rx={70} ry={150} fill={pal.sil} opacity={0.9} />
            <ellipse cx={width + 12} cy={height * 0.93} rx={74} ry={156} fill={pal.sil} opacity={0.9} />
          </>
        )}
        {camMode === 'rack_focus_prop_to_face' && allowedProps[0] ? (
          renderHandInkedProp(allowedProps[0], width * 0.22, height * 0.78, 1.85)
        ) : null}
      </svg>

      {/* Opt-in captions ONLY (burnCaptions === false by default!) */}
      {burnCaptions && captionWords.length > 0 ? (
        <div
          style={{
            position: 'absolute',
            bottom: '14%',
            left: '6%',
            right: '6%',
            display: 'flex',
            justifyContent: 'center',
            gap: '0 12px',
          }}
        >
          {captionWords.map((item, idx) => (
            <span
              key={idx}
              style={{
                fontSize: width < height ? 34 : 38,
                fontWeight: 900,
                color: item.active ? '#FFE135' : '#FFFFFF',
                WebkitTextStroke: '3px #1A1A18',
                paintOrder: 'stroke fill',
                fontFamily: "'Inter', 'Noto Sans Devanagari', sans-serif",
              }}
            >
              {item.text}
            </span>
          ))}
        </div>
      ) : null}

      {/* Opt-in Subscribe Pill ONLY (showSubscribePill === false by default!) */}
      {renderSub ? (
        <div
          style={{
            position: 'absolute',
            top: '10%',
            left: '50%',
            transform: 'translateX(-50%)',
            backgroundColor: '#DC2626',
            color: '#FFFFFF',
            fontWeight: 900,
            fontSize: 20,
            padding: '10px 22px',
            borderRadius: 999,
            border: '3px solid #1A1A18',
          }}
        >
          {lang === 'hi' ? '▶ SUBSCRIBE · डेली कॉमेडी' : '▶ SUBSCRIBE · DAILY COMEDY'}
        </div>
      ) : null}
    </div>
  );
};
