import {
  RigFn, TAU, clamp, lerp, smooth, tri, part, gear, fillStroke, hatch, box, disc, rod, pin, spring, arrow, curvedArrow, hexA,
  roundRect, glowDot, label, flowParticles, hash01,
} from './mechanismCore';

// ---------- PIN TUMBLER LOCK ----------
export const pinTumblerRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { plug: { x: 0, y: 160 }, housing: { x: 0, y: -200 }, key_pins: { x: -160, y: 80 }, driver_pins: { x: 160, y: -120 }, springs: { x: 0, y: -300 }, key: { x: 0, y: 320 } };
  const per = 7;
  const u = (t % per) / per;
  const keyIn = smooth(clamp(u / 0.3, 0, 1)) - smooth(clamp((u - 0.85) / 0.15, 0, 1));
  const turn = smooth(clamp((u - 0.42) / 0.18, 0, 1)) - smooth(clamp((u - 0.68) / 0.14, 0, 1));
  const shear = 0;
  const plugR = 150;
  const bitting = [0.55, 0.3, 0.75, 0.45, 0.6];
  const pinXs = [-140, -70, 0, 70, 140];
  const keyX = -520 + keyIn * 470; // key tip x
  // housing (side view): big block with plug bore
  part(rc, 'housing', { x: 0, y: -260 }, () => {
    roundRect(ctx, -300, -400, 600, 700, 26); fillStroke(rc, p.metalDark, 4);
    hatch(rc, () => roundRect(ctx, -300, -400, 600, 700, 26));
  });
  // shear line
  ctx.save(); ctx.strokeStyle = hexA(p.accent, 0.9); ctx.setLineDash([14, 10]); ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-260, -plugR); ctx.lineTo(260, -plugR); ctx.stroke(); ctx.restore();
  // plug group rotates about plug centre (0,0)
  const plugGroup = () => {
    ctx.save(); ctx.rotate(turn * 0.6);
    part(rc, 'plug', { x: 0, y: 0 }, () => {
      disc(rc, 0, 0, plugR, p.metal, 4);
      // keyway slot
      roundRect(ctx, -plugR + 10, -12, 2 * plugR - 20, 24, 6); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.2) : p.ink; ctx.fill();
    });
    part(rc, 'key', { x: keyX + 120, y: 0 }, () => {
      ctx.save();
      // key blade with bitting profile
      ctx.beginPath(); ctx.moveTo(keyX, 10);
      for (let i = 0; i < 5; i++) { const x = keyX + 40 + i * 70; const h = 10 - bitting[i] * 34; ctx.lineTo(x - 22, 10); ctx.lineTo(x, h); ctx.lineTo(x + 22, 10); }
      ctx.lineTo(keyX + 380, 10); ctx.lineTo(keyX + 380, -12); ctx.lineTo(keyX, -12); ctx.closePath();
      fillStroke(rc, p.accent, 3);
      // bow
      ctx.beginPath(); ctx.arc(keyX - 70, 0, 80, 0, TAU); fillStroke(rc, p.accent, 3);
      ctx.restore();
    });
    // key pins: rest at bottom of keyway, lifted by key profile when key under them
    part(rc, 'key_pins', { x: 0, y: -60 }, () => {
      for (let i = 0; i < 5; i++) {
        const x = pinXs[i];
        const under = clamp((keyX + 380 - x) / 60, 0, 1) * keyIn;
        const lift = under * bitting[i] * 80;
        const h = 60 + bitting[i] * 40; // different key pin lengths
        const y0 = -12 - lift;
        roundRect(ctx, x - 14, y0 - h, 28, h, 6); fillStroke(rc, p.accent2, 3);
        ctx.beginPath(); ctx.moveTo(x - 14, y0); ctx.lineTo(x, y0 + 14); ctx.lineTo(x + 14, y0); ctx.closePath(); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.3) : p.accent2; ctx.fill();
      }
    });
    ctx.restore();
  };
  plugGroup();
  // driver pins + springs live in housing (drawn unrotated; they sit above shear line when aligned)
  part(rc, 'driver_pins', { x: 0, y: -plugR - 50 }, () => {
    for (let i = 0; i < 5; i++) {
      const x = pinXs[i];
      const under = clamp((keyX + 380 - x) / 60, 0, 1) * keyIn;
      const lift = under * bitting[i] * 80;
      const kp = 60 + bitting[i] * 40;
      const top = -12 - lift - kp; // top of key pin
      const dh = 90;
      const y = turn > 0.02 ? -plugR - dh : top - dh; // when plug turns, drivers rest on shear line
      roundRect(ctx, x - 14, y, 28, dh, 6); fillStroke(rc, p.metalLight, 3);
    }
  });
  part(rc, 'springs', { x: 0, y: -330 }, () => {
    for (let i = 0; i < 5; i++) {
      const x = pinXs[i];
      const under = clamp((keyX + 380 - x) / 60, 0, 1) * keyIn;
      const lift = under * bitting[i] * 80;
      const kp = 60 + bitting[i] * 40;
      const top = turn > 0.02 ? -plugR - 90 : -12 - lift - kp - 90;
      spring(rc, x, -380, x, top, 6, 10, p.accent2, 3);
    }
  });
  if (!rc.xray && rc.explode < 0.2) {
    if (keyIn > 0.95 && turn < 0.05) label(ctx, 'all splits on the line', 0, -plugR - 30, p.accent, 22);
    if (turn > 0.3) { curvedArrow(ctx, 0, 0, plugR + 40, 0.3, 1.0, hexA(p.accent, 0.9), 6); label(ctx, 'plug turns', 0, plugR + 90, p.accent, 26); }
    if (keyIn < 0.9 && keyIn > 0.05) arrow(ctx, keyX - 200, 60, keyX - 120, 60, hexA(p.accent, 0.9), 6);
  }
  void shear;
};

// ---------- ZIPPER ----------
export const zipperRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { slider: { x: 200, y: 0 }, wedge: { x: 260, y: -80 }, teeth_left: { x: -150, y: 0 }, teeth_right: { x: 150, y: 0 }, pull_tab: { x: 200, y: 160 } };
  const sY = 80 + Math.sin(t * 0.9) * -230; // slider y (up = closed more)
  const pitch = 36;
  const n = 24;
  // tapes
  const tape = (side: number) => {
    ctx.save();
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.1) : '#1E3A5F';
    ctx.beginPath();
    for (let i = 0; i <= 60; i++) { const y = -440 + i * 15; const spread = y > sY ? clamp((y - sY) / 260, 0, 1) : 0; const x = side * (14 + spread * 140); if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.lineTo(side * 300, 460); ctx.lineTo(side * 300, -440); ctx.closePath(); ctx.fill();
    ctx.restore();
  };
  tape(-1); tape(1);
  const toothRow = (side: number, col: string) => {
    for (let i = 0; i < n; i++) {
      const baseY = -420 + i * pitch + (side < 0 ? 0 : pitch / 2);
      const spread = baseY > sY ? clamp((baseY - sY) / 260, 0, 1) : 0;
      const x = side * (spread * 140);
      const tilt = baseY > sY ? side * (1 - spread) * 0.5 : 0;
      ctx.save(); ctx.translate(x, baseY); ctx.rotate(tilt);
      roundRect(ctx, side < 0 ? -48 : -4, -12, 52, 24, 8); fillStroke(rc, col, 3);
      // bump
      ctx.beginPath(); ctx.arc(side < 0 ? -6 : 6, -4, 6, 0, TAU); ctx.fillStyle = rc.xray ? p.accent2 : p.metalLight; ctx.fill();
      ctx.restore();
    }
  };
  part(rc, 'teeth_left', { x: -60, y: sY - 200 }, () => toothRow(-1, p.metal));
  part(rc, 'teeth_right', { x: 60, y: sY - 200 }, () => toothRow(1, p.metalLight));
  part(rc, 'slider', { x: 0, y: sY + 20 }, () => {
    ctx.beginPath(); ctx.moveTo(-60, sY - 50); ctx.lineTo(60, sY - 50); ctx.lineTo(110, sY + 110); ctx.lineTo(-110, sY + 110); ctx.closePath();
    fillStroke(rc, p.accent, 4);
    hatch(rc, () => { ctx.beginPath(); ctx.moveTo(-60, sY - 50); ctx.lineTo(60, sY - 50); ctx.lineTo(110, sY + 110); ctx.lineTo(-110, sY + 110); ctx.closePath(); });
  });
  part(rc, 'wedge', { x: 0, y: sY + 80 }, () => {
    ctx.beginPath(); ctx.moveTo(0, sY + 10); ctx.lineTo(40, sY + 110); ctx.lineTo(-40, sY + 110); ctx.closePath();
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.5) : p.ink; ctx.fill();
    if (rc.highlight === 'wedge' || rc.xray) { ctx.strokeStyle = p.accent2; ctx.lineWidth = 3; ctx.stroke(); }
  });
  part(rc, 'pull_tab', { x: 0, y: sY + 200 }, () => { rod(rc, 0, sY + 100, 0, sY + 150, 12, p.metalDark); roundRect(ctx, -30, sY + 150, 60, 110, 16); fillStroke(rc, p.accent, 4); });
  if (!rc.xray && rc.explode < 0.2) {
    const up = Math.cos(t * 0.9) < 0;
    arrow(ctx, 180, sY + (up ? 80 : -60), 180, sY + (up ? -60 : 80), hexA(p.accent2, 0.9), 6);
    label(ctx, up ? 'closing' : 'opening', 250, sY + 10, p.accent2, 24, 'left');
  }
};

// ---------- SPRING LATCH FAMILY (click_pen, trap, door_latch) ----------
export const springLatchRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const mode = rc.mode;
  if (mode === 'door_latch') {
    rc.offsets = { plunger: { x: 220, y: 0 }, cam: { x: 0, y: -180 }, teeth: { x: -200, y: -120 }, spring: { x: 0, y: 180 }, cartridge: { x: 260, y: 160 } };
    const turn = smooth(tri(t / 3.2)) * 0.9;
    const retract = turn / 0.9 * 80;
    part(rc, 'cartridge', { x: 300, y: 0 }, () => { box(rc, 300, -170, 30, 340, p.metalLight, 6); box(rc, 330, -170, 90, 340, '#6B4F2A', 4); box(rc, 300, -40, 30, 80, p.ink, 2); });
    box(rc, -120, -120, 260, 240, p.metalDark, 14); // latch case
    hatch(rc, () => roundRect(ctx, -120, -120, 260, 240, 14));
    part(rc, 'spring', { x: -40, y: 0 }, () => spring(rc, -100, 0, 40 - retract, 0, 7, 16, p.accent2, 5));
    part(rc, 'plunger', { x: 200 - retract, y: 0 }, () => {
      const x0 = 40 - retract;
      ctx.beginPath(); ctx.moveTo(x0, -34); ctx.lineTo(x0 + 250, -34); ctx.lineTo(x0 + 290, 0); ctx.lineTo(x0 + 250, 34); ctx.lineTo(x0, 34); ctx.closePath(); fillStroke(rc, p.accent, 4);
      hatch(rc, () => { ctx.beginPath(); ctx.moveTo(x0, -34); ctx.lineTo(x0 + 250, -34); ctx.lineTo(x0 + 290, 0); ctx.lineTo(x0 + 250, 34); ctx.lineTo(x0, 34); ctx.closePath(); });
      rod(rc, x0, 0, x0 - 60, 0, 20, p.metal); // tail
    });
    part(rc, 'cam', { x: -140, y: 0 }, () => {
      ctx.save(); ctx.translate(-140, 0); ctx.rotate(-turn);
      roundRect(ctx, -24, -24, 48, 48, 8); fillStroke(rc, p.metalLight, 3);
      roundRect(ctx, 0, -14, 110, 28, 12); fillStroke(rc, p.metalLight, 3);
      ctx.restore();
    });
    part(rc, 'teeth', { x: -140, y: -200 }, () => {
      // square spindle into knob
      ctx.save(); ctx.translate(-140, 0); ctx.rotate(-turn);
      roundRect(ctx, -12, -12, 24, 24, 3); ctx.fillStyle = rc.xray ? p.accent2 : p.ink; ctx.fill();
      ctx.restore();
      disc(rc, -140, -250, 80, p.metal, 4);
      ctx.save(); ctx.translate(-140, -250); ctx.rotate(-turn); rod(rc, -60, 0, 60, 0, 16, p.metalDark); ctx.restore();
      rod(rc, -140, -170, -140, -30, 18, p.metalLight);
    });
    if (!rc.xray && rc.explode < 0.2) { curvedArrow(ctx, -140, -250, 110, -1.2, -0.2, hexA(p.accent2, 0.9), 5); if (retract > 20) arrow(ctx, 320, 80, 200, 80, hexA(p.accent, 0.9), 6); }
    return;
  }
  if (mode === 'trap') {
    rc.offsets = { plunger: { x: 0, y: -240 }, cam: { x: -200, y: -60 }, teeth: { x: 220, y: -80 }, spring: { x: 0, y: 200 }, cartridge: { x: 0, y: 260 } };
    const per = 7;
    const u = (t % per) / per;
    const armed = u < 0.7;
    const snapT = clamp((u - 0.7) / 0.06, 0, 1);
    const reset = clamp((u - 0.85) / 0.15, 0, 1);
    const ang = armed ? 0.02 + reset * 0 : Math.PI * (1 - smooth(snapT)) + reset * 0;
    const barAng = reset > 0 ? Math.PI * smooth(reset) : ang;
    part(rc, 'cartridge', { x: 0, y: 260 }, () => box(rc, -330, 180, 660, 80, '#8B5A2B', 10));
    part(rc, 'cam', { x: 0, y: 150 }, () => {
      ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.accent2; ctx.lineWidth = 9; ctx.lineCap = 'round';
      for (let i = 0; i < 6; i++) { ctx.beginPath(); ctx.arc(-80 + i * 32, 150, 30, Math.PI, 0); ctx.stroke(); }
      ctx.restore();
    });
    part(rc, 'plunger', { x: 0, y: 150 - Math.sin(barAng) * 200 }, () => {
      ctx.save(); ctx.translate(0, 150); ctx.rotate(-(Math.PI - barAng));
      roundRect(ctx, -260, -14, 520, 28, 14); fillStroke(rc, p.metal, 4);
      ctx.restore();
      ctx.save(); ctx.translate(0, 150); ctx.rotate(-(Math.PI - barAng));
      roundRect(ctx, -12, -14, 24, -250, 12); fillStroke(rc, p.metal, 4);
      roundRect(ctx, -260, -264, 520, 28, 14); fillStroke(rc, p.metal, 4);
      ctx.restore();
    });
    part(rc, 'teeth', { x: 160, y: 40 }, () => {
      const hold = armed ? 1 : 1 - smooth(snapT * 3);
      ctx.save(); ctx.translate(-280, 150); ctx.rotate(-hold * 0.05 - (1 - hold) * 1.2);
      roundRect(ctx, 0, -8, 420, 16, 8); fillStroke(rc, p.metalLight, 3);
      ctx.restore();
    });
    part(rc, 'spring', { x: 150, y: 140 }, () => { box(rc, 110, 100, 90, 60, p.accent, 8); box(rc, 90, 90, 130, 12, p.metalDark, 3); });
    if (!rc.xray && rc.explode < 0.2) { label(ctx, armed ? 'energy stored' : 'RELEASE', 0, -300, armed ? p.accent2 : p.accent, 34); if (!armed && snapT < 1) for (let i = 0; i < 10; i++) glowDot(ctx, (hash01(i) - 0.5) * 400, -100 + (hash01(i, 2) - 0.5) * 200, 8, p.paper, 1 - snapT); }
    return;
  }
  // click pen (default)
  rc.offsets = { plunger: { x: 0, y: -220 }, cam: { x: 200, y: -100 }, teeth: { x: -200, y: -60 }, spring: { x: 200, y: 160 }, cartridge: { x: 0, y: 260 } };
  const per = 2.6;
  const u = (t % per) / per;
  const press = u < 0.35 ? smooth(u / 0.35) : u < 0.5 ? 1 : 1 - smooth((u - 0.5) / 0.3);
  const clicks = Math.floor(t / per);
  const extended = clicks % 2 === 0;
  const camRot = (clicks + (u > 0.45 ? 1 : 0)) * (Math.PI / 4);
  const camY = -200 + press * 90 + (extended ? 0 : -40) * (1 - press) * 0;
  const barrelTop = -320;
  box(rc, -70, barrelTop, 140, 560, hexA(p.metalDark, rc.xray ? 1 : 0.55), 20, 3); // barrel (translucent)
  part(rc, 'teeth', { x: -70, y: -60 }, () => {
    ctx.save(); ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.5) : p.metalLight;
    for (const side of [-1, 1]) for (let i = 0; i < 4; i++) { const y = -90 + i * 34; ctx.beginPath(); ctx.moveTo(side * 70, y); ctx.lineTo(side * 48, y + 17); ctx.lineTo(side * 70, y + 34); ctx.closePath(); ctx.fill(); }
    ctx.restore();
  });
  const tipOut = extended ? 1 - press * 0.3 : press * 0.7;
  part(rc, 'cartridge', { x: 0, y: 150 }, () => { rod(rc, 0, camY + 100, 0, 200 + tipOut * 40, 18, p.accent2); ctx.beginPath(); ctx.moveTo(-12, 200 + tipOut * 40); ctx.lineTo(12, 200 + tipOut * 40); ctx.lineTo(0, 240 + tipOut * 40); ctx.closePath(); fillStroke(rc, p.ink, 2); });
  part(rc, 'spring', { x: 0, y: 200 }, () => spring(rc, -2, 200 + tipOut * 40 - 30, -2, 230, 6, 26, p.accent2, 4));
  part(rc, 'cam', { x: 0, y: camY + 50 }, () => {
    ctx.save(); ctx.translate(0, camY);
    roundRect(ctx, -46, 0, 92, 100, 10); fillStroke(rc, p.accent, 4);
    // angled faces
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.4) : p.metalDark;
    for (let i = 0; i < 4; i++) { const x = -46 + i * 23 + ((camRot * 20) % 23); if (x < -46 || x > 23) continue; ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + 23, 0); ctx.lineTo(x + 23, -20); ctx.closePath(); ctx.fill(); }
    ctx.restore();
  });
  part(rc, 'plunger', { x: 0, y: camY - 80 }, () => { box(rc, -34, camY - 170, 68, 170, p.metalLight, 10); box(rc, -44, barrelTop - 40 + press * 90, 88, 36, p.accent, 10); });
  if (!rc.xray && rc.explode < 0.2) {
    if (press > 0.1) arrow(ctx, 0, barrelTop - 140, 0, barrelTop - 70 + press * 60, hexA(p.accent, 0.9), 7);
    curvedArrow(ctx, 0, camY + 50, 110, -0.4, 0.5, hexA(p.accent2, 0.9), 4);
    if (u > 0.45 && u < 0.6) label(ctx, 'click', 150, camY + 40, p.paper, 30, 'left');
  }
};

// ---------- SIPHON (toilet) ----------
export const siphonRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = { tank: { x: 0, y: -200 }, flapper: { x: -200, y: -120 }, float: { x: 200, y: -200 }, bowl: { x: 0, y: 200 }, trap: { x: 260, y: 220 }, rim_jets: { x: -240, y: 60 } };
  const per = 9;
  const u = (t % per) / per;
  const flush = u > 0.1 && u < 0.4;
  const flapOpen = flush ? smooth(clamp((u - 0.1) / 0.05, 0, 1)) * (1 - smooth(clamp((u - 0.33) / 0.07, 0, 1))) : 0;
  const tankLevel = u < 0.1 ? 1 : u < 0.4 ? 1 - smooth((u - 0.1) / 0.3) : smooth((u - 0.4) / 0.5);
  const bowlFill = u < 0.1 ? 0.45 : u < 0.22 ? 0.45 + smooth((u - 0.1) / 0.12) * 0.45 : u < 0.36 ? 0.9 - smooth((u - 0.22) / 0.14) * 0.8 : 0.1 + smooth(clamp((u - 0.36) / 0.4, 0, 1)) * 0.35;
  const siphoning = u > 0.2 && u < 0.36;
  const water = rc.xray ? hexA(p.accent2, 0.25) : 'rgba(56,189,248,0.6)';
  part(rc, 'tank', { x: 0, y: -280 }, () => {
    box(rc, -260, -420, 520, 260, p.metalLight, 14);
    hatch(rc, () => roundRect(ctx, -260, -420, 520, 260, 14));
    ctx.fillStyle = water; ctx.fillRect(-250, -170 - tankLevel * 230, 500, tankLevel * 230);
  });
  part(rc, 'float', { x: 150, y: -180 - tankLevel * 200 }, () => { rod(rc, 200, -400, 200, -210 - tankLevel * 200, 12, p.metal); disc(rc, 200, -200 - tankLevel * 200, 40, p.accent, 3); rod(rc, 200, -230 - tankLevel * 200, 90, -300 - tankLevel * 60, 10, p.metalDark); });
  part(rc, 'flapper', { x: -150, y: -165 }, () => {
    ctx.save(); ctx.translate(-190, -165); ctx.rotate(-flapOpen * 1.3);
    roundRect(ctx, 0, -14, 90, 28, 14); fillStroke(rc, p.accent2, 3);
    ctx.restore();
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark; ctx.lineWidth = 3; ctx.setLineDash([6, 6]);
    ctx.beginPath(); ctx.moveTo(-110, -165 - flapOpen * 60); ctx.lineTo(-110, -380); ctx.stroke(); ctx.restore();
    rod(rc, -200, -400, -100, -400, 20, p.metal); // handle
  });
  // bowl (side cutaway) + S-trap
  const bowlPath = () => { ctx.beginPath(); ctx.moveTo(-250, -150); ctx.lineTo(-250, 120); ctx.quadraticCurveTo(-250, 300, 0, 300); ctx.quadraticCurveTo(120, 300, 120, 200); ctx.lineTo(120, -150); };
  part(rc, 'bowl', { x: -80, y: 120 }, () => {
    ctx.save(); bowlPath(); ctx.lineWidth = rc.xray ? 3 : 14; ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight; ctx.lineJoin = 'round'; ctx.stroke(); ctx.restore();
    // water in bowl
    ctx.save(); bowlPath(); ctx.lineTo(120, 300); ctx.lineTo(-250, 300); ctx.closePath(); ctx.clip();
    ctx.fillStyle = water; ctx.fillRect(-260, 300 - bowlFill * 380, 400, bowlFill * 380);
    ctx.restore();
  });
  part(rc, 'trap', { x: 230, y: 130 }, () => {
    ctx.save(); ctx.lineWidth = rc.xray ? 3 : 14; ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(120, 200); ctx.quadraticCurveTo(220, 260, 220, 130); ctx.quadraticCurveTo(220, 40, 300, 60); ctx.quadraticCurveTo(360, 90, 340, 200); ctx.lineTo(340, 430); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(120, 300); ctx.quadraticCurveTo(290, 330, 290, 140); ctx.quadraticCurveTo(290, 100, 300, 130); ctx.quadraticCurveTo(290, 160, 280, 230); ctx.lineTo(280, 430); ctx.stroke();
    ctx.restore();
    if (!rc.xray && siphoning) flowParticles(ctx, [{ x: 60, y: 250 }, { x: 230, y: 260 }, { x: 260, y: 110 }, { x: 310, y: 150 }, { x: 310, y: 420 }], t, 26, 420, '#38BDF8', 6, 11);
    if (!rc.xray && !siphoning && u > 0.36 && u < 0.42) label(ctx, 'gurgle — air breaks siphon', 120, 480, p.accent, 22);
  });
  part(rc, 'rim_jets', { x: -240, y: -120 }, () => {
    if (!rc.xray && flapOpen > 0.2) { flowParticles(ctx, [{ x: -110, y: -160 }, { x: -230, y: -120 }, { x: -240, y: 150 }], t, 16, 380, '#38BDF8', 5, 3); flowParticles(ctx, [{ x: -110, y: -160 }, { x: 80, y: -120 }, { x: 100, y: 150 }], t, 12, 380, '#38BDF8', 5, 4); }
    ctx.save(); ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-110, -160); ctx.lineTo(-110, -130); ctx.lineTo(-236, -130); ctx.moveTo(-110, -130); ctx.lineTo(106, -130); ctx.stroke(); ctx.restore();
  });
  if (!rc.xray && rc.explode < 0.2) { if (siphoning) { arrow(ctx, 390, 150, 390, 330, hexA(p.accent, 0.9), 8, 22); label(ctx, 'SIPHON', 390, 100, p.accent, 30); } if (flush && !siphoning) label(ctx, 'rim jets', -330, -60, p.accent2, 22); }
};

// ---------- TURBINE (wind, jet) ----------
export const turbineRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const jet = rc.mode === 'jet';
  if (jet) {
    rc.offsets = { blades: { x: -200, y: -40 }, hub: { x: -80, y: 160 }, gearbox: { x: 0, y: -200 }, generator: { x: 100, y: 180 }, yaw: { x: 240, y: -40 } };
    const ang = t * 6;
    // nacelle outline
    ctx.save(); ctx.beginPath(); ctx.moveTo(-420, -170); ctx.quadraticCurveTo(-100, -215, 160, -150); ctx.lineTo(420, -90); ctx.lineTo(420, 90); ctx.lineTo(160, 150); ctx.quadraticCurveTo(-100, 215, -420, 170); ctx.closePath();
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight; ctx.lineWidth = rc.xray ? 3 : 10; ctx.stroke(); ctx.fillStyle = rc.xray ? 'rgba(0,0,0,0)' : hexA(p.metalDark, 0.35); ctx.fill(); ctx.restore();
    // core duct
    box(rc, -180, -70, 520, 140, hexA(p.metalDark, 0.5), 8, 3);
    part(rc, 'blades', { x: -340, y: 0 }, () => {
      // fan: tall ellipse of blades
      ctx.save(); ctx.translate(-340, 0);
      for (let i = 0; i < 10; i++) { ctx.save(); ctx.rotate(ang + i * TAU / 10); ctx.scale(0.35, 1); roundRect(ctx, -22, 0, 44, 160, 20); fillStroke(rc, p.accent, 2); ctx.restore(); }
      ctx.beginPath(); ctx.arc(0, 0, 36, 0, TAU); fillStroke(rc, p.metalLight, 3);
      ctx.restore();
    });
    part(rc, 'hub', { x: -80, y: 0 }, () => { for (let i = 0; i < 6; i++) { const h = 60 - i * 7; box(rc, -170 + i * 30, -h, 18, 2 * h, i % 2 ? p.metal : p.accent2, 4, 2); } });
    part(rc, 'gearbox', { x: 50, y: 0 }, () => {
      box(rc, 20, -50, 90, 100, '#7C2D12', 10);
      if (!rc.xray) for (let i = 0; i < 12; i++) glowDot(ctx, 30 + hash01(i) * 70, (hash01(i, 2) - 0.5) * 70, 8 + 6 * hash01(i, 3), i % 2 ? '#FB923C' : '#FDE68A', 0.6 + 0.4 * Math.sin(t * 10 + i));
    });
    part(rc, 'generator', { x: 180, y: 0 }, () => { for (let i = 0; i < 4; i++) { const h = 40 + i * 6; box(rc, 130 + i * 30, -h, 18, 2 * h, i % 2 ? p.metal : p.accent, 4, 2); } });
    part(rc, 'yaw', { x: 320, y: 0 }, () => {
      ctx.beginPath(); ctx.moveTo(260, -70); ctx.lineTo(420, -50); ctx.lineTo(420, 50); ctx.lineTo(260, 70); ctx.closePath(); fillStroke(rc, p.metalDark, 3);
      if (!rc.xray) { flowParticles(ctx, [{ x: 260, y: 0 }, { x: 520, y: 0 }], t, 24, 700, '#FB923C', 7, 21); flowParticles(ctx, [{ x: 160, y: 110 }, { x: 520, y: 115 }], t, 20, 600, '#BAE6FD', 5, 22); flowParticles(ctx, [{ x: 160, y: -110 }, { x: 520, y: -115 }], t, 20, 600, '#BAE6FD', 5, 23); }
    });
    if (!rc.xray && rc.explode < 0.2) { flowParticles(ctx, [{ x: -520, y: 0 }, { x: -360, y: 0 }], t, 14, 500, '#BAE6FD', 5, 24); for (const [x, s] of [[-80, 'SQUEEZE'], [60, 'BANG'], [180, 'BLOW']] as Array<[number, string]>) label(ctx, s, x, -250, p.accent, 22); label(ctx, 'SUCK', -340, -250, p.accent, 22); }
    return;
  }
  rc.offsets = { blades: { x: -140, y: -200 }, hub: { x: -100, y: 40 }, gearbox: { x: 60, y: 200 }, generator: { x: 220, y: 220 }, yaw: { x: 0, y: 360 } };
  const ang = t * 1.2;
  const hx = -120, hy = -60;
  // tower
  box(rc, hx - 22, hy + 60, 44, 500, p.metalLight, 8);
  part(rc, 'yaw', { x: hx, y: hy + 110 }, () => { disc(rc, hx + 60, hy + 80, 36, p.metalDark, 3); gear(rc, hx + 60, hy + 80, 28, 10, t * 0.3, p.accent2, 3); });
  // nacelle
  box(rc, hx - 20, hy - 60, 340, 120, p.metalDark, 24);
  part(rc, 'gearbox', { x: hx + 110, y: hy }, () => { gear(rc, hx + 90, hy, 44, 14, ang, p.metal, 3); gear(rc, hx + 150, hy + 10, 22, 7, -ang * 2, p.accent2, 2); });
  part(rc, 'generator', { x: hx + 250, y: hy }, () => { box(rc, hx + 200, hy - 40, 100, 80, p.accent, 12); if (!rc.xray) for (let i = 0; i < 4; i++) glowDot(ctx, hx + 320 + i * 14, hy + Math.sin(t * 12 + i) * 10, 4, '#FDE68A', 0.8); });
  part(rc, 'hub', { x: hx, y: hy }, () => disc(rc, hx, hy, 46, p.metalLight, 4));
  part(rc, 'blades', { x: hx, y: hy - 200 }, () => {
    for (let i = 0; i < 3; i++) {
      ctx.save(); ctx.translate(hx, hy); ctx.rotate(ang + i * TAU / 3);
      ctx.beginPath(); ctx.moveTo(-14, -40); ctx.quadraticCurveTo(-40, -200, -8, -380); ctx.quadraticCurveTo(26, -220, 16, -40); ctx.closePath();
      fillStroke(rc, p.paper, 3);
      hatch(rc, () => { ctx.beginPath(); ctx.moveTo(-14, -40); ctx.quadraticCurveTo(-40, -200, -8, -380); ctx.quadraticCurveTo(26, -220, 16, -40); ctx.closePath(); });
      ctx.restore();
    }
  });
  if (!rc.xray && rc.explode < 0.2) {
    // wind streamlines bending around blade tip
    for (let i = 0; i < 7; i++) { const y = hy - 330 + i * 110; flowParticles(ctx, [{ x: -520, y }, { x: hx - 60, y: y - 10 }, { x: hx + 80, y: y + 10 }, { x: 420, y }], t, 8, 330, '#BAE6FD', 4, 30 + i); }
    const tipX = hx + Math.cos(ang - Math.PI / 2) * 380, tipY = hy + Math.sin(ang - Math.PI / 2) * 380;
    arrow(ctx, tipX, tipY, tipX + Math.cos(ang) * 90, tipY + Math.sin(ang) * 90, hexA(p.accent, 0.95), 7);
    label(ctx, 'LIFT', tipX + Math.cos(ang) * 130, tipY + Math.sin(ang) * 130, p.accent, 24);
  }
};
