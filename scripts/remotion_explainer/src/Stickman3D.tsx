import * as THREE from 'three';
import { addOutlineMesh } from './props3d';
import type { StickmanPose, Vec3Like } from './actionChoreographies';

const INK_HEX = 0x0e1016;
const HEAD_RADIUS = 0.30;

export interface FaceParams {
  mood: string;
  isSpeaking: boolean;
  prosodyRms: number;
  gazeX: number; // -1..1
  gazeY: number; // -1..1
  blink: boolean;
  t: number;
  silhouetteAmount: number; // 0 = lit, 1 = pure dark silhouette
}

export interface Stickman3DRig {
  root: THREE.Group;
  bodyGroup: THREE.Group;
  torsoGroup: THREE.Group;
  headGroup: THREE.Group;
  faceGroup: THREE.Group;
  eyeL: THREE.Group;
  eyeR: THREE.Group;
  eyeLWhite: THREE.Mesh;
  eyeRWhite: THREE.Mesh;
  eyeLOut: THREE.Mesh;
  eyeROut: THREE.Mesh;
  lidL: THREE.Mesh;
  lidR: THREE.Mesh;
  pupilL: THREE.Group;
  pupilR: THREE.Group;
  browL: THREE.Mesh;
  browR: THREE.Mesh;
  mouthGroup: THREE.Group;
  mouthCavity: THREE.Mesh;
  mouthOutline: THREE.Mesh;
  mouthTeeth: THREE.Mesh;
  mouthTongue: THREE.Mesh;
  mouthLine: THREE.Mesh;
  headMat: THREE.MeshToonMaterial;
  torsoMat: THREE.MeshToonMaterial;
  limbMat: THREE.MeshToonMaterial;
  handLMat: THREE.MeshToonMaterial;
  handRMat: THREE.MeshToonMaterial;
  shoeMat: THREE.MeshToonMaterial;
  outlineMats: THREE.MeshBasicMaterial[];
  armLGroup: THREE.Group;
  armRGroup: THREE.Group;
  legLGroup: THREE.Group;
  legRGroup: THREE.Group;
  handLMesh: THREE.Group;
  handRMesh: THREE.Group;
  shoeLMesh: THREE.Group;
  shoeRMesh: THREE.Group;
  shadowMesh: THREE.Mesh;
  smearMesh: THREE.Mesh;
  accessoryGroup: THREE.Group;
  baseColorHex: number;
  baseShoeHex: number;
}

function makeRoundedCapsule(
  r: number,
  len: number,
  mat: THREE.Material,
  outlineScale = 1.07,
): { group: THREE.Group; outline: THREE.MeshBasicMaterial } {
  const g = new THREE.Group();
  const geo = new THREE.CapsuleGeometry(r, len, 10, 18);
  const mesh = new THREE.Mesh(geo, mat);
  const outMat = new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide });
  const out = new THREE.Mesh(geo, outMat);
  out.scale.setScalar(outlineScale);
  g.add(mesh, out);
  return { group: g, outline: outMat };
}

function buildAccessoryMesh(acc: string, grad: THREE.DataTexture, accentColor: number): THREE.Group {
  const g = new THREE.Group();
  const k = acc.toLowerCase();
  if (k === 'baseball_cap') {
    const domeGeo = new THREE.SphereGeometry(HEAD_RADIUS * 1.04, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.42);
    const dome = new THREE.Mesh(domeGeo, new THREE.MeshToonMaterial({ color: accentColor || 0xef4444, gradientMap: grad }));
    dome.position.y = 0.08;
    const domeOut = addOutlineMesh(domeGeo, 1.05);
    domeOut.position.copy(dome.position);
    const brimGeo = new THREE.BoxGeometry(0.32, 0.032, 0.24);
    const brim = new THREE.Mesh(brimGeo, new THREE.MeshToonMaterial({ color: accentColor || 0xef4444, gradientMap: grad }));
    brim.position.set(0, 0.16, 0.24);
    brim.rotation.x = -0.22;
    const brimOut = addOutlineMesh(brimGeo, 1.08);
    brimOut.position.copy(brim.position);
    brimOut.rotation.copy(brim.rotation);
    g.add(dome, domeOut, brim, brimOut);
    // Raised slightly so huge cartoon eyes & eyebrows stay 100% unobstructed!
    g.position.y = 0.11;
  } else if (k === 'glasses' || k === 'sunglasses') {
    const col = k === 'sunglasses' ? 0x0f172a : 0x1e293b;
    const rimGeo = new THREE.TorusGeometry(0.086, 0.014, 8, 18);
    for (const s of [-1, 1]) {
      const rim = new THREE.Mesh(rimGeo, new THREE.MeshBasicMaterial({ color: col }));
      rim.position.set(s * 0.108, 0.035, HEAD_RADIUS + 0.034);
      g.add(rim);
      if (k === 'sunglasses') {
        const lens = new THREE.Mesh(new THREE.CircleGeometry(0.082, 16), new THREE.MeshBasicMaterial({ color: 0x0b101b }));
        lens.position.set(s * 0.108, 0.035, HEAD_RADIUS + 0.032);
        g.add(lens);
      }
    }
    const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.056, 0.015, 0.015), new THREE.MeshBasicMaterial({ color: col }));
    bridge.position.set(0, 0.04, HEAD_RADIUS + 0.034);
    g.add(bridge);
  } else if (k === 'crown') {
    const bandGeo = new THREE.CylinderGeometry(0.16, 0.14, 0.13, 12);
    const band = new THREE.Mesh(bandGeo, new THREE.MeshToonMaterial({ color: 0xfacc15, gradientMap: grad }));
    g.add(band, addOutlineMesh(bandGeo, 1.09));
    for (let i = 0; i < 5; i++) {
      const ang = (i / 5) * Math.PI * 2;
      const spGeo = new THREE.ConeGeometry(0.042, 0.10, 6);
      const sp = new THREE.Mesh(spGeo, new THREE.MeshToonMaterial({ color: 0xfbbf24, gradientMap: grad }));
      sp.position.set(Math.cos(ang) * 0.13, 0.11, Math.sin(ang) * 0.13);
      g.add(sp);
    }
    g.position.y = HEAD_RADIUS + 0.05;
  } else if (k === 'laurel_wreath') {
    const torusGeo = new THREE.TorusGeometry(HEAD_RADIUS * 1.01, 0.028, 8, 20);
    const torus = new THREE.Mesh(torusGeo, new THREE.MeshToonMaterial({ color: 0x22c55e, gradientMap: grad }));
    torus.rotation.x = Math.PI * 0.45;
    torus.position.y = 0.18;
    g.add(torus);
  } else if (k === 'vr_headset') {
    const boxGeo = new THREE.BoxGeometry(0.36, 0.13, 0.14);
    const visor = new THREE.Mesh(boxGeo, new THREE.MeshToonMaterial({ color: 0x334155, gradientMap: grad }));
    visor.position.set(0, 0.25, 0.18);
    const visorOut = addOutlineMesh(boxGeo, 1.08);
    visorOut.position.copy(visor.position);
    g.add(visor, visorOut);
  } else if (k === 'suit_jacket') {
    const tieGeo = new THREE.ConeGeometry(0.055, 0.26, 4);
    const tie = new THREE.Mesh(tieGeo, new THREE.MeshToonMaterial({ color: accentColor || 0xdc2626, gradientMap: grad }));
    tie.rotation.z = Math.PI;
    tie.position.set(0, -0.34, 0.15);
    g.add(tie);
  } else if (k === 'gold_chain') {
    const chainGeo = new THREE.TorusGeometry(0.14, 0.022, 8, 18);
    const chain = new THREE.Mesh(chainGeo, new THREE.MeshToonMaterial({ color: 0xfacc15, gradientMap: grad }));
    chain.rotation.x = Math.PI * 0.42;
    chain.position.set(0, -0.26, 0.10);
    g.add(chain);
  }
  return g;
}

function createEye3D(): {
  group: THREE.Group;
  white: THREE.Mesh;
  outline: THREE.Mesh;
  lid: THREE.Mesh;
  pupilGroup: THREE.Group;
} {
  const group = new THREE.Group();
  const whiteGeo = new THREE.SphereGeometry(0.072, 16, 14);
  const white = new THREE.Mesh(whiteGeo, new THREE.MeshBasicMaterial({ color: 0xffffff }));
  white.scale.set(0.95, 1.18, 0.26);

  const outline = new THREE.Mesh(whiteGeo, new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide }));
  outline.scale.set(1.12, 1.32, 0.28);

  // Heavy top eyelid matching head cream tint, shaped tightly to the eye oval
  const lid = new THREE.Mesh(new THREE.BoxGeometry(0.118, 0.068, 0.036), new THREE.MeshBasicMaterial({ color: 0xfff9ee }));
  lid.position.set(0, 0.052, 0.012);
  const lidEdge = new THREE.Mesh(new THREE.BoxGeometry(0.124, 0.015, 0.040), new THREE.MeshBasicMaterial({ color: INK_HEX }));
  lidEdge.position.set(0, -0.032, 0.002);
  lid.add(lidEdge);
  lid.visible = false;

  // Pupil + crisp white specular sparkle
  const pupilGroup = new THREE.Group();
  const pupMesh = new THREE.Mesh(new THREE.SphereGeometry(0.032, 12, 10), new THREE.MeshBasicMaterial({ color: INK_HEX }));
  pupMesh.scale.set(1.0, 1.0, 0.35);
  const glint = new THREE.Mesh(new THREE.SphereGeometry(0.011, 8, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  glint.position.set(-0.010, 0.010, 0.012);
  pupilGroup.add(pupMesh, glint);
  pupilGroup.position.set(0, 0, 0.022);

  group.add(white, outline, pupilGroup, lid);
  return { group, white, outline, lid, pupilGroup };
}

export function createStickman3DRig(
  grad: THREE.DataTexture,
  accentColorHex: number,
  accessories: string[],
  isLeft: boolean,
): Stickman3DRig {
  const root = new THREE.Group();
  const bodyGroup = new THREE.Group();
  root.add(bodyGroup);

  const headMat = new THREE.MeshToonMaterial({ color: 0xfff9ee, gradientMap: grad });
  const torsoMat = new THREE.MeshToonMaterial({ color: accentColorHex || (isLeft ? 0xef4444 : 0x2563eb), gradientMap: grad });
  const limbMat = new THREE.MeshToonMaterial({ color: 0x161922, gradientMap: grad });
  const handLMat = new THREE.MeshToonMaterial({ color: 0xfff9ee, gradientMap: grad });
  const handRMat = new THREE.MeshToonMaterial({ color: 0xfff9ee, gradientMap: grad });
  const shoeMat = new THREE.MeshToonMaterial({ color: 0x1b1e28, gradientMap: grad });
  const outlineMats: THREE.MeshBasicMaterial[] = [];

  // Tapered rounded 3D capsule/bean torso (NOT a 1px vertical line!)
  const torsoGroup = new THREE.Group();
  torsoGroup.position.set(0, 0.96, 0);
  const torsoGeo = new THREE.CapsuleGeometry(0.20, 0.34, 12, 20);
  const torsoMesh = new THREE.Mesh(torsoGeo, torsoMat);
  const torsoOutMat = new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide });
  const torsoOut = new THREE.Mesh(torsoGeo, torsoOutMat);
  torsoOut.scale.setScalar(1.075);
  outlineMats.push(torsoOutMat);
  torsoGroup.add(torsoMesh, torsoOut);
  bodyGroup.add(torsoGroup);

  // Oversized rounded 3D toon head (radius = 0.30)
  const headGroup = new THREE.Group();
  headGroup.position.set(0, 1.54, 0);
  const headGeo = new THREE.SphereGeometry(HEAD_RADIUS, 26, 20);
  const headMesh = new THREE.Mesh(headGeo, headMat);
  const headOutMat = new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide });
  const headOut = new THREE.Mesh(headGeo, headOutMat);
  headOut.scale.setScalar(1.07);
  outlineMats.push(headOutMat);
  headGroup.add(headMesh, headOut);

  // TRUE 3D TOON FACIAL ACTING (100% immune to CanvasTexture/alpha/SwiftShader quirks!)
  const faceGroup = new THREE.Group();
  const eyeL = createEye3D();
  const eyeR = createEye3D();
  eyeL.group.position.set(-0.105, 0.036, HEAD_RADIUS - 0.015);
  eyeL.group.rotation.y = -0.32;
  eyeR.group.position.set(0.105, 0.036, HEAD_RADIUS - 0.015);
  eyeR.group.rotation.y = 0.32;

  const browGeo = new THREE.BoxGeometry(0.14, 0.028, 0.032);
  const browMat = new THREE.MeshBasicMaterial({ color: INK_HEX });
  const browL = new THREE.Mesh(browGeo, browMat);
  const browR = new THREE.Mesh(browGeo, browMat);
  browL.position.set(-0.105, 0.145, HEAD_RADIUS + 0.008);
  browR.position.set(0.105, 0.145, HEAD_RADIUS + 0.008);

  // Bold 3D red-and-black animated viseme mouth
  const mouthGroup = new THREE.Group();
  mouthGroup.position.set(0, -0.105, HEAD_RADIUS - 0.014);
  const mouthCavityGeo = new THREE.SphereGeometry(0.088, 16, 12);
  const mouthCavity = new THREE.Mesh(mouthCavityGeo, new THREE.MeshBasicMaterial({ color: 0x450a0a }));
  mouthCavity.scale.set(1.05, 0.85, 0.35);
  const mouthOutline = new THREE.Mesh(mouthCavityGeo, new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide }));
  mouthOutline.scale.set(1.22, 1.02, 0.38);

  const mouthTeeth = new THREE.Mesh(new THREE.BoxGeometry(0.125, 0.032, 0.032), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  mouthTeeth.position.set(0, 0.038, 0.022);
  const mouthTongue = new THREE.Mesh(new THREE.SphereGeometry(0.048, 12, 10), new THREE.MeshBasicMaterial({ color: 0xef4444 }));
  mouthTongue.scale.set(1.1, 0.62, 0.45);
  mouthTongue.position.set(0, -0.035, 0.024);

  const mouthLine = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.022, 0.026), new THREE.MeshBasicMaterial({ color: INK_HEX }));
  mouthLine.position.set(0, 0, 0.02);

  mouthGroup.add(mouthCavity, mouthOutline, mouthTeeth, mouthTongue, mouthLine);
  faceGroup.add(eyeL.group, eyeR.group, browL, browR, mouthGroup);
  headGroup.add(faceGroup);

  // Accessories
  const accessoryGroup = new THREE.Group();
  for (const acc of accessories || []) {
    if (acc === 'suit_jacket' || acc === 'gold_chain') {
      torsoGroup.add(buildAccessoryMesh(acc, grad, accentColorHex));
    } else {
      accessoryGroup.add(buildAccessoryMesh(acc, grad, accentColorHex));
    }
  }
  headGroup.add(accessoryGroup);
  bodyGroup.add(headGroup);

  // Rubber-hose limb groups
  const armLGroup = new THREE.Group();
  const armRGroup = new THREE.Group();
  const legLGroup = new THREE.Group();
  const legRGroup = new THREE.Group();
  bodyGroup.add(armLGroup, armRGroup, legLGroup, legRGroup);

  // Chunky cartoon rounded mitten hands
  const handLBuild = makeRoundedCapsule(0.068, 0.02, handLMat, 1.14);
  const handRBuild = makeRoundedCapsule(0.068, 0.02, handRMat, 1.14);
  outlineMats.push(handLBuild.outline, handRBuild.outline);
  bodyGroup.add(handLBuild.group, handRBuild.group);

  // Oversized rounded pill shoes planted firmly on floor plane
  const shoeGeo = new THREE.CapsuleGeometry(0.078, 0.14, 8, 14);
  const shoeOutMat = new THREE.MeshBasicMaterial({ color: INK_HEX, side: THREE.BackSide });
  outlineMats.push(shoeOutMat);
  const makeShoe = () => {
    const g = new THREE.Group();
    const m = new THREE.Mesh(shoeGeo, shoeMat);
    m.rotation.x = Math.PI / 2;
    const o = new THREE.Mesh(shoeGeo, shoeOutMat);
    o.rotation.x = Math.PI / 2;
    o.scale.setScalar(1.09);
    g.add(m, o);
    return g;
  };
  const shoeLMesh = makeShoe();
  const shoeRMesh = makeShoe();
  bodyGroup.add(shoeLMesh, shoeRMesh);

  // Soft dark elliptical contact shadow grounded beneath character
  const shadowGeo = new THREE.CircleGeometry(0.46, 24);
  const shadowMat = new THREE.MeshBasicMaterial({ color: 0x0b0f19, transparent: true, opacity: 0.34, depthWrite: false });
  const shadowMesh = new THREE.Mesh(shadowGeo, shadowMat);
  shadowMesh.rotation.x = -Math.PI / 2;
  shadowMesh.position.y = 0.012;
  root.add(shadowMesh);

  // Subtle crescent smear arc mesh
  const smearGeo = new THREE.RingGeometry(0.56, 0.70, 24, 1, -0.65, 1.3);
  const smearMat = new THREE.MeshBasicMaterial({
    color: 0xffffff,
    transparent: true,
    opacity: 0.44,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const smearMesh = new THREE.Mesh(smearGeo, smearMat);
  smearMesh.visible = false;
  smearMesh.position.set(0, 1.25, 0.25);
  bodyGroup.add(smearMesh);

  return {
    root,
    bodyGroup,
    torsoGroup,
    headGroup,
    faceGroup,
    eyeL: eyeL.group,
    eyeR: eyeR.group,
    eyeLWhite: eyeL.white,
    eyeRWhite: eyeR.white,
    eyeLOut: eyeL.outline,
    eyeROut: eyeR.outline,
    lidL: eyeL.lid,
    lidR: eyeR.lid,
    pupilL: eyeL.pupilGroup,
    pupilR: eyeR.pupilGroup,
    browL,
    browR,
    mouthGroup,
    mouthCavity,
    mouthOutline,
    mouthTeeth,
    mouthTongue,
    mouthLine,
    headMat,
    torsoMat,
    limbMat,
    handLMat,
    handRMat,
    shoeMat,
    outlineMats,
    armLGroup,
    armRGroup,
    legLGroup,
    legRGroup,
    handLMesh: handLBuild.group,
    handRMesh: handRBuild.group,
    shoeLMesh,
    shoeRMesh,
    shadowMesh,
    smearMesh,
    accessoryGroup,
    baseColorHex: accentColorHex || (isLeft ? 0xef4444 : 0x2563eb),
    baseShoeHex: 0x1b1e28,
  };
}

function updateRubberHoseLimb(
  group: THREE.Group,
  start: Vec3Like,
  end: Vec3Like,
  ctrlOffset: Vec3Like,
  radius: number,
  mat: THREE.Material,
  outlineMat: THREE.Material,
) {
  while (group.children.length > 0) {
    const ch = group.children.pop() as THREE.Mesh;
    ch.geometry?.dispose();
  }
  const p0 = new THREE.Vector3(start.x, start.y, start.z);
  const p3 = new THREE.Vector3(end.x, end.y, end.z);
  const mid = p0.clone().lerp(p3, 0.5);
  const p1 = p0.clone().lerp(mid, 0.65).add(new THREE.Vector3(ctrlOffset.x, ctrlOffset.y, ctrlOffset.z));
  const p2 = p3.clone().lerp(mid, 0.65).add(new THREE.Vector3(ctrlOffset.x, ctrlOffset.y, ctrlOffset.z));
  const curve = new THREE.CubicBezierCurve3(p0, p1, p2, p3);
  const geo = new THREE.TubeGeometry(curve, 12, radius, 10, false);
  const mesh = new THREE.Mesh(geo, mat);
  const out = new THREE.Mesh(geo, outlineMat);
  out.scale.set(1.02, 1.0, 1.02);
  group.add(mesh, out);
}

export function updateRicoFace3D(rig: Stickman3DRig, params: FaceParams) {
  const isSil = params.silhouetteAmount > 0.65;
  const mood = String(params.mood || 'smug').toLowerCase();
  const isShock = mood === 'shock' || mood === 'panic' || mood === 'mind_blown';
  const isAngry = mood === 'angry_rage' || mood === 'evil_scheme';
  const isSmug = mood === 'smug' || mood === 'side_eye' || mood === 'cool_shades';
  const isLaugh = mood === 'laugh_tears' || mood === 'manic_grin';
  const isDeadpan = mood === 'deadpan' || mood === 'blank_stare' || mood === 'exhausted' || mood === 'confused';

  if (isSil) {
    // Dramatic backlit silhouette mode: glowing crisp white eyes only!
    rig.eyeL.visible = true;
    rig.eyeR.visible = true;
    rig.eyeL.scale.set(0.9, 0.65, 1);
    rig.eyeR.scale.set(0.9, 0.65, 1);
    rig.pupilL.visible = false;
    rig.pupilR.visible = false;
    rig.lidL.visible = false;
    rig.lidR.visible = false;
    rig.browL.visible = false;
    rig.browR.visible = false;
    rig.mouthGroup.visible = false;
    return;
  }

  rig.eyeL.visible = true;
  rig.eyeR.visible = true;
  rig.pupilL.visible = !params.blink;
  rig.pupilR.visible = !params.blink;
  rig.browL.visible = true;
  rig.browR.visible = true;
  rig.mouthGroup.visible = true;

  // Eye shape & blink
  const eyeScaleX = isShock ? 1.18 : 1.0;
  const eyeScaleY = params.blink ? 0.14 : isShock ? 1.28 : isLaugh ? 0.92 : 1.04;
  rig.eyeL.scale.set(eyeScaleX, eyeScaleY, 1.0);
  rig.eyeR.scale.set(eyeScaleX, eyeScaleY, 1.0);

  // Heavy top eyelids for smug / deadpan acting
  const showLids = !params.blink && (isSmug || isDeadpan);
  rig.lidL.visible = showLids;
  rig.lidR.visible = showLids;
  if (showLids) {
    rig.lidL.position.y = isDeadpan ? 0.042 : 0.056;
    rig.lidR.position.y = isDeadpan ? 0.042 : 0.056;
  }

  // Darting independent pupils tracking speaker / prop
  const gx = Math.max(-1, Math.min(1, params.gazeX)) * 0.024;
  const gy = Math.max(-1, Math.min(1, params.gazeY)) * 0.020;
  const pScale = isShock ? 0.72 : 1.05;
  rig.pupilL.position.set(gx, gy, 0.024);
  rig.pupilR.position.set(gx, gy, 0.024);
  rig.pupilL.scale.setScalar(pScale);
  rig.pupilR.scale.setScalar(pScale);

  // Thick floating animated eyebrows (literally pop above the eyes on shock!)
  if (isShock) {
    rig.browL.position.set(-0.105, 0.195, HEAD_RADIUS + 0.015);
    rig.browR.position.set(0.105, 0.195, HEAD_RADIUS + 0.015);
    rig.browL.rotation.z = 0.25;
    rig.browR.rotation.z = -0.25;
  } else if (isAngry) {
    rig.browL.position.set(-0.105, 0.125, HEAD_RADIUS + 0.015);
    rig.browR.position.set(0.105, 0.125, HEAD_RADIUS + 0.015);
    rig.browL.rotation.z = -0.34;
    rig.browR.rotation.z = 0.34;
  } else if (isSmug) {
    rig.browL.position.set(-0.105, 0.122, HEAD_RADIUS + 0.015);
    rig.browR.position.set(0.105, 0.165, HEAD_RADIUS + 0.015);
    rig.browL.rotation.z = 0.04;
    rig.browR.rotation.z = -0.22;
  } else if (isDeadpan) {
    rig.browL.position.set(-0.105, 0.125, HEAD_RADIUS + 0.015);
    rig.browR.position.set(0.105, 0.125, HEAD_RADIUS + 0.015);
    rig.browL.rotation.z = 0;
    rig.browR.rotation.z = 0;
  } else {
    rig.browL.position.set(-0.105, 0.155, HEAD_RADIUS + 0.015);
    rig.browR.position.set(0.105, 0.155, HEAD_RADIUS + 0.015);
    rig.browL.rotation.z = 0.14;
    rig.browR.rotation.z = -0.14;
  }

  // Animated 3D viseme mouth synced to speech + prosody RMS peaks
  const openAmt = params.isSpeaking
    ? Math.max(0.32, Math.min(1.0, params.prosodyRms * 1.2 + Math.abs(Math.sin(params.t * 15.0)) * 0.38))
    : isShock
      ? 1.0
      : isLaugh
        ? 0.85
        : 0.08;

  const wideOpen = isShock || isLaugh || (params.isSpeaking && openAmt > 0.36);
  rig.mouthCavity.visible = wideOpen;
  rig.mouthOutline.visible = wideOpen;
  rig.mouthTeeth.visible = wideOpen && !isShock;
  rig.mouthTongue.visible = wideOpen;
  rig.mouthLine.visible = !wideOpen;

  if (wideOpen) {
    const sx = isShock ? 0.86 : isLaugh ? 1.24 : 1.0;
    const sy = isShock ? 1.25 : 0.65 + openAmt * 0.65;
    rig.mouthCavity.scale.set(sx, sy, 0.36);
    rig.mouthOutline.scale.set(sx * 1.15, sy * 1.18, 0.38);
    rig.mouthTeeth.position.y = 0.032 * sy;
    rig.mouthTongue.position.y = -0.028 * sy;
  } else if (isSmug) {
    rig.mouthLine.rotation.z = 0.18;
    rig.mouthLine.position.set(0.02, 0.01, 0.022);
  } else {
    rig.mouthLine.rotation.z = 0;
    rig.mouthLine.position.set(0, 0, 0.022);
  }
}

export function updateStickman3DRig(
  rig: Stickman3DRig,
  pose: StickmanPose,
  face: FaceParams,
  worldPos: Vec3Like,
  facingAngleY: number,
) {
  rig.root.position.set(worldPos.x + pose.offsetX, worldPos.y, worldPos.z + pose.offsetZ);
  rig.bodyGroup.position.y = pose.offsetY;
  rig.bodyGroup.rotation.y = facingAngleY;

  // Volume-preserving squash & stretch
  const k = Math.max(0.76, Math.min(1.32, pose.squashK));
  const sxz = 1 / Math.sqrt(k);
  rig.torsoGroup.scale.set(sxz, k, sxz);
  rig.torsoGroup.rotation.set(pose.torsoLeanX, 0, pose.torsoLeanZ);

  rig.headGroup.position.set(
    Math.sin(-pose.torsoLeanZ) * 0.48,
    1.54 * (0.94 + k * 0.06),
    Math.sin(pose.torsoLeanX) * 0.24,
  );
  rig.headGroup.rotation.set(pose.headNodX, pose.headTurnY, pose.headTiltZ);

  // Silhouette-to-reveal material swap (#05070B pitch-black fill)
  const sil = face.silhouetteAmount;
  if (sil > 0.5) {
    rig.headMat.color.setHex(0x05070b);
    rig.torsoMat.color.setHex(0x05070b);
    rig.limbMat.color.setHex(0x05070b);
    rig.handLMat.color.setHex(0x05070b);
    rig.handRMat.color.setHex(0x05070b);
    rig.shoeMat.color.setHex(0x05070b);
    rig.accessoryGroup.visible = false;
  } else {
    rig.headMat.color.setHex(0xfff9ee);
    rig.torsoMat.color.setHex(rig.baseColorHex);
    rig.limbMat.color.setHex(0x161922);
    const handCol = pose.handTintHex || 0xfff9ee;
    rig.handLMat.color.setHex(handCol);
    rig.handRMat.color.setHex(handCol);
    rig.shoeMat.color.setHex(rig.baseShoeHex);
    rig.accessoryGroup.visible = true;
  }

  // Rubber-hose curving arms & legs attached dynamically to torso shoulders/hips
  const shoulderL: Vec3Like = { x: -0.18 + Math.sin(-pose.torsoLeanZ) * 0.2, y: 1.18, z: 0 };
  const shoulderR: Vec3Like = { x: 0.18 + Math.sin(-pose.torsoLeanZ) * 0.2, y: 1.18, z: 0 };
  const hipL: Vec3Like = { x: -0.10, y: 0.72, z: 0 };
  const hipR: Vec3Like = { x: 0.10, y: 0.72, z: 0 };

  const armOutMat = rig.outlineMats[0];
  updateRubberHoseLimb(rig.armLGroup, shoulderL, pose.handL, { x: pose.elbowBendL * 0.28, y: -0.10, z: 0.12 }, 0.044, rig.limbMat, armOutMat);
  updateRubberHoseLimb(rig.armRGroup, shoulderR, pose.handR, { x: pose.elbowBendR * 0.28, y: -0.10, z: 0.12 }, 0.044, rig.limbMat, armOutMat);
  updateRubberHoseLimb(rig.legLGroup, hipL, { x: pose.footL.x, y: pose.footL.y + 0.08, z: pose.footL.z }, { x: -pose.kneeBendL * 0.35, y: 0.05, z: 0.14 }, 0.052, rig.limbMat, armOutMat);
  updateRubberHoseLimb(rig.legRGroup, hipR, { x: pose.footR.x, y: pose.footR.y + 0.08, z: pose.footR.z }, { x: pose.kneeBendR * 0.35, y: 0.05, z: 0.14 }, 0.052, rig.limbMat, armOutMat);

  rig.handLMesh.position.set(pose.handL.x, pose.handL.y, pose.handL.z);
  rig.handRMesh.position.set(pose.handR.x, pose.handR.y, pose.handR.z);
  rig.shoeLMesh.position.set(pose.footL.x, pose.footL.y + 0.075, pose.footL.z + 0.06);
  rig.shoeRMesh.position.set(pose.footR.x, pose.footR.y + 0.075, pose.footR.z + 0.06);

  // Dynamic contact shadow scaling based on jump height
  const shScale = Math.max(0.45, 1.0 - pose.offsetY * 0.9);
  rig.shadowMesh.scale.set(shScale, shScale, 1);

  // Crescent smear arc on fast punchline motions
  rig.smearMesh.visible = Boolean(pose.smearActive);
  if (pose.smearActive) {
    rig.smearMesh.rotation.z = pose.smearAngle || 0;
  }

  updateRicoFace3D(rig, face);
}
