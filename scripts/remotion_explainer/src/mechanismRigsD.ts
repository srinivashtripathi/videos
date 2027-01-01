import {
  RigCtx, RigFn, TAU, clamp, lerp, smooth, pulse, part, gear, gearPath, fillStroke, hatch, box, disc, rod, pin, spring,
  arrow, curvedArrow, hexA, roundRect, glowDot, flowParticles, label,
} from './mechanismCore';

// Helper to draw a wound copper coil stack
function drawCoil(rc: RigCtx, cx: number, cy: number, w: number, h: number, turns: number, color: string, lw = 8): void {
  const { ctx } = rc;
  const x0 = cx - w / 2;
  const y0 = cy - h / 2;
  for (let i = 0; i < turns; i++) {
    const yy = lerp(y0 + 10, y0 + h - 10, turns <= 1 ? 0.5 : i / (turns - 1));
    ctx.strokeStyle = rc.xray ? rc.palette.accent2 : color;
    ctx.lineWidth = lw;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(x0, yy);
    ctx.lineTo(x0 + w, yy + 4);
    ctx.stroke();
  }
}

// ---------- ELECTRIC MOTOR / GENERATOR (modes: dc_motor, generator) ----------
export const electricMotorRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const isGen = rc.mode === 'generator';
  rc.offsets = {
    stator_magnets: { x: -240, y: 0 },
    rotor_coil: { x: 0, y: -150 },
    commutator: { x: 0, y: 170 },
    brushes: { x: 220, y: 120 },
    drive_shaft: { x: 220, y: -150 },
  };
  const ang = t * (isGen ? 2.1 : 2.8);

  // Stator N / S curved poles
  part(rc, 'stator_magnets', { x: -220, y: 0 }, () => {
    // North pole (left)
    ctx.beginPath();
    ctx.arc(0, 0, 260, Math.PI * 0.62, Math.PI * 1.38);
    ctx.arc(0, 0, 175, Math.PI * 1.38, Math.PI * 0.62, true);
    ctx.closePath();
    fillStroke(rc, '#DC4C4C', 4);
    hatch(rc, () => {
      ctx.beginPath();
      ctx.arc(0, 0, 260, Math.PI * 0.62, Math.PI * 1.38);
      ctx.arc(0, 0, 175, Math.PI * 1.38, Math.PI * 0.62, true);
      ctx.closePath();
    });
    label(ctx, 'N', -218, 8, '#F8FAFC', 36);
    // South pole (right)
    ctx.beginPath();
    ctx.arc(0, 0, 260, -Math.PI * 0.38, Math.PI * 0.38);
    ctx.arc(0, 0, 175, Math.PI * 0.38, -Math.PI * 0.38, true);
    ctx.closePath();
    fillStroke(rc, '#3B82F6', 4);
    hatch(rc, () => {
      ctx.beginPath();
      ctx.arc(0, 0, 260, -Math.PI * 0.38, Math.PI * 0.38);
      ctx.arc(0, 0, 175, Math.PI * 0.38, -Math.PI * 0.38, true);
      ctx.closePath();
    });
    label(ctx, 'S', 218, 8, '#F8FAFC', 36);
    // Animated magnetic field lines across the air gap
    if (rc.explode < 0.25) {
      for (const yy of [-75, 0, 75]) {
        flowParticles(ctx, [{ x: -172, y: yy }, { x: 172, y: yy }], t, 4, 0.7, hexA(p.accent2, 0.65), 4.5, yy);
      }
    }
  });

  // Spinning rotor copper coil
  part(rc, 'rotor_coil', { x: 0, y: -60 }, () => {
    ctx.save();
    ctx.rotate(ang);
    // Iron core armature
    roundRect(ctx, -125, -48, 250, 96, 20);
    fillStroke(rc, p.metal, 4);
    hatch(rc, () => roundRect(ctx, -125, -48, 250, 96, 20));
    // Left & right copper coil bundles
    roundRect(ctx, -142, -34, 48, 68, 12);
    fillStroke(rc, p.accent, 3);
    roundRect(ctx, 94, -34, 48, 68, 12);
    fillStroke(rc, p.accent2, 3);
    // Current indicator dots
    glowDot(ctx, -118, 0, 7, '#F8FAFC', 0.9);
    glowDot(ctx, 118, 0, 7, '#F8FAFC', 0.9);
    ctx.restore();
  });

  // Split-ring commutator
  part(rc, 'commutator', { x: 0, y: 0 }, () => {
    ctx.save();
    ctx.translate(0, 0);
    ctx.rotate(ang);
    ctx.beginPath();
    ctx.arc(0, 0, 56, 0.14, Math.PI - 0.14);
    ctx.arc(0, 0, 36, Math.PI - 0.14, 0.14, true);
    ctx.closePath();
    fillStroke(rc, p.accent, 3);
    ctx.beginPath();
    ctx.arc(0, 0, 56, Math.PI + 0.14, TAU - 0.14);
    ctx.arc(0, 0, 36, TAU - 0.14, Math.PI + 0.14, true);
    ctx.closePath();
    fillStroke(rc, p.accent2, 3);
    ctx.restore();
  });

  // Carbon brushes + terminals
  part(rc, 'brushes', { x: 86, y: 0 }, () => {
    box(rc, -98, -18, 38, 36, p.metalDark, 6, 3);
    box(rc, 60, -18, 38, 36, p.metalDark, 6, 3);
    label(ctx, isGen ? '−' : '+', -122, 10, p.accent, 30);
    label(ctx, isGen ? '+' : '−', 122, 10, p.accent2, 30);
    if (!rc.xray && rc.explode < 0.25) {
      flowParticles(ctx, [{ x: -175, y: 0 }, { x: -98, y: 0 }], t, 3, isGen ? -0.9 : 0.9, p.accent, 5, 1);
      flowParticles(ctx, [{ x: 98, y: 0 }, { x: 175, y: 0 }], t, 3, isGen ? -0.9 : 0.9, p.accent2, 5, 2);
    }
  });

  // Center shaft
  part(rc, 'drive_shaft', { x: 0, y: 0 }, () => {
    disc(rc, 0, 0, 26, p.metalLight, 4);
    ctx.save();
    ctx.rotate(ang);
    box(rc, -8, -22, 16, 44, p.ink, 3, 1);
    ctx.restore();
    pin(rc, 0, 0, 8);
  });

  if (!rc.xray && rc.explode < 0.2) {
    curvedArrow(ctx, 0, 0, 152, -0.8, 0.5, p.accent, 6);
  }
};

// ---------- AC TRANSFORMER (modes: step_down, step_up) ----------
export const transformerRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const stepUp = rc.mode === 'step_up';
  rc.offsets = {
    iron_core: { x: 0, y: -155 },
    primary_coil: { x: -210, y: 0 },
    secondary_coil: { x: 210, y: 0 },
    magnetic_flux: { x: 0, y: 175 },
    terminals: { x: 0, y: 270 },
  };
  const ac = Math.sin(t * 3.4);

  // Laminated square iron core window
  part(rc, 'iron_core', { x: 0, y: -130 }, () => {
    roundRect(ctx, -200, -175, 400, 350, 22);
    fillStroke(rc, p.metal, 5);
    hatch(rc, () => roundRect(ctx, -200, -175, 400, 350, 22));
    ctx.fillStyle = '#0B1020';
    roundRect(ctx, -116, -95, 232, 190, 14);
    ctx.fill();
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalDark;
    ctx.lineWidth = 4;
    ctx.stroke();
  });

  // Animated AC magnetic flux loop pulsing around the core
  part(rc, 'magnetic_flux', { x: 0, y: 135 }, () => {
    const loopPts = [
      { x: -158, y: -135 },
      { x: 158, y: -135 },
      { x: 158, y: 135 },
      { x: -158, y: 135 },
      { x: -158, y: -135 },
    ];
    ctx.save();
    ctx.strokeStyle = hexA(p.accent2, 0.25 + 0.55 * Math.abs(ac));
    ctx.lineWidth = 6;
    ctx.setLineDash([16, 12]);
    ctx.lineDashOffset = -t * 70 * (ac >= 0 ? 1 : -1);
    ctx.beginPath();
    ctx.moveTo(loopPts[0].x, loopPts[0].y);
    for (const pt of loopPts.slice(1)) ctx.lineTo(pt.x, pt.y);
    ctx.stroke();
    ctx.restore();
    if (rc.explode < 0.35) {
      flowParticles(ctx, loopPts, t, 8, ac >= 0 ? 0.45 : -0.45, p.accent2, 6, 3);
    }
  });

  // Primary coil (left)
  part(rc, 'primary_coil', { x: -158, y: 0 }, () => {
    drawCoil(rc, -158, 0, 122, 188, stepUp ? 5 : 11, p.accent, stepUp ? 12 : 7);
    label(ctx, stepUp ? 'LOW V' : 'HIGH V', -265, -18, p.accent, 24, 'right');
    label(ctx, stepUp ? '5T' : '11T', -265, 16, '#CBD5E1', 22, 'right');
  });

  // Secondary coil (right)
  part(rc, 'secondary_coil', { x: 158, y: 0 }, () => {
    drawCoil(rc, 158, 0, 122, 188, stepUp ? 11 : 5, p.accent2, stepUp ? 7 : 12);
    label(ctx, stepUp ? 'HIGH V' : 'LOW V', 265, -18, p.accent2, 24, 'left');
    label(ctx, stepUp ? '11T' : '5T', 265, 16, '#CBD5E1', 22, 'left');
  });

  // Input / output leads & AC wave indicator
  part(rc, 'terminals', { x: 0, y: 230 }, () => {
    ctx.strokeStyle = p.accent;
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(-218, -70); ctx.lineTo(-278, -70);
    ctx.moveTo(-218, 70); ctx.lineTo(-278, 70);
    ctx.stroke();
    ctx.strokeStyle = p.accent2;
    ctx.beginPath();
    ctx.moveTo(218, -70); ctx.lineTo(278, -70);
    ctx.moveTo(218, 70); ctx.lineTo(278, 70);
    ctx.stroke();
    glowDot(ctx, -278, -70, 9, p.accent, 0.5 + 0.5 * Math.abs(ac));
    glowDot(ctx, 278, -70, 9, p.accent2, 0.5 + 0.5 * Math.abs(ac));
  });
};

// ---------- MOSFET TRANSISTOR SWITCH (modes: mosfet) ----------
export const transistorSwitchRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = {
    substrate: { x: 0, y: 170 },
    source_well: { x: -220, y: 40 },
    drain_well: { x: 220, y: 40 },
    oxide_layer: { x: 0, y: -90 },
    gate_electrode: { x: 0, y: -220 },
  };
  const on = Math.sin(t * 1.45) > -0.15;
  const ch = smooth(clamp((Math.sin(t * 1.45) + 0.35) / 0.5, 0, 1));

  // P-type silicon substrate
  part(rc, 'substrate', { x: 0, y: 120 }, () => {
    box(rc, -300, -10, 600, 220, '#2B3A55', 18, 5);
    hatch(rc, () => roundRect(ctx, -300, -10, 600, 220, 18));
    label(ctx, 'P-TYPE SILICON', 0, 150, '#94A3B8', 24);
  });

  // N+ Source well
  part(rc, 'source_well', { x: -195, y: 30 }, () => {
    box(rc, -270, -10, 155, 110, '#0E7490', 14, 4);
    hatch(rc, () => roundRect(ctx, -270, -10, 155, 110, 14));
    label(ctx, 'N+ SRC', -192, 54, '#F8FAFC', 22);
    // Contact pin
    rod(rc, -192, -10, -192, -135, 18, p.metalLight);
  });

  // N+ Drain well
  part(rc, 'drain_well', { x: 195, y: 30 }, () => {
    box(rc, 115, -10, 155, 110, '#0E7490', 14, 4);
    hatch(rc, () => roundRect(ctx, 115, -10, 155, 110, 14));
    label(ctx, 'N+ DRN', 192, 54, '#F8FAFC', 22);
    rod(rc, 192, -10, 192, -135, 18, p.metalLight);
  });

  // Insulating SiO2 oxide barrier
  part(rc, 'oxide_layer', { x: 0, y: -38 }, () => {
    box(rc, -138, -62, 276, 52, '#E2E8F0', 8, 3);
    label(ctx, 'OXIDE INSULATOR', 0, -28, '#0B1020', 19);
  });

  // Metal gate electrode + glowing electric field + electron channel
  part(rc, 'gate_electrode', { x: 0, y: -182 }, () => {
    box(rc, -110, -125, 220, 62, on ? p.accent : p.metal, 12, 4);
    rod(rc, 0, -125, 0, -210, 18, on ? p.accent : p.metalLight);
    label(ctx, on ? 'GATE ON' : 'GATE OFF', 0, -86, '#0B1020', 22);
  });

  // Live conductive inversion channel + flowing electrons
  if (rc.explode < 0.2 && ch > 0.08) {
    ctx.save();
    ctx.fillStyle = hexA(p.accent2, 0.28 * ch);
    roundRect(ctx, -118, -8, 236, 36 * ch + 8, 8);
    ctx.fill();
    flowParticles(ctx, [{ x: -245, y: 18 }, { x: 245, y: 18 }], t, 9, 1.35 * ch, p.accent2, 6, 4);
    ctx.restore();
  }
};

// ---------- SOLENOID VALVE / RELAY (modes: valve, relay) ----------
export const solenoidValveRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const isRelay = rc.mode === 'relay';
  rc.offsets = {
    housing: { x: 0, y: 180 },
    coil: { x: -200, y: -40 },
    plunger: { x: 0, y: -180 },
    return_spring: { x: 195, y: -100 },
    valve_seat: { x: 205, y: 140 },
  };
  const energ = smooth(clamp((Math.sin(t * 1.8) + 0.1) / 0.35, 0, 1));
  const lift = energ * 68;

  // Lower valve body or relay switch base
  part(rc, 'housing', { x: 0, y: 140 }, () => {
    box(rc, -260, 80, 520, 110, p.metalDark, 16, 4);
    hatch(rc, () => roundRect(ctx, -260, 80, 520, 110, 16));
    if (!isRelay) {
      // Pipe inlet / outlet channel
      ctx.fillStyle = '#0B1020';
      ctx.fillRect(-260, 112, 520, 48);
      if (energ > 0.35 && rc.explode < 0.2) {
        flowParticles(ctx, [{ x: -255, y: 136 }, { x: 255, y: 136 }], t, 10, 1.2, p.accent2, 6, 5);
      } else if (rc.explode < 0.2) {
        flowParticles(ctx, [{ x: -255, y: 136 }, { x: -35, y: 136 }], t, 4, 0.4, p.accent2, 6, 6);
      }
    } else {
      // Heavy copper relay contacts
      box(rc, -140, 100, 90, 26, p.accent, 6, 3);
      box(rc, 50, 100, 90, 26, p.accent, 6, 3);
      if (energ > 0.65 && rc.explode < 0.2) {
        flowParticles(ctx, [{ x: -220, y: 112 }, { x: 220, y: 112 }], t, 8, 1.4, p.accent, 6, 7);
      }
    }
  });

  // Copper electromagnetic coil
  part(rc, 'coil', { x: -120, y: -40 }, () => {
    roundRect(ctx, -145, -145, 70, 185, 10);
    fillStroke(rc, energ > 0.5 ? p.accent : p.metal, 3);
    roundRect(ctx, 75, -145, 70, 185, 10);
    fillStroke(rc, energ > 0.5 ? p.accent : p.metal, 3);
    drawCoil(rc, -110, -52, 60, 165, 8, energ > 0.5 ? '#FDE68A' : p.accent, 5);
    drawCoil(rc, 110, -52, 60, 165, 8, energ > 0.5 ? '#FDE68A' : p.accent, 5);
  });

  // Ferromagnetic plunger / armature
  part(rc, 'plunger', { x: 0, y: -60 - lift }, () => {
    box(rc, -42, -135 - lift, 84, 210, p.metalLight, 14, 4);
    hatch(rc, () => roundRect(ctx, -42, -135 - lift, 84, 210, 14));
  });

  // Return spring
  part(rc, 'return_spring', { x: 0, y: -170 }, () => {
    spring(rc, 0, -235, 0, -135 - lift, 6, 26, p.accent2, 4);
  });

  // Valve seal plug or movable relay bridge bar
  part(rc, 'valve_seat', { x: 0, y: 80 - lift }, () => {
    if (isRelay) {
      box(rc, -135, 72 - lift * 0.55, 270, 24, energ > 0.65 ? p.accent : p.metalLight, 6, 3);
    } else {
      roundRect(ctx, -56, 72 - lift, 112, 42, 12);
      fillStroke(rc, '#DC4C4C', 4);
    }
  });
};

// ---------- LOUDSPEAKER VOICE COIL ----------
export const speakerCoilRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = {
    permanent_magnet: { x: -210, y: 0 },
    voice_coil: { x: -40, y: -160 },
    spider_damper: { x: -20, y: 185 },
    paper_cone: { x: 180, y: 0 },
    sound_waves: { x: 250, y: -120 },
  };
  const disp = Math.sin(t * 7.5) * 28;

  // Rear permanent magnet assembly
  part(rc, 'permanent_magnet', { x: -200, y: 0 }, () => {
    box(rc, -260, -130, 110, 260, '#DC4C4C', 14, 4);
    hatch(rc, () => roundRect(ctx, -260, -130, 110, 260, 14));
    box(rc, -150, -52, 85, 104, p.metalDark, 8, 3);
    label(ctx, 'MAGNET', -205, 8, '#F8FAFC', 18);
  });

  // Oscillating copper voice coil
  part(rc, 'voice_coil', { x: -55 + disp, y: 0 }, () => {
    box(rc, -92 + disp, -78, 74, 156, p.accent, 10, 3);
    drawCoil(rc, -55 + disp, 0, 62, 138, 7, '#FDE68A', 5);
  });

  // Corrugated spider suspension
  part(rc, 'spider_damper', { x: -10, y: 120 }, () => {
    spring(rc, -90, 128, -18 + disp, 76, 5, 12, p.accent2, 4);
    spring(rc, -90, -128, -18 + disp, -76, 5, 12, p.accent2, 4);
  });

  // Conical diaphragm
  part(rc, 'paper_cone', { x: 75 + disp, y: 0 }, () => {
    ctx.beginPath();
    ctx.moveTo(-18 + disp, -76);
    ctx.lineTo(148 + disp, -228);
    ctx.lineTo(164 + disp, -214);
    ctx.lineTo(8 + disp, -62);
    ctx.lineTo(8 + disp, 62);
    ctx.lineTo(164 + disp, 214);
    ctx.lineTo(148 + disp, 228);
    ctx.lineTo(-18 + disp, 76);
    ctx.closePath();
    fillStroke(rc, p.metalLight, 4);
  });

  // Expanding acoustic pressure rings
  part(rc, 'sound_waves', { x: 245, y: 0 }, () => {
    for (let i = 0; i < 3; i++) {
      const ph = ((t * 1.4 + i / 3) % 1);
      const rr = 55 + ph * 195;
      ctx.save();
      ctx.strokeStyle = hexA(p.accent2, (1 - ph) * 0.9);
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(145, 0, rr, -0.78, 0.78);
      ctx.stroke();
      ctx.restore();
    }
  });
};

// ---------- CAR OPEN DIFFERENTIAL GEAR ----------
export const differentialGearRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = {
    pinion_gear: { x: 0, y: 210 },
    ring_gear: { x: 0, y: -195 },
    spider_gears: { x: 0, y: 0 },
    left_axle: { x: -210, y: 0 },
    right_axle: { x: 210, y: 0 },
  };
  const angCarrier = t * 1.1;
  const speedDiff = Math.sin(t * 0.9) * 1.4;

  // Input driveshaft pinion
  part(rc, 'pinion_gear', { x: 0, y: 175 }, () => {
    rod(rc, 0, 175, 0, 315, 28, p.metal);
    box(rc, -58, 128, 116, 48, p.accent, 10, 4);
    hatch(rc, () => roundRect(ctx, -58, 128, 116, 48, 10));
  });

  // Crown ring gear + cage
  part(rc, 'ring_gear', { x: 0, y: -135 }, () => {
    gear(rc, 0, 0, 162, 24, angCarrier, p.metal, 4);
    disc(rc, 0, 0, 118, '#0B1020', 4);
  });

  // Left axle side gear (spins faster in turn)
  part(rc, 'left_axle', { x: -165, y: 0 }, () => {
    rod(rc, -320, 0, -68, 0, 26, p.accent2);
    box(rc, -92, -62, 34, 124, p.accent2, 8, 3);
    if (!rc.xray && rc.explode < 0.25) {
      curvedArrow(ctx, -230, 0, 56, -0.7, 0.7, p.accent2, 5);
      label(ctx, 'L', -230, -76, p.accent2, 26);
    }
  });

  // Right axle side gear (spins slower in turn)
  part(rc, 'right_axle', { x: 165, y: 0 }, () => {
    rod(rc, 68, 0, 320, 0, 26, p.accent);
    box(rc, 58, -62, 34, 124, p.accent, 8, 3);
    if (!rc.xray && rc.explode < 0.25) {
      curvedArrow(ctx, 230, 0, 56, -0.4, 0.4 + Math.max(0.2, speedDiff * 0.2), p.accent, 5);
      label(ctx, 'R', 230, -76, p.accent, 26);
    }
  });

  // Orbiting spider bevel gears
  part(rc, 'spider_gears', { x: 0, y: 0 }, () => {
    rod(rc, 0, -82, 0, 82, 16, p.metalLight);
    box(rc, -34, -96, 68, 34, p.metalLight, 8, 3);
    box(rc, -34, 62, 68, 34, p.metalLight, 8, 3);
    pin(rc, 0, 0, 12);
  });
};

// ---------- EPICYCLIC PLANETARY GEARBOX ----------
export const planetaryGearRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = {
    ring_gear: { x: 0, y: -170 },
    sun_gear: { x: 0, y: 170 },
    planet_gears: { x: 200, y: -60 },
    carrier_arm: { x: -200, y: 90 },
    output_shaft: { x: 0, y: 0 },
  };
  const nSun = 12, nPlanet = 10, nRing = nSun + 2 * nPlanet; // 32
  const rSun = 72, rPlanet = 60, rRing = rSun + 2 * rPlanet; // 192
  const wSun = t * 2.2;
  // Ring held fixed => carrier rotates at wSun * nSun / (nSun + nRing)
  const wCarrier = wSun * (nSun / (nSun + nRing));
  const wPlanet = -(rSun / rPlanet) * (wSun - wCarrier) + wCarrier;

  // Outer internal ring gear
  part(rc, 'ring_gear', { x: 0, y: -rRing - 18 }, () => {
    ctx.beginPath();
    ctx.arc(0, 0, rRing + 42, 0, TAU);
    ctx.arc(0, 0, rRing + 6, 0, TAU, true);
    ctx.fillStyle = rc.xray ? hexA(p.accent2, 0.16) : p.metalDark;
    ctx.fill('evenodd');
    ctx.strokeStyle = rc.xray ? p.accent2 : p.metalLight;
    ctx.lineWidth = 4;
    ctx.stroke();
    // Internal tooth notches
    for (let i = 0; i < nRing; i++) {
      const a = (i / nRing) * TAU;
      ctx.save();
      ctx.rotate(a);
      ctx.fillStyle = rc.xray ? p.accent2 : p.metal;
      ctx.fillRect(rRing - 6, -6, 16, 12);
      ctx.restore();
    }
  });

  // 3 orbiting planet gears
  part(rc, 'planet_gears', { x: rSun + rPlanet, y: 0 }, () => {
    for (let i = 0; i < 3; i++) {
      const a = wCarrier + (i * TAU) / 3;
      const px = Math.cos(a) * (rSun + rPlanet);
      const py = Math.sin(a) * (rSun + rPlanet);
      gear(rc, px, py, rPlanet, nPlanet, wPlanet + i * 0.4, p.accent2, 3);
    }
  });

  // Central sun gear
  part(rc, 'sun_gear', { x: 0, y: 0 }, () => {
    gear(rc, 0, 0, rSun, nSun, wSun, p.accent, 4);
  });

  // Triangular planet carrier arm
  part(rc, 'carrier_arm', { x: -115, y: 75 }, () => {
    ctx.save();
    ctx.strokeStyle = rc.xray ? p.accent2 : p.paper;
    ctx.lineWidth = 10;
    ctx.beginPath();
    for (let i = 0; i < 3; i++) {
      const a = wCarrier + (i * TAU) / 3;
      const px = Math.cos(a) * (rSun + rPlanet);
      const py = Math.sin(a) * (rSun + rPlanet);
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.stroke();
    ctx.restore();
  });

  part(rc, 'output_shaft', { x: 0, y: 0 }, () => {
    pin(rc, 0, 0, 14);
  });
};

// ---------- REFRIGERATION / AC VAPOR-COMPRESSION LOOP ----------
export const refrigerationLoopRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  const isAc = rc.mode !== 'fridge';
  rc.offsets = {
    compressor: { x: 0, y: 170 },
    condenser: { x: 195, y: -20 },
    expansion_valve: { x: 0, y: -175 },
    evaporator: { x: -195, y: -20 },
    refrigerant: { x: 0, y: 0 },
  };
  const loop = [
    { x: -185, y: 160 },
    { x: 185, y: 160 },
    { x: 185, y: -155 },
    { x: -185, y: -155 },
    { x: -185, y: 160 },
  ];

  // Tubing + flowing refrigerant droplets shifting hot red -> cold cyan
  part(rc, 'refrigerant', { x: 0, y: 0 }, () => {
    ctx.save();
    ctx.strokeStyle = p.metalDark;
    ctx.lineWidth = 22;
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(loop[0].x, loop[0].y);
    for (const pt of loop.slice(1)) ctx.lineTo(pt.x, pt.y);
    ctx.stroke();
    ctx.strokeStyle = '#0F172A';
    ctx.lineWidth = 14;
    ctx.stroke();
    ctx.restore();
    if (rc.explode < 0.2) {
      flowParticles(ctx, [{ x: 0, y: 160 }, { x: 185, y: 160 }, { x: 185, y: -155 }], t, 6, 0.7, '#F97316', 6, 8);
      flowParticles(ctx, [{ x: 0, y: -155 }, { x: -185, y: -155 }, { x: -185, y: 160 }], t, 6, 0.7, '#22D3EE', 6, 9);
    }
  });

  // Compressor (bottom)
  part(rc, 'compressor', { x: 0, y: 160 }, () => {
    disc(rc, 0, 160, 68, p.accent, 4);
    gear(rc, 0, 160, 38, 10, t * 3.0, p.metalDark, 3);
    label(ctx, 'COMP', 0, 258, p.accent, 22);
  });

  // Condenser coil (right, hot outdoors)
  part(rc, 'condenser', { x: 185, y: 0 }, () => {
    box(rc, 138, -110, 94, 220, '#DC4C4C', 14, 4);
    for (let y = -82; y <= 82; y += 32) {
      ctx.strokeStyle = '#FDBA74';
      ctx.lineWidth = 6;
      ctx.beginPath(); ctx.moveTo(152, y); ctx.lineTo(218, y); ctx.stroke();
    }
    if (!rc.xray) arrow(ctx, 248, 0, 322, 0, '#FB923C', 6, 16);
    label(ctx, 'HOT OUT', 185, -138, '#FB923C', 20);
  });

  // Throttling expansion valve (top)
  part(rc, 'expansion_valve', { x: 0, y: -155 }, () => {
    ctx.beginPath();
    ctx.moveTo(-58, -196); ctx.lineTo(0, -155); ctx.lineTo(-58, -114); ctx.closePath();
    fillStroke(rc, p.metalLight, 4);
    ctx.beginPath();
    ctx.moveTo(58, -196); ctx.lineTo(0, -155); ctx.lineTo(58, -114); ctx.closePath();
    fillStroke(rc, p.metalLight, 4);
    label(ctx, 'VALVE', 0, -220, p.paper, 20);
  });

  // Evaporator coil (left, cold indoors)
  part(rc, 'evaporator', { x: -185, y: 0 }, () => {
    box(rc, -232, -110, 94, 220, '#0E7490', 14, 4);
    for (let y = -82; y <= 82; y += 32) {
      ctx.strokeStyle = '#67E8F9';
      ctx.lineWidth = 6;
      ctx.beginPath(); ctx.moveTo(-218, y); ctx.lineTo(-152, y); ctx.stroke();
    }
    if (!rc.xray) arrow(ctx, -322, 0, -248, 0, '#22D3EE', 6, 16);
    label(ctx, isAc ? 'COLD IN' : 'FRIDGE', -185, -138, '#22D3EE', 20);
  });
};

// ---------- OPTICAL CAMERA LENS, IRIS & SHUTTER ----------
export const cameraShutterRig: RigFn = (rc) => {
  const { ctx, t, palette: p } = rc;
  rc.offsets = {
    glass_lens: { x: -210, y: 0 },
    iris_blades: { x: -75, y: -165 },
    shutter_curtain: { x: 80, y: 170 },
    cmos_sensor: { x: 225, y: 0 },
    light_rays: { x: 0, y: 0 },
  };
  const openAmt = 0.25 + 0.72 * pulse(t, 0.55);
  const shutterSlit = Math.sin(t * 2.4) > 0.2;

  // Incoming & converging light rays
  part(rc, 'light_rays', { x: 0, y: 0 }, () => {
    const spread = 85 * openAmt;
    ctx.save();
    ctx.strokeStyle = hexA(p.accent, 0.65);
    ctx.lineWidth = 4;
    for (const s of [-1, 0, 1]) {
      ctx.beginPath();
      ctx.moveTo(-340, s * spread);
      ctx.lineTo(-185, s * spread);
      ctx.lineTo(225, 0);
      ctx.stroke();
    }
    ctx.restore();
  });

  // Convex glass lens element
  part(rc, 'glass_lens', { x: -185, y: 0 }, () => {
    ctx.beginPath();
    ctx.moveTo(-185, -190);
    ctx.quadraticCurveTo(-115, 0, -185, 190);
    ctx.quadraticCurveTo(-255, 0, -185, -190);
    ctx.closePath();
    fillStroke(rc, hexA('#67E8F9', 0.42), 4, '#67E8F9');
  });

  // Mechanical aperture iris blades
  part(rc, 'iris_blades', { x: -45, y: 0 }, () => {
    const gap = 24 + openAmt * 105;
    box(rc, -62, -210, 34, 210 - gap, p.metalDark, 6, 3);
    box(rc, -62, gap, 34, 210 - gap, p.metalDark, 6, 3);
  });

  // Focal-plane shutter curtain
  part(rc, 'shutter_curtain', { x: 110, y: 0 }, () => {
    if (shutterSlit) {
      box(rc, 96, -210, 28, 125, p.metal, 4, 3);
      box(rc, 96, 85, 28, 125, p.metal, 4, 3);
    } else {
      box(rc, 96, -210, 28, 420, p.metalDark, 4, 3);
    }
  });

  // CMOS silicon sensor array
  part(rc, 'cmos_sensor', { x: 225, y: 0 }, () => {
    box(rc, 210, -155, 36, 310, '#1E293B', 8, 4);
    for (let y = -126; y <= 126; y += 36) {
      glowDot(ctx, 228, y, 5, shutterSlit ? p.accent2 : '#475569', shutterSlit ? 0.95 : 0.4);
    }
    label(ctx, 'SENSOR', 228, 195, p.accent2, 20);
  });
};
