import { WorldPalette } from './dynamicVisuals';

/**
 * Renders 36+ crisp, glowing, animated motion-graphic hero visuals
 * matching the exact noun/mechanism narrated on the current spoken line.
 */
export function drawHeroVisual(
  ctx: CanvasRenderingContext2D,
  hero: string,
  pal: WorldPalette,
  cx: number,
  cy: number,
  scale: number,
  t: number,
  beatProgress: number,
) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(scale, scale);

  // Soft floating breath + glow halo behind every hero visual
  const floatY = Math.sin(t * 2.4) * 6;
  ctx.translate(0, floatY);

  const halo = ctx.createRadialGradient(0, 0, 14, 0, 0, 138);
  halo.addColorStop(0, `${pal.accent}52`);
  halo.addColorStop(0.6, `${pal.secondary}18`);
  halo.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = halo;
  ctx.beginPath();
  ctx.arc(0, 0, 138, 0, Math.PI * 2);
  ctx.fill();

  const ink = '#0f172a';
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  switch (hero) {
    case 'black_hole': {
      // Swirling glowing accretion disk + pitch black event horizon
      for (let i = 3; i >= 0; i--) {
        ctx.save();
        ctx.rotate(-0.2 + i * 0.04);
        ctx.strokeStyle = i === 0 ? '#fef08a' : i === 1 ? '#fb923c' : '#ea580c';
        ctx.lineWidth = 10 - i * 2;
        ctx.beginPath();
        ctx.ellipse(0, 0, 108 + i * 10, 26 + i * 5, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
      ctx.fillStyle = '#02040a';
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(0, 0, 48, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Orbiting photon dots
      for (let i = 0; i < 6; i++) {
        const a = t * 2.4 + (i * Math.PI * 2) / 6;
        ctx.fillStyle = '#fef08a';
        ctx.beginPath();
        ctx.arc(Math.cos(a) * 106, Math.sin(a) * 26, 4.5, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }

    case 'saturn_planet': {
      ctx.strokeStyle = `${pal.highlight}99`;
      ctx.lineWidth = 14;
      ctx.beginPath();
      ctx.ellipse(0, 0, 114, 30, -0.22, Math.PI, Math.PI * 2);
      ctx.stroke();
      const pg = ctx.createRadialGradient(-22, -24, 12, 0, 0, 68);
      pg.addColorStop(0, '#fde68a');
      pg.addColorStop(0.65, '#d97706');
      pg.addColorStop(1, '#78350f');
      ctx.fillStyle = pg;
      ctx.beginPath();
      ctx.arc(0, 0, 64, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 11;
      ctx.beginPath();
      ctx.ellipse(0, 0, 114, 30, -0.22, 0, Math.PI);
      ctx.stroke();
      break;
    }

    case 'earth_globe': {
      const eg = ctx.createRadialGradient(-24, -22, 12, 0, 0, 74);
      eg.addColorStop(0, '#38bdf8');
      eg.addColorStop(0.7, '#0284c7');
      eg.addColorStop(1, '#0c4a6e');
      ctx.fillStyle = eg;
      ctx.beginPath();
      ctx.arc(0, 0, 72, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = 'rgba(186,230,253,0.65)';
      ctx.lineWidth = 3;
      ctx.stroke();
      // Stylized drifting continents
      ctx.save();
      ctx.beginPath();
      ctx.arc(0, 0, 70, 0, Math.PI * 2);
      ctx.clip();
      const shift = ((t * 18) % 140) - 70;
      ctx.fillStyle = '#4ade80';
      ctx.beginPath();
      ctx.ellipse(-28 + shift * 0.4, -18, 28, 18, 0.3, 0, Math.PI * 2);
      ctx.ellipse(26 + shift * 0.4, 16, 30, 20, -0.2, 0, Math.PI * 2);
      ctx.ellipse(-10 + shift * 0.4, 34, 18, 12, 0.1, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      // Orbiting signal arc
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 3;
      ctx.setLineDash([8, 6]);
      ctx.lineDashOffset = -t * 48;
      ctx.beginPath();
      ctx.ellipse(0, 0, 96, 34, -0.35, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      break;
    }

    case 'atom': {
      for (let i = 0; i < 3; i++) {
        ctx.save();
        ctx.rotate((i * Math.PI) / 3 + t * 0.35);
        ctx.strokeStyle = i === 0 ? pal.accent : i === 1 ? pal.secondary : pal.highlight;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.ellipse(0, 0, 98, 34, 0, 0, Math.PI * 2);
        ctx.stroke();
        const a = t * 3.8 + i * 2.1;
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(Math.cos(a) * 98, Math.sin(a) * 34, 8, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      ctx.fillStyle = '#fbbf24';
      ctx.beginPath();
      ctx.arc(0, 0, 22, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(-6, -6, 6, 0, Math.PI * 2);
      ctx.fill();
      break;
    }

    case 'dna': {
      const steps = 10;
      for (let i = -steps / 2; i <= steps / 2; i++) {
        const yy = i * 18;
        const phase = t * 2.8 + i * 0.55;
        const x1 = Math.sin(phase) * 52;
        const x2 = -x1;
        ctx.strokeStyle = 'rgba(255,255,255,0.45)';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(x1, yy);
        ctx.lineTo(x2, yy);
        ctx.stroke();
        ctx.fillStyle = pal.accent;
        ctx.beginPath();
        ctx.arc(x1, yy, 8, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = pal.secondary;
        ctx.beginPath();
        ctx.arc(x2, yy, 8, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }

    case 'brain': {
      // Glowing stylized brain lobes + firing neural sparks
      ctx.fillStyle = '#e879f9';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(-28, 0, 44, 52, -0.1, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.ellipse(28, 0, 44, 52, 0.1, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Firing nodes
      for (let i = 0; i < 6; i++) {
        const a = t * 3 + i * 1.1;
        const lx = Math.cos(i * 1.4) * 38;
        const ly = Math.sin(i * 1.9) * 30;
        const r = 5 + Math.max(0, Math.sin(a)) * 6;
        ctx.fillStyle = '#fde047';
        ctx.beginPath();
        ctx.arc(lx, ly, r, 0, Math.PI * 2);
        ctx.fill();
      }
      break;
    }

    case 'airplane_wing': {
      // Airfoil cross-section + animated lift (up) & downwash (down) streamlines
      ctx.strokeStyle = '#7dd3fc';
      ctx.lineWidth = 3.5;
      for (let i = -2; i <= 2; i++) {
        const y0 = i * 24;
        ctx.beginPath();
        ctx.moveTo(-118, y0 - 8);
        ctx.quadraticCurveTo(0, y0 - (i <= 0 ? 44 : 6), 118, y0 + 28);
        ctx.setLineDash([16, 12]);
        ctx.lineDashOffset = -t * 150;
        ctx.stroke();
      }
      ctx.setLineDash([]);
      // Wing airfoil
      ctx.save();
      ctx.rotate(-0.14);
      ctx.fillStyle = '#f8fafc';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-88, 6);
      ctx.quadraticCurveTo(-24, -36, 94, 8);
      ctx.quadraticCurveTo(10, 18, -88, 6);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.restore();
      // Lift arrow UP
      ctx.strokeStyle = '#4ade80';
      ctx.fillStyle = '#4ade80';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-10, -24);
      ctx.lineTo(-10, -88);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-10, -104);
      ctx.lineTo(-24, -80);
      ctx.lineTo(4, -80);
      ctx.closePath();
      ctx.fill();
      // Downwash arrow DOWN
      ctx.strokeStyle = '#fb923c';
      ctx.fillStyle = '#fb923c';
      ctx.beginPath();
      ctx.moveTo(64, 24);
      ctx.lineTo(64, 84);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(64, 98);
      ctx.lineTo(50, 74);
      ctx.lineTo(78, 74);
      ctx.closePath();
      ctx.fill();
      break;
    }

    case 'onion_tears': {
      // Sliced onion bulb + rising golden vapor waves + tear drop
      ctx.fillStyle = '#c084fc';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(0, 20, 62, 54, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#f3e8ff';
      for (const r of [46, 32, 18]) {
        ctx.strokeStyle = '#9333ea';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.ellipse(0, 20, r, r * 0.86, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      // Rising chemical vapor waves
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 4;
      for (const dx of [-28, 0, 28]) {
        ctx.beginPath();
        for (let y = -18; y >= -92; y -= 10) {
          const x = dx + Math.sin(y * 0.12 - t * 6 + dx) * 8;
          if (y === -18) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      break;
    }

    case 'microwave_waves': {
      // Rotating water dipole + glowing wave rings
      for (let i = 0; i < 3; i++) {
        const p = (t * 1.1 + i * 0.33) % 1;
        ctx.strokeStyle = `rgba(251,146,60,${(1 - p).toFixed(2)})`;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.arc(0, 0, 34 + p * 74, -0.8, 0.8);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(0, 0, 34 + p * 74, Math.PI - 0.8, Math.PI + 0.8);
        ctx.stroke();
      }
      ctx.rotate(Math.sin(t * 7) * 0.65);
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(0, 0, 26, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(-28, 22, 16, 0, Math.PI * 2);
      ctx.arc(28, 22, 16, 0, Math.PI * 2);
      ctx.fill();
      break;
    }

    case 'prism_light': {
      // Incoming white beam -> triangle prism -> rainbow spectrum split
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.moveTo(-128, -2);
      ctx.lineTo(-22, -2);
      ctx.stroke();
      const colors = ['#ef4444', '#f97316', '#fde047', '#22c55e', '#38bdf8', '#a855f7'];
      colors.forEach((c, idx) => {
        ctx.strokeStyle = c;
        ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.moveTo(22, -6 + idx * 3);
        ctx.lineTo(132, -48 + idx * 21);
        ctx.stroke();
      });
      ctx.fillStyle = 'rgba(224,242,254,0.32)';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(0, -68);
      ctx.lineTo(-68, 56);
      ctx.lineTo(68, 56);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }

    case 'mirror_3d': {
      // Reflective glass plane flipping an arrow front-to-back
      ctx.fillStyle = 'rgba(186,230,253,0.35)';
      ctx.strokeStyle = '#7dd3fc';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(-12, -84);
      ctx.lineTo(16, -64);
      ctx.lineTo(16, 86);
      ctx.lineTo(-12, 66);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Left object + right flipped reflection
      ctx.fillStyle = '#fbbf24';
      ctx.beginPath();
      ctx.arc(-58, -16, 18, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(-66, 2, 16, 44);
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(58, -16, 18, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(50, 2, 16, 44);
      // Z-axis flip double arrow
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-42, 68);
      ctx.lineTo(42, 68);
      ctx.stroke();
      break;
    }

    case 'pyramid': {
      ctx.fillStyle = '#f59e0b';
      ctx.beginPath();
      ctx.moveTo(0, -82);
      ctx.lineTo(-86, 62);
      ctx.lineTo(10, 74);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#b45309';
      ctx.beginPath();
      ctx.moveTo(0, -82);
      ctx.lineTo(10, 74);
      ctx.lineTo(86, 56);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#fef3c7';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(0, -82);
      ctx.lineTo(-86, 62);
      ctx.lineTo(10, 74);
      ctx.lineTo(86, 56);
      ctx.closePath();
      ctx.stroke();
      break;
    }

    case 'gears': {
      const drawGear = (gx: number, gy: number, r: number, dir: number, col: string) => {
        ctx.save();
        ctx.translate(gx, gy);
        ctx.rotate(t * 1.4 * dir);
        ctx.fillStyle = col;
        ctx.strokeStyle = ink;
        ctx.lineWidth = 3;
        const teeth = 10;
        ctx.beginPath();
        for (let i = 0; i < teeth * 2; i++) {
          const a = (i * Math.PI) / teeth;
          const rad = i % 2 === 0 ? r + 12 : r;
          const px = Math.cos(a) * rad;
          const py = Math.sin(a) * rad;
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = pal.bgTop;
        ctx.beginPath();
        ctx.arc(0, 0, r * 0.36, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      };
      drawGear(-36, -12, 46, 1, '#f59e0b');
      drawGear(44, 34, 34, -1.35, '#38bdf8');
      break;
    }

    case 'clock_time':
    case 'hourglass': {
      ctx.fillStyle = '#0f172a';
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.arc(0, 0, 74, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      for (let i = 0; i < 12; i++) {
        const a = (i * Math.PI) / 6;
        ctx.strokeStyle = '#fde047';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 56, Math.sin(a) * 56);
        ctx.lineTo(Math.cos(a) * 65, Math.sin(a) * 65);
        ctx.stroke();
      }
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(Math.cos(t * 2.5 - Math.PI / 2) * 48, Math.sin(t * 2.5 - Math.PI / 2) * 48);
      ctx.stroke();
      ctx.strokeStyle = '#f97316';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(Math.cos(t * 0.45 - Math.PI / 2) * 32, Math.sin(t * 0.45 - Math.PI / 2) * 32);
      ctx.stroke();
      break;
    }

    case 'volcano': {
      ctx.fillStyle = '#5c2b16';
      ctx.beginPath();
      ctx.moveTo(-98, 76);
      ctx.lineTo(-26, -34);
      ctx.lineTo(26, -34);
      ctx.lineTo(98, 76);
      ctx.closePath();
      ctx.fill();
      // Erupting lava plume
      ctx.fillStyle = '#fb923c';
      ctx.beginPath();
      ctx.arc(0, -52 - Math.sin(t * 6) * 8, 28, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#fde047';
      ctx.beginPath();
      ctx.arc(0, -44, 16, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.moveTo(-10, -28);
      ctx.quadraticCurveTo(-24, 16, -12, 72);
      ctx.moveTo(12, -28);
      ctx.quadraticCurveTo(28, 20, 18, 72);
      ctx.stroke();
      break;
    }

    case 'submarine': {
      ctx.fillStyle = '#facc15';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(0, 8, 78, 34, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillRect(-16, -42, 32, 26);
      ctx.strokeRect(-16, -42, 32, 26);
      // Spotlight beam
      const lg = ctx.createLinearGradient(74, 8, 168, 8);
      lg.addColorStop(0, 'rgba(254,240,138,0.65)');
      lg.addColorStop(1, 'rgba(254,240,138,0)');
      ctx.fillStyle = lg;
      ctx.beginPath();
      ctx.moveTo(74, -4);
      ctx.lineTo(170, -44);
      ctx.lineTo(170, 56);
      ctx.lineTo(74, 20);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#38bdf8';
      for (const px of [-32, 0, 32]) {
        ctx.beginPath();
        ctx.arc(px, 8, 10, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
      break;
    }

    case 'chip_cpu': {
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 5;
      for (let i = -3; i <= 3; i++) {
        ctx.beginPath();
        ctx.moveTo(i * 18, -56);
        ctx.lineTo(i * 18, -86);
        ctx.moveTo(i * 18, 56);
        ctx.lineTo(i * 18, 86);
        ctx.moveTo(-56, i * 18);
        ctx.lineTo(-86, i * 18);
        ctx.moveTo(56, i * 18);
        ctx.lineTo(86, i * 18);
        ctx.stroke();
      }
      ctx.fillStyle = '#0f172a';
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 6;
      ctx.fillRect(-56, -56, 112, 112);
      ctx.strokeRect(-56, -56, 112, 112);
      const pulse = 0.55 + 0.45 * Math.sin(t * 5);
      ctx.fillStyle = `rgba(34,211,238,${pulse.toFixed(2)})`;
      ctx.fillRect(-26, -26, 52, 52);
      ctx.fillStyle = '#ffffff';
      ctx.font = '900 22px monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('AI', 0, 2);
      break;
    }

    case 'satellite':
    case 'telescope': {
      ctx.fillStyle = '#1e3a8a';
      ctx.strokeStyle = '#7dd3fc';
      ctx.lineWidth = 3;
      ctx.fillRect(-108, -24, 64, 48);
      ctx.strokeRect(-108, -24, 64, 48);
      ctx.fillRect(44, -24, 64, 48);
      ctx.strokeRect(44, -24, 64, 48);
      ctx.fillStyle = '#fbbf24';
      ctx.fillRect(-30, -34, 60, 68);
      ctx.strokeStyle = ink;
      ctx.strokeRect(-30, -34, 60, 68);
      // Radio waves down
      for (let i = 0; i < 3; i++) {
        const r = 20 + ((t * 50 + i * 24) % 72);
        ctx.strokeStyle = `rgba(253,224,71,${(1 - r / 96).toFixed(2)})`;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(0, 42, r, 0.35, Math.PI - 0.35);
        ctx.stroke();
      }
      break;
    }

    case 'bar_chart':
    case 'line_graph': {
      const bars = [0.35, 0.55, 0.42, 0.78, 0.96];
      bars.forEach((b, i) => {
        const prog = Math.min(1, beatProgress * 2.2 - i * 0.14);
        const hBar = Math.max(8, b * 124 * Math.max(0.15, prog));
        ctx.fillStyle = i === 4 ? '#fde047' : i % 2 === 0 ? pal.accent : pal.secondary;
        ctx.fillRect(-88 + i * 38, 66 - hBar, 28, hBar);
      });
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-102, 68);
      ctx.lineTo(104, 68);
      ctx.stroke();
      break;
    }

    case 'eye_iris': {
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(-98, 0);
      ctx.quadraticCurveTo(0, -68, 98, 0);
      ctx.quadraticCurveTo(0, 68, -98, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = pal.accent;
      ctx.beginPath();
      ctx.arc(0, 0, 34, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#020617';
      ctx.beginPath();
      ctx.arc(0, 0, 16 + Math.sin(t * 3) * 2.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(-10, -10, 7, 0, Math.PI * 2);
      ctx.fill();
      break;
    }

    case 'heart_pulse': {
      const beat = 1 + Math.pow(Math.max(0, Math.sin(t * 5.2)), 6) * 0.14;
      ctx.save();
      ctx.scale(beat, beat);
      ctx.fillStyle = '#f43f5e';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, 68);
      ctx.bezierCurveTo(-92, 16, -86, -68, 0, -24);
      ctx.bezierCurveTo(86, -68, 92, 16, 0, 68);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.restore();
      break;
    }

    case 'sound_wave':
    case 'wave_spectrum': {
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 6;
      ctx.beginPath();
      for (let x = -118; x <= 118; x += 6) {
        const y = Math.sin(x * 0.08 - t * 8) * (46 * (1 - Math.abs(x) / 138));
        if (x === -118) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.strokeStyle = pal.highlight;
      ctx.lineWidth = 4;
      ctx.beginPath();
      for (let x = -118; x <= 118; x += 6) {
        const y = Math.cos(x * 0.12 + t * 6) * (28 * (1 - Math.abs(x) / 138));
        if (x === -118) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      break;
    }

    case 'snowflake': {
      ctx.strokeStyle = '#e0f2fe';
      ctx.lineWidth = 6;
      ctx.rotate(t * 0.5);
      for (let i = 0; i < 6; i++) {
        ctx.rotate(Math.PI / 3);
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(0, -78);
        ctx.moveTo(-18, -42);
        ctx.lineTo(0, -56);
        ctx.lineTo(18, -42);
        ctx.stroke();
      }
      break;
    }

    case 'lightning': {
      ctx.fillStyle = '#fde047';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(16, -92);
      ctx.lineTo(-42, 4);
      ctx.lineTo(4, 4);
      ctx.lineTo(-18, 92);
      ctx.lineTo(48, -12);
      ctx.lineTo(2, -12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      break;
    }

    case 'cell_divide':
    case 'molecule': {
      const split = Math.sin(t * 2.2) * 16;
      ctx.fillStyle = `${pal.accent}cc`;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(-28 - split, 0, 44, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = `${pal.secondary}cc`;
      ctx.beginPath();
      ctx.arc(28 + split, 0, 44, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#fde047';
      ctx.beginPath();
      ctx.arc(-28 - split, 0, 14, 0, Math.PI * 2);
      ctx.arc(28 + split, 0, 14, 0, Math.PI * 2);
      ctx.fill();
      break;
    }

    case 'compass': {
      ctx.fillStyle = '#0f172a';
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.arc(0, 0, 74, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.rotate(Math.sin(t * 2.2) * 0.4);
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.moveTo(0, -56);
      ctx.lineTo(-14, 0);
      ctx.lineTo(14, 0);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.moveTo(0, 56);
      ctx.lineTo(-14, 0);
      ctx.lineTo(14, 0);
      ctx.closePath();
      ctx.fill();
      break;
    }

    case 'rocket': {
      ctx.rotate(-0.35);
      // Exhaust flame
      ctx.fillStyle = '#fb923c';
      ctx.beginPath();
      ctx.moveTo(-16, 48);
      ctx.lineTo(0, 96 + Math.sin(t * 24) * 14);
      ctx.lineTo(16, 48);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#f8fafc';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, -86);
      ctx.quadraticCurveTo(36, -24, 24, 48);
      ctx.lineTo(-24, 48);
      ctx.quadraticCurveTo(-36, -24, 0, -86);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.moveTo(-24, 22);
      ctx.lineTo(-48, 56);
      ctx.lineTo(-20, 48);
      ctx.closePath();
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(24, 22);
      ctx.lineTo(48, 56);
      ctx.lineTo(20, 48);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(0, -14, 14, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      break;
    }

    case 'tree_canopy': {
      ctx.fillStyle = '#78350f';
      ctx.fillRect(-14, 8, 28, 72);
      ctx.fillStyle = '#22c55e';
      ctx.beginPath();
      ctx.arc(0, -28, 48, 0, Math.PI * 2);
      ctx.arc(-38, 0, 34, 0, Math.PI * 2);
      ctx.arc(38, 0, 34, 0, Math.PI * 2);
      ctx.fill();
      break;
    }

    case 'thermometer': {
      const level = 0.45 + 0.45 * (0.5 + 0.5 * Math.sin(t * 2.8));
      ctx.fillStyle = '#e2e8f0';
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, 56, 30, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillRect(-14, -76, 28, 120);
      ctx.strokeRect(-14, -76, 28, 120);
      ctx.fillStyle = '#ef4444';
      ctx.beginPath();
      ctx.arc(0, 56, 22, 0, Math.PI * 2);
      ctx.fill();
      const mercuryH = Math.round(98 * level);
      ctx.fillRect(-7, 46 - mercuryH, 14, mercuryH + 10);
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 3;
      for (let i = 0; i < 4; i++) {
        const ty = -54 + i * 24;
        ctx.beginPath();
        ctx.moveTo(18, ty);
        ctx.lineTo(32, ty);
        ctx.stroke();
      }
      break;
    }

    case 'scale_balance':
    default: {
      const tilt = Math.sin(t * 2.2) * 0.14;
      ctx.fillStyle = pal.highlight;
      ctx.fillRect(-6, -54, 12, 124);
      ctx.fillRect(-46, 66, 92, 12);
      ctx.save();
      ctx.translate(0, -48);
      ctx.rotate(tilt);
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.moveTo(-78, 0);
      ctx.lineTo(78, 0);
      ctx.stroke();
      ctx.fillStyle = pal.accent;
      ctx.beginPath();
      ctx.arc(-78, 36, 22, 0, Math.PI);
      ctx.fill();
      ctx.fillStyle = pal.secondary;
      ctx.beginPath();
      ctx.arc(78, 36, 22, 0, Math.PI);
      ctx.fill();
      ctx.restore();
    }
  }
  ctx.restore();
}
