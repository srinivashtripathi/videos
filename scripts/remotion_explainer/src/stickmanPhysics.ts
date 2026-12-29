/**
 * Real 2D Physics & Acting Solver inspired by anomalyco/bloodshot
 * (references/acting.md & references/simulation.md) + animated-drawings FK/IK.
 *
 * Includes:
 * - Analytical Two-Bone IK (law of cosines with bend-side choice)
 * - Volume-preserving squash & stretch (scaleX = 1 / sqrt(k), scaleY = k)
 * - Real kinematic gravity (9.81 m/s^2 scaled to stage px) with multi-bounce
 *   restitution, floor friction, spin inertia, and exact impact timestamps
 * - Damped harmonic oscillator spring-damper for secondary physics (ties, caps, recoil)
 * - Bloodshot 12-viseme lip-sync cue mapper (50 ms visual lead)
 */

export const GRAVITY_MPS2 = 9.81;
export const PX_PER_METER = 195; // 1 m ~= 195 px on 540x960 Shorts canvas
export const GRAVITY_PX_S2 = GRAVITY_MPS2 * PX_PER_METER; // ~1913 px/s^2

export interface Point2D {
  x: number;
  y: number;
}

export interface TwoBoneResult {
  joint: Point2D;
  end: Point2D;
}

/** Analytical two-bone IK solver keeping limb segment lengths strictly constant. */
export function solveTwoBoneIK(
  rootX: number,
  rootY: number,
  targetX: number,
  targetY: number,
  len1: number,
  len2: number,
  bendSign: 1 | -1 = 1,
): TwoBoneResult {
  const dx = targetX - rootX;
  const dy = targetY - rootY;
  const rawDist = Math.hypot(dx, dy) || 0.001;
  const maxReach = Math.max(0.01, len1 + len2 - 0.5);
  const minReach = Math.abs(len1 - len2) + 0.5;
  const d = Math.max(minReach, Math.min(maxReach, rawDist));

  const baseAngle = Math.atan2(dy, dx);
  const cosAngle = Math.max(-1, Math.min(1, (len1 * len1 + d * d - len2 * len2) / (2 * len1 * d)));
  const offsetAngle = Math.acos(cosAngle) * bendSign;

  const jointAngle = baseAngle + offsetAngle;
  const jx = rootX + Math.cos(jointAngle) * len1;
  const jy = rootY + Math.sin(jointAngle) * len1;
  const ex = rootX + (dx / rawDist) * d;
  const ey = rootY + (dy / rawDist) * d;

  return { joint: { x: jx, y: jy }, end: { x: ex, y: ey } };
}

/** Bloodshot volume-preserving squash & stretch: k along force, 1/sqrt(k) transverse. */
export function volumePreservingSquash(kY: number): { sx: number; sy: number } {
  const clamped = Math.max(0.72, Math.min(1.36, kY));
  return { sx: 1 / Math.sqrt(clamped), sy: clamped };
}

/** Damped harmonic spring response for secondary motion (cap wobble, tie swing, recoil). */
export function springDamper(t: number, omega = 18, zeta = 0.38): number {
  if (t <= 0) return 0;
  const wd = omega * Math.sqrt(Math.max(0.01, 1 - zeta * zeta));
  const env = Math.exp(-zeta * omega * t);
  return 1 - env * (Math.cos(wd * t) + ((zeta * omega) / wd) * Math.sin(wd * t));
}

export interface PhysicsBodyState {
  x: number;
  y: number;
  vy: number;
  angle: number;
  heightAboveFloor: number;
  justImpacted: boolean;
  impactAge: number;
  impactX: number;
  impactStrength: number; // 0..1
  bounceCount: number;
}

/**
 * Deterministic multi-bounce rigid-body gravity simulation (closed-form integration).
 * Accurately produces parabolic arcs, floor bounces, restitution decay, horizontal friction,
 * angular spin, and exact impact timing for Bloodshot contact dust puffs & Foley!
 */
export function simulateGravityProp(
  tLocal: number,
  x0: number,
  y0: number,
  vx0: number,
  vy0: number,
  floorY: number,
  restitution = 0.48,
  friction = 0.68,
  spinRadPerSec = 5.4,
  gravityScale = 0.58, // slightly stylized for clear readability at 24fps
): PhysicsBodyState {
  const g = GRAVITY_PX_S2 * gravityScale;
  const dt = Math.max(0, tLocal);

  let x = x0;
  let y = Math.min(floorY, y0);
  let vx = vx0;
  let vy = vy0;
  let angle = 0;
  let omega = spinRadPerSec;
  let remaining = dt;
  let bounceCount = 0;
  let lastImpactAge = 999;
  let lastImpactX = x0;
  let lastImpactStrength = 0;

  for (let iter = 0; iter < 6 && remaining > 0; iter++) {
    // Solve y + vy*s + 0.5*g*s^2 = floorY
    const dy = Math.max(0, floorY - y);
    const disc = Math.max(0, vy * vy + 2 * g * dy);
    const tHit = (Math.sqrt(disc) - vy) / g;

    if (tHit > remaining || (dy < 0.5 && Math.abs(vy) < 35)) {
      x += vx * remaining;
      y = Math.min(floorY, y + vy * remaining + 0.5 * g * remaining * remaining);
      vy += g * remaining;
      angle += omega * remaining;
      if (dy < 0.5 && Math.abs(vy) < 35) {
        y = floorY;
        vy = 0;
        vx *= Math.max(0, 1 - friction * remaining * 2.5);
        omega *= Math.max(0, 1 - friction * remaining * 3.0);
      }
      remaining = 0;
    } else {
      x += vx * tHit;
      y = floorY;
      angle += omega * tHit;
      const vImpact = Math.abs(vy + g * tHit);
      remaining -= tHit;
      bounceCount += 1;
      lastImpactAge = remaining;
      lastImpactX = x;
      lastImpactStrength = Math.max(0.15, Math.min(1, vImpact / 520));

      vy = -vImpact * restitution;
      vx *= friction;
      omega = -omega * 0.55;
      if (Math.abs(vy) < 42) {
        vy = 0;
        omega = 0;
      }
    }
  }

  return {
    x,
    y,
    vy,
    angle,
    heightAboveFloor: Math.max(0, floorY - y),
    justImpacted: lastImpactAge < 0.28,
    impactAge: lastImpactAge,
    impactX: lastImpactX,
    impactStrength: lastImpactStrength,
    bounceCount,
  };
}

export type VisemeShape = 'rest' | 'closed' | 'teeth' | 'wide' | 'open' | 'round';

export interface WordTimingLite {
  word: string;
  start: number;
  end: number;
}

/**
 * Bloodshot-style viseme tracker with 50 ms visual lead mapped from timed English words.
 */
export function getVisemeFromWords(words: WordTimingLite[], tSec: number): VisemeShape {
  if (!Array.isArray(words) || words.length === 0) return 'rest';
  const tLead = tSec + 0.05; // 50 ms visual lead per Bloodshot acting.md
  const active = words.find((w) => w && tLead >= w.start && tLead <= w.end);
  if (!active) return 'rest';
  const clean = (active.word || '').toLowerCase().replace(/[^a-z]/g, '');
  if (!clean) return 'rest';
  const span = Math.max(0.06, active.end - active.start);
  const frac = (tLead - active.start) / span;
  const idx = Math.min(clean.length - 1, Math.floor(frac * clean.length));
  const ch = clean[idx];
  if ('mbp'.includes(ch)) return 'closed';
  if ('fv'.includes(ch)) return 'teeth';
  if ('ou'.includes(ch)) return 'round';
  if ('ei'.includes(ch)) return 'wide';
  if ('ay'.includes(ch)) return 'open';
  return 'wide';
}

/** Bloodshot-style blink curve (2-frame close, 1-frame held shut, 3-frame reopen at 24fps). */
export function isBlinkingAtFrame(frame: number, seed: number): boolean {
  const period = 68 + ((seed * 17) % 34);
  const local = (frame + seed * 23) % period;
  return local >= period - 4 && local <= period - 1;
}

/** Contact dust puff drawer on exact rigid-body bounce frames (Bloodshot simulation.md). */
export function drawContactDustPuffs(
  ctx: CanvasRenderingContext2D,
  impactX: number,
  floorY: number,
  impactAge: number,
  strength: number,
) {
  if (impactAge < 0 || impactAge > 0.42) return;
  const p = impactAge / 0.42;
  const alpha = (1 - p) * Math.min(0.85, 0.45 + strength * 0.4);
  ctx.save();
  ctx.fillStyle = `rgba(241, 245, 249, ${alpha.toFixed(3)})`;
  ctx.strokeStyle = `rgba(100, 116, 139, ${(alpha * 0.55).toFixed(3)})`;
  ctx.lineWidth = 1.6;
  const count = 6;
  for (let i = 0; i < count; i++) {
    const dir = i < count / 2 ? -1 : 1;
    const lane = (i % (count / 2)) + 1;
    const dx = dir * (10 + p * (30 + lane * 18) * strength);
    const dy = -Math.sin(p * Math.PI) * (8 + lane * 6) * strength;
    const r = (5 + p * 14) * (0.6 + strength * 0.45);
    ctx.beginPath();
    ctx.arc(impactX + dx, floorY + dy - r * 0.3, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

/** Dynamic grounded contact shadow shrinking and fading smoothly by height above floor. */
export function drawGroundedShadow(
  ctx: CanvasRenderingContext2D,
  x: number,
  floorY: number,
  baseRadiusX: number,
  heightAboveFloor: number,
) {
  const factor = Math.max(0.28, 1 - heightAboveFloor / 420);
  const alpha = Math.max(0.08, 0.28 * factor);
  ctx.save();
  ctx.fillStyle = `rgba(15, 23, 42, ${alpha.toFixed(3)})`;
  ctx.beginPath();
  ctx.ellipse(x, floorY + 3, baseRadiusX * factor, 6.5 * factor, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}
