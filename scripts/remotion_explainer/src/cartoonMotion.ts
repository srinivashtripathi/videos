import { eases } from 'animejs/easings/eases';

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export type FaceMood =
  | 'laugh_tears'
  | 'deadpan'
  | 'smug'
  | 'chug'
  | 'exhausted'
  | 'shock'
  | 'focused'
  | 'panic'
  | 'angry_rage'
  | 'crying_sad'
  | 'side_eye'
  | 'eyeroll'
  | 'confused'
  | 'mind_blown'
  | 'manic_grin'
  | 'evil_scheme'
  | 'disgusted'
  | 'love_hearts'
  | 'cool_shades'
  | 'sleepy_yawn'
  | 'facepalm_cringe'
  | 'blank_stare';

export type BodyPose =
  | 'stand'
  | 'laugh_hold_cash'
  | 'wipe_tear'
  | 'chug_bottle'
  | 'point_right'
  | 'point_left'
  | 'exhausted_point'
  | 'hands_up_shock'
  | 'typing'
  | 'scroll_phone'
  | 'run';

export type VfxType =
  | 'none'
  | 'impact_burst'
  | 'speed_lines'
  | 'cash_rain'
  | 'email_storm'
  | 'rain'
  | 'heart_float'
  | 'angry_steam'
  | 'zzz_float'
  | 'question_burst'
  | 'sweat_storm';

export type CameraMode =
  | 'wide'
  | 'close_left'
  | 'close_right'
  | 'close_center'
  | 'dutch_shock'
  | 'low_heroic'
  | 'high_overview'
  | 'pan_lr'
  | 'ots_left'
  | 'ots_right'
  | 'macro_prop';

export interface BeatPlan {
  beatIdx: 0 | 1 | 2;
  startFrac: number;
  endFrac: number;
  camera: CameraMode;
  moodLeft: FaceMood;
  moodRight: FaceMood;
  poseLeft: BodyPose;
  poseRight: BodyPose;
  speaker: 'left' | 'right' | 'center' | 'both';
  speechText: string;
  reactionTag: string;
  vfx: VfxType;
}

export interface CameraTransform {
  zoom: number;
  panX: number; // fraction of width offset (e.g. -0.15 shifts view left -> focuses right)
  panY: number; // fraction of height offset
  rotRad: number; // Dutch tilt
  parallaxX: number; // background drift multiplier
  flashAlpha: number; // brief 2-frame impact flash on beat cut
  speedLineAlpha: number; // whip-pan radial/horizontal speed lines
}

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

// Anime.js v5 easing wrappers
export const easeOutBack = (x: number): number => eases.outBack()(clamp01(x));
export const easeOutElastic = (x: number): number => eases.outElastic()(clamp01(x));
export const easeInOutCubic = (x: number): number => eases.inOutCubic(clamp01(x));
export const easeOutExpo = (x: number): number => eases.outExpo(clamp01(x));
export const easeOutBounce = (x: number): number => eases.outBounce(clamp01(x));

export function pickMoodFromText(text: string, fallback: FaceMood): FaceMood {
  const s = (text || '').toLowerCase();
  if (/furious|rage|angry|mad|hate|yell|scream|stapler|warfare/.test(s)) return 'angry_rage';
  if (/cry|sob|tears of sadness|depress|sad|breakup|heartbreak|funeral|poorer/.test(s)) return 'crying_sad';
  if (/side.?eye|sus|suspicious|doubt|judg|polite|quietly/.test(s)) return 'side_eye';
  if (/eye.?roll|ugh|whatever|annoy|circle back|synergy|agenda|sync/.test(s)) return 'eyeroll';
  if (/confus|huh|wait what|mystery|how |why /.test(s)) return 'confused';
  if (/mind.?blow|boom|insane|unbelievable|plot twist|surprise|thirty-seven|37/.test(s)) return 'mind_blown';
  if (/this is fine|unhinged|fake smile|pretend|coping|manic|optimis|no worries/.test(s)) return 'manic_grin';
  if (/evil|scheme|trap|scam|corporate|boss|landlord|bank|contract|overtime|guilt/.test(s)) return 'evil_scheme';
  if (/gross|disgust|yuck|ew|cringe|cold slice|pizza|weird|creepy/.test(s)) return 'disgusted';
  if (/love|obsess|crush|latte|coffee|oat|heart|paradise/.test(s)) return 'love_hearts';
  if (/cool|chill|unbothered|rich|flex|sunglass|loudest|confident/.test(s)) return 'cool_shades';
  if (/sleep|yawn|nap|3 am|03:00|11 pm|insomnia|bed|pillow/.test(s)) return 'sleepy_yawn';
  if (/awkward|embarrass|secondhand|oops|mistake|fail|fraud/.test(s)) return 'facepalm_cringe';
  if (/stare|empty|void|soul|burnout|numb|monday|tired|exhaust|rectangle/.test(s)) return 'blank_stare';
  if (/laugh|hilarious|lol|haha|joke|congrat/.test(s)) return 'laugh_tears';
  if (/panic|stress|deadline|anxi|fear|dread|notif/.test(s)) return 'panic';
  if (/smug|proud|genius|expert|aesthetic|color-cod/.test(s)) return 'smug';
  if (/chug|drink|sip|bean water|caffeine/.test(s)) return 'chug';
  if (/focus|work|type|email|tab/.test(s)) return 'focused';
  return fallback;
}

function pickVfxFromText(text: string, mood: FaceMood, rigType: string): VfxType {
  const s = (text || '').toLowerCase();
  if (rigType === 'stickman_street_commute' || /rain|monday|commute|bus|weather/.test(s)) return 'rain';
  if (rigType === 'stickman_wallet_cry' || rigType === 'stickman_bank_chart' || /\$|dollar|cash|money|rent|bank|cost|afford|pay/.test(s)) return 'cash_rain';
  if (/email|inbox|slack|notif|tab|ping|sync|calendar|meeting/.test(s)) return 'email_storm';
  if (mood === 'angry_rage') return 'angry_steam';
  if (mood === 'love_hearts') return 'heart_float';
  if (mood === 'sleepy_yawn') return 'zzz_float';
  if (mood === 'confused') return 'question_burst';
  if (mood === 'mind_blown' || mood === 'shock') return 'impact_burst';
  if (mood === 'panic' || mood === 'exhausted') return 'sweat_storm';
  return 'none';
}

function extractPunchySnippet(text: string, maxWords = 4): string {
  const cleaned = String(text || '')
    .replace(/["""''()[\]]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (!cleaned) return '';
  const words = cleaned.split(' ').filter(Boolean);
  return words.slice(0, maxWords).join(' ').toUpperCase();
}

function pickReactionTag(mood: FaceMood, metricBadge: string, idx: number): string {
  if (idx === 2 && metricBadge) return metricBadge.toUpperCase().slice(0, 16);
  const map: Record<FaceMood, string> = {
    laugh_tears: 'LMAO',
    deadpan: '...',
    smug: 'Heh.',
    chug: '*GULP*',
    exhausted: 'DEAD.',
    shock: 'WHAT?!',
    focused: 'LOCKED IN',
    panic: 'SOS!!',
    angry_rage: 'RAGE!!',
    crying_sad: 'RIP ME',
    side_eye: 'SUS...',
    eyeroll: 'UGH.',
    confused: 'HUH??',
    mind_blown: 'BOOM!',
    manic_grin: 'FINE :)',
    evil_scheme: 'HEH HEH',
    disgusted: 'NOPE.',
    love_hearts: 'NEED IT',
    cool_shades: 'EASY',
    sleepy_yawn: 'ZZZ...',
    facepalm_cringe: 'OOF.',
    blank_stare: '404 SOUL',
  };
  return map[mood] || '!';
}

function angleToBaseCamera(angle: string): CameraMode {
  const a = (angle || '').toLowerCase();
  if (a.includes('over-the-shoulder')) return 'ots_left';
  if (a.includes('low-angle')) return 'low_heroic';
  if (a.includes('dutch') || a.includes('high-angle')) return 'dutch_shock';
  if (a.includes('tracking')) return 'pan_lr';
  if (a.includes('macro')) return 'macro_prop';
  if (a.includes('rack-focus')) return 'close_right';
  return 'wide';
}

/**
 * Splits scene narration into 3 expressive cartoon acting beats with
 * distinct camera angles, human/meme expressions, poses, speech bubbles & VFX.
 */
export function buildSceneBeats(
  rigType: string,
  cameraAngle: string,
  title: string,
  narration: string,
  keyLabels: string[],
  metricBadge: string,
  words: WordTiming[],
): BeatPlan[] {
  const safeNar = narration || title || '';
  const tokens = safeNar.split(/\s+/).filter(Boolean);
  const third = Math.max(1, Math.ceil(tokens.length / 3));
  const seg0 = tokens.slice(0, third).join(' ');
  const seg1 = tokens.slice(third, third * 2).join(' ');
  const seg2 = tokens.slice(third * 2).join(' ');

  const baseCam = angleToBaseCamera(cameraAngle);
  const isSingleHero = rigType === 'stickman_brain_overthink' || rigType === 'stickman_phone_doomscroll';

  // Derive distinct beat moods directly from each third of the script!
  const m0Default: FaceMood = rigType === 'stickman_wallet_cry' ? 'laugh_tears'
    : rigType === 'stickman_brain_overthink' ? 'sleepy_yawn'
    : rigType === 'stickman_phone_doomscroll' ? 'cool_shades'
    : rigType === 'stickman_street_commute' ? 'blank_stare'
    : rigType === 'stickman_bank_chart' ? 'smug'
    : 'deadpan';
  const m1Default: FaceMood = rigType === 'stickman_wallet_cry' ? 'chug'
    : rigType === 'stickman_brain_overthink' ? 'confused'
    : rigType === 'stickman_phone_doomscroll' ? 'eyeroll'
    : rigType === 'stickman_treadmill_ratrace' ? 'angry_rage'
    : rigType === 'stickman_bank_chart' ? 'panic'
    : 'shock';
  const m2Default: FaceMood = rigType === 'stickman_wallet_cry' ? 'exhausted'
    : rigType === 'stickman_brain_overthink' ? 'mind_blown'
    : rigType === 'stickman_phone_doomscroll' ? 'blank_stare'
    : rigType === 'stickman_treadmill_ratrace' ? 'crying_sad'
    : rigType === 'stickman_bank_chart' ? 'facepalm_cringe'
    : 'exhausted';

  const moodL0 = pickMoodFromText(seg0 || title, m0Default);
  const moodL1 = pickMoodFromText(seg1, m1Default);
  const moodL2 = pickMoodFromText(seg2 || metricBadge, m2Default);

  const moodR0: FaceMood = rigType === 'stickman_meeting_pain' || rigType === 'stickman_treadmill_ratrace' || rigType === 'stickman_bank_chart'
    ? 'evil_scheme'
    : rigType === 'stickman_wallet_cry' ? 'laugh_tears' : 'smug';
  const moodR1: FaceMood = rigType === 'stickman_wallet_cry' ? 'chug' : pickMoodFromText(seg1, 'smug');
  const moodR2: FaceMood = rigType === 'stickman_wallet_cry' ? 'deadpan' : 'side_eye';

  // Ensure every beat switches camera angle noticeably!
  const cam0: CameraMode = baseCam;
  const cam1: CameraMode = isSingleHero
    ? 'close_center'
    : (baseCam === 'close_left' || baseCam === 'ots_left' ? 'close_right' : 'close_left');
  const cam2: CameraMode = isSingleHero
    ? 'dutch_shock'
    : (moodL2 === 'panic' || moodL2 === 'mind_blown' || moodL2 === 'angry_rage' || moodL2 === 'shock'
      ? 'dutch_shock'
      : 'close_right');

  // If word timings exist, align beat cut fractions gently to word boundaries
  let f1 = 0.34;
  let f2 = 0.68;
  if (words.length >= 6) {
    const totalEnd = Math.max(0.5, words[words.length - 1].end || 1);
    const w1 = words[Math.floor(words.length * 0.34)];
    const w2 = words[Math.floor(words.length * 0.68)];
    if (w1 && w2) {
      f1 = Math.max(0.24, Math.min(0.45, w1.start / totalEnd));
      f2 = Math.max(0.56, Math.min(0.8, w2.start / totalEnd));
    }
  }

  return [
    {
      beatIdx: 0,
      startFrac: 0,
      endFrac: f1,
      camera: cam0,
      moodLeft: moodL0,
      moodRight: moodR0,
      poseLeft: rigType === 'stickman_wallet_cry' ? 'laugh_hold_cash'
        : rigType === 'stickman_desk_burnout' ? 'typing'
        : rigType === 'stickman_phone_doomscroll' ? 'scroll_phone'
        : rigType === 'stickman_treadmill_ratrace' ? 'run'
        : 'stand',
      poseRight: rigType === 'stickman_wallet_cry' ? 'wipe_tear' : 'laugh_hold_cash',
      speaker: isSingleHero ? 'center' : 'left',
      speechText: extractPunchySnippet(seg0 || keyLabels[0] || '', 3),
      reactionTag: pickReactionTag(moodL0, metricBadge, 0),
      vfx: pickVfxFromText(seg0, moodL0, rigType),
    },
    {
      beatIdx: 1,
      startFrac: f1,
      endFrac: f2,
      camera: cam1,
      moodLeft: moodL1,
      moodRight: moodR1,
      poseLeft: rigType === 'stickman_wallet_cry' ? 'chug_bottle'
        : rigType === 'stickman_treadmill_ratrace' ? 'run'
        : rigType === 'stickman_phone_doomscroll' ? 'scroll_phone'
        : (moodL1 === 'shock' || moodL1 === 'panic' || moodL1 === 'angry_rage' ? 'hands_up_shock' : 'point_right'),
      poseRight: rigType === 'stickman_wallet_cry' ? 'chug_bottle' : 'point_left',
      speaker: isSingleHero ? 'center' : 'right',
      speechText: extractPunchySnippet(seg1 || keyLabels[1] || '', 3),
      reactionTag: pickReactionTag(moodL1, metricBadge, 1),
      vfx: pickVfxFromText(seg1, moodL1, rigType) || 'speed_lines',
    },
    {
      beatIdx: 2,
      startFrac: f2,
      endFrac: 1,
      camera: cam2,
      moodLeft: moodL2,
      moodRight: moodR2,
      poseLeft: rigType === 'stickman_treadmill_ratrace' ? 'run' : 'exhausted_point',
      poseRight: 'stand',
      speaker: isSingleHero ? 'center' : 'left',
      speechText: extractPunchySnippet(seg2 || metricBadge || '', 3),
      reactionTag: pickReactionTag(moodL2, metricBadge, 2),
      vfx: pickVfxFromText(seg2, moodL2, rigType) || 'impact_burst',
    },
  ];
}

/**
 * Computes smooth virtual camera transform with Anime.js easing,
 * subtle continuous push/drift, Dutch tilt on shock beats, and whip-pan flashes on cuts.
 */
export function computeShotCamera(
  mode: CameraMode,
  beatProgress: number, // 0..1 inside current beat
  framesSinceCut: number,
  t: number,
  lensMm: number,
): CameraTransform {
  const cutEase = easeOutExpo(Math.min(1, framesSinceCut / 7));
  const drift = easeInOutCubic(beatProgress);
  const lensBoost = lensMm >= 70 ? 1.08 : lensMm <= 26 ? 0.96 : 1.0;

  let targetZoom = 1.0 * lensBoost;
  let panX = 0;
  let panY = 0;
  let rotRad = 0;

  switch (mode) {
    case 'wide':
      targetZoom = (0.98 + drift * 0.04) * lensBoost;
      panX = (drift - 0.5) * 0.02;
      panY = 0;
      break;
    case 'close_left':
      targetZoom = 1.18 + drift * 0.05;
      panX = 0.08;
      panY = 0.02;
      break;
    case 'close_right':
      targetZoom = 1.18 + drift * 0.05;
      panX = -0.08;
      panY = 0.02;
      break;
    case 'close_center':
      targetZoom = 1.18 + drift * 0.06;
      panX = 0;
      panY = 0.03;
      break;
    case 'dutch_shock':
      targetZoom = 1.15 + drift * 0.06;
      panX = Math.sin(t * 18) * (framesSinceCut < 6 ? 0.012 : 0.002);
      panY = 0.01 + Math.cos(t * 16) * (framesSinceCut < 6 ? 0.009 : 0.001);
      rotRad = -0.045 + Math.sin(beatProgress * Math.PI) * 0.012;
      break;
    case 'low_heroic':
      targetZoom = 1.12 + drift * 0.05;
      panY = -0.03 + drift * 0.02;
      break;
    case 'high_overview':
      targetZoom = 0.97 + drift * 0.05;
      panY = 0.02;
      rotRad = 0.02;
      break;
    case 'pan_lr':
      targetZoom = 1.09;
      panX = 0.07 - drift * 0.14;
      panY = 0.01;
      break;
    case 'ots_left':
      targetZoom = 1.13 + drift * 0.04;
      panX = -0.05;
      panY = 0.02;
      break;
    case 'ots_right':
      targetZoom = 1.13 + drift * 0.04;
      panX = 0.05;
      panY = 0.02;
      break;
    case 'macro_prop':
      targetZoom = 1.18 + drift * 0.05;
      panY = 0.05;
      break;
  }

  // Punchy camera settle bounce right after a cut
  const punch = framesSinceCut < 6 ? (1 - cutEase) * 0.12 : 0;
  const flashAlpha = framesSinceCut < 2 ? 0.35 * (1 - framesSinceCut / 2) : 0;
  const speedLineAlpha = framesSinceCut < 6 ? (1 - cutEase) * 0.55 : 0;

  return {
    zoom: targetZoom + punch,
    panX,
    panY,
    rotRad,
    parallaxX: panX * 0.45,
    flashAlpha,
    speedLineAlpha,
  };
}

/**
 * Squash-and-stretch impulse on beat cuts / expression swaps (ToonCrafter + Anime.js).
 */
export function getSquashStretch(framesSinceCut: number): { sx: number; sy: number } {
  if (framesSinceCut >= 10) return { sx: 1, sy: 1 };
  const p = framesSinceCut / 10;
  const wave = Math.sin(p * Math.PI * 2.2) * (1 - p) * 0.16;
  return { sx: 1 + wave, sy: 1 - wave };
}

/**
 * Deterministic blink cycle (~every 3.1s, 3 frames closed).
 */
export function isBlinking(frame: number, fps: number, seedOffset = 0): boolean {
  const period = Math.round(fps * 3.1);
  const f = (frame + Math.round(seedOffset * 37)) % period;
  return f >= period - 3;
}

/**
 * Lip-sync mouth openness (0..1) driven directly by faster-whisper word timestamps.
 */
export function getMouthOpenness(
  words: WordTiming[],
  currentTimeSec: number,
  isActiveSpeaker: boolean,
): number {
  if (!isActiveSpeaker) return 0;
  if (!Array.isArray(words) || words.length === 0) {
    // Smooth fallback cadence when timestamps are absent
    return Math.max(0, Math.sin(currentTimeSec * 15)) * 0.7;
  }
  const active = words.find((w) => currentTimeSec >= w.start && currentTimeSec <= w.end);
  if (!active) return 0;
  const dur = Math.max(0.08, active.end - active.start);
  const u = (currentTimeSec - active.start) / dur;
  return Math.sin(u * Math.PI) * (0.55 + 0.45 * Math.abs(Math.sin(currentTimeSec * 22)));
}
