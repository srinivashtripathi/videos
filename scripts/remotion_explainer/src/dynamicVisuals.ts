export interface WorldPalette {
  bgTop: string;
  bgBottom: string;
  accent: string;
  secondary: string;
  highlight: string;
  ink: string;
}

export interface BeatBlueprint {
  beat_idx: number;
  line_text: string;
  start_frac: number;
  end_frac: number;
  setting: string;
  palette: WorldPalette;
  hero_icon: string;
  vfx: string;
  camera_mode: string;
  transition: string;
  headline_tag: string;
  stat_callout: string;
  custom_svg?: string;
}

export interface VisualBlueprint {
  source: string;
  music_mood: string;
  primary_setting: string;
  palette: WorldPalette;
  is_first_scene?: boolean;
  is_last_scene?: boolean;
  scene_index?: number;
  total_scenes?: number;
  hook_banner?: string;
  beats: BeatBlueprint[];
}

function seeded(n: number): number {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

function rrect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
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

export function drawWorldBackground(
  ctx: CanvasRenderingContext2D,
  setting: string,
  pal: WorldPalette,
  w: number,
  h: number,
  t: number,
  parallaxX: number,
) {
  const ox = -120;
  const oy = -120;
  const fw = w + 240;
  const fh = h + 240;

  // Base full-bleed atmospheric gradient (covers extra margin for pans & Dutch tilt)
  const bg = ctx.createLinearGradient(0, oy, 0, h + 120);
  bg.addColorStop(0, pal.bgTop);
  bg.addColorStop(1, pal.bgBottom);
  ctx.fillStyle = bg;
  ctx.fillRect(ox, oy, fw, fh);

  const px = parallaxX * w;

  // Ambient soft radial glow behind focal center
  const glow = ctx.createRadialGradient(w * 0.5 - px * 0.12, h * 0.43, 18, w * 0.5 - px * 0.12, h * 0.43, w * 0.72);
  glow.addColorStop(0, `${pal.accent}42`);
  glow.addColorStop(0.55, `${pal.secondary}18`);
  glow.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = glow;
  ctx.fillRect(ox, oy, fw, fh);

  switch (setting) {
    case 'cosmos_nebula':
    case 'black_hole_horizon':
    case 'solar_system': {
      // Deep nebula clouds
      for (let i = 0; i < 4; i++) {
        const nx = w * (0.2 + i * 0.22) + Math.sin(t * 0.25 + i) * 18 - px * 0.25;
        const ny = h * (0.24 + (i % 2) * 0.28) + Math.cos(t * 0.2 + i) * 14;
        const ng = ctx.createRadialGradient(nx, ny, 8, nx, ny, 160);
        ng.addColorStop(0, i % 2 === 0 ? `${pal.secondary}35` : `${pal.accent}30`);
        ng.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = ng;
        ctx.beginPath();
        ctx.arc(nx, ny, 160, 0, Math.PI * 2);
        ctx.fill();
      }
      // Crisp twinkling starfield
      for (let i = 0; i < 72; i++) {
        const sx = seeded(i * 3.1) * fw + ox - px * (0.08 + seeded(i) * 0.25);
        const sy = seeded(i * 7.3) * fh + oy;
        const sr = 0.8 + seeded(i * 11.7) * 2.1;
        const alpha = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * (1.8 + seeded(i) * 3) + i));
        ctx.fillStyle = `rgba(255,255,255,${alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(((sx % fw) + fw) % fw + ox, sy, sr, 0, Math.PI * 2);
        ctx.fill();
      }
      // Horizon planet arc at bottom
      if (setting === 'solar_system') {
        const pg = ctx.createRadialGradient(w * 0.5, h * 1.15, w * 0.38, w * 0.5, h * 1.15, w * 0.72);
        pg.addColorStop(0, '#0c2d5e');
        pg.addColorStop(0.86, '#1e5aa8');
        pg.addColorStop(0.97, `${pal.secondary}88`);
        pg.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = pg;
        ctx.beginPath();
        ctx.arc(w * 0.5, h * 1.15, w * 0.72, 0, Math.PI * 2);
        ctx.fill();
      } else if (setting === 'black_hole_horizon') {
        ctx.strokeStyle = `${pal.accent}44`;
        ctx.lineWidth = 2;
        for (let r = 1; r <= 4; r++) {
          ctx.beginPath();
          ctx.ellipse(w * 0.5, h * 0.45, 110 + r * 52, 42 + r * 18, -0.14, 0, Math.PI * 2);
          ctx.stroke();
        }
      }
      break;
    }

    case 'deep_ocean_abyss':
    case 'subsea_cable_floor': {
      // Subtle god-rays from far surface
      for (let i = 0; i < 5; i++) {
        const rx = w * (0.12 + i * 0.2) + Math.sin(t * 0.35 + i) * 16 - px * 0.15;
        const rg = ctx.createLinearGradient(rx, oy, rx + 60, h * 0.8);
        rg.addColorStop(0, 'rgba(125,211,252,0.16)');
        rg.addColorStop(1, 'rgba(125,211,252,0)');
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.moveTo(rx - 22, oy);
        ctx.lineTo(rx + 28, oy);
        ctx.lineTo(rx + 120, h * 0.85);
        ctx.lineTo(rx + 20, h * 0.85);
        ctx.closePath();
        ctx.fill();
      }
      // Seafloor ridge
      ctx.fillStyle = '#021a2d';
      ctx.beginPath();
      ctx.moveTo(ox, h * 0.78);
      for (let x = ox; x <= w + 140; x += 48) {
        ctx.lineTo(x, h * 0.76 + Math.sin(x * 0.02 + 1.2) * 18 + Math.cos(x * 0.05) * 8);
      }
      ctx.lineTo(w + 140, h + 140);
      ctx.lineTo(ox, h + 140);
      ctx.closePath();
      ctx.fill();

      if (setting === 'subsea_cable_floor') {
        // Glowing optical subsea cable across seabed with traveling data packets
        ctx.strokeStyle = '#0ea5e9';
        ctx.lineWidth = 7;
        ctx.beginPath();
        ctx.moveTo(ox, h * 0.78);
        ctx.bezierCurveTo(w * 0.3, h * 0.7, w * 0.7, h * 0.84, w + 140, h * 0.75);
        ctx.stroke();
        ctx.strokeStyle = '#bae6fd';
        ctx.lineWidth = 2.5;
        ctx.setLineDash([16, 22]);
        ctx.lineDashOffset = -t * 140;
        ctx.stroke();
        ctx.setLineDash([]);
      }
      break;
    }

    case 'ocean_surface': {
      // Bright sun disc
      const sx = w * 0.78 - px * 0.2;
      const sy = h * 0.22;
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.arc(sx, sy, 42, 0, Math.PI * 2);
      ctx.fill();
      // Rolling ocean waves
      for (let layer = 0; layer < 4; layer++) {
        const wy = h * (0.64 + layer * 0.085);
        ctx.fillStyle = layer === 0 ? '#0284c7' : layer === 1 ? '#0369a1' : layer === 2 ? '#075985' : '#0c4a6e';
        ctx.beginPath();
        ctx.moveTo(ox, h + 140);
        for (let x = ox; x <= w + 140; x += 32) {
          ctx.lineTo(x, wy + Math.sin(x * 0.025 + t * (1.5 + layer * 0.4) + layer) * (12 - layer));
        }
        ctx.lineTo(w + 140, h + 140);
        ctx.closePath();
        ctx.fill();
      }
      break;
    }

    case 'volcano_magma':
    case 'desert_canyon': {
      // Dramatic layered ridges
      const colors = setting === 'volcano_magma' ? ['#2e0e08', '#451408', '#7c2d12'] : ['#7c2d12', '#9a3412', '#c2410c'];
      for (let i = 0; i < 3; i++) {
        const base = h * (0.58 + i * 0.1);
        ctx.fillStyle = colors[i];
        ctx.beginPath();
        ctx.moveTo(ox, h + 140);
        for (let x = ox; x <= w + 140; x += 40) {
          const ridge = Math.sin((x + px * (0.2 + i * 0.15)) * 0.015 + i * 2.1) * (36 - i * 8);
          ctx.lineTo(x, base + ridge);
        }
        ctx.lineTo(w + 140, h + 140);
        ctx.closePath();
        ctx.fill();
      }
      if (setting === 'volcano_magma') {
        // Glowing magma fissure glow at bottom
        const mg = ctx.createLinearGradient(0, h * 0.72, 0, h + 80);
        mg.addColorStop(0, 'rgba(249,115,22,0)');
        mg.addColorStop(1, 'rgba(251,146,60,0.55)');
        ctx.fillStyle = mg;
        ctx.fillRect(ox, h * 0.72, fw, h * 0.45);
      }
      break;
    }

    case 'ancient_ruins_desert': {
      // Giant desert sun behind distant pyramids
      ctx.fillStyle = 'rgba(254, 240, 138, 0.85)';
      ctx.beginPath();
      ctx.arc(w * 0.52 - px * 0.15, h * 0.34, 72, 0, Math.PI * 2);
      ctx.fill();
      // Pyramids silhouettes
      ctx.fillStyle = '#6c3b16';
      ctx.beginPath();
      ctx.moveTo(w * 0.05 - px * 0.25, h * 0.72);
      ctx.lineTo(w * 0.28 - px * 0.25, h * 0.47);
      ctx.lineTo(w * 0.52 - px * 0.25, h * 0.72);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#572f12';
      ctx.beginPath();
      ctx.moveTo(w * 0.45 - px * 0.35, h * 0.73);
      ctx.lineTo(w * 0.72 - px * 0.35, h * 0.43);
      ctx.lineTo(w * 0.99 - px * 0.35, h * 0.73);
      ctx.closePath();
      ctx.fill();
      // Golden sand floor
      ctx.fillStyle = '#9a541d';
      ctx.fillRect(ox, h * 0.7, fw, h * 0.45);
      break;
    }

    case 'historical_archive': {
      // Tall library bookshelves with warm reading lamp shafts
      ctx.fillStyle = '#2a1d14';
      for (let i = 0; i < 6; i++) {
        const bx = i * 102 - 20 - px * 0.2;
        ctx.fillRect(bx, h * 0.1, 76, h * 0.65);
        for (let r = 0; r < 6; r++) {
          ctx.fillStyle = '#3d2a1c';
          ctx.fillRect(bx + 6, h * 0.14 + r * 86, 64, 10);
          ctx.fillStyle = r % 2 === 0 ? '#7c2d12' : '#1e3a5f';
          ctx.fillRect(bx + 10, h * 0.14 + r * 86 - 38, 14, 38);
          ctx.fillStyle = '#92400e';
          ctx.fillRect(bx + 28, h * 0.14 + r * 86 - 46, 16, 46);
          ctx.fillStyle = '#3f6212';
          ctx.fillRect(bx + 48, h * 0.14 + r * 86 - 34, 14, 34);
          ctx.fillStyle = '#2a1d14';
        }
      }
      ctx.fillStyle = '#3b2818';
      ctx.fillRect(ox, h * 0.72, fw, h * 0.4);
      break;
    }

    case 'quantum_lab':
    case 'tech_datacenter': {
      // Crisp perspective grid floor + subtle circuitry nodes
      ctx.strokeStyle = `${pal.accent}28`;
      ctx.lineWidth = 1.5;
      const horizonY = h * 0.62;
      for (let i = -8; i <= 8; i++) {
        ctx.beginPath();
        ctx.moveTo(w * 0.5 + i * 28, horizonY);
        ctx.lineTo(w * 0.5 + i * 140 - px * 0.3, h + 120);
        ctx.stroke();
      }
      for (let j = 0; j < 9; j++) {
        const yy = horizonY + Math.pow(j / 8, 1.7) * (h * 0.5);
        ctx.beginPath();
        ctx.moveTo(ox, yy);
        ctx.lineTo(w + 140, yy);
        ctx.stroke();
      }
      // Data rack pillars on edges
      if (setting === 'tech_datacenter') {
        for (const side of [0, 1]) {
          const rx = side === 0 ? 12 - px * 0.2 : w - 76 - px * 0.2;
          ctx.fillStyle = '#0a192f';
          ctx.fillRect(rx, h * 0.22, 64, h * 0.46);
          for (let k = 0; k < 10; k++) {
            const on = Math.sin(t * 4 + k * 1.7 + side * 3) > -0.1;
            ctx.fillStyle = on ? pal.accent : '#1e293b';
            ctx.fillRect(rx + 10, h * 0.25 + k * 34, 44, 6);
          }
        }
      }
      break;
    }

    case 'human_brain_neural':
    case 'dna_helix_bio':
    case 'microscopic_cell': {
      // Connected floating nodes / biological bokeh network
      const pts: [number, number][] = [];
      for (let i = 0; i < 18; i++) {
        const bx = seeded(i * 5.2) * w + Math.sin(t * 0.6 + i) * 20 - px * 0.22;
        const by = seeded(i * 9.7) * h * 0.85 + Math.cos(t * 0.5 + i * 1.3) * 18;
        pts.push([bx, by]);
      }
      ctx.strokeStyle = `${pal.accent}38`;
      ctx.lineWidth = 1.6;
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]);
          if (d < 155) {
            ctx.beginPath();
            ctx.moveTo(pts[i][0], pts[i][1]);
            ctx.lineTo(pts[j][0], pts[j][1]);
            ctx.stroke();
          }
        }
      }
      for (let i = 0; i < pts.length; i++) {
        const [bx, by] = pts[i];
        const r = 4 + seeded(i * 3.9) * 8;
        ctx.fillStyle = i % 2 === 0 ? `${pal.accent}55` : `${pal.secondary}45`;
        ctx.beginPath();
        ctx.arc(bx, by, r, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }

    case 'atmosphere_sky':
    case 'aerospace_runway': {
      // Layered sunlit drifting clouds
      ctx.fillStyle = 'rgba(255,255,255,0.22)';
      for (let i = 0; i < 6; i++) {
        const cx = ((i * 150 + t * (14 + (i % 3) * 6) - px * 0.3) % (fw + 120)) + ox;
        const cy = h * (0.14 + (i % 4) * 0.14);
        ctx.beginPath();
        ctx.arc(cx, cy, 34, 0, Math.PI * 2);
        ctx.arc(cx + 30, cy - 10, 40, 0, Math.PI * 2);
        ctx.arc(cx + 66, cy, 32, 0, Math.PI * 2);
        ctx.fill();
      }
      if (setting === 'aerospace_runway') {
        ctx.fillStyle = '#0f172a';
        ctx.beginPath();
        ctx.moveTo(ox, h * 0.72);
        ctx.lineTo(w + 140, h * 0.72);
        ctx.lineTo(w + 140, h + 140);
        ctx.lineTo(ox, h + 140);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = '#fde047';
        ctx.lineWidth = 4;
        ctx.setLineDash([28, 22]);
        ctx.lineDashOffset = t * 180;
        ctx.beginPath();
        ctx.moveTo(w * 0.5, h * 0.72);
        ctx.lineTo(w * 0.5, h + 120);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      break;
    }

    case 'arctic_glacier': {
      // Aurora ribbon
      ctx.strokeStyle = 'rgba(52, 211, 153, 0.28)';
      ctx.lineWidth = 28;
      ctx.lineCap = 'round';
      ctx.beginPath();
      for (let x = ox; x <= w + 140; x += 24) {
        const y = h * 0.22 + Math.sin(x * 0.012 + t * 0.8) * 32;
        if (x === ox) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      // Jagged icy peaks
      ctx.fillStyle = '#bae6fd';
      ctx.beginPath();
      ctx.moveTo(ox, h * 0.74);
      ctx.lineTo(w * 0.16 - px * 0.2, h * 0.5);
      ctx.lineTo(w * 0.34 - px * 0.2, h * 0.66);
      ctx.lineTo(w * 0.58 - px * 0.2, h * 0.44);
      ctx.lineTo(w * 0.82 - px * 0.2, h * 0.64);
      ctx.lineTo(w + 140, h * 0.48);
      ctx.lineTo(w + 140, h + 140);
      ctx.lineTo(ox, h + 140);
      ctx.closePath();
      ctx.fill();
      break;
    }

    case 'lush_rainforest': {
      // Layered tropical foliage hills
      for (let l = 0; l < 3; l++) {
        ctx.fillStyle = l === 0 ? '#166534' : l === 1 ? '#14532d' : '#052e16';
        ctx.beginPath();
        ctx.moveTo(ox, h + 140);
        for (let x = ox; x <= w + 140; x += 36) {
          ctx.lineTo(x, h * (0.58 + l * 0.11) + Math.sin(x * 0.02 + l * 1.9 + px * 0.005) * 26);
        }
        ctx.lineTo(w + 140, h + 140);
        ctx.closePath();
        ctx.fill();
      }
      break;
    }

    case 'world_map_geo': {
      // Latitude / longitude spherical map grid + stylized continent silhouettes
      ctx.strokeStyle = `${pal.accent}24`;
      ctx.lineWidth = 1.4;
      for (let y = 0; y < h + 120; y += 64) {
        ctx.beginPath();
        ctx.moveTo(ox, y);
        ctx.lineTo(w + 140, y);
        ctx.stroke();
      }
      for (let x = ox; x < w + 140; x += 72) {
        ctx.beginPath();
        ctx.moveTo(x - px * 0.18, oy);
        ctx.lineTo(x - px * 0.18, h + 120);
        ctx.stroke();
      }
      ctx.fillStyle = 'rgba(56, 189, 248, 0.14)';
      rrect(ctx, w * 0.08 - px * 0.15, h * 0.28, w * 0.3, h * 0.14, 34);
      ctx.fill();
      rrect(ctx, w * 0.46 - px * 0.15, h * 0.24, w * 0.42, h * 0.2, 42);
      ctx.fill();
      rrect(ctx, w * 0.2 - px * 0.15, h * 0.48, w * 0.18, h * 0.2, 28);
      ctx.fill();
      rrect(ctx, w * 0.62 - px * 0.15, h * 0.56, w * 0.24, h * 0.13, 24);
      ctx.fill();
      break;
    }

    case 'city_skyline_night':
    case 'rainy_street': {
      // City skyline buildings with glowing lit windows
      for (let i = 0; i < 8; i++) {
        const bw = 62 + (i % 3) * 18;
        const bh = 160 + (i % 4) * 58;
        const bx = i * 74 - 24 - px * 0.25;
        const by = h * 0.78 - bh;
        ctx.fillStyle = i % 2 === 0 ? '#0f172a' : '#1e293b';
        ctx.fillRect(bx, by, bw, bh + 180);
        for (let ry = by + 18; ry < h * 0.72; ry += 26) {
          for (let rx = bx + 10; rx < bx + bw - 12; rx += 18) {
            if (seeded(i * 13 + ry * 0.1 + rx * 0.2) > 0.52) {
              ctx.fillStyle = 'rgba(253, 224, 71, 0.52)';
              ctx.fillRect(rx, ry, 8, 12);
            }
          }
        }
      }
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(ox, h * 0.76, fw, h * 0.35);
      break;
    }

    case 'kitchen_everyday': {
      // Warm tiled kitchen backsplash + wooden counter
      ctx.strokeStyle = 'rgba(254, 243, 199, 0.12)';
      ctx.lineWidth = 2;
      for (let y = 0; y < h * 0.7; y += 54) {
        ctx.beginPath();
        ctx.moveTo(ox, y);
        ctx.lineTo(w + 140, y);
        ctx.stroke();
        const off = (Math.floor(y / 54) % 2) * 44;
        for (let x = ox + off; x < w + 140; x += 88) {
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(x, y + 54);
          ctx.stroke();
        }
      }
      ctx.fillStyle = '#5c3317';
      ctx.fillRect(ox, h * 0.68, fw, h * 0.45);
      ctx.fillStyle = '#92542b';
      ctx.fillRect(ox, h * 0.66, fw, 22);
      break;
    }

    case 'concert_soundwave': {
      // Pulsing equalizer bars across lower background
      const bars = 26;
      const bw = (w + 40) / bars;
      for (let i = 0; i < bars; i++) {
        const amp = 0.22 + 0.78 * Math.abs(Math.sin(t * 3.8 + i * 0.45));
        const bh = 40 + amp * 165;
        ctx.fillStyle = i % 2 === 0 ? `${pal.accent}42` : `${pal.secondary}42`;
        ctx.fillRect(-20 + i * bw, h * 0.78 - bh, bw - 5, bh);
      }
      break;
    }

    default: {
      // Subtle geometric depth circles
      ctx.strokeStyle = `${pal.accent}25`;
      ctx.lineWidth = 2;
      for (let r = 1; r <= 4; r++) {
        ctx.beginPath();
        ctx.arc(w * 0.5, h * 0.45, 70 + r * 68, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
  }
}

export function drawVfxLayer(
  ctx: CanvasRenderingContext2D,
  vfx: string,
  pal: WorldPalette,
  w: number,
  h: number,
  t: number,
  beatProgress: number,
) {
  ctx.save();
  switch (vfx) {
    case 'bubbles': {
      for (let i = 0; i < 20; i++) {
        const x = seeded(i * 4.3) * w + Math.sin(t * 2 + i) * 14;
        const y = h - ((t * (48 + seeded(i) * 55) + i * 64) % (h + 80));
        const r = 3 + seeded(i * 9.1) * 9;
        ctx.strokeStyle = 'rgba(224,242,254,0.6)';
        ctx.fillStyle = 'rgba(125,211,252,0.18)';
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      break;
    }
    case 'rain': {
      ctx.strokeStyle = 'rgba(186,230,253,0.48)';
      ctx.lineWidth = 2;
      for (let i = 0; i < 36; i++) {
        const x = ((seeded(i * 7.1) * (w + 160) - t * 90) % (w + 160) + (w + 160)) % (w + 160) - 80;
        const y = ((seeded(i * 3.7) * h + t * 560) % (h + 120)) - 60;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x - 10, y + 32);
        ctx.stroke();
      }
      break;
    }
    case 'snow': {
      ctx.fillStyle = 'rgba(255,255,255,0.75)';
      for (let i = 0; i < 34; i++) {
        const x = seeded(i * 6.3) * w + Math.sin(t * 1.4 + i) * 20;
        const y = ((seeded(i * 2.9) * h + t * (45 + seeded(i) * 40)) % (h + 40)) - 20;
        ctx.beginPath();
        ctx.arc(x, y, 2 + seeded(i * 5.1) * 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }
    case 'sparks': {
      for (let i = 0; i < 22; i++) {
        const x = w * 0.5 + Math.cos(i * 2.1 + t * 1.2) * (90 + beatProgress * 180);
        const y = h * 0.44 + Math.sin(i * 1.7 + t * 1.4) * (90 + beatProgress * 160) - t * 18;
        ctx.fillStyle = i % 2 === 0 ? '#fde047' : pal.accent;
        ctx.beginPath();
        ctx.arc(x, ((y % h) + h) % h, 2.5 + seeded(i) * 2.5, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }
    case 'shock_ring':
    case 'energy_pulse': {
      const rings = 3;
      for (let i = 0; i < rings; i++) {
        const p = (beatProgress + i / rings) % 1;
        const r = 46 + p * 230;
        ctx.strokeStyle = `${pal.accent}${Math.round((1 - p) * 140).toString(16).padStart(2, '0')}`;
        ctx.lineWidth = 3.2 - p * 2.2;
        ctx.beginPath();
        ctx.arc(w * 0.5, h * 0.43, r, 0, Math.PI * 2);
        ctx.stroke();
      }
      break;
    }
    case 'data_stream': {
      ctx.font = '700 13px monospace';
      for (let i = 0; i < 16; i++) {
        const x = (i / 16) * w + 8;
        const y = ((t * (120 + (i % 4) * 35) + i * 80) % (h + 60)) - 30;
        ctx.fillStyle = `${pal.accent}55`;
        ctx.fillText(i % 2 === 0 ? '0110' : '1001', x, y);
      }
      break;
    }
    case 'glow_rays': {
      ctx.save();
      ctx.translate(w * 0.5, h * 0.43);
      ctx.rotate(t * 0.12);
      for (let i = 0; i < 10; i++) {
        ctx.rotate((Math.PI * 2) / 10);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.05)';
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(-28, -h * 0.8);
        ctx.lineTo(28, -h * 0.8);
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
      break;
    }
    case 'floating_formulas': {
      const syms = ['E=mc²', 'F=ma', 'λ', 'Δt', 'ħ', 'π', '∑', 'c', 'Ω', '∞'];
      ctx.font = '700 18px "DejaVu Sans", Arial, sans-serif';
      for (let i = 0; i < syms.length; i++) {
        const x = 36 + seeded(i * 4.7) * (w - 72);
        const y = h * 0.78 - ((t * 28 + i * 74) % (h * 0.68));
        ctx.fillStyle = `${pal.highlight}44`;
        ctx.fillText(syms[i], x, y);
      }
      break;
    }
    case 'heat_waves': {
      ctx.strokeStyle = 'rgba(251, 146, 60, 0.35)';
      ctx.lineWidth = 2.5;
      for (let i = 0; i < 6; i++) {
        const bx = w * (0.14 + i * 0.15);
        ctx.beginPath();
        for (let y = h * 0.82; y > h * 0.35; y -= 14) {
          const x = bx + Math.sin(y * 0.05 - t * 6 + i) * 10;
          if (y === h * 0.82) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      break;
    }
    case 'speed_lines': {
      ctx.save();
      ctx.translate(w * 0.5, h * 0.43);
      for (let i = 0; i < 20; i++) {
        const ang = (i / 20) * Math.PI * 2 + Math.sin(t * 2) * 0.04;
        const inner = 135 + (i % 3) * 18;
        ctx.strokeStyle = 'rgba(255,255,255,0.22)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(ang) * inner, Math.sin(ang) * inner);
        ctx.lineTo(Math.cos(ang) * w * 0.9, Math.sin(ang) * w * 0.9);
        ctx.stroke();
      }
      ctx.restore();
      break;
    }
    case 'star_twinkle':
    default: {
      for (let i = 0; i < 16; i++) {
        const x = seeded(i * 11.3) * w;
        const y = seeded(i * 6.9) * h * 0.8;
        const s = 4 + Math.sin(t * 4 + i * 1.4) * 3;
        ctx.fillStyle = `${pal.highlight}88`;
        ctx.beginPath();
        ctx.arc(x, y, Math.max(1, s * 0.45), 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }
  ctx.restore();
}
