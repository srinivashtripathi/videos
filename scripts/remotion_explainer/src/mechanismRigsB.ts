import {
  RigFn, TAU, clamp, lerp, smooth, tri, part, gear, fillStroke, hatch, box, disc, rod, pin, spring, arrow, curvedArrow, hexA,
  roundRect, glowDot, label, flowParticles, hash01,
} from './mechanismCore';

// ---------- PISTON ENGINE / PUMP (four_stroke, crank_slider[pump]) ----------
export const engineRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const pump = rc.mode === 'pump';
  rc.offsets = { piston: { x: 0, y: -120 }, conrod: { x: 180, y: 40 }, crank: { x: 0, y: 200 }, intake_valve: { x: -170, y: -260 }, exhaust_valve: { x: 170, y: -260 }, spark: { x: 0, y: -330 } };
  const omega = pump ? 1.6 : 3.2;
  const theta = t * omega;
  const R = 90, L = 230;
  const crankX = 0, crankY = 250;
  const pinX = crankX + R * Math.sin(theta);
  const pinY = crankY - R * Math.cos(theta);
  const pistonY = crankY - (R * Math.cos(theta) + Math.sqrt(L * L - (R * Math.sin(theta)) ** 2));
  const cycle = ((theta / TAU) % 2 + 2) % 2; // 0..2 revolutions per 4-stroke
  const stroke = Math.floor(cycle * 2); // 0 intake 1 comp 2 power 3 exhaust
  const within = (cycle * 2) % 1;
  const bore = 150, topY = -250;
  const gasColors = ['#38BDF8', '#A78BFA', '#FB923C', '#94A3B8'];
  // cylinder walls
  box(rc, -bore - 26, topY - 40, 26, 330, p.metalDark, 4);
  box(rc, bore, topY - 40, 26, 330, p.metalDark, 4);
  // gas charge
  if (!rc.xray) {
    ctx.save();
    const gc = pump ? '#38BDF8' : gasColors[stroke];
    const glow = stroke === 2 ? 0.8 * (1 - within) : 0.25;
    ctx.fillStyle = hexA(gc, 0.25 + glow * 0.5);
    ctx.fillRect(-bore, topY - 40, bore * 2, Math.max(4, pistonY - 40 - (topY - 40)));
    ctx.restore();
    if (stroke === 2 && within < 0.25 && !pump) {
      for (let i = 0; i < 14; i++) { const a = hash01(i, 3) * TAU; const r = 30 + within * 300 * hash01(i, 5); glowDot(ctx, Math.cos(a) * r * 0.5, topY + 20 + Math.sin(a) * r * 0.5, 8 + 10 * hash01(i), '#FDBA74', 1 - within * 4); }
    }
    if (pump && pistonY < 0) {
      // heat shimmer when compressing
      for (let i = 0; i < 5; i++) glowDot(ctx, -100 + i * 50, topY - 60 - ((t * 60 + i * 30) % 80), 5, '#FB923C', 0.5);
    }
  }
  part(rc, 'crank', { x: crankX, y: crankY }, () => {
    disc(rc, crankX, crankY, 130, p.metal, 4);
    ctx.save(); ctx.translate(crankX, crankY); ctx.rotate(theta);
    roundRect(ctx, -34, -R - 20, 68, R + 60, 22); fillStroke(rc, p.metalLight, 3);
    hatch(rc, () => roundRect(ctx, -34, -R - 20, 68, R + 60, 22));
    ctx.beginPath(); ctx.arc(0, 60, 60, 0, TAU); fillStroke(rc, p.metalDark, 3); // counterweight
    ctx.restore();
    pin(rc, crankX, crankY, 14);
  });
  part(rc, 'conrod', { x: (pinX + 0) / 2, y: (pinY + pistonY) / 2 }, () => { rod(rc, pinX, pinY, 0, pistonY, 34, p.metalLight); pin(rc, pinX, pinY, 12); });
  part(rc, 'piston', { x: 0, y: pistonY - 40 }, () => {
    box(rc, -bore, pistonY - 80, bore * 2, 96, p.accent, 10);
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark; ctx.lineWidth = 4;
    for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.moveTo(-bore, pistonY - 66 + i * 14); ctx.lineTo(bore, pistonY - 66 + i * 14); ctx.stroke(); }
    ctx.restore();
    pin(rc, 0, pistonY, 12);
  });
  // head + valves
  box(rc, -bore - 26, topY - 120, bore * 2 + 52, 80, p.metalDark, 10);
  const inLift = pump ? (theta % TAU > Math.PI ? 1 : 0) * 18 : (stroke === 0 ? Math.sin(within * Math.PI) * 26 : 0);
  const exLift = pump ? (theta % TAU <= Math.PI ? 1 : 0) * 18 : (stroke === 3 ? Math.sin(within * Math.PI) * 26 : 0);
  const drawValve = (x: number, lift: number, col: string, portDir: number) => {
    rod(rc, x, topY - 200 + lift, x, topY - 50 + lift, 14, p.metalLight);
    ctx.beginPath(); ctx.moveTo(x - 46, topY - 50 + lift); ctx.lineTo(x + 46, topY - 50 + lift); ctx.lineTo(x + 30, topY - 28 + lift); ctx.lineTo(x - 30, topY - 28 + lift); ctx.closePath();
    fillStroke(rc, col, 3);
    spring(rc, x - 22, topY - 200, x - 22, topY - 110, 5, 10, p.accent2, 3);
    spring(rc, x + 22, topY - 200, x + 22, topY - 110, 5, 10, p.accent2, 3);
    if (!rc.xray && lift > 4) flowParticles(ctx, [{ x: x + portDir * 200, y: topY - 150 }, { x: x + portDir * 40, y: topY - 90 }, { x: x, y: topY + 10 }], t, 10, 260, col, 5, portDir + 5);
  };
  part(rc, 'intake_valve', { x: -95, y: topY - 130 }, () => drawValve(-95, inLift, pump ? p.accent2 : '#38BDF8', -1));
  part(rc, 'exhaust_valve', { x: 95, y: topY - 130 }, () => drawValve(95, exLift, pump ? p.accent : '#94A3B8', 1));
  part(rc, 'spark', { x: 0, y: topY - 160 }, () => {
    if (pump) { box(rc, -30, topY - 190, 60, 90, p.metal, 10); rod(rc, 0, topY - 190, 0, topY - 330, 16, p.metal); box(rc, -90, topY - 360, 180, 34, p.accent, 12); return; }
    box(rc, -16, topY - 200, 32, 90, p.metalLight, 6);
    box(rc, -26, topY - 230, 52, 40, p.metal, 8);
    if (!rc.xray && stroke === 2 && within < 0.12) glowDot(ctx, 0, topY - 95, 22, '#FDE68A', 1);
  });
  if (!rc.xray && rc.explode < 0.2) {
    curvedArrow(ctx, crankX, crankY, 170, -2.2, -0.9, hexA(p.accent2, 0.9), 5);
    if (!pump) label(ctx, ['INTAKE', 'COMPRESSION', 'POWER', 'EXHAUST'][stroke], 0, 420, gasColors[stroke], 34);
    const dir = pistonY > (crankY - L) ? -1 : 1;
    arrow(ctx, bore + 90, pistonY - 40 - dir * 60, bore + 90, pistonY - 40 + dir * 60, hexA(p.accent, 0.9), 6);
  }
};

// ---------- HYDRAULIC (jack, brakes) ----------
export const hydraulicRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const brakes = rc.mode === 'brakes';
  rc.offsets = { small_piston: { x: -120, y: -160 }, large_piston: { x: 160, y: -180 }, oil: { x: 0, y: 160 }, check_valve: { x: 0, y: -80 }, handle: { x: -260, y: -260 } };
  const per = 3;
  const u = (t % per) / per;
  const press = u < 0.5 ? smooth(u / 0.5) : 1 - smooth((u - 0.5) / 0.5);
  const smallX = -230, bigX = 150;
  const floor = 180;
  const smallStroke = 160, bigStroke = 18;
  const smallTop = -120 + press * smallStroke;
  const bigLift = brakes ? press * 30 : -(Math.floor(t / per) % 6) * 14 - press * bigStroke;
  const oilPath = () => {
    ctx.beginPath();
    ctx.moveTo(smallX - 50, smallTop + 20); ctx.lineTo(smallX + 50, smallTop + 20); ctx.lineTo(smallX + 50, floor - 40); ctx.lineTo(bigX - 150, floor - 40);
    ctx.lineTo(bigX - 150, -20 + bigLift); ctx.lineTo(bigX + 150, -20 + bigLift); ctx.lineTo(bigX + 150, floor); ctx.lineTo(smallX - 50, floor); ctx.closePath();
  };
  part(rc, 'oil', { x: -40, y: floor - 60 }, () => {
    oilPath();
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.2) : hexA(brakes ? '#FBBF24' : '#F59E0B', 0.55);
    ctx.fill();
    hatch(rc, oilPath);
    if (!rc.xray) {
      for (let i = 0; i < 22; i++) {
        const x = lerp(smallX - 30, bigX + 130, hash01(i, 1));
        const y = lerp(floor - 30, floor - 10, hash01(i, 2));
        glowDot(ctx, x, y, 3 + 2 * Math.sin(t * 6 + i), '#FDE68A', 0.5 + 0.5 * press);
      }
      // pressure arrows radiating in big cylinder
      const n = 5;
      for (let i = 0; i < n; i++) { const x = bigX - 110 + i * 55; arrow(ctx, x, floor - 80, x, -20 + bigLift + 14, hexA('#FDE68A', 0.4 + 0.5 * press), 4, 12); }
    }
  });
  // cylinders
  box(rc, smallX - 56, -320, 12, floor + 320, p.metalDark, 3);
  box(rc, smallX + 44, -320, 12, floor + 320, p.metalDark, 3);
  box(rc, bigX - 162, -240, 12, floor + 240, p.metalDark, 3);
  box(rc, bigX + 150, -240, 12, floor + 240, p.metalDark, 3);
  box(rc, smallX - 56, floor, bigX + 162 - (smallX - 56), 26, p.metalDark, 4);
  part(rc, 'small_piston', { x: smallX, y: smallTop - 50 }, () => { box(rc, smallX - 44, smallTop - 30, 88, 50, p.accent, 8); rod(rc, smallX, smallTop - 30, smallX, smallTop - 200, 20, p.metal); });
  part(rc, 'large_piston', { x: bigX, y: -60 + bigLift }, () => {
    box(rc, bigX - 150, -70 + bigLift, 300, 50, p.accent2, 8);
    if (brakes) {
      box(rc, bigX - 110, -120 + bigLift, 220, 50, '#7F1D1D', 6); // pad
    } else {
      rod(rc, bigX, -70 + bigLift, bigX, -250 + bigLift, 60, p.metal);
      box(rc, bigX - 130, -300 + bigLift, 260, 50, p.metalLight, 10); // saddle
    }
  });
  part(rc, 'check_valve', { x: (smallX + 50 + bigX - 150) / 2, y: floor - 40 }, () => {
    const vx = (smallX + 50 + bigX - 150) / 2;
    if (brakes) {
      // disc + second pad
      ctx.save(); ctx.translate(bigX, -260); ctx.rotate(t * (1.4 - press * 1.0));
      ctx.beginPath(); ctx.arc(0, 0, 150, 0, TAU); fillStroke(rc, p.metal, 4);
      hatch(rc, () => { ctx.beginPath(); ctx.arc(0, 0, 150, 0, TAU); });
      for (let i = 0; i < 8; i++) { ctx.beginPath(); ctx.arc(Math.cos(i * TAU / 8) * 95, Math.sin(i * TAU / 8) * 95, 14, 0, TAU); ctx.fillStyle = rc.xray ? 'rgba(0,0,0,0)' : p.ink; ctx.fill(); }
      ctx.restore();
      box(rc, bigX - 110, -440 + 0, 220, 50, '#7F1D1D', 6);
      if (!rc.xray && press > 0.6) for (let i = 0; i < 8; i++) glowDot(ctx, bigX + 120 + hash01(i) * 40, -150 - hash01(i, 2) * 60, 5, '#FB923C', press - 0.5);
    } else {
      disc(rc, vx, floor - 40, 22, p.metalLight, 3);
      ctx.save(); ctx.translate(vx, floor - 40); ctx.rotate(press * 1.2 - 0.6);
      roundRect(ctx, -4, -30, 8, 60, 4); ctx.fillStyle = rc.xray ? p.accent2 : p.ink; ctx.fill(); ctx.restore();
    }
  });
  part(rc, 'handle', { x: smallX - 120, y: smallTop - 260 }, () => {
    const pivX = smallX - 80, pivY = -330;
    const a = -0.3 + press * 0.55;
    ctx.save(); ctx.translate(pivX, pivY); ctx.rotate(a);
    roundRect(ctx, -250, -14, 340, 28, 14); fillStroke(rc, p.metal, 4);
    hatch(rc, () => roundRect(ctx, -250, -14, 340, 28, 14));
    ctx.restore();
    pin(rc, pivX, pivY, 12);
    if (!rc.xray && rc.explode < 0.2) arrow(ctx, pivX - 230, pivY - 120 + press * 40, pivX - 230, pivY - 20 + press * 60, hexA(p.accent, 0.9), 6);
  });
  if (!rc.xray && rc.explode < 0.2) {
    label(ctx, 'small area', smallX, floor + 70, p.accent, 24);
    label(ctx, 'big area', bigX, floor + 70, p.accent2, 24);
    arrow(ctx, bigX + 230, -40 + bigLift, bigX + 230, -180 + bigLift, hexA(p.accent2, 0.9), 10, 26);
  }
};

// ---------- PULLEY (elevator, block_tackle) ----------
export const pulleyRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const bt = rc.mode === 'block_tackle';
  rc.offsets = { car: { x: -150, y: 120 }, ropes: { x: 0, y: -60 }, sheave: { x: 0, y: -200 }, counterweight: { x: 170, y: 120 }, motor: { x: 160, y: -260 } };
  const s = Math.sin(t * 0.8);
  if (bt) {
    const lift = smooth(tri(t / 6)) * 160;
    const fx = 0, fy = -330;
    const my = 120 - lift;
    part(rc, 'sheave', { x: fx, y: fy }, () => { box(rc, -110, -420, 220, 60, p.metalDark, 10); disc(rc, -45, fy, 42, p.metal, 3); disc(rc, 45, fy, 42, p.metal, 3); });
    part(rc, 'ropes', { x: 120, y: -100 }, () => {
      ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent; ctx.lineWidth = 6; ctx.lineCap = 'round';
      const xs = [-87, -3, 3, 87];
      ctx.beginPath();
      for (const x of xs) { ctx.moveTo(x, fy); ctx.lineTo(x, my); }
      ctx.moveTo(87, fy); ctx.lineTo(180, fy + 40); ctx.lineTo(200, 380 - lift * 4 + 300); // free end
      ctx.stroke();
      ctx.setLineDash([12, 10]); ctx.lineDashOffset = t * 80; ctx.strokeStyle = hexA(p.paper, 0.5); ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(87, fy); ctx.lineTo(180, fy + 40); ctx.lineTo(200, 380); ctx.stroke();
      ctx.restore();
    });
    part(rc, 'counterweight', { x: 0, y: my }, () => { box(rc, -110, my - 30, 220, 60, p.metalDark, 10); disc(rc, -45, my, 42, p.metal, 3); disc(rc, 45, my, 42, p.metal, 3); });
    part(rc, 'car', { x: 0, y: my + 170 }, () => { rod(rc, 0, my + 30, 0, my + 90, 10, p.metal); box(rc, -120, my + 90, 240, 160, '#7C3AED', 16); label(ctx, '♪', 0, my + 170, p.paper, 60); });
    part(rc, 'motor', { x: 200, y: 380 }, () => { disc(rc, 200, 380, 30, p.accent2, 3); if (!rc.xray && rc.explode < 0.2) arrow(ctx, 200, 300, 200, 200 + 0 * lift, hexA(p.accent2, 0.9), 6); });
    if (!rc.xray && rc.explode < 0.2) { for (let i = 0; i < 4; i++) label(ctx, '¼', [-87, -3, 3, 87][i] + (i < 2 ? -22 : 22), -120, p.accent, 22); arrow(ctx, -170, my + 40, -170, my - 60, hexA(p.accent, 0.9), 8); }
    return;
  }
  // elevator
  const carY = -60 + s * 160;
  const cwY = -60 - s * 160;
  const sx = 0, sy = -330;
  part(rc, 'motor', { x: 150, y: -330 }, () => { box(rc, 90, -380, 150, 100, p.metalDark, 14); disc(rc, 165, -330, 22, p.accent2, 3); });
  part(rc, 'sheave', { x: sx, y: sy }, () => {
    disc(rc, sx, sy, 100, p.metal, 4);
    ctx.save(); ctx.translate(sx, sy); ctx.rotate(-s * 1.6);
    for (let i = 0; i < 6; i++) { ctx.save(); ctx.rotate(i * TAU / 6); roundRect(ctx, -7, -80, 14, 160, 7); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.2) : p.metalDark; ctx.fill(); ctx.restore(); }
    ctx.restore(); pin(rc, sx, sy, 12);
  });
  part(rc, 'ropes', { x: 0, y: -200 }, () => {
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent; ctx.lineWidth = 7; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.arc(sx, sy, 106, Math.PI, 0, false); ctx.moveTo(sx - 106, sy); ctx.lineTo(sx - 106, carY - 140); ctx.moveTo(sx + 106, sy); ctx.lineTo(sx + 106, cwY - 80); ctx.stroke();
    ctx.restore();
  });
  part(rc, 'car', { x: -106, y: carY }, () => {
    box(rc, -216, carY - 140, 220, 280, p.accent, 16);
    box(rc, -196, carY - 120, 86, 240, hexA(p.ink, 0.8), 6);
    box(rc, -106, carY - 120, 86, 240, hexA(p.ink, 0.8), 6);
    for (let i = 0; i < 3; i++) disc(rc, -180 + i * 50, carY + 30, 22, p.paper, 2);
  });
  part(rc, 'counterweight', { x: 106, y: cwY }, () => {
    box(rc, 56, cwY - 80, 100, 200, p.metalDark, 8);
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.metal; ctx.lineWidth = 3;
    for (let i = 1; i < 6; i++) { ctx.beginPath(); ctx.moveTo(56, cwY - 80 + i * 33); ctx.lineTo(156, cwY - 80 + i * 33); ctx.stroke(); }
    ctx.restore();
  });
  // guide rails
  box(rc, -236, -250, 10, 700, hexA(p.metalDark, 0.6), 2, 2);
  box(rc, 10, -250, 10, 700, hexA(p.metalDark, 0.6), 2, 2);
  if (!rc.xray && rc.explode < 0.2) {
    const dir = Math.cos(t * 0.8) > 0 ? 1 : -1;
    arrow(ctx, -300, carY - dir * 60, -300, carY + dir * 60, hexA(p.accent, 0.9), 6);
    arrow(ctx, 210, cwY + dir * 60, 210, cwY - dir * 60, hexA(p.accent2, 0.9), 6);
  }
};

// ---------- LEVER (scissors) ----------
export const leverRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { pivot: { x: 0, y: 0 }, blade_a: { x: 140, y: -150 }, blade_b: { x: 140, y: 150 }, handle_a: { x: -220, y: 0 }, material: { x: 260, y: 0 } };
  const open = 0.18 + 0.22 * (0.5 + 0.5 * Math.sin(t * 1.6));
  const cutX = 120 + 60 * Math.sin(t * 0.4);
  const blade = (sign: number, col: string) => {
    ctx.save(); ctx.rotate(sign * open);
    // blade
    ctx.beginPath(); ctx.moveTo(0, -18 * sign); ctx.lineTo(380, -6 * sign); ctx.lineTo(400, 0); ctx.lineTo(0, 22 * sign); ctx.closePath();
    fillStroke(rc, col, 4);
    hatch(rc, () => { ctx.beginPath(); ctx.moveTo(0, -18 * sign); ctx.lineTo(380, -6 * sign); ctx.lineTo(400, 0); ctx.lineTo(0, 22 * sign); ctx.closePath(); });
    ctx.restore();
  };
  const handle = (sign: number) => {
    ctx.save(); ctx.rotate(sign * open + Math.PI);
    roundRect(ctx, 0, -16, 200, 32, 14); fillStroke(rc, p.metalDark, 4);
    hatch(rc, () => roundRect(ctx, 0, -16, 200, 32, 14));
    ctx.beginPath(); ctx.ellipse(270, 0, 80, 52 * 1.0, 0, 0, TAU); ctx.lineWidth = 22; ctx.strokeStyle = rc.xray ? p.accent2 : p.accent; ctx.stroke();
    ctx.restore();
  };
  part(rc, 'material', { x: cutX + 80, y: 0 }, () => { box(rc, cutX, -120, 40, 240, '#C2A878', 4); if (!rc.xray && open < 0.25) for (let i = 0; i < 5; i++) glowDot(ctx, cutX + 20 + (hash01(i) - 0.5) * 60, (hash01(i, 2) - 0.5) * 60, 4, '#E7D3A7', 0.8); });
  part(rc, 'handle_a', { x: -220, y: 0 }, () => { handle(1); handle(-1); });
  part(rc, 'blade_b', { x: 200, y: 60 }, () => blade(1, p.metalLight));
  part(rc, 'blade_a', { x: 200, y: -60 }, () => blade(-1, p.metal));
  part(rc, 'pivot', { x: 0, y: 0 }, () => { disc(rc, 0, 0, 30, p.accent2, 4); pin(rc, 0, 0, 12); });
  if (!rc.xray && rc.explode < 0.2) {
    arrow(ctx, -330, -150, -330, -80, hexA(p.accent, 0.9), 6);
    arrow(ctx, -330, 150, -330, 80, hexA(p.accent, 0.9), 6);
    arrow(ctx, cutX + 20, -220, cutX + 20, -150, hexA(p.accent2, 0.9), 9, 22);
    label(ctx, 'effort', -330, -200, p.accent, 22);
    label(ctx, 'load', cutX + 20, -260, p.accent2, 22);
  }
};

// ---------- FOUR-BAR LINKAGE (wiper) ----------
export const fourbarRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { crank: { x: -140, y: 200 }, coupler: { x: 0, y: 120 }, rocker: { x: 0, y: -120 }, rocker2: { x: 220, y: -120 }, blade: { x: 0, y: -320 } };
  const ang = t * 2.2;
  const cx = -220, cy = 260, r = 60;
  const ax = cx + r * Math.cos(ang), ay = cy + r * Math.sin(ang);
  const px = -80, py = 140, L = 180, rockLen = 150;
  // solve rocker end b such that |a-b| = L, |p-b| = rockLen
  const d = Math.hypot(ax - px, ay - py);
  const aa = (rockLen * rockLen - L * L + d * d) / (2 * d);
  const h = Math.sqrt(Math.max(0, rockLen * rockLen - aa * aa));
  const mx = px + (aa * (ax - px)) / d, my = py + (aa * (ay - py)) / d;
  const bx = mx - (h * (ay - py)) / d, by = my + (h * (ax - px)) / d;
  const rockAng = Math.atan2(by - py, bx - px);
  const p2x = 200, p2y = 140;
  const b2x = p2x + rockLen * Math.cos(rockAng), b2y = p2y + rockLen * Math.sin(rockAng);
  // windshield arc backdrop
  ctx.save(); ctx.strokeStyle = hexA(p.accent2, rc.xray ? 0.6 : 0.25); ctx.lineWidth = 3; ctx.setLineDash([8, 8]);
  for (const ox of [px, p2x]) { ctx.beginPath(); ctx.arc(ox, py, 380, -Math.PI * 0.95, -Math.PI * 0.05); ctx.stroke(); }
  ctx.restore();
  part(rc, 'blade', { x: (px + p2x) / 2, y: py - 300 }, () => {
    for (const [ox, oy] of [[px, py], [p2x, p2y]] as Array<[number, number]>) {
      const wa = rockAng - Math.PI; // wiper arm opposite the rocker
      const ex1 = ox + Math.cos(wa) * 360, ey1 = oy + Math.sin(wa) * 360;
      rod(rc, ox, oy, ex1, ey1, 14, p.metal);
      ctx.save(); ctx.translate(ex1, ey1); ctx.rotate(wa + Math.PI / 2); roundRect(ctx, -110, -8, 220, 16, 8); fillStroke(rc, p.ink, 3); ctx.restore();
      if (!rc.xray) { ctx.save(); ctx.strokeStyle = hexA(p.accent2, 0.35); ctx.lineWidth = 200; ctx.lineCap = 'butt'; ctx.beginPath(); ctx.arc(ox, oy, 260, Math.min(wa, wa - Math.cos(ang) * 0.5), Math.max(wa, wa - Math.cos(ang) * 0.5)); ctx.stroke(); ctx.restore(); }
    }
  });
  part(rc, 'crank', { x: cx, y: cy }, () => { disc(rc, cx, cy, 80, p.metalDark, 4); rod(rc, cx, cy, ax, ay, 22, p.accent); pin(rc, cx, cy, 12); pin(rc, ax, ay, 10); });
  part(rc, 'coupler', { x: (ax + bx) / 2, y: (ay + by) / 2 }, () => rod(rc, ax, ay, bx, by, 20, p.metalLight));
  part(rc, 'rocker', { x: px, y: py }, () => { rod(rc, px, py, bx, by, 22, p.accent2); pin(rc, px, py, 12); pin(rc, bx, by, 10); });
  part(rc, 'rocker2', { x: p2x, y: p2y }, () => { rod(rc, bx, by, b2x, b2y, 18, p.metalLight); rod(rc, p2x, p2y, b2x, b2y, 22, p.accent2); pin(rc, p2x, p2y, 12); pin(rc, b2x, b2y, 10); });
  if (!rc.xray && rc.explode < 0.2) { curvedArrow(ctx, cx, cy, 110, 1.2, 2.6, hexA(p.accent, 0.9), 5); label(ctx, 'rotation → arc', 0, 400, p.paper, 26); }
};

// ---------- SCREW ----------
export const screwRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { head: { x: 0, y: -200 }, shank: { x: 200, y: 0 }, thread: { x: -200, y: 0 }, pitch: { x: 260, y: 140 }, wood: { x: 0, y: 260 } };
  const pitch = 44;
  const ang = t * 2.0;
  const advance = (ang / TAU) * pitch;
  const depth = clamp(80 + advance, 80, 360) - 80;
  const topY = -380 + (depth % 1 === depth ? depth : depth); // keep simple
  const y0 = -330 + Math.min(depth, 280);
  const w = 56;
  part(rc, 'wood', { x: 0, y: 260 }, () => {
    box(rc, -320, 40, 640, 380, '#8B5A2B', 10);
    if (!rc.xray) { ctx.save(); ctx.strokeStyle = hexA('#5B3A1A', 0.6); ctx.lineWidth = 3; for (let i = 0; i < 7; i++) { ctx.beginPath(); ctx.moveTo(-320, 80 + i * 50); ctx.bezierCurveTo(-100, 70 + i * 50 + 10 * Math.sin(i), 100, 90 + i * 50, 320, 80 + i * 50); ctx.stroke(); } ctx.restore(); }
  });
  part(rc, 'shank', { x: 0, y: y0 + 160 }, () => box(rc, -w / 2, y0, w, 420, p.metalLight, 6));
  part(rc, 'thread', { x: -w, y: y0 + 160 }, () => {
    ctx.save();
    const phase = (ang % TAU) / TAU;
    for (let i = -1; i < 10; i++) {
      const y = y0 + 40 + (i + phase) * pitch;
      if (y < y0 + 30 || y > y0 + 410) continue;
      ctx.beginPath(); ctx.moveTo(-w / 2, y); ctx.lineTo(-w / 2 - 26, y + pitch * 0.35); ctx.lineTo(-w / 2, y + pitch * 0.7); ctx.closePath(); fillStroke(rc, p.accent, 2);
      ctx.beginPath(); ctx.moveTo(w / 2, y - pitch * 0.5); ctx.lineTo(w / 2 + 26, y - pitch * 0.15); ctx.lineTo(w / 2, y + pitch * 0.2); ctx.closePath(); fillStroke(rc, p.accent, 2);
      // visible helix line across the shank
      ctx.beginPath(); ctx.moveTo(-w / 2, y + pitch * 0.35); ctx.lineTo(w / 2, y - pitch * 0.15); ctx.strokeStyle = rc.xray ? p.accent2 : hexA(p.metalDark, 0.5); ctx.lineWidth = 3; ctx.stroke();
    }
    ctx.restore();
  });
  part(rc, 'head', { x: 0, y: y0 - 40 }, () => {
    ctx.beginPath(); ctx.moveTo(-110, y0 - 80); ctx.lineTo(110, y0 - 80); ctx.lineTo(w / 2 + 10, y0); ctx.lineTo(-w / 2 - 10, y0); ctx.closePath(); fillStroke(rc, p.metal, 4);
    hatch(rc, () => { ctx.beginPath(); ctx.moveTo(-110, y0 - 80); ctx.lineTo(110, y0 - 80); ctx.lineTo(w / 2 + 10, y0); ctx.lineTo(-w / 2 - 10, y0); ctx.closePath(); });
    ctx.save(); ctx.translate(0, y0 - 80); ctx.scale(1, 0.32); ctx.beginPath(); ctx.arc(0, 0, 110, 0, TAU); fillStroke(rc, p.metalLight, 3);
    ctx.rotate(ang); ctx.strokeStyle = rc.xray ? p.accent2 : p.ink; ctx.lineWidth = 12; ctx.beginPath(); ctx.moveTo(-70, 0); ctx.lineTo(70, 0); ctx.moveTo(0, -70); ctx.lineTo(0, 70); ctx.stroke(); ctx.restore();
  });
  part(rc, 'pitch', { x: 150, y: y0 + 200 }, () => {
    const yy = y0 + 200;
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent2; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(w / 2 + 40, yy); ctx.lineTo(w / 2 + 80, yy); ctx.moveTo(w / 2 + 40, yy + pitch); ctx.lineTo(w / 2 + 80, yy + pitch); ctx.moveTo(w / 2 + 60, yy); ctx.lineTo(w / 2 + 60, yy + pitch); ctx.stroke(); ctx.restore();
    label(ctx, 'pitch', w / 2 + 130, yy + pitch / 2, p.accent2, 22, 'left');
  });
  if (!rc.xray && rc.explode < 0.2) { curvedArrow(ctx, 0, y0 - 80, 150, -0.6, 0.8, hexA(p.accent, 0.9), 5); arrow(ctx, -200, y0 - 40, -200, y0 + 60, hexA(p.accent2, 0.9), 8, 22); }
  void topY;
};
