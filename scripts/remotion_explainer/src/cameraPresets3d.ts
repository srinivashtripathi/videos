import * as THREE from 'three';

export type RicoCameraMode =
  | 'silhouette_enter'
  | 'wide_stage'
  | 'ots_speaker_l'
  | 'ots_speaker_r'
  | 'snap_reaction_cu'
  | 'worms_eye_twist'
  | 'dutch_chaos';

export interface CameraEvalResult {
  position: THREE.Vector3;
  lookAt: THREE.Vector3;
  fov: number;
  rollRad: number;
}

export function normalizeCameraMode(raw: string | undefined, speaker: 'left' | 'right', beatRole?: string): RicoCameraMode {
  const m = String(raw || '').toLowerCase();
  if (m === 'silhouette_enter' || m.includes('silhouette')) return 'silhouette_enter';
  if (m === 'worms_eye_twist' || m.includes('worms_eye') || m === 'low_heroic') return 'worms_eye_twist';
  if (m === 'snap_reaction_cu' || m.includes('snap') || m === 'close_left' || m === 'close_right') return 'snap_reaction_cu';
  if (m === 'dutch_chaos' || m.includes('dutch')) return 'dutch_chaos';
  if (m === 'ots_speaker_l' || m === 'ots_left') return 'ots_speaker_l';
  if (m === 'ots_speaker_r' || m === 'ots_right') return 'ots_speaker_r';
  if (m === 'wide_stage' || m === 'wide') return 'wide_stage';
  if (beatRole === 'silhouette_hook') return 'silhouette_enter';
  if (beatRole === 'snap_cut_twist') return 'snap_reaction_cu';
  if (beatRole === 'worms_eye_payoff') return 'worms_eye_twist';
  return speaker === 'right' ? 'ots_speaker_r' : 'ots_speaker_l';
}

export function evalRicoCamera(
  mode: RicoCameraMode,
  opts: {
    beatU: number;
    t: number;
    speaker: 'left' | 'right';
    leftPos: THREE.Vector3;
    rightPos: THREE.Vector3;
    propPos: THREE.Vector3;
    shakeAmp: number;
    isPortrait: boolean;
  },
): CameraEvalResult {
  const { beatU, t, speaker, leftPos, rightPos, propPos, shakeAmp, isPortrait } = opts;
  const u = Math.max(0, Math.min(1, beatU));
  const smooth = u * u * (3 - 2 * u);
  const zScale = isPortrait ? 1.18 : 0.92;

  const spkPos = speaker === 'left' ? leftPos : rightPos;
  const lstPos = speaker === 'left' ? rightPos : leftPos;

  const pos = new THREE.Vector3();
  const lookAt = new THREE.Vector3();
  let fov = 46;
  let rollRad = 0;

  switch (mode) {
    case 'silhouette_enter': {
      // Dramatic low backlit side angle as character steps forward into key light
      fov = 50;
      pos.set(
        THREE.MathUtils.lerp(-0.4, 0.25, smooth),
        THREE.MathUtils.lerp(0.75, 1.05, smooth),
        THREE.MathUtils.lerp(4.45, 3.65, smooth) * zScale,
      );
      lookAt.set(
        THREE.MathUtils.lerp(leftPos.x, spkPos.x * 0.5, smooth),
        1.12,
        0.0,
      );
      rollRad = THREE.MathUtils.degToRad(-2.5 * (1 - smooth));
      break;
    }
    case 'wide_stage': {
      fov = 46;
      pos.set(
        THREE.MathUtils.lerp(-0.35, 0.35, smooth),
        THREE.MathUtils.lerp(1.42, 1.28, smooth),
        THREE.MathUtils.lerp(5.25, 4.75, smooth) * zScale,
      );
      lookAt.set(
        (leftPos.x + rightPos.x) * 0.5,
        1.12,
        0.0,
      );
      break;
    }
    case 'ots_speaker_l': {
      // Frame left speaker heroically with right listener visible in depth
      fov = 44;
      pos.set(
        THREE.MathUtils.lerp(rightPos.x + 0.35, rightPos.x + 0.10, smooth),
        THREE.MathUtils.lerp(1.42, 1.34, smooth),
        THREE.MathUtils.lerp(4.05, 3.65, smooth) * zScale,
      );
      lookAt.set(
        THREE.MathUtils.lerp(leftPos.x + 0.20, leftPos.x + 0.08, smooth),
        1.30,
        leftPos.z,
      );
      break;
    }
    case 'ots_speaker_r': {
      // Frame right speaker heroically with left listener visible in depth
      fov = 44;
      pos.set(
        THREE.MathUtils.lerp(leftPos.x - 0.35, leftPos.x - 0.10, smooth),
        THREE.MathUtils.lerp(1.42, 1.34, smooth),
        THREE.MathUtils.lerp(4.05, 3.65, smooth) * zScale,
      );
      lookAt.set(
        THREE.MathUtils.lerp(rightPos.x - 0.20, rightPos.x - 0.08, smooth),
        1.30,
        rightPos.z,
      );
      break;
    }
    case 'snap_reaction_cu': {
      // Instant 0-frame tight close-up on reacting character's giant eyes & mouth!
      fov = 36;
      const target = spkPos;
      const sideBias = speaker === 'left' ? 0.08 : -0.08;
      pos.set(
        target.x + sideBias + Math.sin(u * Math.PI) * 0.06,
        1.52,
        target.z + (isPortrait ? 2.75 : 2.10),
      );
      lookAt.set(target.x, 1.46, target.z);
      rollRad = THREE.MathUtils.degToRad(speaker === 'left' ? -2.5 : 2.5);
      break;
    }
    case 'worms_eye_twist': {
      // Signature Rico extreme low-angle worm's-eye (y=0.28, pitch +38deg UP!) so legs foreshorten massively
      fov = 96;
      const victim = lstPos;
      const loom = spkPos;
      const dirX = loom.x >= victim.x ? 1 : -1;
      pos.set(
        THREE.MathUtils.lerp(victim.x - dirX * 0.25, victim.x - dirX * 0.05, smooth),
        0.28,
        THREE.MathUtils.lerp(2.15, 1.78, smooth),
      );
      // Steep upward lookAt gives ~+38deg pitch toward looming character head & upper torso
      const lookX = THREE.MathUtils.lerp(loom.x, (loom.x + propPos.x) * 0.5, 0.2);
      lookAt.set(lookX, 1.62, loom.z);
      rollRad = THREE.MathUtils.degToRad(-dirX * 4.5);
      break;
    }
    case 'dutch_chaos': {
      fov = 70;
      const sign = Math.sin(t * 2.1) >= 0 ? 1 : -1;
      pos.set(
        THREE.MathUtils.lerp(-0.45, 0.45, smooth),
        THREE.MathUtils.lerp(1.02, 1.48, smooth),
        THREE.MathUtils.lerp(3.9, 3.15, smooth) * zScale,
      );
      lookAt.set(
        (spkPos.x + propPos.x) * 0.5,
        1.16,
        0.0,
      );
      rollRad = THREE.MathUtils.degToRad(13.0 * sign * (0.75 + 0.25 * Math.sin(t * 6.0)));
      break;
    }
  }

  // Deterministic organic micro-drift + physics impact shake
  const driftX = Math.sin(t * 1.45) * 0.028;
  const driftY = Math.cos(t * 1.15) * 0.022;
  const shakeX = shakeAmp > 0 ? Math.sin(t * 61.3) * shakeAmp * 0.20 : 0;
  const shakeY = shakeAmp > 0 ? Math.cos(t * 73.7) * shakeAmp * 0.16 : 0;
  const shakeRoll = shakeAmp > 0 ? Math.sin(t * 47.9) * shakeAmp * 0.08 : 0;

  pos.x += driftX + shakeX;
  pos.y += driftY + shakeY;
  lookAt.x += shakeX * 0.45;
  lookAt.y += shakeY * 0.35;
  rollRad += shakeRoll;

  return { position: pos, lookAt, fov, rollRad };
}
