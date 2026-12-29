export interface ComedyBeat {
  beat_idx: number;
  line_text: string;
  start_frac: number;
  end_frac: number;
  room: string;
  lighting: string;
  prop: string;
  action: string;
  mood_left: string;
  mood_right: string;
  camera_mode: string;
  sfx: string;
  has_second_char: boolean;
  speaker: 'left' | 'right';
  speech_text: string;
  reaction_tag: string;
}

export interface ComedyBlueprint {
  source: string;
  music_mood: string;
  primary_room: string;
  primary_prop: string;
  is_first_scene?: boolean;
  is_last_scene?: boolean;
  scene_index?: number;
  total_scenes?: number;
  beats: ComedyBeat[];
}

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
 * Draws 12 richly illustrated, sunlit/lit daily-life rooms with Bloodshot 3-point
 * key-light shafts and Krita warm-vs-cool depth separation (zero dark wireframe void!).
 */
export function drawDailyRoom(
  ctx: CanvasRenderingContext2D,
  room: string,
  lighting: string,
  w: number,
  h: number,
  floorY: number,
  t: number,
  px: number,
) {
  const ox = -120;
  const oy = -120;
  const fw = w + 240;
  const fh = h + 240;

  // Room palettes with strong warm-vs-cool foreground/background separation
  const roomColors: Record<string, { wall1: string; wall2: string; floor: string; trim: string }> = {
    bedroom_morning: { wall1: '#fef3c7', wall2: '#fde68a', floor: '#b08968', trim: '#7f5539' },
    laundry_bedroom: { wall1: '#ede9fe', wall2: '#ddd6fe', floor: '#c4a484', trim: '#6d28d9' },
    kitchen_chaos: { wall1: '#ffedd5', wall2: '#fed7aa', floor: '#cbd5e1', trim: '#94a3b8' },
    bathroom_mirror: { wall1: '#e0f2fe', wall2: '#bae6fd', floor: '#94a3b8', trim: '#0284c7' },
    bus_stop_rain: { wall1: '#52657c', wall2: '#8ea4bd', floor: '#94a3b8', trim: '#334155' },
    street_sidewalk: { wall1: '#58b1e6', wall2: '#cce8f8', floor: '#cbd5e1', trim: '#64748b' },
    living_room_couch: { wall1: '#f5f0e6', wall2: '#e6dcc8', floor: '#a87c4f', trim: '#6e4e30' },
    grocery_store: { wall1: '#ecfeff', wall2: '#cffafe', floor: '#e2e8f0', trim: '#0e7490' },
    office_cubicle: { wall1: '#e5eef5', wall2: '#dbe4ee', floor: '#b09572', trim: '#64748b' },
    elevator_interior: { wall1: '#cbd5e1', wall2: '#94a3b8', floor: '#475569', trim: '#1e293b' },
    staircase_hall: { wall1: '#fef9c3', wall2: '#e2e8f0', floor: '#b59268', trim: '#64748b' },
    coffee_shop: { wall1: '#f3e2c7', wall2: '#e0c097', floor: '#7f5539', trim: '#4a2e1a' },
  };
  const rc = roomColors[room] || roomColors.living_room_couch;

  // Apply night/cozy lighting tint
  const isNight = lighting === 'night_blue';
  const wallGrad = ctx.createLinearGradient(0, oy, 0, floorY);
  wallGrad.addColorStop(0, isNight ? '#1e293b' : rc.wall1);
  wallGrad.addColorStop(1, isNight ? '#334155' : rc.wall2);
  ctx.fillStyle = wallGrad;
  ctx.fillRect(ox, oy, fw, fh);

  // Floor plane + crisp baseboard trim + subtle perspective lines
  ctx.fillStyle = isNight ? '#3f342a' : rc.floor;
  ctx.fillRect(ox, floorY, fw, h + 140 - floorY);
  ctx.fillStyle = isNight ? '#1e293b' : rc.trim;
  ctx.fillRect(ox, floorY - 12, fw, 14);
  ctx.strokeStyle = 'rgba(15, 23, 42, 0.14)';
  ctx.lineWidth = 1.6;
  for (let i = -6; i <= 6; i++) {
    ctx.beginPath();
    ctx.moveTo(w * 0.5 + i * 52, floorY);
    ctx.lineTo(w * 0.5 + i * 115 - px * 0.15, h + 120);
    ctx.stroke();
  }

  // Room-specific hero furniture & details (behind actors)
  ctx.lineWidth = 3;
  ctx.strokeStyle = '#1e293b';

  if (room === 'bedroom_morning' || room === 'laundry_bedroom') {
    // Hanging ceiling pendant lamp (fills upper space cleanly)
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(w * 0.78, oy);
    ctx.lineTo(w * 0.78, h * 0.14);
    ctx.stroke();
    ctx.fillStyle = '#fef08a';
    ctx.beginPath();
    ctx.moveTo(w * 0.7, h * 0.19);
    ctx.lineTo(w * 0.86, h * 0.19);
    ctx.lineTo(w * 0.82, h * 0.14);
    ctx.lineTo(w * 0.74, h * 0.14);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    // Framed poster on right wall
    ctx.fillStyle = '#fef9c3';
    rrect(ctx, w * 0.64, h * 0.25, 118, 92, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fb7185';
    ctx.beginPath();
    ctx.arc(w * 0.64 + 59, h * 0.25 + 46, 24, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 3;
    // Window with mullions, curtains & sunlight/moon (lowered slightly below speech bubble)
    ctx.fillStyle = isNight ? '#0f172a' : '#7dd3fc';
    rrect(ctx, w * 0.08 - px * 0.18, h * 0.26, 132, 132, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fef08a';
    ctx.beginPath();
    ctx.arc(w * 0.16 - px * 0.18, h * 0.305, isNight ? 17 : 21, 0, Math.PI * 2);
    ctx.fill();
    // Window crossbars
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(w * 0.08 - px * 0.18 + 66, h * 0.26);
    ctx.lineTo(w * 0.08 - px * 0.18 + 66, h * 0.26 + 132);
    ctx.moveTo(w * 0.08 - px * 0.18, h * 0.26 + 66);
    ctx.lineTo(w * 0.08 - px * 0.18 + 132, h * 0.26 + 66);
    ctx.stroke();
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 3;
    // Cozy bed frame + tall headboard + pillow + folded blanket
    ctx.fillStyle = '#7f5539';
    rrect(ctx, w * 0.56, floorY - 126, 22, 126, 5);
    ctx.fill();
    ctx.stroke();
    rrect(ctx, w * 0.56, floorY - 82, 228, 84, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    rrect(ctx, w * 0.6, floorY - 84, 68, 28, 12);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = room === 'laundry_bedroom' ? '#8b5cf6' : '#3b82f6';
    rrect(ctx, w * 0.65, floorY - 72, 174, 58, 12);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,0.28)';
    ctx.fillRect(w * 0.66, floorY - 70, 160, 10);
    // Nightstand + digital clock positioned cleanly to the FAR LEFT (zero leg overlap!)
    ctx.fillStyle = '#9c6644';
    rrect(ctx, w * 0.09, floorY - 72, 74, 72, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#7f5539';
    ctx.fillRect(w * 0.11, floorY - 46, 54, 4);
    ctx.fillStyle = '#0f172a';
    rrect(ctx, w * 0.105, floorY - 98, 56, 26, 5);
    ctx.fill();
    ctx.fillStyle = '#ef4444';
    ctx.font = '900 13px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(Math.sin(t * 4) > 0 ? '07:00' : '08:52', w * 0.105 + 28, floorY - 80);
  } else if (room === 'kitchen_chaos') {
    // Upper wall cabinets + brass knobs (fills upper wall richly)
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 3;
    for (let c = 0; c < 3; c++) {
      const cx = w * 0.04 + c * 118;
      ctx.fillStyle = '#fef3c7';
      rrect(ctx, cx, h * 0.23, 106, 118, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#b45309';
      ctx.beginPath();
      ctx.arc(cx + 86, h * 0.23 + 88, 5, 0, Math.PI * 2);
      ctx.fill();
    }
    // Round kitchen wall clock on upper right
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(w * 0.82, h * 0.28, 34, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(w * 0.82, h * 0.28);
    ctx.lineTo(w * 0.82 + Math.cos(t * 2) * 22, h * 0.28 + Math.sin(t * 2) * 22);
    ctx.moveTo(w * 0.82, h * 0.28);
    ctx.lineTo(w * 0.82, h * 0.28 - 16);
    ctx.stroke();
    // Hanging utensils bar under cabinets
    ctx.strokeStyle = '#475569';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(w * 0.08, h * 0.4);
    ctx.lineTo(w * 0.48, h * 0.4);
    ctx.stroke();
    for (let u = 0; u < 3; u++) {
      const ux = w * 0.14 + u * 54;
      ctx.fillStyle = '#64748b';
      ctx.fillRect(ux - 3, h * 0.4, 6, 36);
      ctx.beginPath();
      ctx.arc(ux, h * 0.4 + 42, u === 0 ? 13 : 8, 0, Math.PI * 2);
      ctx.fill();
    }
    // Backsplash tiles
    ctx.strokeStyle = 'rgba(154, 52, 18, 0.16)';
    ctx.lineWidth = 1.5;
    for (let y = h * 0.37; y < floorY - 75; y += 30) {
      ctx.beginPath();
      ctx.moveTo(ox, y);
      ctx.lineTo(w + 140, y);
      ctx.stroke();
    }
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 3;
    // Fridge with handles
    ctx.fillStyle = '#e2e8f0';
    rrect(ctx, w * 0.72, floorY - 256, 128, 256, 10);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(w * 0.72, floorY - 156);
    ctx.lineTo(w * 0.72 + 128, floorY - 156);
    ctx.stroke();
    ctx.fillStyle = '#94a3b8';
    ctx.fillRect(w * 0.74, floorY - 210, 8, 38);
    ctx.fillRect(w * 0.74, floorY - 134, 8, 52);
    // Counter + toaster + microwave
    ctx.fillStyle = '#b08968';
    ctx.fillRect(w * 0.04, floorY - 88, w * 0.65, 88);
    ctx.strokeRect(w * 0.04, floorY - 88, w * 0.65, 88);
    ctx.fillStyle = '#475569';
    rrect(ctx, w * 0.08, floorY - 138, 96, 50, 6);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#38bdf8';
    ctx.fillRect(w * 0.095, floorY - 128, 54, 30);
    // Toaster
    ctx.fillStyle = '#cbd5e1';
    rrect(ctx, w * 0.44, floorY - 122, 58, 34, 6);
    ctx.fill();
    ctx.stroke();
  } else if (room === 'bathroom_mirror') {
    // Mirror + sink + shower curtain
    ctx.fillStyle = '#e0f2fe';
    rrect(ctx, w * 0.14, h * 0.25, 132, 118, 12);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,0.55)';
    ctx.fillRect(w * 0.17, h * 0.27, 22, 92);
    // Shower stall
    ctx.fillStyle = '#bae6fd';
    ctx.fillRect(w * 0.64, h * 0.24, 150, floorY - h * 0.24);
    ctx.strokeRect(w * 0.64, h * 0.24, 150, floorY - h * 0.24);
    // Steam puff
    ctx.fillStyle = 'rgba(255,255,255,0.45)';
    for (let i = 0; i < 4; i++) {
      ctx.beginPath();
      ctx.arc(w * 0.72 + Math.sin(t * 2 + i) * 18, floorY - 140 - ((t * 32 + i * 45) % 120), 22, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (room === 'bus_stop_rain' || room === 'street_sidewalk') {
    // Clouds drifting across upper sky
    ctx.fillStyle = room === 'bus_stop_rain' ? '#475569' : 'rgba(255,255,255,0.88)';
    for (let c = 0; c < 3; c++) {
      const cx = ((c * 210 + t * (room === 'bus_stop_rain' ? 18 : 12)) % (w + 180)) - 90;
      const cy = h * 0.22 + (c % 2) * 38;
      ctx.beginPath();
      ctx.arc(cx, cy, 34, 0, Math.PI * 2);
      ctx.arc(cx + 30, cy - 10, 40, 0, Math.PI * 2);
      ctx.arc(cx + 66, cy, 32, 0, Math.PI * 2);
      ctx.fill();
    }
    // Taller city skyline parallax + lit windows
    ctx.fillStyle = room === 'bus_stop_rain' ? '#475569' : '#93c5fd';
    for (let i = 0; i < 6; i++) {
      const bx = i * 102 - 20 - px * 0.25;
      const bh = 190 + (i % 3) * 62;
      ctx.fillRect(bx, floorY - bh, 86, bh);
      ctx.fillStyle = room === 'bus_stop_rain' ? 'rgba(254,240,138,0.32)' : 'rgba(255,255,255,0.45)';
      for (let wy = floorY - bh + 20; wy < floorY - 40; wy += 32) {
        ctx.fillRect(bx + 14, wy, 14, 18);
        ctx.fillRect(bx + 48, wy, 14, 18);
      }
      ctx.fillStyle = room === 'bus_stop_rain' ? '#475569' : '#93c5fd';
    }
    if (room === 'street_sidewalk') {
      ctx.fillStyle = '#fde047';
      ctx.beginPath();
      ctx.arc(w * 0.82 - px * 0.2, h * 0.22, 34, 0, Math.PI * 2);
      ctx.fill();
    } else {
      // Glowing streetlamp
      ctx.fillStyle = '#1e293b';
      ctx.fillRect(w * 0.84, floorY - 320, 10, 320);
      ctx.fillRect(w * 0.72, floorY - 324, 74, 10);
      const lampG = ctx.createRadialGradient(w * 0.73, floorY - 310, 8, w * 0.73, floorY - 310, 110);
      lampG.addColorStop(0, 'rgba(254,240,138,0.55)');
      lampG.addColorStop(1, 'rgba(254,240,138,0)');
      ctx.fillStyle = lampG;
      ctx.beginPath();
      ctx.arc(w * 0.73, floorY - 310, 110, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.arc(w * 0.73, floorY - 310, 11, 0, Math.PI * 2);
      ctx.fill();
      // Bus shelter canopy + glass + bench
      ctx.fillStyle = '#334155';
      ctx.fillRect(w * 0.08, floorY - 220, 10, 220);
      ctx.fillRect(w * 0.64, floorY - 220, 10, 220);
      ctx.fillStyle = 'rgba(226,232,240,0.3)';
      ctx.fillRect(w * 0.09, floorY - 206, w * 0.55, 152);
      ctx.fillStyle = '#475569';
      ctx.fillRect(w * 0.04, floorY - 236, w * 0.66, 18);
      // BUS sign badge
      ctx.fillStyle = '#facc15';
      rrect(ctx, w * 0.56, floorY - 278, 52, 34, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#0f172a';
      ctx.font = '900 13px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('BUS', w * 0.56 + 26, floorY - 256);
      // Legged bench
      ctx.fillStyle = '#9c6644';
      ctx.fillRect(w * 0.14, floorY - 62, w * 0.44, 16);
      ctx.strokeRect(w * 0.14, floorY - 62, w * 0.44, 16);
      ctx.fillStyle = '#334155';
      ctx.fillRect(w * 0.17, floorY - 46, 8, 46);
      ctx.fillRect(w * 0.52, floorY - 46, 8, 46);
      // Animated speeding bus driving away across background
      const busX = w * 0.72 + ((t * 155) % (w + 260)) - 130;
      ctx.fillStyle = '#eab308';
      rrect(ctx, busX, floorY - 122, 160, 82, 10);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#bae6fd';
      for (let bw = 0; bw < 3; bw++) {
        ctx.fillRect(busX + 16 + bw * 44, floorY - 108, 34, 28);
      }
      ctx.fillStyle = '#0f172a';
      ctx.beginPath();
      ctx.arc(busX + 34, floorY - 40, 14, 0, Math.PI * 2);
      ctx.arc(busX + 126, floorY - 40, 14, 0, Math.PI * 2);
      ctx.fill();
      // Puddle + expanding raindrop ripple rings
      ctx.fillStyle = 'rgba(125,211,252,0.58)';
      ctx.beginPath();
      ctx.ellipse(w * 0.46, floorY + 14, 78, 13, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = 'rgba(224,242,254,0.85)';
      ctx.lineWidth = 2;
      const rip = (t * 2.2) % 1;
      ctx.beginPath();
      ctx.ellipse(w * 0.46, floorY + 14, 10 + rip * 44, 2 + rip * 8, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
  } else if (room === 'grocery_store') {
    // Hanging ceiling aisle sign + red SALE banner (fills upper space!)
    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(w * 0.28, oy); ctx.lineTo(w * 0.28, h * 0.24);
    ctx.moveTo(w * 0.72, oy); ctx.lineTo(w * 0.72, h * 0.24);
    ctx.stroke();
    ctx.fillStyle = '#0f766e';
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 3;
    rrect(ctx, w * 0.14, h * 0.24, w * 0.72, 62, 10);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#fef08a';
    ctx.font = '900 22px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('AISLE 3 · SELF-CHECKOUT', w * 0.5, h * 0.24 + 39);
    // Stocked supermarket shelves + glowing self-checkout screen
    for (let s = 0; s < 3; s++) {
      const sx = w * 0.04 + s * 116;
      ctx.fillStyle = '#e2e8f0';
      ctx.fillRect(sx, floorY - 246, 96, 246);
      ctx.strokeRect(sx, floorY - 246, 96, 246);
      const colors = ['#ef4444', '#facc15', '#22c55e', '#38bdf8', '#fb923c'];
      for (let r = 0; r < 5; r++) {
        ctx.fillStyle = colors[(s + r) % colors.length];
        ctx.fillRect(sx + 10, floorY - 226 + r * 44, 22, 30);
        ctx.fillStyle = colors[(s + r + 2) % colors.length];
        ctx.fillRect(sx + 38, floorY - 226 + r * 44, 22, 30);
        ctx.fillStyle = colors[(s + r + 4) % colors.length];
        ctx.fillRect(sx + 66, floorY - 226 + r * 44, 20, 30);
      }
    }
    // Red blinking self-checkout kiosk
    ctx.fillStyle = '#334155';
    rrect(ctx, w * 0.72, floorY - 146, 100, 146, 8);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = Math.sin(t * 7) > 0 ? '#ef4444' : '#38bdf8';
    ctx.fillRect(w * 0.74, floorY - 132, 72, 46);
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 11px monospace';
    ctx.fillText(Math.sin(t * 7) > 0 ? 'BEEP!' : 'SCAN', w * 0.74 + 36, floorY - 104);
  } else if (room === 'office_cubicle' || room === 'elevator_interior') {
    if (room === 'elevator_interior') {
      // Metallic sliding elevator doors + glowing floor counter
      ctx.fillStyle = '#64748b';
      ctx.fillRect(w * 0.14, floorY - 290, w * 0.72, 290);
      ctx.strokeRect(w * 0.14, floorY - 290, w * 0.72, 290);
      ctx.beginPath();
      ctx.moveTo(w * 0.5, floorY - 290);
      ctx.lineTo(w * 0.5, floorY);
      ctx.stroke();
      ctx.fillStyle = '#0f172a';
      rrect(ctx, w * 0.38, floorY - 340, w * 0.24, 34, 6);
      ctx.fill();
      ctx.fillStyle = '#fde047';
      ctx.font = '900 18px monospace';
      ctx.textAlign = 'center';
      ctx.fillText(`F${1 + (Math.floor(t * 0.8) % 9)}`, w * 0.5, floorY - 317);
    } else {
      // Window + spinning clock + desk + printer
      ctx.fillStyle = '#7dd3fc';
      rrect(ctx, w * 0.08, h * 0.21, 128, 100, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(w * 0.82, h * 0.24, 30, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(w * 0.82, h * 0.24);
      ctx.lineTo(w * 0.82 + Math.cos(t * 4) * 20, h * 0.24 + Math.sin(t * 4) * 20);
      ctx.stroke();
      // Wooden desk
      ctx.fillStyle = '#b58d61';
      ctx.fillRect(w * 0.08, floorY - 82, w * 0.84, 24);
      ctx.strokeRect(w * 0.08, floorY - 82, w * 0.84, 24);
      ctx.fillRect(w * 0.12, floorY - 58, 14, 58);
      ctx.fillRect(w * 0.84, floorY - 58, 14, 58);
    }
  } else {
    // Cozy living room / coffee shop / staircase hall
    ctx.fillStyle = room === 'coffee_shop' ? '#9c6644' : '#3b82f6';
    rrect(ctx, w * 0.18, floorY - 94, 260, 64, 18);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = room === 'coffee_shop' ? '#7f5539' : '#2563eb';
    rrect(ctx, w * 0.16, floorY - 46, 280, 46, 12);
    ctx.fill();
    ctx.stroke();
    // Floor lamp glow
    ctx.fillStyle = '#1e293b';
    ctx.fillRect(w * 0.82, floorY - 190, 8, 190);
    ctx.fillStyle = '#fef08a';
    ctx.beginPath();
    ctx.moveTo(w * 0.76, floorY - 184);
    ctx.lineTo(w * 0.89, floorY - 184);
    ctx.lineTo(w * 0.86, floorY - 220);
    ctx.lineTo(w * 0.79, floorY - 220);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // Bloodshot-style 3-point diagonal key-light shaft across room
  if (!isNight && room !== 'bus_stop_rain') {
    const shaft = ctx.createLinearGradient(0, 0, w * 0.65, floorY);
    shaft.addColorStop(0, 'rgba(255, 251, 235, 0.28)');
    shaft.addColorStop(1, 'rgba(255, 251, 235, 0)');
    ctx.fillStyle = shaft;
    ctx.beginPath();
    ctx.moveTo(0, oy);
    ctx.lineTo(w * 0.42, oy);
    ctx.lineTo(w * 0.78, floorY);
    ctx.lineTo(w * 0.1, floorY);
    ctx.closePath();
    ctx.fill();
  }
}

/** Draws 14 crisp daily-life physics props centered at (0,0) so gravity/spin rotates them cleanly. */
export function drawPhysicsProp(ctx: CanvasRenderingContext2D, prop: string) {
  ctx.save();
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 3;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  switch (prop) {
    case 'phone': {
      ctx.fillStyle = '#1e293b';
      rrect(ctx, -14, -24, 28, 48, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#7dd3fc';
      rrect(ctx, -10, -19, 20, 34, 3);
      ctx.fill();
      break;
    }
    case 'toast': {
      ctx.fillStyle = '#d97706';
      rrect(ctx, -20, -16, 40, 32, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#fde68a';
      rrect(ctx, -14, -10, 28, 20, 5);
      ctx.fill();
      // Melted butter pat on top
      ctx.fillStyle = '#facc15';
      ctx.fillRect(-7, -14, 14, 6);
      break;
    }
    case 'coffee_mug': {
      ctx.fillStyle = '#f97316';
      rrect(ctx, -15, -16, 30, 32, 5);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(16, 0, 8, -Math.PI / 2, Math.PI / 2);
      ctx.stroke();
      break;
    }
    case 'grocery_bag': {
      ctx.fillStyle = '#fef3c7';
      ctx.beginPath();
      ctx.moveTo(-22, -16);
      ctx.lineTo(22, -16);
      ctx.lineTo(26, 22);
      ctx.lineTo(-26, 22);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, -16, 12, Math.PI, 0);
      ctx.stroke();
      ctx.fillStyle = '#4ade80';
      ctx.beginPath();
      ctx.arc(-8, -18, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#fb923c';
      ctx.beginPath();
      ctx.arc(8, -18, 7, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case 'umbrella': {
      // Classic curved umbrella with scalloped canopy, ribs, tip & J-handle
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 3;
      // Shaft + curved J-handle
      ctx.beginPath();
      ctx.moveTo(0, -34);
      ctx.lineTo(0, 22);
      ctx.arc(-6, 22, 6, 0, Math.PI);
      ctx.stroke();
      // Scalloped red dome canopy
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(0, -6, 28, Math.PI, 0);
      ctx.quadraticCurveTo(18, -12, 9, -6);
      ctx.quadraticCurveTo(0, -12, -9, -6);
      ctx.quadraticCurveTo(-18, -12, -28, -6);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Rib highlight seams
      ctx.strokeStyle = '#7f1d1d';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(0, -34); ctx.quadraticCurveTo(-11, -22, -9, -6);
      ctx.moveTo(0, -34); ctx.quadraticCurveTo(11, -22, 9, -6);
      ctx.stroke();
      break;
    }
    case 'alarm_clock': {
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(0, 0, 22, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(0, -11);
      ctx.moveTo(0, 0);
      ctx.lineTo(8, 3);
      ctx.stroke();
      ctx.fillStyle = '#facc15';
      ctx.beginPath();
      ctx.arc(-16, -18, 7, 0, Math.PI * 2);
      ctx.arc(16, -18, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      break;
    }
    case 'banana': {
      ctx.fillStyle = '#fde047';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-26, -12);
      ctx.quadraticCurveTo(-2, 30, 28, -4);
      ctx.quadraticCurveTo(4, 10, -26, -12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#78350f';
      ctx.beginPath();
      ctx.arc(-26, -12, 3.5, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case 'bowl': {
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.arc(0, -4, 24, 0, Math.PI);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#fb923c';
      ctx.beginPath();
      ctx.ellipse(0, -4, 20, 6, 0, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
    case 'laptop': {
      ctx.fillStyle = '#334155';
      rrect(ctx, -26, -18, 52, 32, 4);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#7dd3fc';
      ctx.fillRect(-21, -13, 42, 22);
      break;
    }
    case 'paper': {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(-16, -20, 32, 40);
      ctx.strokeRect(-16, -20, 32, 40);
      ctx.strokeStyle = '#94a3b8';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(-10, -10); ctx.lineTo(10, -10);
      ctx.moveTo(-10, 0); ctx.lineTo(10, 0);
      ctx.moveTo(-10, 10); ctx.lineTo(4, 10);
      ctx.stroke();
      break;
    }
    case 'usb_cable': {
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(-22, 10);
      ctx.bezierCurveTo(-6, -22, 8, 22, 22, -8);
      ctx.stroke();
      ctx.fillStyle = '#94a3b8';
      ctx.fillRect(16, -14, 12, 10);
      ctx.strokeRect(16, -14, 12, 10);
      break;
    }
    case 'coin': {
      ctx.fillStyle = '#facc15';
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#854d0e';
      ctx.font = '900 18px sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('$', 0, 1);
      break;
    }
    case 'sock': {
      ctx.fillStyle = '#e2e8f0';
      ctx.beginPath();
      ctx.moveTo(-8, -20);
      ctx.lineTo(8, -20);
      ctx.lineTo(8, 6);
      ctx.lineTo(24, 14);
      ctx.lineTo(16, 24);
      ctx.lineTo(-8, 12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }
    default: {
      ctx.fillStyle = '#9c6644';
      ctx.fillRect(-18, -14, 36, 28);
      ctx.strokeRect(-18, -14, 36, 28);
    }
  }
  ctx.restore();
}
