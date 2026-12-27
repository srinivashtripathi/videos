import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

export interface ThreeSceneProps {
  rigType: string;
  cameraAngle: string;
  lensMm: number;
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
}

interface EnvPalette {
  top: string;
  mid: string;
  bottom: string;
  grid: string;
  particle: string;
  hexBg: number;
  hexGrid: number;
  kind: 'ocean' | 'space' | 'bio' | 'thermal' | 'arctic' | 'desert' | 'maritime' | 'lab';
}

function getEnvPalette(rigType: string): EnvPalette {
  switch (rigType) {
    case 'hydrothermal_vent':
    case 'deep_sea_trench':
    case 'subsea_cable':
      return {
        top: '#02121e',
        mid: '#04263b',
        bottom: '#06374f',
        grid: 'rgba(34, 211, 238, 0.16)',
        particle: 'rgba(103, 232, 249, 0.55)',
        hexBg: 0x041e2e,
        hexGrid: 0x0e4a66,
        kind: 'ocean',
      };
    case 'microbe_chemosynthesis':
    case 'dna_genetics':
      return {
        top: '#041a1a',
        mid: '#092e2e',
        bottom: '#0f3d38',
        grid: 'rgba(52, 211, 153, 0.15)',
        particle: 'rgba(110, 231, 183, 0.5)',
        hexBg: 0x06201f,
        hexGrid: 0x134e4a,
        kind: 'bio',
      };
    case 'pressure_vessel':
    case 'volcano_magma':
    case 'radiation_fungi':
      return {
        top: '#180908',
        mid: '#2a100c',
        bottom: '#3a1810',
        grid: 'rgba(251, 146, 60, 0.16)',
        particle: 'rgba(253, 186, 116, 0.55)',
        hexBg: 0x1c0b09,
        hexGrid: 0x5c2416,
        kind: 'thermal',
      };
    case 'arctic_seed_vault':
      return {
        top: '#091524',
        mid: '#122842',
        bottom: '#1b3a5c',
        grid: 'rgba(147, 197, 253, 0.18)',
        particle: 'rgba(224, 242, 254, 0.65)',
        hexBg: 0x0d1f33,
        hexGrid: 0x264b73,
        kind: 'arctic',
      };
    case 'ancient_monument':
      return {
        top: '#1a120b',
        mid: '#2b1e12',
        bottom: '#3b2918',
        grid: 'rgba(251, 191, 36, 0.15)',
        particle: 'rgba(253, 230, 138, 0.45)',
        hexBg: 0x1e150c,
        hexGrid: 0x573d20,
        kind: 'desert',
      };
    case 'maritime_strait':
      return {
        top: '#061526',
        mid: '#0b2540',
        bottom: '#103559',
        grid: 'rgba(56, 189, 248, 0.16)',
        particle: 'rgba(186, 230, 253, 0.45)',
        hexBg: 0x071b2e,
        hexGrid: 0x164268,
        kind: 'maritime',
      };
    case 'space_telescope':
    case 'voyager_spacecraft':
    case 'gps_relativity_sat':
    case 'planetary_orbit':
      return {
        top: '#03050d',
        mid: '#080e24',
        bottom: '#101836',
        grid: 'rgba(99, 102, 241, 0.16)',
        particle: 'rgba(224, 231, 255, 0.65)',
        hexBg: 0x050816,
        hexGrid: 0x1e2959,
        kind: 'space',
      };
    case 'stickman_desk_burnout':
    case 'stickman_meeting_pain':
    case 'stickman_wallet_cry':
    case 'stickman_brain_overthink':
    case 'stickman_phone_doomscroll':
    case 'stickman_treadmill_ratrace':
      return {
        top: '#0a0b10',
        mid: '#141722',
        bottom: '#1c2030',
        grid: 'rgba(148, 163, 184, 0.16)',
        particle: 'rgba(226, 232, 240, 0.42)',
        hexBg: 0x10121a,
        hexGrid: 0x334155,
        kind: 'lab',
      };
    default:
      return {
        top: '#070b14',
        mid: '#0f172a',
        bottom: '#162238',
        grid: 'rgba(56, 189, 248, 0.16)',
        particle: 'rgba(125, 211, 252, 0.5)',
        hexBg: 0x0b101b,
        hexGrid: 0x1e3a5f,
        kind: 'lab',
      };
  }
}

function buildArrow(color: number, start: THREE.Vector3, end: THREE.Vector3): THREE.Group {
  const grp = new THREE.Group();
  const diff = new THREE.Vector3().subVectors(end, start);
  const len = Math.max(0.2, diff.length());
  const dir = diff.clone().normalize();
  const mat = new THREE.MeshStandardMaterial({
    color,
    emissive: color,
    emissiveIntensity: 0.65,
    roughness: 0.25,
    metalness: 0.2,
  });

  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, len * 0.76, 16), mat);
  shaft.position.copy(start).addScaledVector(dir, len * 0.38);
  shaft.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  shaft.castShadow = true;
  grp.add(shaft);

  const head = new THREE.Mesh(new THREE.ConeGeometry(0.14, len * 0.28, 18), mat);
  head.position.copy(start).addScaledVector(dir, len * 0.86);
  head.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  head.castShadow = true;
  grp.add(head);

  return grp;
}

function project3D(
  pt: THREE.Vector3,
  camera: THREE.PerspectiveCamera,
  width: number,
  height: number,
): { x: number; y: number; z: number } {
  const v = pt.clone().project(camera);
  return {
    x: (v.x * 0.5 + 0.5) * width,
    y: (-v.y * 0.5 + 0.5) * height,
    z: v.z,
  };
}

function drawCanvas3DFallback(
  ctx: CanvasRenderingContext2D,
  rigType: string,
  camera: THREE.PerspectiveCamera,
  t: number,
  u: number,
  width: number,
  height: number,
) {
  const pal = getEnvPalette(rigType);
  const grad = ctx.createLinearGradient(0, 0, 0, height);
  grad.addColorStop(0, pal.top);
  grad.addColorStop(0.6, pal.mid);
  grad.addColorStop(1, pal.bottom);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, width, height);

  // Environment-specific background particles / light shafts
  if (pal.kind === 'ocean') {
    for (let r = 0; r < 5; r++) {
      const rx = width * (0.15 + r * 0.18);
      const rg = ctx.createLinearGradient(rx, 0, rx + 40, height * 0.7);
      rg.addColorStop(0, 'rgba(34, 211, 238, 0.12)');
      rg.addColorStop(1, 'rgba(34, 211, 238, 0)');
      ctx.fillStyle = rg;
      ctx.beginPath();
      ctx.moveTo(rx - 20, 0);
      ctx.lineTo(rx + 25, 0);
      ctx.lineTo(rx + 90, height * 0.75);
      ctx.lineTo(rx - 50, height * 0.75);
      ctx.closePath();
      ctx.fill();
    }
  }

  for (let i = 0; i < 80; i++) {
    const baseX = (Math.sin(i * 12.9898) * 0.5 + 0.5) * width;
    const baseY = (Math.cos(i * 78.233) * 0.5 + 0.5) * height * 0.85;
    const sx = pal.kind === 'ocean' ? baseX + Math.sin(t * 2 + i) * 6 : (baseX + t * 5) % width;
    const sy = pal.kind === 'ocean' || pal.kind === 'thermal' ? (baseY - t * 28 + height) % height : baseY;
    ctx.fillStyle = pal.particle;
    ctx.beginPath();
    ctx.arc(sx, sy, i % 4 === 0 ? 2.4 : 1.3, 0, Math.PI * 2);
    ctx.fill();
  }

  // 3D perspective floor grid
  ctx.strokeStyle = pal.grid;
  ctx.lineWidth = 1;
  for (let gx = -10; gx <= 10; gx += 2) {
    const a = project3D(new THREE.Vector3(gx, -1.6, -10), camera, width, height);
    const b = project3D(new THREE.Vector3(gx, -1.6, 10), camera, width, height);
    if (a.z < 1 && b.z < 1) {
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
  }
  for (let gz = -10; gz <= 10; gz += 2) {
    const a = project3D(new THREE.Vector3(-10, -1.6, gz), camera, width, height);
    const b = project3D(new THREE.Vector3(10, -1.6, gz), camera, width, height);
    if (a.z < 1 && b.z < 1) {
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
  }

  const draw3DArrow = (p0: THREE.Vector3, p1: THREE.Vector3, color: string) => {
    const s = project3D(p0, camera, width, height);
    const e = project3D(p1, camera, width, height);
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = Math.max(4, width * 0.006);
    ctx.beginPath();
    ctx.moveTo(s.x, s.y);
    ctx.lineTo(e.x, e.y);
    ctx.stroke();
    const ang = Math.atan2(e.y - s.y, e.x - s.x);
    const hs = Math.max(10, width * 0.016);
    ctx.beginPath();
    ctx.moveTo(e.x, e.y);
    ctx.lineTo(e.x - Math.cos(ang - 0.45) * hs, e.y - Math.sin(ang - 0.45) * hs);
    ctx.lineTo(e.x - Math.cos(ang + 0.45) * hs, e.y - Math.sin(ang + 0.45) * hs);
    ctx.closePath();
    ctx.fill();
  };

  const drawStickman3D = (
    base: THREE.Vector3,
    pose: 'slump' | 'typing' | 'facepalm' | 'point' | 'run' | 'shock' | 'scroll',
    accent = '#f8fafc',
    mood: 'deadpan' | 'stressed' | 'smug' = 'deadpan',
  ) => {
    const hip = project3D(new THREE.Vector3(base.x, base.y + 0.72, base.z), camera, width, height);
    const sh = project3D(new THREE.Vector3(base.x + (pose === 'slump' ? 0.12 : 0), base.y + (pose === 'slump' ? 1.48 : 1.62), base.z), camera, width, height);
    const headP = project3D(new THREE.Vector3(base.x + (pose === 'slump' ? 0.2 : 0), base.y + (pose === 'slump' ? 1.92 : 2.12), base.z), camera, width, height);

    const shdw = project3D(new THREE.Vector3(base.x, -1.58, base.z), camera, width, height);
    ctx.fillStyle = 'rgba(0,0,0,0.45)';
    ctx.beginPath();
    ctx.ellipse(shdw.x, shdw.y, width * 0.08, height * 0.025, 0, 0, Math.PI * 2);
    ctx.fill();

    const legSwing = pose === 'run' ? Math.sin(t * 11) * 0.55 : 0.22;
    const footL = project3D(new THREE.Vector3(base.x - 0.28 + legSwing * 0.4, base.y, base.z + legSwing * 0.3), camera, width, height);
    const footR = project3D(new THREE.Vector3(base.x + 0.28 - legSwing * 0.4, base.y, base.z - legSwing * 0.3), camera, width, height);

    const drawLimb = (a: { x: number; y: number }, b: { x: number; y: number }, lw = 6) => {
      ctx.strokeStyle = accent;
      ctx.lineWidth = Math.max(4, lw * (width / 540));
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    };

    drawLimb(hip, footL, 7);
    drawLimb(hip, footR, 7);
    drawLimb(hip, sh, 8);

    let handL3 = new THREE.Vector3(base.x - 0.55, base.y + 1.05, base.z + 0.2);
    let handR3 = new THREE.Vector3(base.x + 0.55, base.y + 1.05, base.z + 0.2);
    if (pose === 'typing') {
      handL3 = new THREE.Vector3(base.x + 0.42, base.y + 1.12 + Math.sin(t * 18) * 0.08, base.z + 0.35);
      handR3 = new THREE.Vector3(base.x + 0.56, base.y + 1.12 + Math.cos(t * 18) * 0.08, base.z + 0.25);
    } else if (pose === 'facepalm') {
      handL3 = new THREE.Vector3(base.x + 0.14, base.y + 1.98, base.z + 0.25);
      handR3 = new THREE.Vector3(base.x - 0.38, base.y + 0.95, base.z);
    } else if (pose === 'point') {
      handR3 = new THREE.Vector3(base.x + 0.95, base.y + 1.72 + Math.sin(t * 4) * 0.08, base.z + 0.2);
    } else if (pose === 'shock') {
      handL3 = new THREE.Vector3(base.x - 0.65, base.y + 2.05 + Math.sin(t * 6) * 0.06, base.z + 0.2);
      handR3 = new THREE.Vector3(base.x + 0.65, base.y + 2.05 + Math.cos(t * 6) * 0.06, base.z + 0.2);
    } else if (pose === 'scroll') {
      handL3 = new THREE.Vector3(base.x + 0.42, base.y + 1.38, base.z + 0.3);
      handR3 = new THREE.Vector3(base.x + 0.46, base.y + 1.44 + Math.sin(t * 6) * 0.12, base.z + 0.32);
    } else if (pose === 'run') {
      handL3 = new THREE.Vector3(base.x - 0.45 + Math.cos(t * 11) * 0.4, base.y + 1.35, base.z + 0.2);
      handR3 = new THREE.Vector3(base.x + 0.45 - Math.cos(t * 11) * 0.4, base.y + 1.35, base.z - 0.2);
    }
    drawLimb(sh, project3D(handL3, camera, width, height), 6);
    drawLimb(sh, project3D(handR3, camera, width, height), 6);

    const hr = Math.max(18, width * 0.056);
    const hGrad = ctx.createRadialGradient(headP.x - hr * 0.28, headP.y - hr * 0.28, hr * 0.1, headP.x, headP.y, hr);
    hGrad.addColorStop(0, '#ffffff');
    hGrad.addColorStop(0.65, '#cbd5e1');
    hGrad.addColorStop(1, '#475569');
    ctx.fillStyle = hGrad;
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.arc(headP.x, headP.y, hr, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#0f172a';
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 2.2;
    const eyeY = headP.y - hr * 0.12;
    const eyeDx = hr * 0.32;
    ctx.beginPath();
    ctx.arc(headP.x - eyeDx, eyeY, hr * 0.11, 0, Math.PI * 2);
    ctx.arc(headP.x + eyeDx, eyeY, hr * 0.11, 0, Math.PI * 2);
    ctx.fill();
    if (mood === 'deadpan') {
      ctx.beginPath();
      ctx.moveTo(headP.x - eyeDx - hr * 0.18, eyeY - hr * 0.08);
      ctx.lineTo(headP.x - eyeDx + hr * 0.18, eyeY - hr * 0.08);
      ctx.moveTo(headP.x + eyeDx - hr * 0.18, eyeY - hr * 0.08);
      ctx.lineTo(headP.x + eyeDx + hr * 0.18, eyeY - hr * 0.08);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(headP.x - hr * 0.25, headP.y + hr * 0.36);
      ctx.lineTo(headP.x + hr * 0.25, headP.y + hr * 0.32);
      ctx.stroke();
    } else if (mood === 'stressed') {
      ctx.beginPath();
      ctx.moveTo(headP.x - eyeDx - hr * 0.15, eyeY - hr * 0.28);
      ctx.lineTo(headP.x - eyeDx + hr * 0.15, eyeY - hr * 0.16);
      ctx.moveTo(headP.x + eyeDx + hr * 0.15, eyeY - hr * 0.28);
      ctx.lineTo(headP.x + eyeDx - hr * 0.15, eyeY - hr * 0.16);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(headP.x, headP.y + hr * 0.42, hr * 0.18, Math.PI, 0);
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.arc(headP.x, headP.y + hr * 0.24, hr * 0.24, 0.15, Math.PI - 0.15);
      ctx.stroke();
    }
  };

  if (rigType === 'stickman_desk_burnout') {
    const dL = project3D(new THREE.Vector3(-0.3, -0.45, -0.5), camera, width, height);
    const dR = project3D(new THREE.Vector3(1.6, -0.45, 0.5), camera, width, height);
    ctx.fillStyle = '#334155';
    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 2;
    ctx.fillRect(Math.min(dL.x, dR.x), Math.min(dL.y, dR.y), Math.abs(dR.x - dL.x) + 40, 18);
    const lap = project3D(new THREE.Vector3(0.75, -0.1, 0), camera, width, height);
    ctx.fillStyle = '#38bdf8';
    ctx.fillRect(lap.x - 18, lap.y - 26, 36, 26);
    const mug = project3D(new THREE.Vector3(1.25, -0.35, 0.2), camera, width, height);
    ctx.fillStyle = '#f59e0b';
    ctx.fillRect(mug.x - 8, mug.y - 14, 16, 16);
    drawStickman3D(new THREE.Vector3(-0.55, -1.55, 0), 'typing', '#f8fafc', 'deadpan');
    for (let e = 0; e < 4; e++) {
      const ey = 1.8 - ((t * 0.9 + e * 0.65) % 2.4);
      const ep = project3D(new THREE.Vector3(0.4 + e * 0.35, ey, 0.1), camera, width, height);
      ctx.fillStyle = '#ef4444';
      ctx.fillRect(ep.x - 11, ep.y - 7, 22, 14);
    }
  } else if (rigType === 'stickman_meeting_pain') {
    const tL = project3D(new THREE.Vector3(-1.2, -0.5, 0), camera, width, height);
    const tR = project3D(new THREE.Vector3(1.2, -0.5, 0), camera, width, height);
    ctx.fillStyle = '#475569';
    ctx.fillRect(tL.x, tL.y, tR.x - tL.x, 14);
    drawStickman3D(new THREE.Vector3(-1.25, -1.55, 0), 'facepalm', '#f8fafc', 'stressed');
    drawStickman3D(new THREE.Vector3(1.25, -1.55, 0), 'point', '#fde68a', 'smug');
    const clk = project3D(new THREE.Vector3(0, 1.35, -0.4), camera, width, height);
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(clk.x, clk.y, 26 * (width / 540), 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(clk.x, clk.y);
    ctx.lineTo(clk.x + Math.cos(t * 6) * 18, clk.y + Math.sin(t * 6) * 18);
    ctx.stroke();
  } else if (rigType === 'stickman_wallet_cry') {
    drawStickman3D(new THREE.Vector3(-0.9, -1.55, 0), 'shock', '#f8fafc', 'stressed');
    const cup = project3D(new THREE.Vector3(1.05, -0.6, 0), camera, width, height);
    ctx.fillStyle = '#fbbf24';
    ctx.fillRect(cup.x - 24, cup.y - 38, 48, 64);
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(cup.x - 28, cup.y - 46, 56, 10);
    for (let c = 0; c < 5; c++) {
      const f = (t * 0.8 + c / 5) % 1;
      const cp = project3D(new THREE.Vector3(-0.4 + f * 1.45, -0.2 + Math.sin(f * Math.PI) * 0.9, 0), camera, width, height);
      ctx.fillStyle = '#fbbf24';
      ctx.beginPath();
      ctx.arc(cp.x, cp.y, 8 * (width / 540), 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (rigType === 'stickman_brain_overthink') {
    drawStickman3D(new THREE.Vector3(0, -1.55, 0), 'facepalm', '#f8fafc', 'stressed');
    const br = project3D(new THREE.Vector3(0, 1.45, 0), camera, width, height);
    ctx.strokeStyle = '#ec4899';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(br.x - 18, br.y, 20, t * 3, t * 3 + Math.PI * 1.5);
    ctx.stroke();
    ctx.strokeStyle = '#38bdf8';
    ctx.beginPath();
    ctx.arc(br.x + 18, br.y, 18, -t * 4, -t * 4 + Math.PI * 1.5);
    ctx.stroke();
  } else if (rigType === 'stickman_phone_doomscroll') {
    drawStickman3D(new THREE.Vector3(-0.95, -1.55, 0), 'scroll', '#f8fafc', 'deadpan');
    const ph = project3D(new THREE.Vector3(0.85, -0.2, 0.2), camera, width, height);
    ctx.fillStyle = '#1e293b';
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3;
    ctx.fillRect(ph.x - 38, ph.y - 72, 76, 144);
    ctx.strokeRect(ph.x - 38, ph.y - 72, 76, 144);
    for (let card = 0; card < 4; card++) {
      const cy = ((t * 50 + card * 34) % 120) - 56;
      ctx.fillStyle = card % 2 === 0 ? 'rgba(56, 189, 248, 0.35)' : 'rgba(251, 191, 36, 0.35)';
      ctx.fillRect(ph.x - 28, ph.y + cy, 56, 22);
    }
  } else if (rigType === 'stickman_treadmill_ratrace') {
    const tmL = project3D(new THREE.Vector3(-1.3, -1.45, 0), camera, width, height);
    const tmR = project3D(new THREE.Vector3(1.3, -1.45, 0), camera, width, height);
    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.moveTo(tmL.x, tmL.y);
    ctx.lineTo(tmR.x, tmR.y);
    ctx.stroke();
    drawStickman3D(new THREE.Vector3(-0.2, -1.4, 0), 'run', '#f8fafc', 'deadpan');
    const dol = project3D(new THREE.Vector3(1.25, 0.85 + Math.sin(t * 4) * 0.1, 0), camera, width, height);
    ctx.fillStyle = '#22c55e';
    ctx.fillRect(dol.x - 16, dol.y - 10, 32, 20);
  } else if (rigType === 'hydrothermal_vent') {
    // 3D rocky chimneys venting glowing mineral plumes + Alvin submersible
    const chimneys = [
      { x: -0.9, h: 2.0, r: 0.42 },
      { x: 0.1, h: 2.7, r: 0.55 },
      { x: 1.05, h: 1.7, r: 0.36 },
    ];
    for (const c of chimneys) {
      const baseL = project3D(new THREE.Vector3(c.x - c.r, -1.6, 0), camera, width, height);
      const baseR = project3D(new THREE.Vector3(c.x + c.r, -1.6, 0), camera, width, height);
      const topL = project3D(new THREE.Vector3(c.x - c.r * 0.45, -1.6 + c.h, 0), camera, width, height);
      const topR = project3D(new THREE.Vector3(c.x + c.r * 0.45, -1.6 + c.h, 0), camera, width, height);
      ctx.fillStyle = '#334155';
      ctx.strokeStyle = '#64748b';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(baseL.x, baseL.y);
      ctx.lineTo(topL.x, topL.y);
      ctx.lineTo(topR.x, topR.y);
      ctx.lineTo(baseR.x, baseR.y);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Glowing thermal vent mouth & rising plume particles
      const mouth = project3D(new THREE.Vector3(c.x, -1.6 + c.h, 0), camera, width, height);
      ctx.fillStyle = '#f97316';
      ctx.beginPath();
      ctx.ellipse(mouth.x, mouth.y, width * 0.03, height * 0.01, 0, 0, Math.PI * 2);
      ctx.fill();

      for (let p = 0; p < 7; p++) {
        const life = ((t * 0.7 + p / 7 + c.x * 0.3) % 1);
        const pt = project3D(
          new THREE.Vector3(c.x + Math.sin(t * 2 + p) * 0.25 * life, -1.6 + c.h + life * 2.2, 0),
          camera,
          width,
          height,
        );
        ctx.fillStyle = `rgba(251, 146, 60, ${(1 - life) * 0.65})`;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, (8 + life * 16) * (width / 540), 0, Math.PI * 2);
        ctx.fill();
      }
    }
    // 3D Submersible Alvin with searchlight beam
    const subX = -2.1 + Math.sin(u * Math.PI) * 0.9;
    const subY = 0.85 + Math.sin(t * 1.4) * 0.14;
    const subC = project3D(new THREE.Vector3(subX, subY, 0.5), camera, width, height);
    const beamTarget = project3D(new THREE.Vector3(0.1, -0.2, 0), camera, width, height);
    const bGrad = ctx.createLinearGradient(subC.x, subC.y, beamTarget.x, beamTarget.y);
    bGrad.addColorStop(0, 'rgba(254, 240, 138, 0.45)');
    bGrad.addColorStop(1, 'rgba(254, 240, 138, 0)');
    ctx.fillStyle = bGrad;
    ctx.beginPath();
    ctx.moveTo(subC.x, subC.y);
    ctx.lineTo(beamTarget.x - 45, beamTarget.y + 40);
    ctx.lineTo(beamTarget.x + 45, beamTarget.y - 30);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = '#eab308';
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(subC.x, subC.y, width * 0.08, height * 0.032, -0.1, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#38bdf8';
    ctx.beginPath();
    ctx.arc(subC.x + width * 0.045, subC.y, width * 0.018, 0, Math.PI * 2);
    ctx.fill();
  } else if (rigType === 'microbe_chemosynthesis') {
    // Translucent 3D bacterial cell + orbiting H2S / CO2 / ATP molecules
    const cell = project3D(new THREE.Vector3(0, 0.25, 0), camera, width, height);
    const rad = width * 0.19;
    const cGrad = ctx.createRadialGradient(cell.x - rad * 0.25, cell.y - rad * 0.25, rad * 0.1, cell.x, cell.y, rad);
    cGrad.addColorStop(0, 'rgba(52, 211, 153, 0.45)');
    cGrad.addColorStop(0.7, 'rgba(16, 185, 129, 0.22)');
    cGrad.addColorStop(1, 'rgba(6, 78, 59, 0.85)');
    ctx.fillStyle = cGrad;
    ctx.strokeStyle = '#34d399';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.ellipse(cell.x, cell.y, rad * 1.25, rad * 0.88, Math.sin(t * 0.5) * 0.1, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Inner nucleus + reaction molecules
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(cell.x, cell.y, rad * 0.28 * (1 + Math.sin(t * 3) * 0.08), 0, Math.PI * 2);
    ctx.fill();

    for (let m = 0; m < 8; m++) {
      const ang = t * 1.2 + (m * Math.PI * 2) / 8;
      const mx = Math.cos(ang) * 2.1;
      const my = 0.25 + Math.sin(ang * 2) * 0.7;
      const mz = Math.sin(ang) * 1.6;
      const mp = project3D(new THREE.Vector3(mx, my, mz), camera, width, height);
      ctx.strokeStyle = 'rgba(52, 211, 153, 0.45)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(cell.x, cell.y);
      ctx.lineTo(mp.x, mp.y);
      ctx.stroke();
      ctx.fillStyle = m % 2 === 0 ? '#38bdf8' : '#f97316';
      ctx.beginPath();
      ctx.arc(mp.x, mp.y, width * 0.022, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (rigType === 'pressure_vessel') {
    // 3D cylindrical pressure column + downward pressure vectors + thermal core
    const topC = project3D(new THREE.Vector3(0, 1.45, 0), camera, width, height);
    const botC = project3D(new THREE.Vector3(0, -1.25, 0), camera, width, height);
    const wPx = width * 0.22;
    const cylGrad = ctx.createLinearGradient(topC.x - wPx, topC.y, topC.x + wPx, topC.y);
    cylGrad.addColorStop(0, 'rgba(56, 189, 248, 0.15)');
    cylGrad.addColorStop(0.5, 'rgba(249, 115, 22, 0.35)');
    cylGrad.addColorStop(1, 'rgba(56, 189, 248, 0.15)');
    ctx.fillStyle = cylGrad;
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 2.5;
    ctx.fillRect(topC.x - wPx, topC.y, wPx * 2, botC.y - topC.y);
    ctx.strokeRect(topC.x - wPx, topC.y, wPx * 2, botC.y - topC.y);

    // Superheated thermal core at base
    ctx.fillStyle = '#f97316';
    ctx.beginPath();
    ctx.ellipse(botC.x, botC.y - 12, wPx * 0.85, 18, 0, 0, Math.PI * 2);
    ctx.fill();

    // Downward crushing pressure arrows
    draw3DArrow(new THREE.Vector3(-0.75, 2.3, 0), new THREE.Vector3(-0.75, 1.3, 0), '#38bdf8');
    draw3DArrow(new THREE.Vector3(0.75, 2.3, 0), new THREE.Vector3(0.75, 1.3, 0), '#38bdf8');
    draw3DArrow(new THREE.Vector3(0, -1.1, 0), new THREE.Vector3(0, 0.2, 0), '#fbbf24');
  } else if (rigType === 'deep_sea_trench') {
    // V-shaped subduction trench walls + descending bathyscaphe
    const leftTop = project3D(new THREE.Vector3(-3.2, 0.8, 0), camera, width, height);
    const leftBot = project3D(new THREE.Vector3(-0.5, -1.6, 0), camera, width, height);
    const rightBot = project3D(new THREE.Vector3(0.5, -1.6, 0), camera, width, height);
    const rightTop = project3D(new THREE.Vector3(3.2, 0.8, 0), camera, width, height);
    ctx.fillStyle = '#0f293a';
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(leftTop.x, leftTop.y);
    ctx.lineTo(leftBot.x, leftBot.y);
    ctx.lineTo(rightBot.x, rightBot.y);
    ctx.lineTo(rightTop.x, rightTop.y);
    ctx.stroke();
    const depthY = 1.0 - u * 2.1;
    const pod = project3D(new THREE.Vector3(0, depthY, 0), camera, width, height);
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(pod.x, pod.y, width * 0.036, 0, Math.PI * 2);
    ctx.fill();
    // Sonar ring
    ctx.strokeStyle = `rgba(34, 211, 238, ${1 - ((t * 0.8) % 1)})`;
    ctx.beginPath();
    ctx.arc(pod.x, pod.y, ((t * 0.8) % 1) * width * 0.25, 0, Math.PI * 2);
    ctx.stroke();
  } else if (rigType === 'subsea_cable') {
    // 3D armored cable running across seafloor with pulsing light packets
    const pA = project3D(new THREE.Vector3(-3.4, -0.3, -0.8), camera, width, height);
    const pB = project3D(new THREE.Vector3(3.4, -0.3, 0.8), camera, width, height);
    ctx.strokeStyle = '#475569';
    ctx.lineWidth = 24 * (width / 540);
    ctx.beginPath();
    ctx.moveTo(pA.x, pA.y);
    ctx.lineTo(pB.x, pB.y);
    ctx.stroke();
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 6 * (width / 540);
    ctx.beginPath();
    ctx.moveTo(pA.x, pA.y);
    ctx.lineTo(pB.x, pB.y);
    ctx.stroke();
    for (let k = 0; k < 5; k++) {
      const f = (t * 0.8 + k / 5) % 1;
      const pk = project3D(new THREE.Vector3(-3.4 + f * 6.8, -0.3, -0.8 + f * 1.6), camera, width, height);
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.arc(pk.x, pk.y, 7 * (width / 540), 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (rigType === 'space_telescope') {
    // 18-segment hexagonal gold mirror + silver sunshield
    const shieldL = project3D(new THREE.Vector3(-1.8, -0.6, 0), camera, width, height);
    const shieldR = project3D(new THREE.Vector3(1.8, -0.6, 0), camera, width, height);
    ctx.strokeStyle = '#cbd5e1';
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(shieldL.x, shieldL.y);
    ctx.lineTo(shieldR.x, shieldR.y);
    ctx.stroke();

    const hexOffsets = [
      [0, 0], [0.55, 0], [-0.55, 0], [0.27, 0.48], [-0.27, 0.48], [0.27, -0.48], [-0.27, -0.48],
    ];
    for (const [hx, hy] of hexOffsets) {
      const hp = project3D(new THREE.Vector3(hx, 0.55 + hy, 0), camera, width, height);
      ctx.fillStyle = '#f59e0b';
      ctx.strokeStyle = '#fef3c7';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(hp.x, hp.y, width * 0.04, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    draw3DArrow(new THREE.Vector3(0, 2.2, 1.5), new THREE.Vector3(0, 0.7, 0.1), '#ef4444');
  } else if (rigType === 'voyager_spacecraft') {
    // High-gain parabolic dish + magnetometer boom + gold record
    const dish = project3D(new THREE.Vector3(0, 0.4, 0), camera, width, height);
    ctx.fillStyle = '#e2e8f0';
    ctx.beginPath();
    ctx.ellipse(dish.x, dish.y, width * 0.14, height * 0.06, 0.25, 0, Math.PI * 2);
    ctx.fill();
    const boomEnd = project3D(new THREE.Vector3(2.8, 0.9, -0.5), camera, width, height);
    ctx.strokeStyle = '#94a3b8';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(dish.x, dish.y);
    ctx.lineTo(boomEnd.x, boomEnd.y);
    ctx.stroke();
    const rec = project3D(new THREE.Vector3(-0.6, 0.05, 0.6), camera, width, height);
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(rec.x, rec.y, width * 0.04, 0, Math.PI * 2);
    ctx.fill();
  } else if (rigType === 'gps_relativity_sat') {
    const earth = project3D(new THREE.Vector3(0, 0.1, 0), camera, width, height);
    ctx.fillStyle = '#2563eb';
    ctx.beginPath();
    ctx.arc(earth.x, earth.y, width * 0.13, 0, Math.PI * 2);
    ctx.fill();
    for (let s = 0; s < 3; s++) {
      const a = t * 0.9 + (s * Math.PI * 2) / 3;
      const sat = project3D(new THREE.Vector3(Math.cos(a) * 2.4, 0.2 + Math.sin(a) * 0.9, Math.sin(a) * 2.4), camera, width, height);
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.45)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(earth.x, earth.y);
      ctx.lineTo(sat.x, sat.y);
      ctx.stroke();
      ctx.fillStyle = '#fbbf24';
      ctx.fillRect(sat.x - 10, sat.y - 6, 20, 12);
    }
  } else if (rigType === 'arctic_seed_vault') {
    const peak = project3D(new THREE.Vector3(0, 1.8, 0), camera, width, height);
    const mL = project3D(new THREE.Vector3(-2.6, -1.5, 0), camera, width, height);
    const mR = project3D(new THREE.Vector3(2.6, -1.5, 0), camera, width, height);
    ctx.fillStyle = '#e2e8f0';
    ctx.beginPath();
    ctx.moveTo(mL.x, mL.y);
    ctx.lineTo(peak.x, peak.y);
    ctx.lineTo(mR.x, mR.y);
    ctx.closePath();
    ctx.fill();
    const door = project3D(new THREE.Vector3(0, -0.5, 0.2), camera, width, height);
    ctx.fillStyle = '#0f172a';
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3;
    ctx.fillRect(door.x - 24, door.y - 36, 48, 72);
    ctx.strokeRect(door.x - 24, door.y - 36, 48, 72);
  } else if (rigType === 'radiation_fungi') {
    const wall = project3D(new THREE.Vector3(0, 0.2, 0), camera, width, height);
    ctx.fillStyle = '#334155';
    ctx.fillRect(wall.x - width * 0.16, wall.y - height * 0.08, width * 0.32, height * 0.16);
    for (let f = -2; f <= 2; f++) {
      const fp = project3D(new THREE.Vector3(f * 0.55, 0.9, 0), camera, width, height);
      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#a855f7';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(fp.x, fp.y, width * 0.04, Math.PI, 0);
      ctx.fill();
      ctx.stroke();
    }
    draw3DArrow(new THREE.Vector3(-2.0, 1.8, 0), new THREE.Vector3(-0.3, 0.8, 0), '#a855f7');
  } else if (rigType === 'volcano_magma') {
    const vL = project3D(new THREE.Vector3(-2.4, -1.5, 0), camera, width, height);
    const vR = project3D(new THREE.Vector3(2.4, -1.5, 0), camera, width, height);
    const cL = project3D(new THREE.Vector3(-0.5, 1.1, 0), camera, width, height);
    const cR = project3D(new THREE.Vector3(0.5, 1.1, 0), camera, width, height);
    ctx.fillStyle = '#451a03';
    ctx.beginPath();
    ctx.moveTo(vL.x, vL.y);
    ctx.lineTo(cL.x, cL.y);
    ctx.lineTo(cR.x, cR.y);
    ctx.lineTo(vR.x, vR.y);
    ctx.closePath();
    ctx.fill();
    draw3DArrow(new THREE.Vector3(0, -1.2, 0), new THREE.Vector3(0, 1.8, 0), '#f97316');
  } else if (rigType === 'dna_genetics') {
    for (let i = 0; i < 14; i++) {
      const y = -1.2 + i * 0.22;
      const a = t * 2.2 + i * 0.48;
      const p1 = project3D(new THREE.Vector3(Math.cos(a) * 0.9, y, Math.sin(a) * 0.9), camera, width, height);
      const p2 = project3D(new THREE.Vector3(-Math.cos(a) * 0.9, y, -Math.sin(a) * 0.9), camera, width, height);
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.65)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.stroke();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(p1.x, p1.y, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#34d399';
      ctx.beginPath();
      ctx.arc(p2.x, p2.y, 7, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (rigType === 'maritime_strait') {
    const chL = project3D(new THREE.Vector3(-2.5, -0.5, 0), camera, width, height);
    const chR = project3D(new THREE.Vector3(2.5, -0.5, 0), camera, width, height);
    ctx.fillStyle = '#3f6212';
    ctx.fillRect(chL.x - 60, chL.y - 30, 110, 60);
    ctx.fillRect(chR.x - 50, chR.y - 30, 110, 60);
    const ship = project3D(new THREE.Vector3(0, -0.4, -1.5 + ((t * 0.6) % 3)), camera, width, height);
    ctx.fillStyle = '#f97316';
    ctx.fillRect(ship.x - 18, ship.y - 8, 36, 16);
  } else if (rigType === 'helicopter_lift') {
    const yOff = -0.45 + Math.sin(u * Math.PI * 0.5) * 1.15;
    const bodyC = project3D(new THREE.Vector3(0, yOff, 0), camera, width, height);
    const tailEnd = project3D(new THREE.Vector3(-2.9, yOff + 0.15, 0), camera, width, height);
    const rotorHub = project3D(new THREE.Vector3(0, yOff + 0.92, 0), camera, width, height);

    ctx.strokeStyle = '#1d70b8';
    ctx.lineWidth = Math.max(8, width * 0.014);
    ctx.beginPath();
    ctx.moveTo(bodyC.x, bodyC.y);
    ctx.lineTo(tailEnd.x, tailEnd.y);
    ctx.stroke();

    const rx = width * 0.13;
    const ry = height * 0.13;
    const fGrad = ctx.createRadialGradient(bodyC.x + rx * 0.25, bodyC.y - ry * 0.3, rx * 0.1, bodyC.x, bodyC.y, rx * 1.2);
    fGrad.addColorStop(0, '#60a5fa');
    fGrad.addColorStop(0.5, '#1d70b8');
    fGrad.addColorStop(1, '#0f294a');
    ctx.fillStyle = fGrad;
    ctx.beginPath();
    ctx.ellipse(bodyC.x, bodyC.y, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();

    for (let b = 0; b < 4; b++) {
      const a = t * 18.0 + (b * Math.PI) / 2;
      const tip = project3D(new THREE.Vector3(Math.cos(a) * 2.4, yOff + 0.92, Math.sin(a) * 2.4), camera, width, height);
      ctx.strokeStyle = '#cbd5e1';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(rotorHub.x, rotorHub.y);
      ctx.lineTo(tip.x, tip.y);
      ctx.stroke();
    }
    draw3DArrow(new THREE.Vector3(0, yOff + 1.05, 0), new THREE.Vector3(0, yOff + 2.6, 0), '#22c55e');
    draw3DArrow(new THREE.Vector3(-2.9, yOff + 0.25, 0.2), new THREE.Vector3(-2.9, yOff + 0.25, 1.4), '#f97316');
  } else if (rigType === 'planetary_orbit' || rigType === 'geopolitical_globe') {
    const center = project3D(new THREE.Vector3(0, 0.2, 0), camera, width, height);
    const rad = width * 0.16;
    const pGrad = ctx.createRadialGradient(center.x - rad * 0.3, center.y - rad * 0.3, rad * 0.1, center.x, center.y, rad);
    pGrad.addColorStop(0, '#60a5fa');
    pGrad.addColorStop(0.6, '#1d4ed8');
    pGrad.addColorStop(1, '#081229');
    ctx.fillStyle = pGrad;
    ctx.beginPath();
    ctx.arc(center.x, center.y, rad, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = 'rgba(56, 189, 248, 0.65)';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    for (let i = 0; i <= 64; i++) {
      const a = (i / 64) * Math.PI * 2;
      const p = project3D(new THREE.Vector3(Math.cos(a) * 2.55, 0.2 + Math.sin(a) * 0.6, Math.sin(a) * 2.55), camera, width, height);
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    }
    ctx.stroke();

    const sat = project3D(new THREE.Vector3(Math.cos(t * 0.8) * 2.55, 0.2 + Math.sin(t * 0.8) * 0.6, Math.sin(t * 0.8) * 2.55), camera, width, height);
    ctx.fillStyle = '#f59e0b';
    ctx.fillRect(sat.x - 10, sat.y - 10, 20, 20);
  } else if (rigType === 'mechanical_gears') {
    const drawGear2D = (cx3: number, r3: number, teeth: number, rot: number, col: string) => {
      const c = project3D(new THREE.Vector3(cx3, 0.25, 0), camera, width, height);
      const edge = project3D(new THREE.Vector3(cx3 + r3, 0.25, 0), camera, width, height);
      const rPx = Math.max(24, Math.hypot(edge.x - c.x, edge.y - c.y));
      ctx.save();
      ctx.translate(c.x, c.y);
      ctx.rotate(rot);
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.arc(0, 0, rPx, 0, Math.PI * 2);
      ctx.fill();
      for (let i = 0; i < teeth; i++) {
        ctx.save();
        ctx.rotate((i / teeth) * Math.PI * 2);
        ctx.fillRect(rPx - 4, -6, 14, 12);
        ctx.restore();
      }
      ctx.fillStyle = '#0f172a';
      ctx.beginPath();
      ctx.arc(0, 0, rPx * 0.32, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    };
    drawGear2D(-1.05, 1.05, 14, t * 0.9, '#d97706');
    drawGear2D(0.95, 0.72, 10, -t * 1.35 + 0.15, '#14b8a6');
    draw3DArrow(new THREE.Vector3(-1.05, 1.7, 0), new THREE.Vector3(0.95, 1.7, 0), '#f59e0b');
  } else if (rigType === 'ancient_monument') {
    for (let lvl = 0; lvl < 6; lvl++) {
      const w = 3.2 - lvl * 0.48;
      const y = -1.2 + lvl * 0.44;
      const xShift = lvl === 2 ? Math.sin(Math.min(1, u * 1.4) * Math.PI * 0.5) * 0.9 : 0;
      const pL = project3D(new THREE.Vector3(-w * 0.5 + xShift, y, 0), camera, width, height);
      const pR = project3D(new THREE.Vector3(w * 0.5 + xShift, y + 0.38, 0), camera, width, height);
      ctx.fillStyle = lvl === 5 ? '#fbbf24' : '#d6c39c';
      ctx.strokeStyle = '#475569';
      ctx.lineWidth = 2;
      ctx.fillRect(Math.min(pL.x, pR.x), Math.min(pL.y, pR.y), Math.abs(pR.x - pL.x), Math.abs(pR.y - pL.y));
      ctx.strokeRect(Math.min(pL.x, pR.x), Math.min(pL.y, pR.y), Math.abs(pR.x - pL.x), Math.abs(pR.y - pL.y));
    }
  } else {
    const core = project3D(new THREE.Vector3(0, 0.25, 0), camera, width, height);
    ctx.fillStyle = '#f97316';
    ctx.beginPath();
    ctx.arc(core.x, core.y, width * 0.045 * (1 + Math.sin(t * 4) * 0.08), 0, Math.PI * 2);
    ctx.fill();
    for (let i = 0; i < 18; i++) {
      const y = 0.25 + Math.sin(t * 3.5 + i * 0.55) * 0.85;
      const orb = project3D(new THREE.Vector3(-2.7 + i * 0.32, y, 0), camera, width, height);
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(orb.x, orb.y, width * 0.015, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

export const ThreeScene: React.FC<ThreeSceneProps> = ({
  rigType,
  cameraAngle,
  lensMm,
  frame,
  fps,
  durationInFrames,
  width,
  height,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef<{
    mode: 'webgl' | 'canvas2d';
    renderer?: THREE.WebGLRenderer;
    ctx?: CanvasRenderingContext2D;
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    update: (t: number, u: number) => void;
  } | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const minFov = height > width ? 38 : 24;
    const fov = Math.max(minFov, Math.min(68, (35 / Math.max(18, lensMm || 35)) * 45));
    const camera = new THREE.PerspectiveCamera(fov, width / height, 0.1, 100);
    const scene = new THREE.Scene();

    let renderer: THREE.WebGLRenderer | undefined;
    let ctx: CanvasRenderingContext2D | undefined;
    let mode: 'webgl' | 'canvas2d' = 'webgl';

    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, preserveDrawingBuffer: true });
      renderer.setSize(width, height, false);
      renderer.setPixelRatio(1);
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.15;
    } catch {
      mode = 'canvas2d';
      canvas.width = width;
      canvas.height = height;
      ctx = canvas.getContext('2d') || undefined;
    }

    let updateFn = (_t: number, _u: number) => {};

    if (mode === 'webgl' && renderer) {
      const pal = getEnvPalette(rigType);
      scene.background = new THREE.Color(pal.hexBg);
      scene.fog = new THREE.FogExp2(pal.hexBg, 0.045);

      scene.add(new THREE.AmbientLight(0x8aa4c8, 0.6));
      const keyLight = new THREE.DirectionalLight(0xfff1dc, 2.3);
      keyLight.position.set(6, 10, 7);
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.set(1024, 1024);
      scene.add(keyLight);

      const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
      rimLight.position.set(-7, 5, -6);
      scene.add(rimLight);

      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(40, 40),
        new THREE.MeshStandardMaterial({ color: pal.hexBg, roughness: 0.6, metalness: 0.25 }),
      );
      floor.rotation.x = -Math.PI / 2;
      floor.position.y = -1.6;
      floor.receiveShadow = true;
      scene.add(floor);

      const grid = new THREE.GridHelper(30, 30, pal.hexGrid, pal.hexBg);
      grid.position.y = -1.58;
      scene.add(grid);

      if (rigType === 'hydrothermal_vent') {
        const rockMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.9, metalness: 0.1 });
        const glowMat = new THREE.MeshStandardMaterial({ color: 0xf97316, emissive: 0xea580c, emissiveIntensity: 1.2 });
        const chimney = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.65, 2.6, 16), rockMat);
        chimney.position.set(0.1, -0.3, 0);
        scene.add(chimney);
        const ventMouth = new THREE.Mesh(new THREE.SphereGeometry(0.26, 16, 12), glowMat);
        ventMouth.position.set(0.1, 1.0, 0);
        scene.add(ventMouth);
        const sub = new THREE.Mesh(
          new THREE.SphereGeometry(0.5, 24, 16),
          new THREE.MeshStandardMaterial({ color: 0xeab308, roughness: 0.3, metalness: 0.5 }),
        );
        sub.scale.set(1.5, 0.85, 0.9);
        sub.position.set(-1.7, 0.8, 0.6);
        scene.add(sub);
        updateFn = (t) => {
          sub.position.y = 0.8 + Math.sin(t * 1.4) * 0.15;
          ventMouth.scale.setScalar(1 + Math.sin(t * 5) * 0.12);
        };
      } else if (rigType === 'microbe_chemosynthesis' || rigType === 'dna_genetics') {
        const cell = new THREE.Mesh(
          new THREE.SphereGeometry(1.25, 32, 24),
          new THREE.MeshStandardMaterial({ color: 0x10b981, transparent: true, opacity: 0.42, roughness: 0.2 }),
        );
        cell.scale.set(1.3, 0.9, 0.9);
        scene.add(cell);
        const core = new THREE.Mesh(
          new THREE.SphereGeometry(0.42, 24, 16),
          new THREE.MeshStandardMaterial({ color: 0xfbbf24, emissive: 0xd97706, emissiveIntensity: 0.8 }),
        );
        scene.add(core);
        updateFn = (t) => {
          cell.rotation.y = t * 0.5;
          core.scale.setScalar(1 + Math.sin(t * 3) * 0.1);
        };
      } else if (rigType === 'helicopter_lift') {
        const rig = new THREE.Group();
        scene.add(rig);
        const bodyMat = new THREE.MeshStandardMaterial({ color: 0x1d70b8, roughness: 0.28, metalness: 0.45 });
        const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.4, metalness: 0.65 });
        const body = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), bodyMat);
        body.scale.set(1.55, 0.78, 0.85);
        rig.add(body);
        const mainRotor = new THREE.Group();
        mainRotor.position.set(0, 0.92, 0);
        for (let b = 0; b < 4; b++) {
          const blade = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.03, 0.15), darkMat);
          blade.rotation.y = (b * Math.PI) / 2;
          mainRotor.add(blade);
        }
        rig.add(mainRotor);
        rig.add(buildArrow(0x22c55e, new THREE.Vector3(0, 1.05, 0), new THREE.Vector3(0, 2.65, 0)));
        updateFn = (t, u) => {
          mainRotor.rotation.y = t * 18.0;
          rig.position.y = -0.45 + Math.sin(u * Math.PI * 0.5) * 1.15;
        };
      } else if (rigType === 'mechanical_gears') {
        const g1 = new THREE.Mesh(
          new THREE.CylinderGeometry(1.1, 1.1, 0.24, 36),
          new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.3, metalness: 0.82 }),
        );
        g1.rotation.x = Math.PI / 2;
        g1.position.set(-1.1, 0.2, 0);
        scene.add(g1);
        const g2 = new THREE.Mesh(
          new THREE.CylinderGeometry(0.76, 0.76, 0.24, 24),
          new THREE.MeshStandardMaterial({ color: 0x14b8a6, roughness: 0.3, metalness: 0.82 }),
        );
        g2.rotation.x = Math.PI / 2;
        g2.position.set(0.95, 0.2, 0);
        scene.add(g2);
        updateFn = (t) => {
          g1.rotation.z = t * 0.9;
          g2.rotation.z = -t * 1.35;
        };
      } else if (rigType === 'ancient_monument') {
        const stoneMat = new THREE.MeshStandardMaterial({ color: 0xd6c39c, roughness: 0.8, metalness: 0.05 });
        let cutaway: THREE.Mesh | null = null;
        for (let lvl = 0; lvl < 6; lvl++) {
          const w = 3.2 - lvl * 0.48;
          const tier = new THREE.Mesh(new THREE.BoxGeometry(w, 0.42, w), stoneMat);
          tier.position.set(0, -1.2 + lvl * 0.44, 0);
          scene.add(tier);
          if (lvl === 2) cutaway = tier;
        }
        updateFn = (_t, u) => {
          if (cutaway) cutaway.position.x = Math.sin(Math.min(1, u * 1.4) * Math.PI * 0.5) * 0.95;
        };
      } else {
        const core = new THREE.Mesh(
          new THREE.SphereGeometry(1.15, 36, 24),
          new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.4, metalness: 0.25 }),
        );
        scene.add(core);
        const sat = new THREE.Mesh(
          new THREE.BoxGeometry(0.4, 0.4, 0.4),
          new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.25, metalness: 0.85 }),
        );
        const pivot = new THREE.Group();
        sat.position.set(2.3, 0.2, 0);
        pivot.add(sat);
        scene.add(pivot);
        updateFn = (t) => {
          core.rotation.y = t * 0.4;
          pivot.rotation.y = t * 0.85;
        };
      }
    }

    stateRef.current = { mode, renderer, ctx, scene, camera, update: updateFn };

    return () => {
      renderer?.dispose();
      stateRef.current = null;
    };
  }, [rigType, lensMm, width, height]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st) return;
    const t = frame / Math.max(1, fps);
    const u = frame / Math.max(1, durationInFrames - 1);

    const isPortrait = height > width;
    const zMul = isPortrait ? 1.32 : 1.0;
    const ang = (cameraAngle || '').toLowerCase();
    let p0 = new THREE.Vector3(-3.2, 2.2, 8.6 * zMul);
    let p1 = new THREE.Vector3(2.4, 2.0, 7.8 * zMul);
    if (ang.includes('low-angle')) {
      p0 = new THREE.Vector3(-2.4, -0.1, 7.6 * zMul);
      p1 = new THREE.Vector3(2.0, 0.5, 7.0 * zMul);
    } else if (ang.includes('high-angle') || ang.includes('dutch')) {
      p0 = new THREE.Vector3(-2.6, 4.6, 7.8 * zMul);
      p1 = new THREE.Vector3(2.2, 4.0, 7.2 * zMul);
    } else if (ang.includes('macro')) {
      p0 = new THREE.Vector3(-1.0, 0.9, (isPortrait ? 7.4 : 5.2));
      p1 = new THREE.Vector3(1.0, 0.7, (isPortrait ? 6.8 : 4.8));
    } else if (ang.includes('over-the-shoulder')) {
      p0 = new THREE.Vector3(-3.6, 1.9, 6.8 * zMul);
      p1 = new THREE.Vector3(-1.4, 1.7, 7.2 * zMul);
    }

    st.camera.position.lerpVectors(p0, p1, u);
    st.camera.lookAt(0, 0.2, 0);
    st.camera.updateMatrixWorld();

    if (st.mode === 'webgl' && st.renderer) {
      st.update(t, u);
      st.renderer.render(st.scene, st.camera);
    } else if (st.ctx) {
      drawCanvas3DFallback(st.ctx, rigType, st.camera, t, u, width, height);
    }
  }, [frame, fps, durationInFrames, cameraAngle, rigType, width, height]);

  return <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />;
};
