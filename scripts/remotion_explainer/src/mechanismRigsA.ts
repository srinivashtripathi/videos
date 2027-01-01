import {
  RigCtx, RigFn, TAU, clamp, lerp, smooth, tri, part, gear, gearPath, sawGearPath, fillStroke, hatch, box, disc, rod, pin, spring, arrow,
  curvedArrow, hexA, roundRect, glowDot, label,
} from './mechanismCore';

// ---------- GEAR TRAIN (modes: default, can_opener, clock) ----------
export const gearTrainRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { gear_a: { x: -140, y: -90 }, gear_b: { x: 150, y: -60 }, feed_wheel: { x: 140, y: 170 }, blade: { x: -150, y: 190 }, handles: { x: 0, y: 300 } };
  const clock = rc.mode === 'clock';
  const nA = clock ? 10 : 12;
  const nB = clock ? 40 : 24;
  const rA = clock ? 70 : 95;
  const rB = rA * (nB / nA);
  const ax = clock ? -215 : -170, ay = clock ? -120 : -40;
  const bx = ax + rA + rB, by = ay;
  const w = clock ? 1.1 : 1.6;
  const angA = t * w;
  const angB = -angA * (nA / nB) + Math.PI / nB;
  // third stage
  const nC = clock ? 12 : 16, rC = rA * (nC / nA);
  const nD = clock ? 36 : 16, rD = rA * (nD / nA);
  const cx = bx, cy = by; // pinion coaxial with gear_b
  const dx = cx - rC - rD, dy = cy + (clock ? 200 : 210);
  const dyy = clock ? by + Math.sqrt(Math.max(1, (rC + rD) ** 2 - (cx - dx) ** 2)) : dy;
  const angC = angB;
  const angD = -angC * (nC / nD) + Math.PI / nD;

  // handles / lever (can opener) or clock face backdrop
  part(rc, 'handles', { x: 0, y: clock ? -330 : 310 }, () => {
    if (clock) {
      // clock hands on gear_b centre: minute hand = gear_b, hour hand = 12x slower
      ctx.save();
      ctx.translate(bx, by);
      ctx.strokeStyle = rc.xray ? p.accent2 : p.paper;
      ctx.lineWidth = 10;
      ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(angB - Math.PI / 2) * 150, Math.sin(angB - Math.PI / 2) * 150); ctx.stroke();
      ctx.lineWidth = 14;
      ctx.strokeStyle = rc.xray ? p.accent2 : p.accent;
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(angB / 12 - Math.PI / 2) * 95, Math.sin(angB / 12 - Math.PI / 2) * 95); ctx.stroke();
      ctx.restore();
    } else {
      rod(rc, -40, 250, -250, 420, 34, p.metal);
      rod(rc, 40, 250, 250, 420, 34, p.accent);
      pin(rc, 0, 262, 12);
    }
  });
  part(rc, 'gear_b', { x: bx, y: by }, () => gear(rc, bx, by, rB, nB, angB, p.metal, 5));
  part(rc, 'gear_a', { x: ax, y: ay }, () => gear(rc, ax, ay, rA, nA, angA, p.accent, 3));
  part(rc, 'feed_wheel', { x: dx, y: dyy }, () => {
    gear(rc, cx, cy, rC, nC, angC, p.metalLight, 3);
    gear(rc, dx, dyy, rD, nD, angD, clock ? p.accent2 : p.metal, 4);
  });
  part(rc, 'blade', { x: dx - rD - 40, y: dyy }, () => {
    if (clock) {
      // hollow hour tube
      ctx.save();
      ctx.translate(bx, by);
      ctx.beginPath(); ctx.arc(0, 0, 26, 0, TAU); ctx.arc(0, 0, 14, 0, TAU, true);
      ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.3) : p.accent2; ctx.fill('evenodd');
      ctx.restore();
    } else {
      // cutting wheel with sharp rim
      ctx.save();
      ctx.beginPath(); ctx.arc(dx - rD - 30, dyy, 64, 0, TAU);
      fillStroke(rc, p.metalLight, 3);
      hatch(rc, () => { ctx.beginPath(); ctx.arc(dx - rD - 30, dyy, 64, 0, TAU); });
      ctx.strokeStyle = rc.xray ? p.accent2 : p.paper; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(dx - rD - 30, dyy, 60, 0, TAU); ctx.stroke();
      pin(rc, dx - rD - 30, dyy, 10);
      ctx.restore();
    }
  });
  // rotation cues
  if (!rc.xray && rc.explode < 0.2) {
    curvedArrow(ctx, ax, ay, rA + 36, -1.2, 0.2, hexA(p.accent, 0.9), 5);
    curvedArrow(ctx, bx, by, rB + 36, 0.9, -0.5, hexA(p.accent2, 0.9), 5);
    // tooth-contact sparkle at mesh point
    const mx = ax + rA, my = ay;
    glowDot(ctx, mx, my, 6 + 3 * Math.sin(t * 9), p.paper, 0.8);
  }
};

// ---------- BELT / CHAIN DRIVE (bicycle) ----------
export const beltDriveRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { chainring: { x: -90, y: 120 }, chain: { x: 0, y: -170 }, cog: { x: 160, y: -60 }, crank_arm: { x: -120, y: 220 }, derailleur: { x: 160, y: 200 } };
  const R = 180, r = 90;
  const cxA = -150, cyA = 60, cxB = 250, cyB = 60;
  const ang = t * 1.3;
  const angB = ang * (R / r);
  const nA = 50, nB = 25;
  // chain loop: two tangents + arcs
  const drawChain = () => {
    const d = cxB - cxA;
    const phi = Math.acos((R - r) / d);
    const pts: Array<[number, number]> = [];
    const steps = 64;
    for (let i = 0; i <= steps; i++) { const a = -phi - (TAU - 2 * phi) * (i / steps); pts.push([cxA + (R + 10) * Math.cos(a + Math.PI), cyA + (R + 10) * Math.sin(a + Math.PI)]); }
    // simple approach: draw polygon around both circles using convex hull-ish sampling
    ctx.beginPath();
    const Ra = R + 10, rb = r + 10;
    const a1 = Math.PI - phi, a2 = Math.PI + phi;
    // big circle arc from a1 going the long way to a2
    ctx.arc(cxA, cyA, Ra, a1, a2, false);
    ctx.arc(cxB, cyB, rb, -phi + TAU, phi, false);
    ctx.closePath();
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark;
    ctx.lineWidth = 16;
    ctx.stroke();
    ctx.strokeStyle = rc.xray ? hexA(p.accent2, 0.5) : p.metalLight;
    ctx.lineWidth = 6;
    ctx.setLineDash([14, 12]);
    ctx.lineDashOffset = -ang * Ra;
    ctx.stroke();
    ctx.setLineDash([]);
    void pts;
  };
  part(rc, 'chain', { x: 50, y: -200 }, drawChain);
  part(rc, 'chainring', { x: cxA, y: cyA }, () => gear(rc, cxA, cyA, R, nA, ang, p.accent, 5));
  part(rc, 'cog', { x: cxB, y: cyB }, () => gear(rc, cxB, cyB, r, nB, -angB * 0 + angB, p.metal, 3));
  part(rc, 'crank_arm', { x: cxA - 100, y: cyA + 140 }, () => {
    const ex1 = cxA + Math.cos(ang) * 170, ey1 = cyA + Math.sin(ang) * 170;
    rod(rc, cxA, cyA, ex1, ey1, 26, p.metalLight);
    box(rc, ex1 - 30, ey1 - 12, 60, 24, p.metalDark, 8, 3);
    pin(rc, cxA, cyA, 14);
  });
  part(rc, 'derailleur', { x: cxB + 20, y: cyB + 190 }, () => {
    rod(rc, cxB + 10, cyB + 110, cxB + 40, cyB + 200, 18, p.metal);
    disc(rc, cxB + 40, cyB + 215, 26, p.metalLight, 3);
    disc(rc, cxB - 20, cyB + 260, 26, p.metalLight, 3);
  });
  if (!rc.xray && rc.explode < 0.2) {
    curvedArrow(ctx, cxA, cyA, R + 50, -0.6, 0.6, hexA(p.accent, 0.9), 5);
    curvedArrow(ctx, cxB, cyB, r + 44, -0.9, 0.9, hexA(p.accent2, 0.9), 5);
    label(ctx, '1 turn', cxA, cyA - R - 70, p.accent, 26);
    label(ctx, '2 turns', cxB, cyB - r - 70, p.accent2, 26);
  }
};

// ---------- RACK & PINION (modes: corkscrew, steering) ----------
export const rackPinionRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const steering = rc.mode === 'steering';
  const s = Math.sin(t * 1.1);
  if (steering) {
    rc.offsets = { rack: { x: 0, y: 140 }, pinion: { x: 0, y: -160 }, wings: { x: 0, y: 220 }, worm: { x: 0, y: -300 }, cork: { x: 0, y: 330 } };
    const shift = s * 90;
    part(rc, 'worm', { x: 0, y: -260 }, () => {
      rod(rc, 0, -120, 120, -330, 22, p.metal);
      disc(rc, 135, -352, 60, p.metalDark, 4);
      ctx.save(); ctx.translate(135, -352); ctx.rotate(-s * 1.6);
      ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight; ctx.lineWidth = 8;
      for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(i * TAU / 3) * 50, Math.sin(i * TAU / 3) * 50); ctx.stroke(); }
      ctx.restore();
    });
    part(rc, 'rack', { x: 0, y: 40 }, () => {
      box(rc, -330 + shift, 20, 660, 44, p.metal, 6);
      ctx.save();
      ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.5) : p.metalLight;
      for (let i = 0; i < 26; i++) { const x = -320 + shift + i * 26; ctx.beginPath(); ctx.moveTo(x, 20); ctx.lineTo(x + 9, -2); ctx.lineTo(x + 18, 20); ctx.closePath(); ctx.fill(); }
      ctx.restore();
    });
    part(rc, 'pinion', { x: 0, y: -60 }, () => gear(rc, 0, -62, 70, 14, s * 1.6, p.accent, 3));
    part(rc, 'wings', { x: 0, y: 130 }, () => {
      rod(rc, -330 + shift, 42, -380, 200, 18, p.metalLight);
      rod(rc, 330 + shift, 42, 380, 200, 18, p.metalLight);
    });
    part(rc, 'cork', { x: 0, y: 300 }, () => {
      for (const side of [-1, 1]) {
        ctx.save(); ctx.translate(side * 330, 300); ctx.rotate(-s * 0.45);
        roundRect(ctx, -34, -95, 68, 190, 18); fillStroke(rc, p.metalDark, 4);
        hatch(rc, () => roundRect(ctx, -34, -95, 68, 190, 18));
        ctx.restore();
        rod(rc, side * 380, 200, side * 330, 300, 16, p.metal);
      }
    });
    if (!rc.xray && rc.explode < 0.2) arrow(ctx, 0, 110, shift * 2.2, 110, hexA(p.accent2, 0.9), 6);
    return;
  }
  // corkscrew: rack rises then wings push it down
  rc.offsets = { rack: { x: 0, y: -80 }, pinion: { x: 0, y: -220 }, wings: { x: 0, y: 160 }, worm: { x: 0, y: 260 }, cork: { x: 0, y: 360 } };
  const cyc = tri(t / 5);
  const rise = smooth(cyc) * 170;
  const wingAng = (rise / 170) * 1.5;
  part(rc, 'cork', { x: 0, y: 330 }, () => {
    box(rc, -130, 250, 260, 60, p.metalDark, 6); // bottle neck
    box(rc, -60, 300 - rise * 0.45, 120, 130, '#B07A4A', 12);
  });
  part(rc, 'worm', { x: 0, y: 200 }, () => {
    ctx.save();
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight; ctx.lineWidth = 8; ctx.lineCap = 'round';
    const top = 120 - rise;
    ctx.beginPath();
    for (let i = 0; i <= 40; i++) { const u = i / 40; const y = top + u * 230; const x = Math.sin(u * 18 + t * 4) * 24; if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.stroke();
    ctx.restore();
  });
  part(rc, 'rack', { x: 0, y: -40 - rise }, () => {
    box(rc, -28, -170 - rise, 56, 300, p.metal, 6);
    ctx.save();
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.5) : p.metalLight;
    for (let side of [-1, 1]) for (let i = 0; i < 12; i++) { const y = -160 - rise + i * 24; ctx.beginPath(); ctx.moveTo(side * 28, y); ctx.lineTo(side * 48, y + 9); ctx.lineTo(side * 28, y + 18); ctx.closePath(); ctx.fill(); }
    ctx.restore();
    disc(rc, 0, -200 - rise, 34, p.metalDark, 4);
  });
  box(rc, -120, -60, 240, 200, p.metalDark, 22); // body
  hatch(rc, () => roundRect(ctx, -120, -60, 240, 200, 22));
  part(rc, 'pinion', { x: 0, y: -60 }, () => {
    gear(rc, -100, -60, 52, 10, wingAng * 1.4, p.accent, 3);
    gear(rc, 100, -60, 52, 10, -wingAng * 1.4, p.accent, 3);
  });
  part(rc, 'wings', { x: 0, y: 60 }, () => {
    for (const side of [-1, 1]) {
      ctx.save(); ctx.translate(side * 100, -60); ctx.rotate(side * (0.25 - wingAng) * 1.0);
      roundRect(ctx, -22, -20, 44, 260, 18); fillStroke(rc, p.metal, 4);
      hatch(rc, () => roundRect(ctx, -22, -20, 44, 260, 18));
      ctx.restore();
    }
  });
  if (!rc.xray && rc.explode < 0.2) {
    const up = cyc < 0.5;
    arrow(ctx, 210, 120, 210, up ? 20 : 220, hexA(p.accent2, 0.9), 6);
  }
};

// ---------- ESCAPEMENT (watch) ----------
export const escapementRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { escape_wheel: { x: -60, y: 200 }, pallet_fork: { x: 180, y: 0 }, balance: { x: 0, y: -220 }, hairspring: { x: 160, y: -260 }, mainspring: { x: -240, y: 220 } };
  const hz = 2.5; // 5 beats/sec → 2.5 full swings
  const beat = Math.floor(t * hz * 2);
  const swing = Math.sin(t * hz * TAU) * 1.1;
  const teeth = 15;
  const step = TAU / teeth;
  // escape wheel advances one tooth per beat with a quick snap
  const frac = (t * hz * 2) % 1;
  const snap = smooth(clamp((frac - 0.85) / 0.15, 0, 1));
  const wheelAng = -(beat + snap) * (step / 2);
  const wx = -120, wy = 200;
  const bx = 60, by = -170;
  part(rc, 'mainspring', { x: -300, y: 230 }, () => {
    disc(rc, -330, 240, 90, p.metalDark, 4);
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent; ctx.lineWidth = 5; ctx.beginPath();
    for (let i = 0; i <= 200; i++) { const u = i / 200; const r = 8 + u * 74; const a = u * TAU * 5 + t * 0.2; const x = -330 + r * Math.cos(a), y = 240 + r * Math.sin(a); if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.stroke(); ctx.restore();
  });
  part(rc, 'escape_wheel', { x: wx, y: wy }, () => {
    sawGearPath(ctx, wx, wy, 150, teeth, wheelAng);
    fillStroke(rc, p.accent, 4);
    hatch(rc, () => sawGearPath(ctx, wx, wy, 150, teeth, wheelAng));
    ctx.beginPath(); ctx.arc(wx, wy, 95, 0, TAU); ctx.fillStyle = rc.xray ? 'rgba(0,0,0,0)' : p.ink; ctx.fill();
    for (let i = 0; i < 5; i++) { ctx.save(); ctx.translate(wx, wy); ctx.rotate(wheelAng + i * TAU / 5); roundRect(ctx, -9, -100, 18, 200, 9); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.2) : p.accent; ctx.fill(); ctx.restore(); }
    pin(rc, wx, wy, 12);
  });
  part(rc, 'pallet_fork', { x: 20, y: 20 }, () => {
    ctx.save(); ctx.translate(40, 30); ctx.rotate(swing * 0.22);
    roundRect(ctx, -14, -150, 28, 200, 12); fillStroke(rc, p.metal, 4);
    hatch(rc, () => roundRect(ctx, -14, -150, 28, 200, 12));
    // two pallets
    rod(rc, 0, 40, -120, 110, 22, p.metal);
    rod(rc, 0, 40, 70, 130, 22, p.metal);
    box(rc, -135, 104, 30, 30, '#E11D48', 6, 3);
    box(rc, 60, 126, 30, 30, '#E11D48', 6, 3);
    pin(rc, 0, 40, 10);
    ctx.restore();
  });
  part(rc, 'balance', { x: bx, y: by }, () => {
    ctx.save(); ctx.translate(bx, by); ctx.rotate(swing * 2.2);
    ctx.beginPath(); ctx.arc(0, 0, 150, 0, TAU); ctx.arc(0, 0, 128, 0, TAU, true);
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.15) : p.accent2; ctx.fill('evenodd');
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, 150, 0, TAU); ctx.stroke();
    for (let i = 0; i < 3; i++) { ctx.save(); ctx.rotate(i * TAU / 3); roundRect(ctx, -8, -132, 16, 264, 8); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.2) : p.accent2; ctx.fill(); ctx.restore(); }
    for (let i = 0; i < 8; i++) { const a = i * TAU / 8; glowDot(ctx, Math.cos(a) * 139, Math.sin(a) * 139, 5, p.paper, 0.9); }
    ctx.restore();
    pin(rc, bx, by, 12);
  });
  part(rc, 'hairspring', { x: bx + 90, y: by - 90 }, () => {
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent; ctx.lineWidth = 3; ctx.beginPath();
    const breathe = 1 + swing * 0.08;
    for (let i = 0; i <= 260; i++) { const u = i / 260; const r = (12 + u * 95) * breathe; const a = u * TAU * 6; const x = bx + r * Math.cos(a), y = by + r * Math.sin(a); if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.stroke(); ctx.restore();
  });
  if (!rc.xray && rc.explode < 0.2 && snap > 0.3) glowDot(ctx, wx + Math.cos(wheelAng - 0.9) * 150, wy + Math.sin(wheelAng - 0.9) * 150, 16, p.paper, snap);
};

// ---------- RATCHET & PAWL (modes: wrench, seatbelt) ----------
export const ratchetRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const seatbelt = rc.mode === 'seatbelt';
  rc.offsets = { gear: { x: 0, y: 0 }, pawl: { x: 200, y: -180 }, spring: { x: 260, y: 60 }, handle: { x: -60, y: 300 }, selector: { x: -220, y: -220 } };
  const teeth = 24;
  const step = TAU / teeth;
  const gx = 0, gy = -20;
  let gearAng = 0, handleAng = 0, pawlLift = 0;
  if (!seatbelt) {
    // forward stroke drives gear; back stroke clicks over teeth
    const per = 3.2;
    const u = (t % per) / per;
    const fwd = u < 0.5;
    const s = fwd ? smooth(u / 0.5) : 1 - smooth((u - 0.5) / 0.5);
    handleAng = -0.55 + s * 1.1;
    gearAng = Math.floor(t / per) * 1.1 + (fwd ? s * 1.1 : 1.1);
    pawlLift = fwd ? 0 : Math.abs(Math.sin(((handleAng + 0.55) / 1.1) * teeth * 0.8 * Math.PI)) * 0.35;
  } else {
    const per = 6;
    const u = (t % per) / per;
    const braking = u > 0.45 && u < 0.8;
    gearAng = braking ? gearAng : t * 0.9;
    handleAng = braking ? smooth((u - 0.45) / 0.08) * 0.9 : 0; // pendulum swing
    pawlLift = braking ? -0.35 * smooth((u - 0.45) / 0.08) : 0;
  }
  part(rc, 'handle', { x: seatbelt ? 0 : -150, y: seatbelt ? 260 : 300 }, () => {
    if (seatbelt) {
      // spool + webbing
      disc(rc, gx, gy, 70, p.metalDark, 4);
      ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : '#334155'; ctx.lineWidth = 34; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(gx + 70, gy); ctx.lineTo(gx + 70 + Math.sin(t * 0.7) * 20, gy + 380); ctx.stroke();
      ctx.restore();
    } else {
      ctx.save(); ctx.translate(gx, gy); ctx.rotate(handleAng);
      roundRect(ctx, -34, 0, 68, 400, 24); fillStroke(rc, p.metal, 4);
      hatch(rc, () => roundRect(ctx, -34, 0, 68, 400, 24));
      ctx.beginPath(); ctx.arc(0, 0, 200, 0, TAU); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.06) : hexA(p.metalDark, 0.6); ctx.fill();
      ctx.restore();
    }
  });
  part(rc, 'gear', { x: gx, y: gy }, () => {
    sawGearPath(ctx, gx, gy, 150, teeth, gearAng);
    fillStroke(rc, p.accent, 4);
    hatch(rc, () => sawGearPath(ctx, gx, gy, 150, teeth, gearAng));
    box(rc, gx - 40, gy - 40, 80, 80, p.metalDark, 8);
    pin(rc, gx, gy, 12);
  });
  // pawl rides with handle (wrench) or fixed frame (seatbelt)
  const pivotAng = seatbelt ? 0 : handleAng;
  const px = gx + Math.cos(-Math.PI / 2 + 0.85 + pivotAng) * 205;
  const py = gy + Math.sin(-Math.PI / 2 + 0.85 + pivotAng) * 205;
  part(rc, 'pawl', { x: px, y: py }, () => {
    ctx.save(); ctx.translate(px, py); ctx.rotate(pivotAng + 2.35 - pawlLift);
    roundRect(ctx, -16, -16, 32, 110, 14); fillStroke(rc, p.metalLight, 4);
    hatch(rc, () => roundRect(ctx, -16, -16, 32, 110, 14));
    ctx.restore();
    pin(rc, px, py, 10);
  });
  part(rc, 'spring', { x: px + 60, y: py - 40 }, () => {
    if (seatbelt) {
      // pendulum under the pawl
      ctx.save(); ctx.translate(px + 40, py + 30); ctx.rotate(-handleAng);
      rod(rc, 0, 0, 0, 90, 8, p.metal);
      disc(rc, 0, 100, 26, p.accent2, 3);
      ctx.restore();
    } else {
      spring(rc, px + 20, py - 10, px + 90, py - 70, 6, 9, p.accent2, 4);
    }
  });
  part(rc, 'selector', { x: -180, y: -250 }, () => {
    if (seatbelt) spring(rc, gx - 70, gy, gx - 200, gy, 8, 10, p.metal, 4);
    else { box(rc, -230, -290, 90, 36, p.accent2, 10); disc(rc, -185, -272, 12, p.ink, 2); }
  });
  if (!rc.xray && rc.explode < 0.2) {
    if (!seatbelt) curvedArrow(ctx, gx, gy, 230, handleAng > 0 ? 1.0 : 2.2, handleAng > 0 ? 2.2 : 1.0, hexA(p.accent2, 0.9), 5);
    if (seatbelt && pawlLift < 0) label(ctx, 'LOCK', gx, gy - 215, p.accent, 36);
    if (!seatbelt && pawlLift > 0.2) label(ctx, 'click', px + 40, py - 120, p.paper, 24);
  }
};

// ---------- CAM & FOLLOWER (valve train) ----------
export const camFollowerRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { cam: { x: 0, y: 160 }, follower: { x: 180, y: 0 }, valve: { x: -180, y: -80 }, spring: { x: 200, y: -200 }, shaft: { x: 0, y: 300 } };
  const ang = t * 2.4;
  const cx = 0, cy = 150;
  const base = 95, lobe = 75;
  const camR = (a: number) => {
    const d = Math.cos(a);
    return base + lobe * Math.pow(Math.max(0, d), 3);
  };
  // follower lift is the cam radius in the "up" direction
  const lift = camR(-Math.PI / 2 - ang) - base;
  const camPath = () => {
    ctx.beginPath();
    for (let i = 0; i <= 90; i++) { const a = (i / 90) * TAU; const r = camR(a); const x = cx + r * Math.cos(a + ang), y = cy + r * Math.sin(a + ang); if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.closePath();
  };
  part(rc, 'shaft', { x: cx, y: cy + 40 }, () => { rod(rc, -300, cy, 300, cy, 36, p.metalDark); });
  part(rc, 'cam', { x: cx, y: cy }, () => { camPath(); fillStroke(rc, p.accent, 4); hatch(rc, camPath); pin(rc, cx, cy, 14); });
  const fy = cy - base - lift;
  part(rc, 'follower', { x: cx, y: fy - 70 }, () => {
    box(rc, -70, fy - 30, 140, 30, p.metalLight, 8);
    rod(rc, 0, fy - 30, 0, fy - 150, 26, p.metal);
  });
  part(rc, 'spring', { x: 0, y: fy - 230 }, () => {
    spring(rc, -48, fy - 150, -48, -380, 9, 22, p.accent2, 5);
    spring(rc, 48, fy - 150, 48, -380, 9, 22, p.accent2, 5);
    box(rc, -110, -400, 220, 22, p.metalDark, 6);
  });
  part(rc, 'valve', { x: 0, y: fy - 300 }, () => {
    rod(rc, 0, fy - 150, 0, fy - 520, 18, p.metalLight);
    // valve head seating in port
    ctx.save();
    ctx.beginPath(); ctx.moveTo(-70, fy - 520); ctx.lineTo(70, fy - 520); ctx.lineTo(50, fy - 560); ctx.lineTo(-50, fy - 560); ctx.closePath();
    fillStroke(rc, p.metal, 4);
    ctx.restore();
    if (!rc.xray && lift > 12) {
      for (let i = 0; i < 6; i++) { const u = ((t * 2 + i / 6) % 1); glowDot(ctx, -110 + i * 44 - 20, fy - 600 + u * 80, 6, p.accent2, 1 - u); }
    }
  });
  if (!rc.xray && rc.explode < 0.2) {
    curvedArrow(ctx, cx, cy, 200, 2.4, 3.6, hexA(p.accent2, 0.9), 5);
    if (lift > 5) arrow(ctx, 160, fy + 20, 160, fy - 80, hexA(p.accent, 0.9), 6);
  }
};
