export interface Vec3Like {
  x: number;
  y: number;
  z: number;
}

export interface StickmanPose {
  offsetX: number;
  offsetY: number;
  offsetZ: number;
  torsoLeanZ: number;
  torsoLeanX: number;
  headTiltZ: number;
  headNodX: number;
  headTurnY: number;
  squashK: number;
  handL: Vec3Like;
  handR: Vec3Like;
  footL: Vec3Like;
  footR: Vec3Like;
  elbowBendL: number;
  elbowBendR: number;
  kneeBendL: number;
  kneeBendR: number;
  handTintHex?: number | null;
  smearActive?: boolean;
  smearAngle?: number;
}

export function defaultIdlePose(side: 'left' | 'right', t: number, facing = 1): StickmanPose {
  const breathe = Math.sin(t * 2.6 + (side === 'left' ? 0 : 1.4));
  return {
    offsetX: 0,
    offsetY: 0,
    offsetZ: 0,
    torsoLeanZ: facing * 0.04 * breathe,
    torsoLeanX: 0.03 * breathe,
    headTiltZ: -facing * 0.05 * breathe,
    headNodX: 0.04 * breathe,
    headTurnY: facing * 0.24,
    squashK: 1.0 + 0.02 * breathe,
    handL: { x: -0.34, y: 0.92 + 0.03 * breathe, z: 0.14 },
    handR: { x: 0.34, y: 0.92 - 0.03 * breathe, z: 0.16 },
    footL: { x: -0.20, y: 0.0, z: 0.02 },
    footR: { x: 0.20, y: 0.0, z: -0.02 },
    elbowBendL: -0.25,
    elbowBendR: 0.25,
    kneeBendL: 0.08,
    kneeBendR: 0.08,
    handTintHex: null,
    smearActive: false,
  };
}

export function evalActionChoreography(
  actionRaw: string | undefined,
  opts: {
    t: number;
    beatU: number;
    side: 'left' | 'right';
    isSpeaker: boolean;
    facing: number;
    prosodyRms: number;
  },
): StickmanPose {
  const { t, beatU, side, isSpeaker, facing, prosodyRms } = opts;
  const action = String(actionRaw || 'point_roast').toLowerCase();
  const base = defaultIdlePose(side, t, facing);
  const pulse = 1.0 + prosodyRms * 0.12;

  if (!isSpeaker) {
    // Listener reacts expressively rather than staying frozen!
    const reactWave = Math.sin(t * 4.2 + (side === 'left' ? 0.5 : 1.7));
    if (action === 'snap_and_launch' || action === 'stagger_ragdoll') {
      base.torsoLeanZ = -facing * 0.22;
      base.offsetY = Math.abs(Math.sin(t * 9.0)) * 0.08;
      base.handL = { x: -0.52, y: 1.56, z: 0.22 };
      base.handR = { x: 0.52, y: 1.52, z: 0.20 };
      base.footL = { x: -0.28, y: 0.04, z: 0.05 };
      base.footR = { x: 0.26, y: 0.0, z: -0.06 };
      base.squashK = 0.90 + 0.14 * Math.abs(reactWave);
      base.headTurnY = facing * 0.35;
      return base;
    }
    if (action === 'jaw_drop_freeze') {
      base.torsoLeanZ = -facing * 0.12;
      base.handL = { x: -0.40, y: 1.32, z: 0.18 };
      base.handR = { x: 0.38, y: 1.28, z: 0.18 };
      base.headTiltZ = facing * 0.09;
      return base;
    }
    // Natural attentive reacting bounce & head nod
    base.headNodX = 0.08 * reactWave;
    base.torsoLeanZ = facing * 0.05 * Math.cos(t * 2.5);
    base.handL = { x: -0.30, y: 1.04 + 0.04 * reactWave, z: 0.14 };
    base.handR = { x: 0.30, y: 0.96 - 0.04 * reactWave, z: 0.12 };
    return base;
  }

  switch (action) {
    case 'carry_heavy_stack':
    case 'carry_heavy_snap': {
      const tremble = Math.sin(t * 26.0) * 0.025;
      base.torsoLeanZ = -facing * 0.24 + tremble;
      base.torsoLeanX = -0.14;
      base.squashK = 0.90 + tremble * 0.8;
      base.handL = { x: -0.46 + tremble, y: 1.06 + tremble, z: 0.34 };
      base.handR = { x: 0.46 - tremble, y: 1.08 - tremble, z: 0.34 };
      base.footL = { x: -0.28, y: 0.0, z: 0.08 };
      base.footR = { x: 0.28, y: 0.0, z: -0.04 };
      base.kneeBendL = 0.28;
      base.kneeBendR = 0.32;
      base.headTiltZ = facing * 0.14;
      // Hands tint purple from cutting off circulation!
      base.handTintHex = 0x7e22ce;
      return base;
    }
    case 'snap_and_launch': {
      const launchP = Math.min(1, beatU * 1.8);
      const recoil = Math.sin(launchP * Math.PI);
      base.torsoLeanZ = -facing * (0.28 * recoil + 0.10);
      base.offsetY = recoil * 0.18;
      base.squashK = 1.0 + 0.20 * recoil;
      base.handL = { x: -0.58 - recoil * 0.18, y: 1.62 + recoil * 0.22, z: 0.28 };
      base.handR = { x: 0.58 + recoil * 0.18, y: 1.60 + recoil * 0.22, z: 0.28 };
      base.footL = { x: -0.32, y: recoil * 0.12, z: 0.08 };
      base.footR = { x: 0.32, y: 0.0, z: -0.08 };
      base.smearActive = launchP < 0.72;
      base.smearAngle = facing * 0.7;
      return base;
    }
    case 'sneak_tiptoe': {
      const step = Math.sin(t * 5.2);
      base.offsetX = facing * THREE_CLAMP(beatU * 0.45 - 0.18, -0.25, 0.35);
      base.offsetY = Math.abs(step) * 0.06;
      base.torsoLeanZ = facing * 0.22;
      base.torsoLeanX = 0.12;
      base.handL = { x: -0.28, y: 1.18 + step * 0.08, z: 0.28 };
      base.handR = { x: 0.32, y: 1.18 - step * 0.08, z: 0.28 };
      base.footL = { x: -0.22 + step * 0.12, y: Math.max(0, step) * 0.14, z: 0.06 };
      base.footR = { x: 0.22 - step * 0.12, y: Math.max(0, -step) * 0.14, z: -0.04 };
      base.headTurnY = facing * 0.32;
      base.squashK = 0.94 + Math.abs(step) * 0.08;
      return base;
    }
    case 'slap_smash':
    case 'smash_desk': {
      const slam = Math.sin(t * 10.5);
      const down = Math.max(0, -slam);
      base.torsoLeanZ = facing * (0.14 + down * 0.24);
      base.squashK = 1.0 - down * 0.16;
      base.handR = { x: facing * 0.48, y: 1.48 - down * 0.68, z: 0.34 };
      base.handL = { x: -facing * 0.34, y: 1.12 + down * 0.18, z: 0.12 };
      base.smearActive = Math.abs(slam) > 0.72;
      base.smearAngle = facing * 1.1;
      return base;
    }
    case 'point_roast':
    case 'point_laugh': {
      const jab = Math.sin(t * 8.0) * 0.06;
      base.torsoLeanZ = facing * 0.12;
      base.headTiltZ = -facing * 0.08;
      base.squashK = pulse;
      if (facing >= 0) {
        base.handR = { x: 0.68 + jab, y: 1.32 + jab * 0.4, z: 0.22 };
        base.handL = { x: -0.34, y: 0.96, z: 0.08 };
      } else {
        base.handL = { x: -0.68 - jab, y: 1.32 + jab * 0.4, z: 0.22 };
        base.handR = { x: 0.34, y: 0.96, z: 0.08 };
      }
      base.headTurnY = facing * 0.45;
      base.smearActive = prosodyRms > 0.62;
      base.smearAngle = facing * 0.15;
      return base;
    }
    case 'dramatic_sprinkle': {
      const sway = Math.sin(t * 6.5);
      base.torsoLeanZ = -facing * 0.10;
      base.headTiltZ = -facing * 0.14;
      base.squashK = 1.04 + sway * 0.04;
      base.handR = { x: facing * 0.48 + sway * 0.10, y: 1.66 + Math.abs(sway) * 0.12, z: 0.32 };
      base.handL = { x: -facing * 0.36, y: 1.18, z: 0.16 };
      base.smearActive = Math.abs(sway) > 0.68;
      base.smearAngle = facing * -0.4;
      return base;
    }
    case 'stagger_ragdoll': {
      const wob = Math.sin(t * 14.0);
      base.offsetX = wob * 0.18;
      base.offsetY = Math.abs(wob) * 0.10;
      base.torsoLeanZ = wob * 0.38 - facing * 0.16;
      base.headTiltZ = -wob * 0.28;
      base.handL = { x: -0.56, y: 1.44 + wob * 0.22, z: 0.24 };
      base.handR = { x: 0.56, y: 1.44 - wob * 0.22, z: 0.24 };
      base.footL = { x: -0.32, y: Math.max(0, wob) * 0.16, z: 0.08 };
      base.footR = { x: 0.32, y: Math.max(0, -wob) * 0.16, z: -0.06 };
      base.squashK = 0.88 + 0.16 * Math.abs(wob);
      base.smearActive = Math.abs(wob) > 0.55;
      base.smearAngle = wob * 0.8;
      return base;
    }
    case 'jaw_drop_freeze': {
      // Dramatic dead-air snap recoil!
      const snapIn = Math.min(1, beatU * 5.0);
      const jitter = Math.sin(t * 36.0) * 0.012;
      base.torsoLeanZ = -facing * 0.18 * snapIn + jitter;
      base.headTiltZ = facing * 0.06 + jitter;
      base.squashK = 1.12 - 0.08 * snapIn;
      base.handL = { x: -0.46, y: 1.48, z: 0.20 };
      base.handR = { x: 0.46, y: 1.48, z: 0.20 };
      base.headTurnY = 0.0; // Face dead straight into the snap close-up lens!
      return base;
    }
    case 'sprint_blur':
    case 'sprint_miss': {
      const cyc = t * 16.0;
      const s = Math.sin(cyc);
      const c = Math.cos(cyc);
      base.offsetX = Math.sin(t * 3.0) * 0.22;
      base.offsetY = Math.abs(c) * 0.18;
      base.torsoLeanZ = facing * 0.34;
      base.squashK = 0.94 + Math.abs(s) * 0.14;
      base.handL = { x: -0.42 + s * 0.28, y: 1.18 + c * 0.18, z: 0.22 };
      base.handR = { x: 0.42 - s * 0.28, y: 1.18 - c * 0.18, z: 0.22 };
      base.footL = { x: -0.26 - s * 0.34, y: Math.max(0, c) * 0.26, z: 0.05 };
      base.footR = { x: 0.26 + s * 0.34, y: Math.max(0, -c) * 0.26, z: -0.05 };
      base.smearActive = true;
      base.smearAngle = facing * 0.4;
      return base;
    }
    case 'jump_shock': {
      const hop = Math.abs(Math.sin(t * 7.5));
      base.offsetY = hop * 0.28;
      base.squashK = 1.0 + (hop - 0.5) * 0.26;
      base.handL = { x: -0.58, y: 1.66, z: 0.18 };
      base.handR = { x: 0.58, y: 1.66, z: 0.18 };
      base.smearActive = hop > 0.65;
      base.smearAngle = 0;
      return base;
    }
    case 'facepalm_slump': {
      base.torsoLeanZ = facing * 0.16;
      base.headNodX = 0.22;
      base.handR = { x: 0.12, y: 1.54, z: 0.32 };
      base.handL = { x: -0.34, y: 0.88, z: 0.10 };
      base.squashK = 0.94;
      return base;
    }
    default: {
      const g = Math.sin(t * 6.0);
      base.torsoLeanZ = facing * (0.08 + g * 0.06);
      base.handR = { x: facing * 0.46, y: 1.18 + g * 0.14 * pulse, z: 0.26 };
      base.handL = { x: -facing * 0.38, y: 1.08 - g * 0.10, z: 0.16 };
      base.squashK = pulse * 0.99;
      return base;
    }
  }
}

function THREE_CLAMP(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}
