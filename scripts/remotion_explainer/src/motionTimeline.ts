/**
 * Continuous per-frame keyframed cartoon motion engine for 2.5D stickman comedy.
 *
 * Supports cubic ease-in-out, anticipation pullback (easeInBack), fast snap (easeOutExpo),
 * elastic settle (easeOutBack), gravity ballistic drops, and prosody-driven living motion
 * so characters NEVER stand frozen like cardboard cutouts between beat cuts.
 */

export type EasingName =
  | 'linear'
  | 'easeInOutCubic'
  | 'easeOutCubic'
  | 'easeInBack'
  | 'easeOutExpo'
  | 'easeOutBack'
  | 'easeInQuad';

export interface KeyframePoint<T = number> {
  frame: number;
  value: T;
  ease?: EasingName;
}

export interface CharacterKeyframeState {
  rootX: number;
  rootY: number;
  bodyRotationDeg: number;
  headTiltDeg: number;
  torsoLeanDeg: number;
  squashK: number;
  leftHand: [number, number];
  rightHand: [number, number];
  leftFoot: [number, number];
  rightFoot: [number, number];
  eyeGaze: [number, number];
  cheekPuff: boolean;
  foreheadBump: number;
  dizzyStars: boolean;
  attachedPropId: string | null;
  droppedPropOffsetY: number;
  impactFlash: boolean;
}

export function applyEasing(uRaw: number, ease: EasingName = 'easeInOutCubic'): number {
  const u = Math.max(0, Math.min(1, uRaw));
  switch (ease) {
    case 'linear':
      return u;
    case 'easeInQuad':
      return u * u;
    case 'easeOutCubic':
      return 1 - Math.pow(1 - u, 3);
    case 'easeInBack': {
      const c1 = 1.70158;
      const c3 = c1 + 1;
      return c3 * u * u * u - c1 * u * u;
    }
    case 'easeOutExpo':
      return u >= 1 ? 1 : 1 - Math.pow(2, -10 * u);
    case 'easeOutBack': {
      const c1 = 1.70158;
      const c3 = c1 + 1;
      return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
    }
    case 'easeInOutCubic':
    default:
      return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  }
}

export function evaluateTrack(keyframes: KeyframePoint<number>[], localFrame: number): number {
  if (!keyframes || keyframes.length === 0) return 0;
  if (localFrame <= keyframes[0].frame) return keyframes[0].value;
  const last = keyframes[keyframes.length - 1];
  if (localFrame >= last.frame) return last.value;

  for (let i = 0; i < keyframes.length - 1; i++) {
    const a = keyframes[i];
    const b = keyframes[i + 1];
    if (localFrame >= a.frame && localFrame <= b.frame) {
      const span = Math.max(0.0001, b.frame - a.frame);
      const u = applyEasing((localFrame - a.frame) / span, b.ease || a.ease || 'easeInOutCubic');
      return a.value + (b.value - a.value) * u;
    }
  }
  return last.value;
}

export function evaluateVec2Track(
  keyframes: KeyframePoint<[number, number]>[],
  localFrame: number,
): [number, number] {
  if (!keyframes || keyframes.length === 0) return [0, 0];
  const x = evaluateTrack(keyframes.map((k) => ({ frame: k.frame, value: k.value[0], ease: k.ease })), localFrame);
  const y = evaluateTrack(keyframes.map((k) => ({ frame: k.frame, value: k.value[1], ease: k.ease })), localFrame);
  return [x, y];
}

/**
 * Compute subtle continuous living motion from prosody RMS volume so characters
 * breathe, nod, squash/bounce, and gesture organically on every spoken syllable.
 */
export function computeLivingProsodyMotion(opts: {
  frame: number;
  fps: number;
  prosodyRms: number;
  isSpeaking: boolean;
  seed?: number;
}): {
  nodDeg: number;
  squashBounce: number;
  handWaveX: number;
  handWaveY: number;
  breathY: number;
} {
  const t = opts.frame / Math.max(1, opts.fps);
  const s = opts.seed ?? 0;
  const rms = Math.max(0, Math.min(1, opts.prosodyRms));
  const speakAmp = opts.isSpeaking ? 0.35 + rms * 0.95 : 0.0;
  return {
    nodDeg: Math.sin(t * 9.5 + s) * 3.8 * speakAmp,
    squashBounce: 1 + (Math.sin(t * 14.0 + s) * 0.025 + rms * 0.03) * (opts.isSpeaking ? 1 : 0.2),
    handWaveX: Math.sin(t * 6.5 + s) * 9.0 * speakAmp,
    handWaveY: Math.cos(t * 7.8 + s) * 7.0 * speakAmp,
    breathY: Math.sin(t * 2.4 + s) * 2.6,
  };
}

/**
 * Evaluate literal story-matched keyframe routines per choreography_id + beat_role.
 * Returns null when no specialized routine matches (allowing standard eased acting).
 */
export function evaluateChoreographyRoutine(opts: {
  choreographyId: string;
  beatRole: string;
  action: string;
  localFrame: number;
  beatDurationFrames: number;
  fps: number;
  speaker: 'left' | 'right';
  isLeftPuppet: boolean;
  prosodyRms: number;
  isSpeaking: boolean;
}): CharacterKeyframeState | null {
  const cid = String(opts.choreographyId || '').toLowerCase();
  const role = String(opts.beatRole || '').toLowerCase();
  const act = String(opts.action || '').toLowerCase();
  const f = opts.localFrame;
  const dur = Math.max(12, opts.beatDurationFrames);
  const live = computeLivingProsodyMotion({
    frame: f,
    fps: opts.fps,
    prosodyRms: opts.prosodyRms,
    isSpeaking: opts.isSpeaking,
    seed: opts.isLeftPuppet ? 0.4 : 2.1,
  });

  // ── 1. phone_drop_in_bed ────────────────────────────────────────────────────
  if (cid === 'phone_drop_in_bed' || act === 'phone_drop_in_bed' || act === 'scroll_drop_on_face') {
    if (!opts.isLeftPuppet) {
      // Friend peeks in from bedroom doorway pointing with eased head shake
      return {
        rootX: 0,
        rootY: live.breathY,
        bodyRotationDeg: 0,
        headTiltDeg: evaluateTrack([{ frame: 0, value: -8 }, { frame: dur * 0.5, value: 9, ease: 'easeInOutCubic' }, { frame: dur, value: -6 }], f) + live.nodDeg,
        torsoLeanDeg: evaluateTrack([{ frame: 0, value: -6 }, { frame: 8, value: 12, ease: 'easeOutBack' }, { frame: dur, value: 9 }], f),
        squashK: live.squashBounce,
        leftHand: [-26, 62],
        rightHand: [evaluateTrack([{ frame: 0, value: 36 }, { frame: 8, value: 84, ease: 'easeOutBack' }, { frame: dur, value: 78 }], f) + live.handWaveX * 0.5, 22 + live.handWaveY * 0.4],
        leftFoot: [-18, 128],
        rightFoot: [18, 128],
        eyeGaze: [-0.75, 0.08],
        cheekPuff: false,
        foreheadBump: 0,
        dizzyStars: false,
        attachedPropId: null,
        droppedPropOffsetY: 0,
        impactFlash: false,
      };
    }

    // Lead character actually lies flat horizontally on the bed mattress (-88 deg!)
    const isDropBeat = role === 'snap_cut_twist' || role === 'abrupt_chaos_twist' || act === 'drop_bounce';
    const isFinalHold = role === 'staring_cu_punchline' || role === 'worms_eye_payoff';
    const impactF = Math.max(8, Math.floor(dur * 0.48));
    // 2-frame hitstop freeze right on phone impact!
    const effF = isDropBeat && f >= impactF && f < impactF + 2 ? impactF : f;

    // Pinky trembles rapidly while holding phone straight above nose!
    const trembleX = isFinalHold ? 0 : Math.sin(effF * 1.9) * (isDropBeat && effF < impactF ? 4.8 : 1.6);
    const armUpY = -126;

    // True gravity drop (y = y0 + 0.5 * g * t^2) from hand above nose straight onto forehead!
    let dropOffsetY = 0;
    let bump = 0;
    let stars = false;
    let flash = false;
    if (isDropBeat) {
      if (effF >= impactF - 10 && effF < impactF) {
        const dtS = (effF - (impactF - 10)) / Math.max(1, opts.fps);
        dropOffsetY = Math.min(126, 0.5 * 3050 * dtS * dtS);
      } else if (effF >= impactF) {
        // Bounces softly off nose onto blanket!
        const bounceU = Math.min(1, (effF - impactF) / 14);
        dropOffsetY = 126 + Math.sin(bounceU * Math.PI) * -42 + bounceU * 38;
        bump = Math.min(1.0, (effF - impactF) / 6);
        stars = true;
        flash = effF >= impactF && effF < impactF + 4;
      }
    } else if (isFinalHold) {
      bump = 1.0;
      stars = true;
    }

    return {
      rootX: 0,
      rootY: isFinalHold ? 0 : 12 + live.breathY * 0.4,
      bodyRotationDeg: isFinalHold ? 0 : -88,
      headTiltDeg: isFinalHold ? live.nodDeg : 10 + (isDropBeat && effF >= impactF ? -8 : 0),
      torsoLeanDeg: 4,
      squashK: isDropBeat && effF >= impactF && effF < impactF + 4 ? 0.88 : live.squashBounce,
      leftHand: [-18, 48],
      rightHand: isFinalHold ? [36, 46] : [18 + trembleX, armUpY + (isDropBeat && effF >= impactF ? 28 : 0)],
      leftFoot: [-14, 118],
      rightFoot: [14, 118],
      eyeGaze: isFinalHold ? [0, 0] : [0.1, -0.85],
      cheekPuff: false,
      foreheadBump: bump,
      dizzyStars: stars,
      attachedPropId: isFinalHold ? null : 'phone',
      droppedPropOffsetY: dropOffsetY,
      impactFlash: flash,
    };
  }

  // ── 2. fry_heist_at_table ───────────────────────────────────────────────────
  if (cid === 'fry_heist_at_table') {
    const isSnatch = role === 'escalation_bait' || act === 'sneak_grab_across';
    const isChew = role === 'abrupt_chaos_twist' || act === 'stuff_cheeks_smug';
    if (!opts.isLeftPuppet && isSnatch) {
      const reachX = evaluateTrack(
        [
          { frame: 0, value: 36, ease: 'easeInBack' },
          { frame: dur * 0.48, value: 240, ease: 'easeInOutCubic' },
          { frame: dur * 0.62, value: 240, ease: 'linear' },
          { frame: dur * 0.80, value: 34, ease: 'easeOutExpo' },
          { frame: dur, value: 30 },
        ],
        f,
      );
      return {
        rootX: 0,
        rootY: live.breathY,
        bodyRotationDeg: 0,
        headTiltDeg: -6 + live.nodDeg,
        torsoLeanDeg: evaluateTrack([{ frame: 0, value: -2 }, { frame: dur * 0.48, value: 18 }, { frame: dur * 0.80, value: -4 }, { frame: dur, value: -3 }], f),
        squashK: live.squashBounce,
        leftHand: [-26, 66],
        rightHand: [reachX, evaluateTrack([{ frame: 0, value: 52 }, { frame: dur * 0.48, value: -10 }, { frame: dur * 0.80, value: -18 }, { frame: dur, value: -12 }], f)],
        leftFoot: [-18, 128],
        rightFoot: [18, 128],
        eyeGaze: [-0.85, 0.25],
        cheekPuff: f > dur * 0.78,
        foreheadBump: 0,
        dizzyStars: false,
        attachedPropId: f > dur * 0.55 ? 'fry' : null,
        droppedPropOffsetY: 0,
        impactFlash: false,
      };
    }
    if (!opts.isLeftPuppet && isChew) {
      return {
        rootX: 0,
        rootY: live.breathY,
        bodyRotationDeg: 0,
        headTiltDeg: -4 + Math.sin(f * 0.6) * 4,
        torsoLeanDeg: -4,
        squashK: 1 + Math.sin(f * 0.85) * 0.03,
        leftHand: [-28, 66],
        rightHand: [26, -12 + Math.sin(f * 0.7) * 5],
        leftFoot: [-18, 128],
        rightFoot: [18, 128],
        eyeGaze: [-0.75, 0.05],
        cheekPuff: true,
        foreheadBump: 0,
        dizzyStars: false,
        attachedPropId: 'fry',
        droppedPropOffsetY: 0,
        impactFlash: false,
      };
    }
  }

  // ── 3. alarm_snooze_launch ──────────────────────────────────────────────────
  if (cid === 'alarm_snooze_launch' && opts.isLeftPuppet) {
    if (act === 'sleep_in_bed') {
      const smackX = evaluateTrack(
        [
          { frame: 0, value: 42 },
          { frame: dur * 0.55, value: 118, ease: 'easeInOutCubic' },
          { frame: dur * 0.72, value: 128, ease: 'easeOutExpo' },
          { frame: dur, value: 58 },
        ],
        f,
      );
      return {
        rootX: 0,
        rootY: 16 + live.breathY * 0.5,
        bodyRotationDeg: -86,
        headTiltDeg: 10,
        torsoLeanDeg: 5,
        squashK: live.squashBounce,
        leftHand: [-20, 52],
        rightHand: [smackX, -20],
        leftFoot: [-14, 118],
        rightFoot: [14, 118],
        eyeGaze: [0.65, -0.15],
        cheekPuff: false,
        foreheadBump: 0,
        dizzyStars: false,
        attachedPropId: null,
        droppedPropOffsetY: 0,
        impactFlash: false,
      };
    }
    if (act === 'spring_out_of_bed') {
      const squashK = evaluateTrack(
        [
          { frame: 0, value: 0.72, ease: 'easeInBack' },
          { frame: Math.floor(dur * 0.25), value: 1.32, ease: 'easeOutExpo' },
          { frame: Math.floor(dur * 0.65), value: 0.94, ease: 'easeOutBack' },
          { frame: dur, value: 1.0 },
        ],
        f,
      );
      const jumpY = evaluateTrack(
        [
          { frame: 0, value: 24 },
          { frame: Math.floor(dur * 0.30), value: -108, ease: 'easeOutExpo' },
          { frame: Math.floor(dur * 0.72), value: 0, ease: 'easeInQuad' },
          { frame: dur, value: 0 },
        ],
        f,
      );
      return {
        rootX: 0,
        rootY: jumpY,
        bodyRotationDeg: 0,
        headTiltDeg: -8 + live.nodDeg,
        torsoLeanDeg: -10,
        squashK,
        leftHand: [-56, -24],
        rightHand: [62, -32],
        leftFoot: [-28, 120],
        rightFoot: [28, 108],
        eyeGaze: [0.55, 0.25],
        cheekPuff: false,
        foreheadBump: 0,
        dizzyStars: false,
        attachedPropId: null,
        droppedPropOffsetY: 0,
        impactFlash: false,
      };
    }
  }

  // ── 4. gym_flex_collapse ────────────────────────────────────────────────────
  if (cid === 'gym_flex_collapse' && opts.isLeftPuppet) {
    const isSnap = role === 'snap_cut_twist' || role === 'abrupt_chaos_twist';
    return {
      rootX: 0,
      rootY: isSnap ? evaluateTrack([{ frame: 0, value: 0 }, { frame: 10, value: 38, ease: 'easeOutExpo' }, { frame: dur, value: 42 }], f) : live.breathY,
      bodyRotationDeg: isSnap ? evaluateTrack([{ frame: 0, value: 0 }, { frame: 10, value: -18, ease: 'easeOutBack' }], f) : 0,
      headTiltDeg: live.nodDeg,
      torsoLeanDeg: isSnap ? -18 : 6,
      squashK: isSnap ? evaluateTrack([{ frame: 0, value: 1.1 }, { frame: 8, value: 0.78, ease: 'easeOutExpo' }, { frame: dur, value: 0.95 }], f) : live.squashBounce,
      leftHand: [-46, isSnap ? 52 : -18],
      rightHand: [48, isSnap ? 56 : -22],
      leftFoot: [-22, 128],
      rightFoot: [22, 128],
      eyeGaze: [0, 0.2],
      cheekPuff: !isSnap,
      foreheadBump: isSnap ? 0.8 : 0,
      dizzyStars: isSnap,
      attachedPropId: null,
      droppedPropOffsetY: 0,
      impactFlash: isSnap && f < 4,
    };
  }

  // ── 5. borrowed_item_betrayal ───────────────────────────────────────────────
  if (cid === 'borrowed_item_betrayal' && !opts.isLeftPuppet) {
    const walkX = evaluateTrack(
      [
        { frame: 0, value: 85 },
        { frame: Math.min(20, dur), value: 0, ease: 'easeOutCubic' },
        { frame: dur, value: 0 },
      ],
      f,
    );
    return {
      rootX: walkX,
      rootY: live.breathY,
      bodyRotationDeg: 0,
      headTiltDeg: -4 + live.nodDeg,
      torsoLeanDeg: role === 'abrupt_chaos_twist' ? 14 : 4,
      squashK: live.squashBounce,
      leftHand: [-26, 62],
      rightHand: [56 + live.handWaveX * 0.5, 22 + live.handWaveY * 0.4],
      leftFoot: [-18, 128],
      rightFoot: [18, 128],
      eyeGaze: [-0.8, 0],
      cheekPuff: false,
      foreheadBump: 0,
      dizzyStars: false,
      attachedPropId: 'power_drill',
      droppedPropOffsetY: 0,
      impactFlash: false,
    };
  }

  return null;
}
