import React from 'react';
import type { ComedyBeat, ComedyBlueprint } from './dailyComedyRooms';
import type { WordTiming } from './ExplainerComposition';
import { computeRicoPose, getRicoAnchorWorld, RicoPuppet } from './RicoPuppet';
import { RicoSlapstickOverlay } from './RicoSlapstickOverlay';
import { computeLivingProsodyMotion, evaluateChoreographyRoutine } from './motionTimeline';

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
  lipsyncTracks?: Record<string, Array<{ frame: number; shape: string; open?: number }>> | null;
  burnCaptions?: boolean;
  showSubscribePill?: boolean;
  watermarkText?: string;
  castRegistry?: Record<string, any> | null;
  isFinalScene?: boolean;
  lang?: string;
}

const INK = '#1A1A18';
const TABLE_ROOMS = new Set([
  'dining_table',
  'coffee_shop',
  'kitchen_chaos',
  'office_cubicle',
  'cinema_booth',
  'bank_counter',
]);

interface PaletteCfg {
  bgTop: string;
  bgBot: string;
  ground: string;
  accent: string;
  vignette: string;
  sil: string;
  tableTop: string;
  tableFront: string;
  tableLeg: string;
}

const PALETTES: Record<string, PaletteCfg> = {
  outdoor_parchment: {
    bgTop: '#F4F2DC',
    bgBot: '#E6E2C3',
    ground: '#D4CFA8',
    accent: '#C9C29B',
    vignette: 'rgba(26,26,24,0.22)',
    sil: '#23231F',
    tableTop: '#9A6D4D',
    tableFront: '#7D5438',
    tableLeg: '#5E3E28',
  },
  interior_olive: {
    bgTop: '#9E9F8B',
    bgBot: '#7F836F',
    ground: '#6A6C5B',
    accent: '#B4B6A1',
    vignette: 'rgba(20,22,18,0.34)',
    sil: '#1C1E1A',
    tableTop: '#936748',
    tableFront: '#724D34',
    tableLeg: '#533724',
  },
  night_dread: {
    bgTop: '#4B525A',
    bgBot: '#2E3339',
    ground: '#25292E',
    accent: '#646D77',
    vignette: 'rgba(10,12,15,0.48)',
    sil: '#121417',
    tableTop: '#564E49',
    tableFront: '#403935',
    tableLeg: '#2D2825',
  },
  gym_muted: {
    bgTop: '#C8C7B6',
    bgBot: '#A7A696',
    ground: '#8E8D7E',
    accent: '#D8D7C8',
    vignette: 'rgba(26,26,22,0.28)',
    sil: '#21211D',
    tableTop: '#8C6C54',
    tableFront: '#6E533F',
    tableLeg: '#523D2D',
  },
};

function wobbleRectPath(x: number, y: number, w: number, h: number, seed = 1): string {
  const j = (n: number) => Math.sin(seed * 12.7 + n * 4.3) * 1.8;
  return [
    `M ${(x + j(1)).toFixed(1)} ${(y + j(2)).toFixed(1)}`,
    `Q ${(x + w * 0.5).toFixed(1)} ${(y + j(3) * 1.2).toFixed(1)} ${(x + w + j(4)).toFixed(1)} ${(y + j(5)).toFixed(1)}`,
    `Q ${(x + w + j(6) * 1.2).toFixed(1)} ${(y + h * 0.5).toFixed(1)} ${(x + w + j(7)).toFixed(1)} ${(y + h + j(8)).toFixed(1)}`,
    `Q ${(x + w * 0.5).toFixed(1)} ${(y + h + j(9) * 1.2).toFixed(1)} ${(x + j(10)).toFixed(1)} ${(y + h + j(11)).toFixed(1)}`,
    `Z`,
  ].join(' ');
}

function renderHandInkedProp(
  propName: string,
  cx: number,
  cy: number,
  scale = 1.0,
  options?: { fillLevel?: 'full' | 'half' | 'empty'; onTable?: boolean; displayTime?: string },
): React.ReactNode {
  const k = String(propName || '').toLowerCase();
  const fillLevel = options?.fillLevel || 'full';
  const onTable = Boolean(options?.onTable);
  const displayTime = String(options?.displayTime || '7:00');

  const known = new Set([
    'fries_tray',
    'burger_box',
    'hot_sauce',
    'grocery_bag_stack',
    'grocery_bag',
    'orange_fruit',
    'alarm_clock',
    'coffee_mug',
    'phone',
  ]);
  if (!known.has(k)) return null;

  const shadowRx = k === 'fries_tray' ? 40 : k === 'burger_box' ? 36 : k === 'hot_sauce' ? 14 : k === 'alarm_clock' ? 34 : 28;
  const shadow = onTable ? (
    <ellipse cx={0} cy={22} rx={shadowRx} ry={6.5} fill="rgba(26,26,24,0.28)" />
  ) : null;

  return (
    <g transform={`translate(${cx.toFixed(1)}, ${cy.toFixed(1)}) scale(${scale})`}>
      {shadow}
      {k === 'fries_tray' ? (
        <>
          {/* Fries fill state: full (7 fries), half (3 fries), empty (crumbs only!) */}
          {fillLevel === 'full' ? (
            <>
              {[-27, -18, -9, 0, 9, 18, 27].map((fx, i) => (
                <rect
                  key={i}
                  x={fx - 4}
                  y={-32 + (i % 3) * 6}
                  width={8.5}
                  height={38}
                  rx={2}
                  fill="#D6B24C"
                  stroke={INK}
                  strokeWidth={2.6}
                  transform={`rotate(${(i - 3) * 4.5}, ${fx}, 6)`}
                />
              ))}
            </>
          ) : fillLevel === 'half' ? (
            <>
              {[-22, -6, 16].map((fx, i) => (
                <rect
                  key={i}
                  x={fx - 4}
                  y={-22 + (i % 2) * 8}
                  width={8.5}
                  height={30}
                  rx={2}
                  fill="#D6B24C"
                  stroke={INK}
                  strokeWidth={2.6}
                  transform={`rotate(${(i - 1) * 9}, ${fx}, 6)`}
                />
              ))}
            </>
          ) : (
            <>
              {/* Empty tray crumbs for instant comedic read */}
              <circle cx={-12} cy={4} r={2.4} fill="#C9A84C" stroke={INK} strokeWidth={1.2} />
              <circle cx={8} cy={5} r={2.0} fill="#C9A84C" stroke={INK} strokeWidth={1.2} />
              <rect x={16} y={1} width={9} height={3.5} rx={1} fill="#C9A84C" stroke={INK} strokeWidth={1.2} transform="rotate(-18, 16, 1)" />
            </>
          )}
          {/* Muted brick-red tray */}
          <path d="M -38 2 L 38 2 L 32 22 L -32 22 Z" fill="#9E4742" stroke={INK} strokeWidth={3.4} strokeLinejoin="round" />
          <line x1={-32} y1={9} x2={32} y2={9} stroke={INK} strokeWidth={1.8} opacity={0.35} />
        </>
      ) : k === 'burger_box' ? (
        <>
          <rect x={-32} y={-2} width={64} height={24} rx={4} fill="#C99642" stroke={INK} strokeWidth={3.4} />
          <path d="M -32 -2 L -26 -24 L 28 -24 L 32 -2 Z" fill="#D8AC58" stroke={INK} strokeWidth={3.2} strokeLinejoin="round" />
          <ellipse cx={0} cy={4} rx={21} ry={7} fill="#6E3B28" stroke={INK} strokeWidth={2.4} />
        </>
      ) : k === 'hot_sauce' ? (
        <>
          <rect x={-10} y={-20} width={20} height={42} rx={5} fill="#96423E" stroke={INK} strokeWidth={3.0} />
          <rect x={-5} y={-34} width={10} height={15} rx={2} fill="#76312E" stroke={INK} strokeWidth={2.6} />
          <rect x={-9} y={-6} width={18} height={14} fill="#E8E1BF" stroke={INK} strokeWidth={2.0} />
        </>
      ) : k === 'grocery_bag_stack' || k === 'grocery_bag' ? (
        <>
          {[-24, 0, 24].map((bx, i) => (
            <g key={i} transform={`translate(${bx}, ${i === 1 ? -16 : 0})`}>
              <rect x={-18} y={-20} width={36} height={40} rx={3} fill={i === 0 ? '#8E6B6B' : i === 1 ? '#58636D' : '#5C6F5B'} stroke={INK} strokeWidth={3.2} />
              <path d="M -10 -20 C -10 -34, 10 -34, 10 -20" fill="none" stroke="#E8E4D3" strokeWidth={3.2} />
            </g>
          ))}
        </>
      ) : k === 'orange_fruit' ? (
        <>
          <circle cx={0} cy={4} r={17} fill="#C97C42" stroke={INK} strokeWidth={3.2} />
          <path d="M 0 -13 Q 10 -22 15 -15 Q 7 -9 0 -13 Z" fill="#5C6F5B" stroke={INK} strokeWidth={2.2} />
        </>
      ) : k === 'alarm_clock' ? (
        <>
          {/* Classic hand-inked digital/twin-bell alarm clock showing exact readable time! */}
          <rect x={-36} y={-16} width={72} height={38} rx={7} fill="#8E4B4B" stroke={INK} strokeWidth={3.6} />
          <circle cx={-20} cy={-22} r={9} fill="#C9A84C" stroke={INK} strokeWidth={2.8} />
          <circle cx={20} cy={-22} r={9} fill="#C9A84C" stroke={INK} strokeWidth={2.8} />
          <rect x={-29} y={-9} width={58} height={24} rx={3} fill="#1E201C" stroke={INK} strokeWidth={2.4} />
          <text
            x={0}
            y={9}
            textAnchor="middle"
            fontSize={18}
            fontWeight={900}
            fill={displayTime.startsWith('8') || displayTime.startsWith('9') ? '#E06055' : '#A9D69A'}
            fontFamily="monospace"
          >
            {displayTime}
          </text>
        </>
      ) : k === 'coffee_mug' ? (
        <>
          <rect x={-15} y={-14} width={30} height={36} rx={4} fill="#6F8A96" stroke={INK} strokeWidth={3.2} />
          <path d="M 15 -7 C 27 -7, 27 11, 15 11" fill="none" stroke="#6F8A96" strokeWidth={6} />
          <path d="M 15 -7 C 27 -7, 27 11, 15 11" fill="none" stroke={INK} strokeWidth={2.6} />
        </>
      ) : k === 'phone' ? (
        <>
          <rect x={-13} y={-28} width={26} height={50} rx={5} fill="#2A2A26" stroke={INK} strokeWidth={3.2} />
          <rect x={-9} y={-22} width={18} height={36} rx={2} fill="#8DA3AE" />
        </>
      ) : null}
    </g>
  );
}

interface CameraSolution {
  transform: string;
  bgBlur: number;
  fgBlur: number;
  stageBlur: number;
}

function solveCameraPreset(opts: {
  camMode: string;
  width: number;
  height: number;
  beatU: number;
  localBeatFrame: number;
  targetHeadX: number;
  targetHeadY: number;
  dominantHeadX: number;
  dominantHeadY: number;
  speaker: 'left' | 'right';
  shakeX: number;
  shakeY: number;
}): CameraSolution {
  const { camMode, width, height, beatU, localBeatFrame, targetHeadX, targetHeadY, dominantHeadX, dominantHeadY, speaker, shakeX, shakeY } = opts;

  switch (camMode) {
    case 'staring_cu_hold': {
      // Hard 0-frame cut dead-center on reacting character's face at zoom 2.65!
      const zoom = 2.65 + beatU * 0.04;
      const desiredX = width * 0.5;
      const desiredY = height * 0.44;
      const tx = (desiredX - targetHeadX) + shakeX;
      const ty = (desiredY - targetHeadY) + shakeY;
      return {
        transform: `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${zoom.toFixed(3)})`,
        bgBlur: 5.5,
        fgBlur: 7.0,
        stageBlur: 0,
      };
    }
    case 'snap_reaction_cu': {
      // Hard 0-frame cut dead-center on shocked character's eyes & mouth at zoom 2.35!
      const zoom = 2.35;
      const desiredX = width * 0.5;
      const desiredY = height * 0.46;
      const tx = (desiredX - targetHeadX) + shakeX;
      const ty = (desiredY - targetHeadY) + shakeY;
      return {
        transform: `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${zoom.toFixed(3)})`,
        bgBlur: 4.0,
        fgBlur: 5.5,
        stageBlur: 0,
      };
    }
    case 'worms_eye_looming': {
      // True low-angle wide perspective looking UP at dominant looming character
      const tx = (width * 0.5 - dominantHeadX) * 0.72 + shakeX;
      const ty = (height * 0.36 - dominantHeadY) * 0.55 + height * 0.05 + shakeY;
      return {
        transform: `perspective(540px) translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) rotateX(-18deg) scale(1.45)`,
        bgBlur: 2.8,
        fgBlur: 4.0,
        stageBlur: 0,
      };
    }
    case 'rack_focus_prop_to_face': {
      // Crisp 6-frame zoom push onto grinning character + sharp->blur foreground DoF pull!
      const push = Math.max(0, Math.min(1, localBeatFrame / 6));
      const pull = Math.max(0, Math.min(1, (beatU - 0.16) / 0.50));
      const zoom = 1.06 + push * 0.24 + pull * 0.10;
      const tx = (width * 0.5 - targetHeadX) * (0.35 + pull * 0.25) + shakeX;
      const ty = (height * 0.47 - targetHeadY) * 0.18 + shakeY;
      return {
        transform: `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${zoom.toFixed(3)})`,
        bgBlur: 1.5 + pull * 2.8,
        fgBlur: pull * 6.5,
        stageBlur: (1 - pull) * 3.8,
      };
    }
    case 'crowd_silhouette_ots': {
      const zoom = 1.24 + beatU * 0.06;
      const tx = (speaker === 'left' ? width * 0.08 : -width * 0.08) + shakeX;
      return {
        transform: `translate(${tx.toFixed(1)}px, ${shakeY.toFixed(1)}px) scale(${zoom.toFixed(3)})`,
        bgBlur: 2.2,
        fgBlur: 5.0,
        stageBlur: 0,
      };
    }
    case 'overhead_pov': {
      const rot = -3.5 + beatU * 7;
      return {
        transform: `translate(${shakeX.toFixed(1)}px, ${(-height * 0.04 + shakeY).toFixed(1)}px) scale(1.14) rotate(${rot.toFixed(2)}deg)`,
        bgBlur: 1.5,
        fgBlur: 0,
        stageBlur: 0,
      };
    }
    default: {
      // wide_tiny_stage
      const zoom = 1.02 + beatU * 0.05;
      return {
        transform: `translate(${shakeX.toFixed(1)}px, ${(8 + shakeY).toFixed(1)}px) scale(${zoom.toFixed(3)})`,
        bgBlur: 0,
        fgBlur: 3.2,
        stageBlur: 0,
      };
    }
  }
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
  lipsyncTracks = null,
  burnCaptions = false,
  showSubscribePill = false,
  watermarkText = '@sri1994-x5r',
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
  const beatStartFrame = Math.floor((activeBeat.start_frac || 0) * Math.max(1, durationInFrames - 1));
  const beatEndFrame = Math.max(beatStartFrame + 1, Math.floor((activeBeat.end_frac || 1) * Math.max(1, durationInFrames - 1)));
  const beatDurFrames = Math.max(1, beatEndFrame - beatStartFrame);
  const localBeatFrame = Math.max(0, frame - beatStartFrame);
  const beatU = Math.max(0, Math.min(1, localBeatFrame / beatDurFrames));

  const palKey = String(activeBeat.palette || (blueprint as any).palette || 'interior_olive');
  const pal = PALETTES[palKey] || PALETTES.interior_olive;
  const camMode = String(activeBeat.rico_camera_mode || activeBeat.camera_mode || 'wide_tiny_stage');
  const vantage = String(activeBeat.camera_vantage || (
    camMode === 'staring_cu_hold' || camMode === 'snap_reaction_cu'
      ? 'vantage_closeup_reaction'
      : camMode === 'worms_eye_looming'
        ? 'vantage_low_prop_worms_eye'
        : camMode === 'crowd_silhouette_ots'
          ? 'vantage_ots_doorway'
          : camMode === 'rack_focus_prop_to_face'
            ? 'vantage_side_action'
            : 'vantage_wide_establishing'
  ));
  const speaker: 'left' | 'right' = activeBeat.speaker === 'right' ? 'right' : 'left';
  const room = String(activeBeat.room || blueprint.primary_room || 'dining_table');
  const rawAlarmObj = (activeBeat.prop_state || {})?.alarm_clock;
  const alarmTime = String(
    activeBeat.alarm_time ||
    (typeof rawAlarmObj === 'object' && rawAlarmObj ? rawAlarmObj.displayTime : '') ||
    (activeBeat.rico_phase === 'snap_cut_twist' || activeBeat.rico_phase === 'abrupt_chaos_twist' || activeBeat.rico_phase === 'staring_cu_punchline' ? '8:52' : '7:00')
  );

  // Silhouette opening beat creeps/walks forward into key light over frames 0..18!
  const isSilActive = Boolean(activeBeat.silhouette) && localBeatFrame < 22;
  const silProgress = Math.max(0, Math.min(1, localBeatFrame / 18));
  const silEnterDx = Boolean(activeBeat.silhouette) ? (1 - silProgress) * -90 : 0;

  // Physics hitstop + damped impact camera shake
  let shakeX = 0;
  let shakeY = 0;
  for (const ev of physicsEvents || []) {
    const df = frame - Number(ev.frame ?? -999);
    if (df >= 0 && df <= 8) {
      const amp = Number(ev.intensity || 0.7) * (1 - df / 8) * 12;
      shakeX += Math.sin(frame * 3.9) * amp;
      shakeY += Math.cos(frame * 4.7) * amp * 0.7;
    }
  }

  const prosIdx = Math.min(Math.max(0, prosodyFrames.length - 1), frame + 1);
  const prosRms = prosodyFrames[prosIdx] ? Number(prosodyFrames[prosIdx].rms || 0) : (0.28 + 0.30 * Math.abs(Math.sin(frame * 0.35)));

  const leftId = String((activeBeat.speaker === 'left' ? activeBeat.speaker_id : activeBeat.listener_id) || 'sam_sarcastic');
  const rightId = String((activeBeat.speaker === 'right' ? activeBeat.speaker_id : activeBeat.listener_id) || 'maya_spouse');
  const leftMeta = castRegistry?.[leftId] || {};
  const rightMeta = castRegistry?.[rightId] || {};
  const leftScale = Number(leftMeta.height_scale || 1.0);
  const rightScale = Number(rightMeta.height_scale || 0.96);
  const showRight =
    rightMeta.visible_on_stage !== false &&
    (Boolean(activeBeat.has_second_char) ||
      camMode === 'wide_tiny_stage' ||
      camMode === 'crowd_silhouette_ots' ||
      camMode === 'worms_eye_looming' ||
      camMode === 'rack_focus_prop_to_face');

  const floorY = height * 0.67;
  const tableSurfaceY = floorY - 68;
  const isBedRoom = room === 'bedroom_morning';
  const baseLeftX = (vantage === 'vantage_side_action' ? width * 0.28 : width * 0.33) + (speaker === 'left' ? silEnterDx : 0);
  const baseRightX = (vantage === 'vantage_ots_doorway' ? width * 0.62 : width * 0.67) + (speaker === 'right' ? silEnterDx : 0);
  const charY = floorY - 134 - (isBedRoom && activeBeat.action === 'sleep_in_bed' ? 42 : 0);

  const exprL = String(activeBeat.expression_left || activeBeat.mood_left || 'neutral_deadpan');
  const exprR = String(activeBeat.expression_right || activeBeat.mood_right || 'smug_scheming');
  const morphL = String(activeBeat.body_morph_left || 'skinny_bean');
  const morphR = String(activeBeat.body_morph_right || 'skinny_bean');
  const activeAction = String(activeBeat.action_choreography || activeBeat.action || 'idle');
  const vfx = String(activeBeat.slapstick_vfx || 'none');

  // Assign choreography strictly to the active character (listener never mirrors speaker!)
  const leftAction = camMode === 'staring_cu_hold' && speaker === 'left'
    ? 'stare_silent'
    : (speaker === 'left' ? activeAction : (exprL === 'wide_eyed_shock' ? 'look_down_shock' : 'idle'));
  const rightAction = camMode === 'staring_cu_hold' && speaker === 'right'
    ? 'stare_silent'
    : (speaker === 'right' ? activeAction : (exprR === 'wide_eyed_shock' ? 'look_down_shock' : 'idle'));

  const choreographyId = String(activeBeat.choreography_id || (blueprint as any).choreography_id || '').toLowerCase();
  const beatRole = String(activeBeat.beat_role || activeBeat.rico_phase || '').toLowerCase();
  const kfL = evaluateChoreographyRoutine({
    choreographyId,
    beatRole,
    action: leftAction,
    localFrame: localBeatFrame,
    beatDurationFrames: beatDurFrames,
    fps,
    speaker,
    isLeftPuppet: true,
    prosodyRms: speaker === 'left' ? prosRms : 0,
    isSpeaking: speaker === 'left' && Boolean(activeBeat.line_text),
  });
  const kfR = evaluateChoreographyRoutine({
    choreographyId,
    beatRole,
    action: rightAction,
    localFrame: localBeatFrame,
    beatDurationFrames: beatDurFrames,
    fps,
    speaker,
    isLeftPuppet: false,
    prosodyRms: speaker === 'right' ? prosRms : 0,
    isSpeaking: speaker === 'right' && Boolean(activeBeat.line_text),
  });
  const liveL = computeLivingProsodyMotion({ frame, fps, prosodyRms: speaker === 'left' ? prosRms : 0, isSpeaking: speaker === 'left' && Boolean(activeBeat.line_text), seed: 0.4 });
  const liveR = computeLivingProsodyMotion({ frame, fps, prosodyRms: speaker === 'right' ? prosRms : 0, isSpeaking: speaker === 'right' && Boolean(activeBeat.line_text), seed: 2.1 });

  const basePoseL = computeRicoPose({
    action: leftAction,
    expression: exprL,
    bodyMorph: morphL,
    isSpeaking: speaker === 'left' && Boolean(activeBeat.line_text),
    facing: 1,
    frame,
    fps,
  });
  const basePoseR = computeRicoPose({
    action: rightAction,
    expression: exprR,
    bodyMorph: morphR,
    isSpeaking: speaker === 'right' && Boolean(activeBeat.line_text),
    facing: -1,
    frame,
    fps,
  });

  const poseL = kfL
    ? {
        ...basePoseL,
        torsoLean: kfL.torsoLeanDeg,
        bobY: kfL.rootY,
        headTilt: kfL.headTiltDeg,
        scaleYMult: kfL.squashK,
        scaleXMult: 1 / Math.sqrt(Math.max(0.5, kfL.squashK)),
        armL: kfL.leftHand,
        armR: kfL.rightHand,
        legL: kfL.leftFoot,
        legR: kfL.rightFoot,
        cheekPuff: kfL.cheekPuff,
        rotOffsetDeg: kfL.bodyRotationDeg,
        moveOffsetX: kfL.rootX,
      }
    : {
        ...basePoseL,
        headTilt: basePoseL.headTilt + liveL.nodDeg,
        bobY: basePoseL.bobY + liveL.breathY,
        scaleYMult: basePoseL.scaleYMult * liveL.squashBounce,
        scaleXMult: basePoseL.scaleXMult / Math.sqrt(Math.max(0.5, liveL.squashBounce)),
        armR: [basePoseL.armR[0] + liveL.handWaveX, basePoseL.armR[1] + liveL.handWaveY] as [number, number],
      };
  const poseR = kfR
    ? {
        ...basePoseR,
        torsoLean: kfR.torsoLeanDeg,
        bobY: kfR.rootY,
        headTilt: kfR.headTiltDeg,
        scaleYMult: kfR.squashK,
        scaleXMult: 1 / Math.sqrt(Math.max(0.5, kfR.squashK)),
        armL: kfR.leftHand,
        armR: kfR.rightHand,
        legL: kfR.leftFoot,
        legR: kfR.rightFoot,
        cheekPuff: kfR.cheekPuff,
        rotOffsetDeg: kfR.bodyRotationDeg,
        moveOffsetX: kfR.rootX,
      }
    : {
        ...basePoseR,
        headTilt: basePoseR.headTilt + liveR.nodDeg,
        bobY: basePoseR.bobY + liveR.breathY,
        scaleYMult: basePoseR.scaleYMult * liveR.squashBounce,
        scaleXMult: basePoseR.scaleXMult / Math.sqrt(Math.max(0.5, liveR.squashBounce)),
        armR: [basePoseR.armR[0] + liveR.handWaveX, basePoseR.armR[1] + liveR.handWaveY] as [number, number],
      };

  const anchorL = getRicoAnchorWorld({ x: baseLeftX, y: charY, facing: 1, heightScale: leftScale, pose: poseL });
  const anchorR = getRicoAnchorWorld({ x: baseRightX, y: charY, facing: -1, heightScale: rightScale, pose: poseR });

  // Single crisp 3-frame blink right at 55% of staring_cu_hold!
  const blinkStartU = 0.55;
  const blinkEndU = Math.min(0.95, blinkStartU + 3 / beatDurFrames);
  const stareForceBlink = camMode === 'staring_cu_hold' && beatU >= blinkStartU && beatU < blinkEndU;

  // Center camera onto exact target (headX, headY)
  const targetIsRight = speaker === 'right' && showRight;
  const targetHeadX = targetIsRight ? anchorR.headX : anchorL.headX;
  const targetHeadY = targetIsRight ? anchorR.headY : anchorL.headY;
  const dominantHeadX = exprR === 'evil_looming' || activeBeat.rico_phase === 'abrupt_chaos_twist' ? anchorR.headX : targetHeadX;
  const dominantHeadY = exprR === 'evil_looming' || activeBeat.rico_phase === 'abrupt_chaos_twist' ? anchorR.headY : targetHeadY;

  const cam = solveCameraPreset({
    camMode,
    width,
    height,
    beatU,
    localBeatFrame,
    targetHeadX,
    targetHeadY,
    dominantHeadX,
    dominantHeadY,
    speaker,
    shakeX,
    shakeY,
  });

  // Transform origin set directly to target head in world coords so scale zooms cleanly onto the face!
  const originX = (camMode === 'staring_cu_hold' || camMode === 'snap_reaction_cu') ? targetHeadX : width * 0.5;
  const originY = (camMode === 'staring_cu_hold' || camMode === 'snap_reaction_cu') ? targetHeadY : height * 0.52;

  const allowedProps: string[] =
    Array.isArray(activeBeat.exact_props) && activeBeat.exact_props.length > 0
      ? activeBeat.exact_props
      : [activeBeat.prop || blueprint.primary_prop || 'fries_tray'];

  // State-driven fries fillLevel! (supports both string and { fillLevel, anchor } object)
  const propStateObj = (activeBeat.prop_state || {}) as Record<string, any>;
  const rawFriesState = typeof propStateObj.fries_tray === 'object' && propStateObj.fries_tray !== null
    ? propStateObj.fries_tray.fillLevel
    : propStateObj.fries_tray;
  let friesFill: 'full' | 'half' | 'empty' = 'full';
  if (rawFriesState === 'empty' || rawFriesState === 'half' || rawFriesState === 'full') {
    friesFill = rawFriesState;
  } else if (activeAction === 'look_down_shock' || activeBeat.rico_phase === 'snap_cut_twist' || activeBeat.rico_phase === 'staring_cu_punchline' || activeBeat.rico_phase === 'abrupt_chaos_twist') {
    friesFill = 'empty';
  } else if (activeAction === 'sneak_grab_across' || activeBeat.rico_phase === 'escalation_bait') {
    friesFill = 'half';
  }

  const isOutdoor = palKey === 'outdoor_parchment';
  const showTable = TABLE_ROOMS.has(room);

  // Anchor 3-frame crescent_smear directly to active swinging hand!
  const smearX = speaker === 'left' ? anchorL.rightHandX : anchorR.rightHandX;
  const smearY = speaker === 'left' ? anchorL.rightHandY : anchorR.rightHandY;
  const overlayX = vfx === 'brawl_dust_cloud' ? width * 0.5 : vfx === 'crescent_smear' ? smearX : (speaker === 'left' ? baseLeftX : baseRightX);
  const overlayY = vfx === 'crescent_smear' ? smearY : (floorY - 82);

  // Tiny stolen fry held in hand during stuff_cheeks_smug!
  const heldFryRenderer = (hx: number, hy: number) => (
    <g transform={`translate(${hx}, ${hy}) rotate(-28)`}>
      <rect x={-4} y={-24} width={7} height={26} rx={2} fill="#D6B24C" stroke={INK} strokeWidth={2.2} />
    </g>
  );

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

  const isSpeakingL = speaker === 'left' && Boolean(activeBeat.line_text);
  const isSpeakingR = speaker === 'right' && Boolean(activeBeat.line_text);

  // Table perspective coordinates
  const tLeftBack = width * 0.14;
  const tRightBack = width * 0.86;
  const tLeftFront = width * 0.08;
  const tRightFront = width * 0.92;
  const tBackY = tableSurfaceY - 18;
  const tFrontY = tableSurfaceY + 24;

  return (
    <div style={{ position: 'relative', width, height, overflow: 'hidden', background: `linear-gradient(180deg, ${pal.bgTop} 0%, ${pal.bgBot} 100%)` }}>
      {/* PLANE 0: Airbrushed sky/wall gradient + corner depth vignette */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `radial-gradient(circle at 50% 42%, rgba(255,255,255,0) 40%, ${pal.vignette} 100%)`,
          filter: cam.bgBlur > 0 ? `blur(${cam.bgBlur.toFixed(1)}px)` : undefined,
        }}
      />

      {/* Camera world container */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          transformOrigin: `${originX.toFixed(1)}px ${originY.toFixed(1)}px`,
          transform: cam.transform,
        }}
      >
        {/* PLANE 1: Rich hand-inked interior/exterior set + warm sunlight shafts + watermark */}
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, filter: cam.bgBlur > 0 ? `blur(${cam.bgBlur.toFixed(1)}px)` : undefined }}>
          <defs>
            <linearGradient id="rico-sunshaft" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#FFF5CC" stopOpacity={0.14} />
              <stop offset="65%" stopColor="#FFF1B8" stopOpacity={0.08} />
              <stop offset="100%" stopColor="#FFF1B8" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="rico-wall-corners" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(26,26,24,0.18)" />
              <stop offset="18%" stopColor="rgba(26,26,24,0)" />
              <stop offset="82%" stopColor="rgba(26,26,24,0)" />
              <stop offset="100%" stopColor="rgba(26,26,24,0.18)" />
            </linearGradient>
          </defs>

          {/* Soft wall corner shading */}
          <rect x={0} y={0} width={width} height={floorY} fill="url(#rico-wall-corners)" />

          {/* Ground plane + wooden baseboard */}
          <rect x={-120} y={floorY} width={width + 240} height={height - floorY + 200} fill={pal.ground} />
          <rect x={-120} y={floorY - 14} width={width + 240} height={14} fill={pal.accent} opacity={0.55} />
          <line x1={-120} y1={floorY - 14} x2={width + 120} y2={floorY - 14} stroke={INK} strokeWidth={2.0} opacity={0.5} />
          <line x1={-120} y1={floorY} x2={width + 120} y2={floorY} stroke={INK} strokeWidth={4} />

          {/* Subtle perspective floor plank lines */}
          {[-0.1, 0.12, 0.35, 0.65, 0.88, 1.1].map((fx, i) => (
            <line key={i} x1={width * (0.5 + (fx - 0.5) * 0.72)} y1={floorY} x2={width * fx} y2={height} stroke={INK} strokeWidth={1.6} opacity={0.14} />
          ))}

          {isOutdoor ? (
            <>
              {/* Layered puffy sage trees + textured sidewalk/path */}
              <rect x={-120} y={floorY - 16} width={width + 240} height={16} fill="#9C9A86" stroke={INK} strokeWidth={2.2} />
              <g>
                <rect x={width * 0.14} y={floorY - 210} width={22} height={210} fill="#6F5139" stroke={INK} strokeWidth={3.2} />
                <ellipse cx={width * 0.15} cy={floorY - 245} rx={88} ry={66} fill="#7B8E6C" stroke={INK} strokeWidth={3.8} />
                <ellipse cx={width * 0.84} cy={floorY - 230} rx={96} ry={70} fill="#6E8260" stroke={INK} strokeWidth={3.8} />
                <rect x={width * 0.83} y={floorY - 195} width={22} height={195} fill="#6F5139" stroke={INK} strokeWidth={3.2} />
              </g>
              {room === 'front_door_porch' ? (
                <g transform={`translate(${width * 0.5}, ${floorY})`}>
                  <path d={wobbleRectPath(-72, -222, 144, 222, 3)} fill="#7D4A35" stroke={INK} strokeWidth={4} />
                  <path d={wobbleRectPath(-95, -22, 190, 22, 5)} fill="#B6B5A7" stroke={INK} strokeWidth={3.4} />
                  <path d={wobbleRectPath(-110, 0, 220, 20, 7)} fill="#9FA091" stroke={INK} strokeWidth={3.4} />
                </g>
              ) : (
                <g transform={`translate(${width * 0.5}, ${floorY})`}>
                  {/* Park bench */}
                  <rect x={-110} y={-68} width={220} height={18} rx={3} fill="#8C6245" stroke={INK} strokeWidth={3.2} />
                  <rect x={-110} y={-40} width={220} height={14} rx={3} fill="#7A5238" stroke={INK} strokeWidth={3.2} />
                  <rect x={-96} y={-68} width={14} height={68} fill="#464540" stroke={INK} strokeWidth={2.8} />
                  <rect x={82} y={-68} width={14} height={68} fill="#464540" stroke={INK} strokeWidth={2.8} />
                </g>
              )}
            </>
          ) : vantage === 'vantage_ots_doorway' ? (
            <>
              {/* Opposite wall perspective: bedroom/room doorway with hallway light! */}
              <path d={wobbleRectPath(width * 0.34, height * 0.16, width * 0.32, floorY - height * 0.16, 21)} fill="#6B523E" stroke={INK} strokeWidth={4.4} />
              <path d={wobbleRectPath(width * 0.365, height * 0.175, width * 0.27, floorY - height * 0.175, 23)} fill="#C7C2A8" stroke={INK} strokeWidth={3.2} />
              <circle cx={width * 0.60} cy={floorY - 125} r={8} fill="#C9A84C" stroke={INK} strokeWidth={2.4} />
              {/* Coat hook / light switch beside door */}
              <rect x={width * 0.23} y={floorY - 145} width={22} height={36} rx={3} fill="#E6E1CA" stroke={INK} strokeWidth={2.6} />
              <rect x={width * 0.72} y={height * 0.24} width={width * 0.16} height={18} rx={4} fill="#8B6F52" stroke={INK} strokeWidth={3.0} />
            </>
          ) : isBedRoom ? (
            <>
              {/* BEDROOM MORNING: angled window + morning sun shaft + headboard + bed/mattress + duvet + pillow + nightstand */}
              <g>
                <path d={wobbleRectPath(vantage === 'vantage_side_action' ? width * 0.56 : width * 0.10, height * 0.20, width * 0.30, height * 0.17, 11)} fill="#C9DCE0" stroke={INK} strokeWidth={4.2} />
                <line x1={(vantage === 'vantage_side_action' ? width * 0.71 : width * 0.25)} y1={height * 0.20} x2={(vantage === 'vantage_side_action' ? width * 0.71 : width * 0.25)} y2={height * 0.37} stroke={INK} strokeWidth={3.2} />
                <line x1={(vantage === 'vantage_side_action' ? width * 0.56 : width * 0.10)} y1={height * 0.285} x2={(vantage === 'vantage_side_action' ? width * 0.86 : width * 0.40)} y2={height * 0.285} stroke={INK} strokeWidth={2.8} />
                <path d={wobbleRectPath((vantage === 'vantage_side_action' ? width * 0.54 : width * 0.08), height * 0.368, width * 0.34, 12, 13)} fill="#9A9682" stroke={INK} strokeWidth={3.0} />
              </g>
              <polygon
                points={`${vantage === 'vantage_side_action' ? width * 0.56 : width * 0.10},${height * 0.21} ${vantage === 'vantage_side_action' ? width * 0.86 : width * 0.40},${height * 0.21} ${width * 0.92},${floorY} ${width * 0.26},${floorY}`}
                fill="url(#rico-sunshaft)"
                pointerEvents="none"
              />
              {/* Doorway tucked on opposite side for spatial continuity */}
              {vantage !== 'vantage_low_prop_worms_eye' ? (
                <path d={wobbleRectPath(vantage === 'vantage_side_action' ? width * 0.06 : width * 0.76, height * 0.26, width * 0.18, floorY - height * 0.26, 29)} fill="#7A5B44" stroke={INK} strokeWidth={3.8} />
              ) : null}
              {/* Bed headboard, mattress, pillow & crumpled duvet */}
              <g>
                {/* Headboard */}
                <path d={wobbleRectPath(width * 0.12, floorY - 190, 26, 190, 31)} fill="#6C4B36" stroke={INK} strokeWidth={3.8} />
                {/* Mattress + wooden frame */}
                <path d={wobbleRectPath(width * 0.14, floorY - 96, width * 0.48, 52, 33)} fill="#EAE5CF" stroke={INK} strokeWidth={3.8} />
                <path d={wobbleRectPath(width * 0.14, floorY - 46, width * 0.48, 34, 35)} fill="#7B553A" stroke={INK} strokeWidth={3.8} />
                {/* Pillow (launches on spring_out_of_bed!) */}
                <ellipse
                  cx={width * 0.21}
                  cy={floorY - 110 - (activeBeat.action === 'spring_out_of_bed' ? Math.sin(Math.min(1, localBeatFrame / 18) * Math.PI) * 145 : 0)}
                  rx={48}
                  ry={22}
                  fill="#F5F3E8"
                  stroke={INK}
                  strokeWidth={3.4}
                  transform={activeBeat.action === 'spring_out_of_bed' ? `rotate(-24, ${width * 0.21}, ${floorY - 160})` : undefined}
                />
                {/* Crumpled duvet blanket */}
                <path
                  d={activeBeat.action === 'spring_out_of_bed'
                    ? `M ${width * 0.26} ${floorY - 175} Q ${width * 0.46} ${floorY - 240} ${width * 0.62} ${floorY - 150} L ${width * 0.60} ${floorY - 82} Q ${width * 0.42} ${floorY - 102} ${width * 0.26} ${floorY - 90} Z`
                    : `M ${width * 0.24} ${floorY - 92} Q ${width * 0.42} ${floorY - 118} ${width * 0.62} ${floorY - 90} L ${width * 0.62} ${floorY - 48} L ${width * 0.24} ${floorY - 48} Z`}
                  fill="#6E7F8A"
                  stroke={INK}
                  strokeWidth={3.6}
                  strokeLinejoin="round"
                />
                {/* Bedside Nightstand */}
                <path d={wobbleRectPath(width * 0.64, floorY - 112, 132, 112, 37)} fill="#7D563B" stroke={INK} strokeWidth={3.8} />
                <rect x={width * 0.655} y={floorY - 96} width={100} height={36} rx={3} fill="#66452E" stroke={INK} strokeWidth={2.6} />
                <circle cx={width * 0.705} cy={floorY - 78} r={5} fill="#C9A84C" stroke={INK} strokeWidth={1.8} />
              </g>
            </>
          ) : room === 'living_room_couch' ? (
            <>
              {/* LIVING ROOM: couch cushions, coffee table, TV glow, wall thermostat */}
              <rect x={width * 0.14} y={height * 0.22} width={width * 0.34} height={height * 0.14} rx={6} fill="#394047" stroke={INK} strokeWidth={4.2} />
              <rect x={width * 0.16} y={height * 0.235} width={width * 0.30} height={height * 0.11} rx={3} fill="#697C87" />
              <rect x={width * 0.72} y={height * 0.28} width={54} height={74} rx={6} fill="#DFDAC2" stroke={INK} strokeWidth={3.2} />
              <circle cx={width * 0.72 + 27} cy={height * 0.28 + 37} r={16} fill="#A7B5B8" stroke={INK} strokeWidth={2.2} />
              {/* Couch */}
              <rect x={width * 0.18} y={floorY - 148} width={width * 0.64} height={82} rx={16} fill="#7B6A58" stroke={INK} strokeWidth={4.0} />
              <rect x={width * 0.16} y={floorY - 90} width={width * 0.68} height={58} rx={10} fill="#8C7A65" stroke={INK} strokeWidth={3.8} />
              <line x1={width * 0.50} y1={floorY - 146} x2={width * 0.50} y2={floorY - 34} stroke={INK} strokeWidth={2.8} />
              {/* Low coffee table */}
              <rect x={width * 0.28} y={floorY - 40} width={width * 0.44} height={16} rx={3} fill="#6C4B36" stroke={INK} strokeWidth={3.4} />
            </>
          ) : room === 'office_cubicle' ? (
            <>
              {/* OFFICE CUBICLE: divider, wall clock, monitor, desk */}
              <rect x={width * 0.08} y={height * 0.28} width={width * 0.84} height={floorY - height * 0.28} fill="#B3B1A1" stroke={INK} strokeWidth={3.8} />
              <circle cx={width * 0.50} cy={height * 0.20} r={34} fill="#F2EFE0" stroke={INK} strokeWidth={3.6} />
              <line x1={width * 0.50} y1={height * 0.20} x2={width * 0.50} y2={height * 0.20 - 19} stroke={INK} strokeWidth={3.2} strokeLinecap="round" />
              <line x1={width * 0.50} y1={height * 0.20} x2={width * 0.50 + 16} y2={height * 0.20 + 6} stroke={INK} strokeWidth={2.8} strokeLinecap="round" />
              <rect x={width * 0.36} y={floorY - 178} width={140} height={92} rx={5} fill="#36393A" stroke={INK} strokeWidth={3.6} />
              <rect x={width * 0.37} y={floorY - 168} width={120} height={72} rx={2} fill="#90A9B5" />
            </>
          ) : room === 'gym_floor' ? (
            <>
              {/* GYM FLOOR: wall mirror, dumbbell rack, weight bench + barbell */}
              <rect x={width * 0.14} y={height * 0.18} width={width * 0.72} height={height * 0.26} rx={4} fill="#C6D4D6" stroke={INK} strokeWidth={4.0} />
              <line x1={width * 0.38} y1={height * 0.18} x2={width * 0.38} y2={height * 0.44} stroke={INK} strokeWidth={2.4} opacity={0.45} />
              <rect x={width * 0.24} y={floorY - 84} width={width * 0.52} height={24} rx={4} fill="#3E4140" stroke={INK} strokeWidth={3.6} />
              <line x1={width * 0.18} y1={floorY - 175} x2={width * 0.82} y2={floorY - 175} stroke={INK} strokeWidth={7} strokeLinecap="round" />
              <circle cx={width * 0.21} cy={floorY - 175} r={34} fill="#2A2B28" stroke={INK} strokeWidth={3.2} />
              <circle cx={width * 0.79} cy={floorY - 175} r={34} fill="#2A2B28" stroke={INK} strokeWidth={3.2} />
            </>
          ) : (
            <>
              {/* DINING / KITCHEN / INTERIOR: hand-inked window panes + sun shaft + framed doodle + chairs */}
              <g>
                <path d={wobbleRectPath(width * 0.12, height * 0.22, width * 0.34, height * 0.17, 11)} fill="#C9D8DC" stroke={INK} strokeWidth={4.2} />
                <line x1={width * 0.29} y1={height * 0.22} x2={width * 0.29} y2={height * 0.39} stroke={INK} strokeWidth={3.2} />
                <line x1={width * 0.12} y1={height * 0.305} x2={width * 0.46} y2={height * 0.305} stroke={INK} strokeWidth={2.8} />
                <path d={wobbleRectPath(width * 0.10, height * 0.388, width * 0.38, 12, 13)} fill="#9A9682" stroke={INK} strokeWidth={3.0} />
              </g>
              <polygon
                points={`${width * 0.12},${height * 0.23} ${width * 0.46},${height * 0.23} ${width * 0.88},${floorY} ${width * 0.38},${floorY}`}
                fill="url(#rico-sunshaft)"
                pointerEvents="none"
              />
              <g>
                <path d={wobbleRectPath(width * 0.60, height * 0.24, width * 0.26, height * 0.14, 17)} fill="#87664C" stroke={INK} strokeWidth={3.8} />
                <path d={wobbleRectPath(width * 0.62, height * 0.254, width * 0.22, height * 0.112, 19)} fill="#E9E4CE" stroke={INK} strokeWidth={2.4} />
                {room === 'dining_table' || room === 'coffee_shop' || room === 'kitchen_chaos' ? (
                  <g transform={`translate(${width * 0.73}, ${height * 0.312})`}>
                    <ellipse cx={0} cy={8} rx={28} ry={8} fill="#D9D5C2" stroke={INK} strokeWidth={2.2} />
                    <path d="M -14 4 Q -6 -16 6 -16 Q 16 -14 14 4 Z" fill="#C99642" stroke={INK} strokeWidth={2.0} />
                    <circle cx={-4} cy={-6} r={2} fill={INK} />
                    <circle cx={5} cy={-8} r={2} fill={INK} />
                  </g>
                ) : (
                  <g transform={`translate(${width * 0.62}, ${height * 0.254})`}>
                    <circle cx={width * 0.16} cy={height * 0.032} r={10} fill="#D6B24C" stroke={INK} strokeWidth={1.8} />
                    <path d={`M 0 ${height * 0.095} Q ${width * 0.07} ${height * 0.045} ${width * 0.13} ${height * 0.095} Q ${width * 0.18} ${height * 0.058} ${width * 0.22} ${height * 0.095}`} fill="#9DA38A" stroke={INK} strokeWidth={2.0} />
                  </g>
                )}
              </g>
              {showTable ? (
                <>
                  <g opacity={0.92}>
                    <rect x={baseLeftX - 42} y={floorY - 124} width={84} height={18} rx={4} fill="#7B553A" stroke={INK} strokeWidth={3.0} />
                    <rect x={baseLeftX - 36} y={floorY - 106} width={12} height={106} fill="#60412B" stroke={INK} strokeWidth={2.6} />
                    <rect x={baseLeftX + 24} y={floorY - 106} width={12} height={106} fill="#60412B" stroke={INK} strokeWidth={2.6} />
                  </g>
                  <g opacity={0.92}>
                    <rect x={baseRightX - 42} y={floorY - 124} width={84} height={18} rx={4} fill="#7B553A" stroke={INK} strokeWidth={3.0} />
                    <rect x={baseRightX - 36} y={floorY - 106} width={12} height={106} fill="#60412B" stroke={INK} strokeWidth={2.6} />
                    <rect x={baseRightX + 24} y={floorY - 106} width={12} height={106} fill="#60412B" stroke={INK} strokeWidth={2.6} />
                  </g>
                </>
              ) : null}
            </>
          )}

          {/* 22%-opacity diegetic background watermark (hidden cleanly if show_watermark=false) */}
          {watermarkText ? (
            <text
              x={width * 0.5}
              y={height * 0.145}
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
          ) : null}
        </svg>

        {/* PLANE 2: Strict 3-sub-layer Z-ordering (2A behind table -> 2B wooden table -> 2C props + reaching arm!) */}
        <svg width={width} height={height} style={{ position: 'absolute', inset: 0, filter: cam.stageBlur > 0 ? `blur(${cam.stageBlur.toFixed(1)}px)` : undefined }}>
          {/* SUB-LAYER 2A: Characters behind the table (waist/legs occluded by Sub-layer 2B!) */}
          {(() => {
            const explicitView = String(activeBeat.view_angle || '').toLowerCase();
            const fallbackView = (camMode === 'staring_cu_hold' || camMode === 'snap_reaction_cu') ? 'front' : 'three_quarter';
            const leftView = String(activeBeat.view_angle_left || (speaker === 'left' && explicitView ? explicitView : fallbackView));
            const rightView = String(activeBeat.view_angle_right || (speaker === 'right' && explicitView ? explicitView : fallbackView));
            const beatExtreme = String(activeBeat.extreme_pose || 'none');
            const leftExtreme = speaker === 'left' ? beatExtreme : (activeBeat.extreme_pose_left ? String(activeBeat.extreme_pose_left) : 'none');
            const rightExtreme = speaker === 'right' ? beatExtreme : (activeBeat.extreme_pose_right ? String(activeBeat.extreme_pose_right) : 'none');
            const lookupMouthShape = (charId: string): string | undefined => {
              if (!lipsyncTracks) return undefined;
              const rows = lipsyncTracks[charId.toLowerCase()];
              if (!Array.isArray(rows) || rows.length === 0) return 'X';
              let shape = 'X';
              for (let ri = 0; ri < rows.length; ri++) {
                if (Number(rows[ri].frame ?? 0) <= frame) {
                  shape = String(rows[ri].shape || 'X').toUpperCase();
                } else {
                  break;
                }
              }
              return shape;
            };
            const mouthShapeL = isSpeakingL ? lookupMouthShape(leftId) : (lipsyncTracks ? 'X' : undefined);
            const mouthShapeR = isSpeakingR ? lookupMouthShape(rightId) : (lipsyncTracks ? 'X' : undefined);
            return (
              <>
                <RicoPuppet
                  id="left_puppet"
                  x={baseLeftX}
                  y={charY}
                  facing={1}
                  heightScale={leftScale}
                  expression={exprL}
                  bodyMorph={morphL}
                  accentColor={String(activeBeat.left_color || '#64748B')}
                  accessories={activeBeat.left_accessories || ['baseball_cap', 'hoodie_collar']}
                  silhouette={isSilActive && speaker === 'left'}
                  isSpeaking={isSpeakingL}
                  prosodyRms={isSpeakingL ? prosRms : 0}
                  mouthShape={mouthShapeL}
                  gazeX={camMode === 'staring_cu_hold' && speaker === 'left' ? 0 : (kfL ? kfL.eyeGaze[0] : (speaker === 'left' ? 0.65 : 0.85))}
                  gazeY={camMode === 'staring_cu_hold' && speaker === 'left' ? 0 : (kfL ? kfL.eyeGaze[1] : (poseL.lookDown ? 0.9 : (camMode === 'worms_eye_looming' ? -0.35 : 0.05)))}
                  action={leftAction}
                  frame={frame}
                  fps={fps}
                  layerMode={showTable ? 'behind_table' : 'full'}
                  forceBlink={stareForceBlink && speaker === 'left'}
                  viewAngle={leftView}
                  extremePose={leftExtreme}
                  foreheadBump={kfL?.foreheadBump || 0}
                  dizzyStars={Boolean(kfL?.dizzyStars)}
                  bodyRotationDeg={kfL?.bodyRotationDeg}
                  poseOverride={poseL}
                  heldPropRenderer={
                    kfL?.attachedPropId === 'phone'
                      ? (hx, hy) => (
                          <g transform={`translate(${hx}, ${(hy + (kfL.droppedPropOffsetY || 0)).toFixed(1)})`}>
                            <rect x={-11} y={-22} width={22} height={42} rx={4} fill="#2A2A26" stroke={INK} strokeWidth={3.0} />
                            <rect x={-7.5} y={-16} width={15} height={29} rx={2} fill="#8DA3AE" />
                            {kfL.impactFlash ? (
                              <polygon points="0,-28 7,-9 26,-11 11,2 20,20 0,9 -20,20 -11,2 -26,-11 -7,-9" fill="#E5C054" stroke={INK} strokeWidth={2.5} />
                            ) : null}
                          </g>
                        )
                      : (!showTable && leftAction === 'stuff_cheeks_smug' ? heldFryRenderer : undefined)
                  }
                />

                {showRight ? (
                  <RicoPuppet
                    id="right_puppet"
                    x={baseRightX}
                    y={charY}
                    facing={-1}
                    heightScale={rightScale}
                    expression={exprR}
                    bodyMorph={morphR}
                    accentColor={String(activeBeat.right_color || '#7C6F64')}
                    accessories={activeBeat.right_accessories || ['glasses']}
                    silhouette={isSilActive && speaker === 'right'}
                    isSpeaking={isSpeakingR}
                    prosodyRms={isSpeakingR ? prosRms : 0}
                    mouthShape={mouthShapeR}
                    gazeX={camMode === 'staring_cu_hold' && speaker === 'right' ? 0 : (kfR ? kfR.eyeGaze[0] : (speaker === 'right' ? -0.65 : -0.85))}
                    gazeY={camMode === 'staring_cu_hold' && speaker === 'right' ? 0 : (kfR ? kfR.eyeGaze[1] : (poseR.lookDown ? 0.9 : (camMode === 'worms_eye_looming' ? 0.25 : 0.05)))}
                    action={rightAction}
                    frame={frame}
                    fps={fps}
                    layerMode={showTable ? 'behind_table' : 'full'}
                    forceBlink={stareForceBlink && speaker === 'right'}
                    viewAngle={rightView}
                    extremePose={rightExtreme}
                    foreheadBump={kfR?.foreheadBump || 0}
                    dizzyStars={Boolean(kfR?.dizzyStars)}
                    bodyRotationDeg={kfR?.bodyRotationDeg}
                    poseOverride={poseR}
                    heldPropRenderer={!showTable && (rightAction === 'stuff_cheeks_smug' || kfR?.attachedPropId === 'fry') ? heldFryRenderer : undefined}
                  />
                ) : null}

                {/* SUB-LAYER 2B: Hand-inked 3D-perspective wooden table/counter (hidden on doorway OTS cuts!) */}
                {showTable && vantage !== 'vantage_ots_doorway' ? (
                  <g>
                    <rect x={tLeftFront + 32} y={tFrontY} width={22} height={floorY - tFrontY + 6} fill={pal.tableLeg} stroke={INK} strokeWidth={3.4} />
                    <rect x={tRightFront - 54} y={tFrontY} width={22} height={floorY - tFrontY + 6} fill={pal.tableLeg} stroke={INK} strokeWidth={3.4} />
                    <rect x={tLeftFront + 54} y={tFrontY} width={tRightFront - tLeftFront - 108} height={18} fill="rgba(26,26,24,0.22)" />
                    <polygon
                      points={`${tLeftBack},${tBackY} ${tRightBack},${tBackY} ${tRightFront},${tFrontY} ${tLeftFront},${tFrontY}`}
                      fill={pal.tableTop}
                      stroke={INK}
                      strokeWidth={4.0}
                      strokeLinejoin="round"
                    />
                    <line x1={tLeftBack + 40} y1={tBackY + 14} x2={tRightBack - 55} y2={tBackY + 14} stroke={INK} strokeWidth={1.6} opacity={0.18} />
                    <line x1={tLeftFront + 60} y1={tFrontY - 12} x2={tRightFront - 65} y2={tFrontY - 12} stroke={INK} strokeWidth={1.6} opacity={0.18} />
                    <rect x={tLeftFront} y={tFrontY} width={tRightFront - tLeftFront} height={24} rx={3} fill={pal.tableFront} stroke={INK} strokeWidth={4.0} />
                  </g>
                ) : null}

                {/* SUB-LAYER 2C: Parent-furniture-bound props (NEVER float when parent furniture is off-screen!) */}
                {vantage !== 'vantage_ots_doorway' && allowedProps.map((pName, idx) => {
                  if (pName === 'front_stairs') return null;
                  // Skip phone on nightstand when held/dropped in hand bone during phone_drop_in_bed!
                  if (pName === 'phone' && (kfL?.attachedPropId === 'phone' || kfR?.attachedPropId === 'phone')) return null;
                  const parentTableVisible = showTable && vantage !== 'vantage_ots_doorway';
                  const parentNightstandVisible = isBedRoom && vantage !== 'vantage_ots_doorway';
                  if ((pName === 'alarm_clock' || pName === 'phone') && isBedRoom && !parentNightstandVisible) return null;
                  if ((pName === 'fries_tray' || pName === 'burger_box' || pName === 'hot_sauce') && !parentTableVisible) return null;

                  const totalP = Math.max(1, allowedProps.length);
                  const spread = totalP === 1 ? 0 : (idx - (totalP - 1) / 2) * 116;
                  let px = parentTableVisible ? width * 0.5 + spread : width * 0.5 + spread * 0.7;
                  let py = parentTableVisible ? tableSurfaceY - 18 : floorY - 22;
                  let pScale = 0.96;
                  if (parentNightstandVisible && (pName === 'alarm_clock' || pName === 'phone')) {
                    px = width * 0.64 + (pName === 'alarm_clock' ? 50 : 104);
                    py = floorY - 128;
                    pScale = pName === 'alarm_clock' ? 0.94 : 0.72;
                  }
                  const slamBounce = (pName === 'alarm_clock' && activeAction === 'slam_prop') ? Math.abs(Math.sin(frame * 0.9)) * -14 : 0;
                  return (
                    <React.Fragment key={`${pName}-${idx}`}>
                      {renderHandInkedProp(pName, px, py + slamBounce, pScale, {
                        fillLevel: pName === 'fries_tray' ? friesFill : 'full',
                        onTable: parentTableVisible || (parentNightstandVisible && (pName === 'alarm_clock' || pName === 'phone')),
                        displayTime: alarmTime,
                      })}
                    </React.Fragment>
                  );
                })}

                {showTable && vantage !== 'vantage_ots_doorway' ? (
                  <>
                    <RicoPuppet
                      id="left_puppet_reach"
                      x={baseLeftX}
                      y={charY}
                      facing={1}
                      heightScale={leftScale}
                      expression={exprL}
                      bodyMorph={morphL}
                      accentColor={String(activeBeat.left_color || '#64748B')}
                      accessories={activeBeat.left_accessories || ['baseball_cap', 'hoodie_collar']}
                      silhouette={isSilActive && speaker === 'left'}
                      isSpeaking={isSpeakingL}
                      prosodyRms={isSpeakingL ? prosRms : 0}
                      action={leftAction}
                      frame={frame}
                      fps={fps}
                      layerMode="reaching_arm_only"
                      viewAngle={leftView}
                      extremePose={leftExtreme}
                      poseOverride={poseL}
                      heldPropRenderer={leftAction === 'stuff_cheeks_smug' ? heldFryRenderer : undefined}
                    />
                    {showRight ? (
                      <RicoPuppet
                        id="right_puppet_reach"
                        x={baseRightX}
                        y={charY}
                        facing={-1}
                        heightScale={rightScale}
                        expression={exprR}
                        bodyMorph={morphR}
                        accentColor={String(activeBeat.right_color || '#7C6F64')}
                        accessories={activeBeat.right_accessories || ['glasses']}
                        silhouette={false}
                        isSpeaking={isSpeakingR}
                        prosodyRms={isSpeakingR ? prosRms : 0}
                        action={rightAction}
                        frame={frame}
                        fps={fps}
                        layerMode="reaching_arm_only"
                        viewAngle={rightView}
                        extremePose={rightExtreme}
                        poseOverride={poseR}
                        heldPropRenderer={(rightAction === 'stuff_cheeks_smug' || kfR?.attachedPropId === 'fry') ? heldFryRenderer : undefined}
                      />
                    ) : null}
                  </>
                ) : null}
              </>
            );
          })()}

          <RicoSlapstickOverlay
            vfx={choreographyId === 'phone_drop_in_bed' && vfx === 'brawl_dust_cloud' ? 'none' : vfx}
            x={overlayX}
            y={overlayY}
            frame={frame}
            triggerFrame={beatStartFrame}
            fps={fps}
            width={width}
            height={height}
          />
        </svg>
      </div>

      {/* PLANE 3: Eyeless dark architectural foreground framing edges ONLY (NO creepy 2-eyed blob, NO duplicate floating props!) */}
      <svg
        width={width}
        height={height}
        style={{ position: 'absolute', inset: 0, pointerEvents: 'none', filter: cam.fgBlur > 0 ? `blur(${cam.fgBlur.toFixed(1)}px)` : undefined }}
      >
        {vantage === 'vantage_ots_doorway' ? (
          <>
            <rect x={-16} y={0} width={58} height={height} fill={pal.sil} opacity={0.86} />
            <rect x={width - 42} y={0} width={58} height={height} fill={pal.sil} opacity={0.78} />
          </>
        ) : (
          <>
            <polygon points={`0,${height} 0,${height * 0.80} ${width * 0.08},${height}`} fill={pal.sil} opacity={0.52} />
            <polygon points={`${width},${height} ${width},${height * 0.82} ${width * 0.92},${height}`} fill={pal.sil} opacity={0.52} />
          </>
        )}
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
            backgroundColor: '#8E4B4B',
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
