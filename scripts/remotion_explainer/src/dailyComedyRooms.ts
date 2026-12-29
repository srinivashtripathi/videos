import type { CutawaySpec } from './CutawayStage';

export interface ComedyBeat {
  beat_idx: number;
  line_text: string;
  start_frac: number;
  end_frac: number;
  duration_sec?: number;
  room: string;
  lighting: string;
  prop: string;
  props_in_scene?: string[];
  action: string;
  mood_left: string;
  mood_right: string;
  camera_mode: string;
  sfx: string;
  has_second_char: boolean;
  speaker: 'left' | 'right';
  gaze_target?: string;
  speech_text: string;
  reaction_tag: string;
  left_accessories?: string[];
  right_accessories?: string[];
  left_color?: string;
  right_color?: string;
  left_tie?: string | null;
  right_tie?: string | null;
  display_text?: string;
  speaker_id?: string;
  listener_id?: string;
  speaker_mood?: string;
  listener_mood?: string;
  action_choreography?: string;
  exact_props?: string[];
  silhouette?: boolean;
  beat_role?: string;
  pause_after_sec?: number;
  cutaway?: CutawaySpec | null;
}

export interface SkillTokens {
  enable_smear_frames?: boolean;
  enable_speed_lines?: boolean;
  enable_cel_shading?: boolean;
  line_boil_fps?: number;
  quarantined_token_sources?: string[];
}

export interface ComedyBlueprint {
  source: string;
  music_mood: string;
  niche_pack?: string;
  lang?: string;
  primary_room: string;
  primary_prop: string;
  props_in_scene?: string[];
  is_first_scene?: boolean;
  is_last_scene?: boolean;
  scene_index?: number;
  total_scenes?: number;
  skill_tokens?: SkillTokens;
  beats: ComedyBeat[];
}

const INK = '#111111';

function rrect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

/**
 * Clean, bright minimalist 2D FlipaClip backgrounds inspired by @ricoanimations0:
 * pure white / soft cream / clean pastel paper walls with bold, simple black-ink
 * architectural outlines — zero dark neon clutter, zero floating dust motes, zero HUD noise.
 */
export function drawDailyRoom(
  ctx: CanvasRenderingContext2D,
  room: string,
  lighting: string,
  w: number,
  h: number,
  floorY: number,
  t: number,
  _px: number,
) {
  const ox = -120;
  const oy = -120;
  const fw = w + 240;
  const fh = h + 240;

  // Bright, airy FlipaClip paper palettes (always high-contrast against bold black ink)
  const palettes: Record<string, { wall: string; floor: string; accent: string }> = {
    bedroom_morning: { wall: '#FFFDF7', floor: '#F3ECE0', accent: '#E2E8F0' },
    laundry_bedroom: { wall: '#FAF8FF', floor: '#EFEAF6', accent: '#DDD6FE' },
    kitchen_chaos: { wall: '#FFF5E4', floor: '#E8D5BC', accent: '#D8C2A6' },
    bathroom_mirror: { wall: '#E3F2FA', floor: '#C8DFEC', accent: '#9CCBE4' },
    bus_stop_rain: { wall: '#D4E0EC', floor: '#94A3B8', accent: '#64748B' },
    street_sidewalk: { wall: '#DCEBFF', floor: '#CBD5E1', accent: '#94A3B8' },
    living_room_couch: { wall: '#F7EFE0', floor: '#DECBB2', accent: '#C6B092' },
    grocery_store: { wall: '#EBF2F7', floor: '#D1DCE6', accent: '#94A3B8' },
    office_cubicle: { wall: '#F9FBFD', floor: '#EAEEF3', accent: '#CBD5E1' },
    elevator_interior: { wall: '#F4F6F8', floor: '#E2E6EB', accent: '#CBD5E1' },
    staircase_hall: { wall: '#FFFDF8', floor: '#F1ECE4', accent: '#E2E8F0' },
    coffee_shop: { wall: '#FFF9F0', floor: '#EFE6DA', accent: '#E7D8C5' },
    trading_desk: { wall: '#F8FAFC', floor: '#EAEEF3', accent: '#E2E8F0' },
    bank_counter: { wall: '#F7FCFB', floor: '#E6F0EE', accent: '#CCFBF1' },
    startup_stage: { wall: '#FAFBFF', floor: '#ECEEF8', accent: '#E0E7FF' },
    ancient_colosseum: { wall: '#FFFBF0', floor: '#F3E9D2', accent: '#E7D7B4' },
    royal_throne_room: { wall: '#FFF7F5', floor: '#F3E6E2', accent: '#FDE68A' },
    medieval_gate: { wall: '#F7F9FB', floor: '#E4E9EE', accent: '#CBD5E1' },
    observatory_hill: { wall: '#F5FBFF', floor: '#ECF5E1', accent: '#D9F99D' },
    server_room: { wall: '#F5F7FB', floor: '#E5E9F0', accent: '#DBEAFE' },
  };
  const pal = palettes[room] || palettes.living_room_couch;

  // Clean paper background + subtle warm edge floor
  ctx.fillStyle = pal.wall;
  ctx.fillRect(ox, oy, fw, fh);
  ctx.fillStyle = pal.floor;
  ctx.fillRect(ox, floorY, fw, h + 160 - floorY);

  // Subtle vertical paper-corner line for minimalist room depth
  ctx.strokeStyle = 'rgba(17, 17, 17, 0.14)';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(w * 0.1, oy);
  ctx.lineTo(w * 0.1, floorY);
  ctx.moveTo(w * 0.9, oy);
  ctx.lineTo(w * 0.9, floorY);
  ctx.stroke();

  // Crisp hand-drawn floor horizon line
  ctx.strokeStyle = INK;
  ctx.lineWidth = 5;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(ox, floorY);
  ctx.lineTo(w + 120, floorY);
  ctx.stroke();

  // Minimalist, bold-ink scene cues (easy to read in 0.2s, NEVER competing with character faces!)
  ctx.strokeStyle = INK;
  ctx.lineWidth = 4;

  if (room === 'bedroom_morning' || room === 'laundry_bedroom') {
    // Simple window outline
    ctx.fillStyle = '#E0F2FE';
    rrect(ctx, w * 0.14, h * 0.22, 118, 128, 6);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(w * 0.14 + 59, h * 0.22);
    ctx.lineTo(w * 0.14 + 59, h * 0.22 + 128);
    ctx.moveTo(w * 0.14, h * 0.22 + 64);
    ctx.lineTo(w * 0.14 + 118, h * 0.22 + 64);
    ctx.stroke();
    // Minimalist bed outline behind actors
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.54, floorY - 70, 190, 70, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = pal.accent;
    rrect(ctx, w * 0.62, floorY - 64, 152, 54, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.55, floorY - 78, 56, 22, 10);
    ctx.fill();
    ctx.stroke();
  } else if (room === 'kitchen_chaos') {
    // Simple counter + toaster
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(w * 0.08, floorY - 82, w * 0.84, 82);
    ctx.strokeRect(w * 0.08, floorY - 82, w * 0.84, 82);
    ctx.fillStyle = '#E2E8F0';
    rrect(ctx, w * 0.44, floorY - 118, 60, 36, 6);
    ctx.fill();
    ctx.stroke();
    // Simple round wall clock
    ctx.fillStyle = '#FFFFFF';
    ctx.beginPath();
    ctx.arc(w * 0.8, h * 0.23, 30, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(w * 0.8, h * 0.23);
    ctx.lineTo(w * 0.8, h * 0.23 - 18);
    ctx.moveTo(w * 0.8, h * 0.23);
    ctx.lineTo(w * 0.8 + 14, h * 0.23 + 4);
    ctx.stroke();
  } else if (room === 'bus_stop_rain') {
    // Minimalist bus stop pole + shelter bar
    ctx.beginPath();
    ctx.moveTo(w * 0.8, floorY - 220);
    ctx.lineTo(w * 0.8, floorY);
    ctx.stroke();
    ctx.fillStyle = '#FFE135';
    rrect(ctx, w * 0.74, floorY - 245, 62, 36, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = INK;
    ctx.font = '900 14px "Inter", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('BUS', w * 0.74 + 31, floorY - 222);
    // Clean diagonal rain lines
    ctx.strokeStyle = 'rgba(30, 41, 59, 0.22)';
    ctx.lineWidth = 2.4;
    for (let i = 0; i < 24; i++) {
      const rx = ((i * 67 - t * 90) % (w + 100) + (w + 100)) % (w + 100) - 50;
      const ry = ((i * 113 + t * 520) % (heightOr(h) + 80)) - 40;
      ctx.beginPath();
      ctx.moveTo(rx, ry);
      ctx.lineTo(rx - 8, ry + 26);
      ctx.stroke();
    }
  } else if (room === 'trading_desk') {
    // Clean whiteboard-style stock chart behind actors (crisp line crash!)
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.14, h * 0.2, w * 0.72, 148, 10);
    ctx.fill();
    ctx.stroke();
    ctx.strokeStyle = '#E2E8F0';
    ctx.lineWidth = 2;
    for (let g = 1; g <= 3; g++) {
      ctx.beginPath();
      ctx.moveTo(w * 0.18, h * 0.2 + g * 36);
      ctx.lineTo(w * 0.82, h * 0.2 + g * 36);
      ctx.stroke();
    }
    // Bold crashing red arrow chart
    ctx.strokeStyle = '#EF4444';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(w * 0.2, h * 0.2 + 44);
    ctx.lineTo(w * 0.36, h * 0.2 + 30);
    ctx.lineTo(w * 0.48, h * 0.2 + 64);
    ctx.lineTo(w * 0.62, h * 0.2 + 48);
    ctx.lineTo(w * 0.79, h * 0.2 + 124);
    ctx.stroke();
    // Minimal desk line
    ctx.strokeStyle = INK;
    ctx.lineWidth = 4;
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(w * 0.1, floorY - 62, w * 0.8, 14);
    ctx.strokeRect(w * 0.1, floorY - 62, w * 0.8, 14);
  } else if (room === 'bank_counter') {
    // Clean teller desk + simple "BANK" sign
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.32, h * 0.21, w * 0.36, 48, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = INK;
    ctx.font = '900 22px "Inter", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('BANK', w * 0.5, h * 0.21 + 32);
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(w * 0.08, floorY - 92, w * 0.84, 92);
    ctx.strokeRect(w * 0.08, floorY - 92, w * 0.84, 92);
  } else if (room === 'startup_stage') {
    // Clean keynote whiteboard screen (no dark neon box!)
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.12, h * 0.2, w * 0.76, 142, 10);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = INK;
    ctx.font = '900 26px "Inter", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('PITCH DECK', w * 0.5, h * 0.2 + 80);
    // Clean podium
    ctx.fillStyle = pal.accent;
    ctx.fillRect(w * 0.12, floorY - 78, 68, 78);
    ctx.strokeRect(w * 0.12, floorY - 78, 68, 78);
  } else if (room === 'server_room') {
    // Clean minimalist server towers with blinking red/green dots
    for (const rx of [w * 0.08, w * 0.76]) {
      ctx.fillStyle = '#F8FAFC';
      rrect(ctx, rx, floorY - 230, 76, 230, 6);
      ctx.fill();
      ctx.stroke();
      for (let b = 0; b < 5; b++) {
        ctx.fillStyle = Math.sin(t * 9 + b * 2) > 0.15 ? '#EF4444' : '#22C55E';
        ctx.beginPath();
        ctx.arc(rx + 20, floorY - 200 + b * 40, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(rx + 36, floorY - 200 + b * 40);
        ctx.lineTo(rx + 64, floorY - 200 + b * 40);
        ctx.stroke();
      }
    }
  } else if (room === 'ancient_colosseum' || room === 'royal_throne_room' || room === 'medieval_gate') {
    // Minimalist stone arches / simple throne silhouette
    if (room === 'royal_throne_room') {
      ctx.fillStyle = '#FFE135';
      rrect(ctx, w * 0.66, floorY - 160, 102, 160, 14);
      ctx.fill();
      ctx.stroke();
    } else if (room === 'medieval_gate') {
      ctx.fillStyle = '#E2E8F0';
      ctx.beginPath();
      ctx.arc(w * 0.5, floorY - 120, 118, Math.PI, 0);
      ctx.lineTo(w * 0.5 + 118, floorY);
      ctx.lineTo(w * 0.5 - 118, floorY);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else {
      for (let a = 0; a < 3; a++) {
        const ax = w * 0.12 + a * (w * 0.27);
        ctx.fillStyle = '#FFFFFF';
        ctx.beginPath();
        ctx.arc(ax + 40, floorY - 120, 36, Math.PI, 0);
        ctx.lineTo(ax + 76, floorY);
        ctx.lineTo(ax + 4, floorY);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
    }
  } else if (room === 'observatory_hill') {
    ctx.fillStyle = '#FFE135';
    ctx.beginPath();
    ctx.arc(w * 0.8, h * 0.2, 34, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#DCFCE7';
    ctx.beginPath();
    ctx.ellipse(w * 0.5, floorY + 28, w * 0.78, 92, 0, Math.PI, 0);
    ctx.fill();
    ctx.stroke();
  } else if (room === 'office_cubicle') {
    // Simple office desk + computer monitor outline
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(w * 0.09, floorY - 68, w * 0.82, 16);
    ctx.strokeRect(w * 0.09, floorY - 68, w * 0.82, 16);
    ctx.fillRect(w * 0.13, floorY - 52, 12, 52);
    ctx.fillRect(w * 0.83, floorY - 52, 12, 52);
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.43, floorY - 122, 74, 48, 5);
    ctx.fill();
    ctx.stroke();
  } else {
    // Clean minimalist couch/wall frame for living room / coffee shop / misc
    ctx.fillStyle = '#FFFFFF';
    rrect(ctx, w * 0.24, floorY - 78, w * 0.52, 56, 14);
    ctx.fill();
    ctx.stroke();
    rrect(ctx, w * 0.22, floorY - 36, w * 0.56, 36, 10);
    ctx.fill();
    ctx.stroke();
  }

  // Silence hint only if mood is awkward night_blue (keep crisp light look)
  if (lighting === 'night_blue') {
    ctx.fillStyle = 'rgba(15, 23, 42, 0.06)';
    ctx.fillRect(ox, oy, fw, fh);
  }
}

function heightOr(h: number) {
  return Math.max(100, h);
}

/** Intentionally minimal for Rico-style clean FlipaClip clarity — no cluttered foreground occluders or dust motes. */
export function drawDailyRoomForeground(
  _ctx: CanvasRenderingContext2D,
  _room: string,
  _lighting: string,
  _w: number,
  _h: number,
  _floorY: number,
  _t: number,
  _px: number,
  _propPos?: { x: number; y: number },
  _propName?: string,
) {
  // Clean open frame like @ricoanimations0!
}

/** Draws bold black-ink minimalist FlipaClip props centered at (0,0). */
export function drawPhysicsProp(ctx: CanvasRenderingContext2D, prop: string) {
  ctx.save();
  ctx.strokeStyle = INK;
  ctx.lineWidth = 4;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  switch (prop) {
    case 'phone': {
      ctx.fillStyle = '#1E293B';
      rrect(ctx, -16, -26, 32, 52, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#E0F2FE';
      rrect(ctx, -11, -20, 22, 36, 3);
      ctx.fill();
      break;
    }
    case 'toast': {
      ctx.fillStyle = '#F59E0B';
      rrect(ctx, -22, -18, 44, 34, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#FEF3C7';
      rrect(ctx, -16, -12, 32, 22, 5);
      ctx.fill();
      break;
    }
    case 'coffee_mug': {
      ctx.fillStyle = '#FFFFFF';
      rrect(ctx, -16, -18, 32, 34, 6);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(17, 0, 8, -Math.PI / 2, Math.PI / 2);
      ctx.stroke();
      break;
    }
    case 'alarm_clock': {
      ctx.fillStyle = '#EF4444';
      ctx.beginPath();
      ctx.arc(0, 0, 23, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(0, 0); ctx.lineTo(0, -11);
      ctx.moveTo(0, 0); ctx.lineTo(8, 3);
      ctx.stroke();
      break;
    }
    case 'wallet': {
      ctx.fillStyle = '#92400E';
      rrect(ctx, -22, -14, 44, 28, 5);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#22C55E';
      ctx.fillRect(-10, -20, 20, 9);
      ctx.strokeRect(-10, -20, 20, 9);
      break;
    }
    case 'credit_card': {
      ctx.fillStyle = '#0D9488';
      rrect(ctx, -24, -15, 48, 30, 5);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#FFE135';
      ctx.fillRect(-16, -4, 11, 8);
      break;
    }
    case 'chart_monitor': {
      ctx.fillStyle = '#FFFFFF';
      rrect(ctx, -30, -22, 60, 40, 6);
      ctx.fill();
      ctx.stroke();
      ctx.strokeStyle = '#EF4444';
      ctx.lineWidth = 4.5;
      ctx.beginPath();
      ctx.moveTo(-20, -12);
      ctx.lineTo(-4, -2);
      ctx.lineTo(8, -8);
      ctx.lineTo(20, 12);
      ctx.stroke();
      break;
    }
    case 'briefcase': {
      ctx.fillStyle = '#78350F';
      rrect(ctx, -25, -16, 50, 34, 6);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, -16, 9, Math.PI, 0);
      ctx.stroke();
      ctx.fillStyle = '#FFE135';
      ctx.fillRect(-5, -2, 10, 7);
      break;
    }
    case 'laptop': {
      ctx.fillStyle = '#FFFFFF';
      rrect(ctx, -28, -19, 56, 34, 5);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#DBEAFE';
      ctx.fillRect(-22, -13, 44, 22);
      break;
    }
    case 'server_rack': {
      ctx.fillStyle = '#F8FAFC';
      rrect(ctx, -21, -28, 42, 56, 5);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#EF4444';
      ctx.beginPath();
      ctx.arc(-8, -14, 4, 0, Math.PI * 2);
      ctx.arc(-8, 0, 4, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case 'fire_extinguisher': {
      ctx.fillStyle = '#EF4444';
      rrect(ctx, -12, -19, 24, 42, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = INK;
      ctx.fillRect(-6, -27, 12, 8);
      break;
    }
    case 'crown': {
      ctx.fillStyle = '#FFE135';
      ctx.beginPath();
      ctx.moveTo(-22, 12); ctx.lineTo(-22, -10); ctx.lineTo(-8, 2);
      ctx.lineTo(0, -16); ctx.lineTo(8, 2); ctx.lineTo(22, -10); ctx.lineTo(22, 12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'scroll': {
      ctx.fillStyle = '#FEF3C7';
      rrect(ctx, -24, -10, 48, 20, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#EF4444';
      ctx.beginPath();
      ctx.arc(0, 0, 4.5, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case 'wooden_horse': {
      ctx.fillStyle = '#B45309';
      rrect(ctx, -22, -10, 44, 24, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillRect(-18, 14, 8, 14);
      ctx.fillRect(10, 14, 8, 14);
      break;
    }
    case 'spear': {
      ctx.strokeStyle = '#78350F';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-30, 0); ctx.lineTo(18, 0);
      ctx.stroke();
      ctx.fillStyle = '#CBD5E1';
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(16, -8); ctx.lineTo(34, 0); ctx.lineTo(16, 8);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'stick': {
      ctx.strokeStyle = '#92400E';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(-30, 4); ctx.lineTo(30, -4);
      ctx.stroke();
      break;
    }
    case 'coin_pouch':
    case 'coin': {
      ctx.fillStyle = '#FFE135';
      ctx.beginPath();
      ctx.arc(0, 0, 18, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = INK;
      ctx.font = '900 18px "Inter", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('$', 0, 1);
      break;
    }
    case 'umbrella': {
      ctx.beginPath();
      ctx.moveTo(0, -32); ctx.lineTo(0, 22);
      ctx.arc(-6, 22, 6, 0, Math.PI);
      ctx.stroke();
      ctx.fillStyle = '#EF4444';
      ctx.beginPath();
      ctx.arc(0, -6, 28, Math.PI, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'grocery_bag': {
      ctx.fillStyle = '#FEF3C7';
      ctx.beginPath();
      ctx.moveTo(-22, -16); ctx.lineTo(22, -16);
      ctx.lineTo(26, 22); ctx.lineTo(-26, 22);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'banana': {
      ctx.fillStyle = '#FFE135';
      ctx.beginPath();
      ctx.moveTo(-26, -12);
      ctx.quadraticCurveTo(-2, 30, 28, -4);
      ctx.quadraticCurveTo(4, 10, -26, -12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'bowl': {
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath();
      ctx.arc(0, -4, 24, 0, Math.PI);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'paper': {
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(-17, -21, 34, 42);
      ctx.strokeRect(-17, -21, 34, 42);
      ctx.strokeStyle = '#64748B';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(-10, -10); ctx.lineTo(10, -10);
      ctx.moveTo(-10, 0); ctx.lineTo(10, 0);
      ctx.moveTo(-10, 10); ctx.lineTo(4, 10);
      ctx.stroke();
      break;
    }
    case 'usb_cable': {
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-22, 10);
      ctx.bezierCurveTo(-6, -22, 8, 22, 22, -8);
      ctx.stroke();
      break;
    }
    case 'sock': {
      ctx.fillStyle = '#E2E8F0';
      ctx.beginPath();
      ctx.moveTo(-8, -20); ctx.lineTo(8, -20); ctx.lineTo(8, 6);
      ctx.lineTo(24, 14); ctx.lineTo(16, 24); ctx.lineTo(-8, 12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    default: {
      ctx.fillStyle = '#FDE68A';
      ctx.fillRect(-18, -14, 36, 28);
      ctx.strokeRect(-18, -14, 36, 28);
    }
  }
  ctx.restore();
}
