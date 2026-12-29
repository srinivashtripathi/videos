import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import type { ComedyBeat, ComedyBlueprint } from './dailyComedyRooms';
import type { WordTiming } from './ExplainerComposition';
import { createToonGradientMap, buildProp3D, addOutlineMesh } from './props3d';
import { createStickman3DRig, updateStickman3DRig, type Stickman3DRig } from './Stickman3D';
import { evalActionChoreography } from './actionChoreographies';
import { evalRicoCamera, normalizeCameraMode } from './cameraPresets3d';

export interface ThreeDailyStageProps {
  title: string;
  blueprint: ComedyBlueprint;
  words: WordTiming[];
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
  physicsFrames?: any[];
  physicsEvents?: any[];
  prosodyFrames?: any[];
  isFinalScene?: boolean;
  totalVideoDurSec?: number;
  sceneStartSec?: number;
  lang?: string;
}

interface RoomTheme {
  skyTop: string;
  skyMid: string;
  skyBot: string;
  floorHex: number;
  wallHex: number;
  trimHex: number;
  keyHex: number;
  hemiSkyHex: number;
  hemiGroundHex: number;
  rimHex: number;
  isOutdoor: boolean;
}

function getRoomTheme(room: string): RoomTheme {
  const k = String(room || 'living_room_couch').toLowerCase();
  if (k === 'front_door_porch' || k === 'street_sidewalk' || k === 'observatory_hill' || k === 'medieval_gate' || k === 'ancient_colosseum') {
    return {
      skyTop: '#1D4ED8',
      skyMid: '#60A5FA',
      skyBot: '#FDBA74',
      floorHex: 0x94a3b8,
      wallHex: 0xfde68a,
      trimHex: 0x92400e,
      keyHex: 0xfff1d6,
      hemiSkyHex: 0x93c5fd,
      hemiGroundHex: 0x78716c,
      rimHex: 0xfbbf24,
      isOutdoor: true,
    };
  }
  if (k === 'bus_stop_rain') {
    return {
      skyTop: '#1E293B',
      skyMid: '#475569',
      skyBot: '#94A3B8',
      floorHex: 0x475569,
      wallHex: 0x64748b,
      trimHex: 0x334155,
      keyHex: 0xdbeafe,
      hemiSkyHex: 0x94a3b8,
      hemiGroundHex: 0x1e293b,
      rimHex: 0x38bdf8,
      isOutdoor: true,
    };
  }
  if (k === 'dining_table' || k === 'kitchen_chaos' || k === 'coffee_shop' || k === 'royal_throne_room') {
    return {
      skyTop: '#5C3A21',
      skyMid: '#C08552',
      skyBot: '#F3D5B5',
      floorHex: 0x9c6644,
      wallHex: 0xe6ccb2,
      trimHex: 0x7f5539,
      keyHex: 0xfff4d6,
      hemiSkyHex: 0xbfdbfe,
      hemiGroundHex: 0x5c3a21,
      rimHex: 0xfde68a,
      isOutdoor: false,
    };
  }
  if (k === 'bedroom_morning' || k === 'laundry_bedroom') {
    return {
      skyTop: '#312E81',
      skyMid: '#6366F1',
      skyBot: '#FBCFE8',
      floorHex: 0x9ca3af,
      wallHex: 0xd8d2e1,
      trimHex: 0x64748b,
      keyHex: 0xfef3c7,
      hemiSkyHex: 0xa5b4fc,
      hemiGroundHex: 0x4b5563,
      rimHex: 0xf9a8d4,
      isOutdoor: false,
    };
  }
  if (k === 'server_room' || k === 'trading_desk') {
    return {
      skyTop: '#0F172A',
      skyMid: '#1E293B',
      skyBot: '#334155',
      floorHex: 0x1e293b,
      wallHex: 0x263449,
      trimHex: 0x0f172a,
      keyHex: 0xe0f2fe,
      hemiSkyHex: 0x38bdf8,
      hemiGroundHex: 0x0f172a,
      rimHex: 0x22d3ee,
      isOutdoor: false,
    };
  }
  if (k === 'office_cubicle' || k === 'grocery_store' || k === 'bank_counter' || k === 'startup_stage' || k === 'elevator_interior') {
    return {
      skyTop: '#334155',
      skyMid: '#64748B',
      skyBot: '#CBD5E1',
      floorHex: 0x94a3b8,
      wallHex: 0xcfd9e5,
      trimHex: 0x475569,
      keyHex: 0xfff8e7,
      hemiSkyHex: 0xbae6fd,
      hemiGroundHex: 0x475569,
      rimHex: 0x38bdf8,
      isOutdoor: false,
    };
  }
  // living_room_couch default warm Rico interior (zero white void!)
  return {
    skyTop: '#2B3A55',
    skyMid: '#5B7A9D',
    skyBot: '#E6CCB2',
    floorHex: 0x8d6e63,
    wallHex: 0xdccbb5,
    trimHex: 0x5d4037,
    keyHex: 0xfff3d1,
    hemiSkyHex: 0x93c5fd,
    hemiGroundHex: 0x5d4037,
    rimHex: 0xfde047,
    isOutdoor: false,
  };
}

function makeBackdropTexture(theme: RoomTheme): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d')!;
  const g = ctx.createLinearGradient(0, 0, 0, 512);
  g.addColorStop(0.0, theme.skyTop);
  g.addColorStop(0.55, theme.skyMid);
  g.addColorStop(1.0, theme.skyBot);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 512, 512);

  if (theme.isOutdoor) {
    // Stylized golden sunset glow + soft cloud ribbons
    const sun = ctx.createRadialGradient(256, 360, 12, 256, 360, 190);
    sun.addColorStop(0, 'rgba(255, 244, 196, 0.85)');
    sun.addColorStop(1, 'rgba(253, 186, 116, 0)');
    ctx.fillStyle = sun;
    ctx.fillRect(0, 0, 512, 512);
    ctx.fillStyle = 'rgba(255,255,255,0.22)';
    for (const [cx, cy, rx, ry] of [[110, 120, 68, 22], [380, 150, 74, 24], [260, 90, 55, 18]]) {
      ctx.beginPath();
      ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  } else {
    // Warm architectural paneling & subtle sunlit shaft diagonals
    ctx.fillStyle = 'rgba(255, 245, 210, 0.14)';
    ctx.beginPath();
    ctx.moveTo(60, 0);
    ctx.lineTo(220, 0);
    ctx.lineTo(390, 512);
    ctx.lineTo(200, 512);
    ctx.closePath();
    ctx.fill();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeFloorTexture(hex: number, isOutdoor: boolean): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d')!;
  const col = new THREE.Color(hex);
  ctx.fillStyle = `#${col.getHexString()}`;
  ctx.fillRect(0, 0, 256, 256);
  ctx.strokeStyle = 'rgba(14,16,22,0.18)';
  ctx.lineWidth = 4;
  const step = isOutdoor ? 64 : 42;
  for (let i = 0; i <= 256; i += step) {
    ctx.beginPath();
    ctx.moveTo(0, i);
    ctx.lineTo(256, i);
    ctx.stroke();
    if (isOutdoor) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, 256);
      ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(8, 8);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildRoomEnvironment(room: string, theme: RoomTheme, grad: THREE.DataTexture): THREE.Group {
  const env = new THREE.Group();
  const backdropTex = makeBackdropTexture(theme);
  const backdropGeo = new THREE.PlaneGeometry(24, 14);
  const backdropMesh = new THREE.Mesh(backdropGeo, new THREE.MeshBasicMaterial({ map: backdropTex }));
  backdropMesh.position.set(0, 5.2, -5.2);
  env.add(backdropMesh);

  // Grounded textured 3D floor plane
  const floorTex = makeFloorTexture(theme.floorHex, theme.isOutdoor);
  const floorGeo = new THREE.PlaneGeometry(22, 16);
  const floorMesh = new THREE.Mesh(
    floorGeo,
    new THREE.MeshToonMaterial({ map: floorTex, gradientMap: grad }),
  );
  floorMesh.rotation.x = -Math.PI / 2;
  env.add(floorMesh);

  if (theme.isOutdoor) {
    // Distant hills/house silhouettes for crisp depth separation
    for (let i = 0; i < 4; i++) {
      const hill = new THREE.Mesh(
        new THREE.SphereGeometry(2.6 + (i % 2) * 0.8, 16, 12),
        new THREE.MeshToonMaterial({ color: i % 2 === 0 ? 0x3b82f6 : 0x2563eb, gradientMap: grad }),
      );
      hill.position.set(-5.0 + i * 3.4, -1.2, -4.4);
      hill.scale.set(1.3, 0.8, 0.5);
      env.add(hill);
    }
    if (room === 'front_door_porch') {
      // Porch house wall + wooden front door + 3D concrete steps
      const wall = new THREE.Mesh(new THREE.BoxGeometry(5.8, 4.2, 0.4), new THREE.MeshToonMaterial({ color: 0xfde68a, gradientMap: grad }));
      wall.position.set(0, 2.1, -2.5);
      const doorGeo = new THREE.BoxGeometry(1.15, 2.25, 0.14);
      const door = new THREE.Mesh(doorGeo, new THREE.MeshToonMaterial({ color: 0x9a3412, gradientMap: grad }));
      door.position.set(0, 1.48, -2.26);
      const doorOut = addOutlineMesh(doorGeo, 1.05);
      doorOut.position.copy(door.position);
      const stairs = buildProp3D('front_stairs', grad);
      stairs.position.set(0, 0, -1.05);
      env.add(wall, door, doorOut, stairs);
    }
  } else {
    // Rich lit interior back wall + baseboard + framed artwork + bright window with sunlit shafts!
    const wall = new THREE.Mesh(
      new THREE.PlaneGeometry(18, 8),
      new THREE.MeshToonMaterial({ color: theme.wallHex, gradientMap: grad }),
    );
    wall.position.set(0, 3.6, -2.85);
    const baseboard = new THREE.Mesh(
      new THREE.BoxGeometry(18, 0.28, 0.18),
      new THREE.MeshToonMaterial({ color: theme.trimHex, gradientMap: grad }),
    );
    baseboard.position.set(0, 0.14, -2.76);
    env.add(wall, baseboard);

    // Window showing warm sky outside
    const winFrameGeo = new THREE.BoxGeometry(2.1, 1.65, 0.10);
    const winFrame = new THREE.Mesh(winFrameGeo, new THREE.MeshToonMaterial({ color: theme.trimHex, gradientMap: grad }));
    winFrame.position.set(-1.35, 2.35, -2.76);
    const winSky = new THREE.Mesh(
      new THREE.PlaneGeometry(1.82, 1.38),
      new THREE.MeshBasicMaterial({ color: 0x93c5fd }),
    );
    winSky.position.set(-1.35, 2.35, -2.70);
    env.add(winFrame, winSky);

    // Framed wall art for rich visual character
    const artFrame = new THREE.Mesh(new THREE.BoxGeometry(1.25, 0.92, 0.08), new THREE.MeshToonMaterial({ color: 0x1e293b, gradientMap: grad }));
    artFrame.position.set(1.55, 2.30, -2.76);
    const artCanvas = new THREE.Mesh(new THREE.PlaneGeometry(1.06, 0.74), new THREE.MeshBasicMaterial({ color: 0xf59e0b }));
    artCanvas.position.set(1.55, 2.30, -2.71);
    env.add(artFrame, artCanvas);

    // Room-specific grounded 3D furniture
    if (room === 'dining_table' || room === 'coffee_shop' || room === 'kitchen_chaos') {
      const topGeo = new THREE.BoxGeometry(2.2, 0.12, 1.0);
      const top = new THREE.Mesh(topGeo, new THREE.MeshToonMaterial({ color: 0x7c2d12, gradientMap: grad }));
      top.position.set(0, 0.76, -0.35);
      const topOut = addOutlineMesh(topGeo, 1.04);
      topOut.position.copy(top.position);
      env.add(top, topOut);
      for (const lx of [-0.88, 0.88]) {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.76, 0.10), new THREE.MeshToonMaterial({ color: 0x451a03, gradientMap: grad }));
        leg.position.set(lx, 0.38, -0.35);
        env.add(leg);
      }
    } else if (room === 'living_room_couch') {
      const sofa = buildProp3D('sofa', grad);
      sofa.position.set(0, 0, -1.35);
      env.add(sofa);
    } else if (room === 'office_cubicle') {
      const desk = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.12, 0.9), new THREE.MeshToonMaterial({ color: 0x64748b, gradientMap: grad }));
      desk.position.set(0, 0.76, -0.45);
      env.add(desk);
    } else if (room === 'server_room') {
      for (const sx of [-1.7, 1.7]) {
        const r = buildProp3D('server_rack', grad);
        r.position.set(sx, 0, -1.65);
        env.add(r);
      }
    } else if (room === 'bedroom_morning' || room === 'laundry_bedroom') {
      const bed = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.45, 1.25), new THREE.MeshToonMaterial({ color: 0x3b82f6, gradientMap: grad }));
      bed.position.set(-0.2, 0.22, -1.35);
      const pillow = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.18, 0.45), new THREE.MeshToonMaterial({ color: 0xfef3c7, gradientMap: grad }));
      pillow.position.set(-0.85, 0.52, -1.35);
      env.add(bed, pillow);
    }
  }

  // Rico Signature Dark #0B0F19 Foreground Silhouette Framing near camera edges!
  const silMat = new THREE.MeshBasicMaterial({ color: 0x0b0f19 });
  if (theme.isOutdoor) {
    // Leafy bush/grass silhouettes hugging left/right bottom foreground edges
    for (const [bx, by, br] of [[-1.65, 0.12, 0.52], [-1.35, -0.10, 0.40], [1.65, 0.12, 0.54], [1.35, -0.10, 0.40]]) {
      const bush = new THREE.Mesh(new THREE.SphereGeometry(br, 10, 8), silMat);
      bush.position.set(bx, by, 2.15);
      env.add(bush);
    }
  } else {
    // Crisp dark doorframe / vignette silhouettes hugging left & right vertical borders
    const frameL = new THREE.Mesh(new THREE.BoxGeometry(0.32, 6.0, 0.2), silMat);
    frameL.position.set(-1.72, 2.2, 2.25);
    const frameR = frameL.clone();
    frameR.position.x = 1.72;
    env.add(frameL, frameR);
  }

  return env;
}

interface StageState {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  grad: THREE.DataTexture;
  leftRig: Stickman3DRig;
  rightRig: Stickman3DRig;
  envGroup: THREE.Group | null;
  activeRoom: string;
  propGroup: THREE.Group;
  propMeshes: Map<string, THREE.Group>;
  orangeBurst: THREE.Group[];
  keyLight: THREE.DirectionalLight;
  hemiLight: THREE.HemisphereLight;
  rimLight: THREE.DirectionalLight;
}

function parseHexColor(val: string | undefined, fallback: number): number {
  if (!val) return fallback;
  try {
    return new THREE.Color(val).getHex();
  } catch {
    return fallback;
  }
}

export const ThreeDailyStage: React.FC<ThreeDailyStageProps> = ({
  blueprint,
  frame,
  fps,
  durationInFrames,
  width,
  height,
  physicsEvents = [],
  prosodyFrames = [],
  isFinalScene = false,
  lang = 'en',
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef<StageState | null>(null);

  const beats = blueprint.beats || [];
  const uScene = frame / Math.max(1, durationInFrames - 1);
  let activeBeatIdx = 0;
  for (let i = 0; i < beats.length; i++) {
    if (uScene >= beats[i].start_frac && uScene <= beats[i].end_frac) {
      activeBeatIdx = i;
      break;
    }
  }
  const activeBeat: ComedyBeat = beats[activeBeatIdx] || beats[0];
  const beatSpan = Math.max(0.05, (activeBeat.end_frac || 1) - (activeBeat.start_frac || 0));
  const beatU = Math.max(0, Math.min(1, (uScene - (activeBeat.start_frac || 0)) / beatSpan));

  const leftColor = useMemo(() => parseHexColor(activeBeat.left_color, 0xef4444), [activeBeat.left_color]);
  const rightColor = useMemo(() => parseHexColor(activeBeat.right_color, 0x2563eb), [activeBeat.right_color]);
  const leftAccKey = (activeBeat.left_accessories || []).join(',');
  const rightAccKey = (activeBeat.right_accessories || []).join(',');

  // Initialize Three.js WebGLRenderer once per dimension / cast signature
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        preserveDrawingBuffer: true,
        powerPreference: 'default',
      });
    } catch (err) {
      throw new Error(`ThreeDailyStage WebGL initialization failed (SwiftShader required, refusing silent 2D white fallback): ${String(err)}`);
    }
    renderer.setPixelRatio(1);
    renderer.setSize(width, height, false);
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    const scene = new THREE.Scene();
    const grad = createToonGradientMap();

    // 3-Point Toon Lighting Rig (warm key + cool hemisphere ambient fill + crisp rim light)
    const keyLight = new THREE.DirectionalLight(0xfff3d1, 2.15);
    keyLight.position.set(3.5, 5.2, 4.4);
    const hemiLight = new THREE.HemisphereLight(0x93c5fd, 0x5d4037, 0.95);
    const rimLight = new THREE.DirectionalLight(0xfde047, 1.35);
    rimLight.position.set(-3.8, 3.2, -3.5);
    scene.add(keyLight, hemiLight, rimLight);

    const camera = new THREE.PerspectiveCamera(46, width / Math.max(1, height), 0.1, 60);

    const leftRig = createStickman3DRig(grad, leftColor, activeBeat.left_accessories || [], true);
    const rightRig = createStickman3DRig(grad, rightColor, activeBeat.right_accessories || [], false);
    scene.add(leftRig.root, rightRig.root);

    const propGroup = new THREE.Group();
    scene.add(propGroup);

    // 6 glossy orange spheres for snap_and_launch parabolic physics bursts!
    const orangeBurst: THREE.Group[] = [];
    for (let i = 0; i < 6; i++) {
      const o = buildProp3D('orange_fruit', grad);
      o.visible = false;
      scene.add(o);
      orangeBurst.push(o);
    }

    stateRef.current = {
      renderer,
      scene,
      camera,
      grad,
      leftRig,
      rightRig,
      envGroup: null,
      activeRoom: '',
      propGroup,
      propMeshes: new Map(),
      orangeBurst,
      keyLight,
      hemiLight,
      rimLight,
    };

    return () => {
      renderer.dispose();
      grad.dispose();
      stateRef.current = null;
    };
  }, [width, height, leftColor, rightColor, leftAccKey, rightAccKey]);

  // Render exact deterministic frame
  useEffect(() => {
    const st = stateRef.current;
    if (!st) return;

    const room = activeBeat.room || blueprint.primary_room || 'living_room_couch';
    const theme = getRoomTheme(room);
    if (st.activeRoom !== room) {
      if (st.envGroup) {
        st.scene.remove(st.envGroup);
      }
      st.envGroup = buildRoomEnvironment(room, theme, st.grad);
      st.scene.add(st.envGroup);
      st.scene.background = new THREE.Color(theme.skyMid);
      st.keyLight.color.setHex(theme.keyHex);
      st.hemiLight.color.setHex(theme.hemiSkyHex);
      st.hemiLight.groundColor.setHex(theme.hemiGroundHex);
      st.rimLight.color.setHex(theme.rimHex);
      st.activeRoom = room;
    }

    // Check physics impact hitstop freeze (2 frames on major impact events)
    let hitstopActive = false;
    let shakeAmp = 0;
    for (const ev of physicsEvents || []) {
      const df = frame - Number(ev.frame ?? -999);
      if (df >= 0 && df < Number(ev.trigger_hitstop_frames || 0)) {
        hitstopActive = true;
      }
      if (df >= 0 && df <= 8) {
        shakeAmp = Math.max(shakeAmp, Number(ev.intensity || 0.7) * (1 - df / 8));
      }
    }

    // Quantize character pose to 12fps ("on 2s") while camera & particles glide smoothly at 24fps!
    const poseFrame = hitstopActive ? Math.max(0, frame - 2) : Math.floor(frame / 2) * 2;
    const tPose = poseFrame / Math.max(1, fps);
    const tSmooth = frame / Math.max(1, fps);

    // Prosody RMS energy (+50ms lead for crisp lip sync!)
    const prosIdx = Math.min(Math.max(0, prosodyFrames.length - 1), frame + 1);
    const prosRms = prosodyFrames[prosIdx] ? Number(prosodyFrames[prosIdx].rms || 0) : (0.35 + 0.35 * Math.abs(Math.sin(tSmooth * 9.0)));

    const speaker = activeBeat.speaker === 'right' ? 'right' : 'left';
    const action = String(activeBeat.action_choreography || activeBeat.action || 'point_roast').toLowerCase();
    const camMode = normalizeCameraMode(activeBeat.camera_mode, speaker, activeBeat.beat_role);

    const leftWorld = new THREE.Vector3(-0.92, 0, 0.15);
    const rightWorld = new THREE.Vector3(0.92, 0, 0.15);

    // Silhouette-to-reveal smooth transition during beat 1 hook
    const isSilBeat = Boolean(activeBeat.silhouette) || camMode === 'silhouette_enter';
    const silAmount = isSilBeat ? Math.max(0, Math.min(1, 1 - (beatU - 0.18) * 3.2)) : 0;

    // Step forward during silhouette reveal
    if (isSilBeat) {
      leftWorld.z = THREE.MathUtils.lerp(-0.95, 0.15, Math.min(1, beatU * 1.6));
      leftWorld.x = THREE.MathUtils.lerp(-0.35, -0.78, Math.min(1, beatU * 1.6));
    }

    const blinkL = (Math.floor(tPose * 1.2) % 4 === 0) && (tPose % 1.0 < 0.09);
    const blinkR = (Math.floor(tPose * 1.1 + 1.5) % 4 === 0) && ((tPose + 0.4) % 1.0 < 0.09);

    const poseL = evalActionChoreography(action, {
      t: tPose,
      beatU,
      side: 'left',
      isSpeaker: speaker === 'left',
      facing: 1,
      prosodyRms: speaker === 'left' ? prosRms : 0,
    });
    const poseR = evalActionChoreography(action, {
      t: tPose,
      beatU,
      side: 'right',
      isSpeaker: speaker === 'right',
      facing: -1,
      prosodyRms: speaker === 'right' ? prosRms : 0,
    });

    const gazeXToProp = 0.0;
    const faceL = {
      mood: activeBeat.mood_left || 'smug',
      isSpeaking: speaker === 'left',
      prosodyRms: speaker === 'left' ? prosRms : 0,
      gazeX: activeBeat.gaze_target === 'active_prop' ? gazeXToProp : 0.72,
      gazeY: camMode === 'worms_eye_twist' ? -0.35 : 0.05,
      blink: blinkL,
      t: tPose,
      silhouetteAmount: speaker === 'left' ? silAmount : 0,
    };
    const faceR = {
      mood: activeBeat.mood_right || 'side_eye',
      isSpeaking: speaker === 'right',
      prosodyRms: speaker === 'right' ? prosRms : 0,
      gazeX: activeBeat.gaze_target === 'active_prop' ? gazeXToProp : -0.72,
      gazeY: camMode === 'worms_eye_twist' ? 0.32 : 0.05,
      blink: blinkR,
      t: tPose,
      silhouetteAmount: 0,
    };

    updateStickman3DRig(st.leftRig, poseL, faceL, leftWorld, Math.PI * 0.16);
    updateStickman3DRig(st.rightRig, poseR, faceR, rightWorld, -Math.PI * 0.16);
    st.rightRig.root.visible = Boolean(activeBeat.has_second_char) || camMode === 'wide_stage' || camMode === 'ots_speaker_r' || camMode === 'worms_eye_twist';

    // Strictly whitelist props from exact_props (NO random bananas/laptops/briefcases!)
    const allowedProps = Array.isArray(activeBeat.exact_props) && activeBeat.exact_props.length > 0
      ? activeBeat.exact_props
      : [activeBeat.prop || blueprint.primary_prop || 'phone'];

    for (const [k, mesh] of st.propMeshes.entries()) {
      mesh.visible = allowedProps.includes(k);
    }
    const primaryPropName = allowedProps[0];
    let primaryPropPos = new THREE.Vector3(0, 0.72, 0.35);

    allowedProps.forEach((pName, idx) => {
      if (pName === 'front_stairs' && room === 'front_door_porch') return; // Built directly into room geometry
      let pm = st.propMeshes.get(pName);
      if (!pm) {
        pm = buildProp3D(pName, st.grad);
        st.propGroup.add(pm);
        st.propMeshes.set(pName, pm);
      }
      pm.visible = true;
      const isTableRoom = room === 'dining_table' || room === 'kitchen_chaos' || room === 'coffee_shop' || room === 'office_cubicle';
      if (pName === 'grocery_bag_stack' || pName === 'grocery_bag') {
        if (action === 'carry_heavy_stack' || action === 'carry_heavy_snap') {
          const sway = Math.sin(tSmooth * 6.0) * 0.08;
          pm.position.set(leftWorld.x + poseL.offsetX, 0.92 + Math.abs(sway) * 0.12, leftWorld.z + 0.42);
          pm.rotation.set(0.08, sway * 1.4, sway);
        } else {
          pm.position.set(0, 0.02 + Math.max(0, Math.sin(beatU * Math.PI)) * 0.15, 0.25);
          pm.rotation.set(0, 0.2, beatU * 0.35);
        }
      } else if (isTableRoom) {
        pm.position.set((idx - (allowedProps.length - 1) * 0.5) * 0.56, 0.82, -0.25);
        pm.rotation.set(0, tSmooth * 0.25 + idx, 0);
      } else {
        const spkW = speaker === 'left' ? leftWorld : rightWorld;
        pm.position.set(spkW.x + (speaker === 'left' ? 0.45 : -0.45) + idx * 0.25, 1.05 + Math.sin(tSmooth * 4.5 + idx) * 0.06, spkW.z + 0.38);
        pm.rotation.set(0.1, Math.sin(tSmooth * 2.0 + idx) * 0.25, 0);
      }
      if (idx === 0) primaryPropPos = pm.position.clone();
    });

    // Snap & Launch 6 glossy orange 3D spheres along parabolic arcs!
    const launchActive = action === 'snap_and_launch' || (allowedProps.includes('orange_fruit') && (activeBeat.beat_role === 'worms_eye_payoff' || action === 'drop_bounce'));
    st.orangeBurst.forEach((o, i) => {
      o.visible = launchActive;
      if (launchActive) {
        const lt = Math.max(0, beatU * 1.45 - i * 0.08);
        const vx = ((i % 2 === 0 ? 1 : -1) * (0.65 + (i % 3) * 0.42));
        const vy = 2.6 + (i % 3) * 0.55;
        const vz = 0.25 + (i - 2.5) * 0.28;
        const y = Math.max(0.12, 1.05 + vy * lt - 4.9 * lt * lt);
        o.position.set(vx * lt, y, 0.35 + vz * lt);
        o.rotation.set(lt * 8.0, lt * 6.0, i);
      }
    });

    // Evaluate Rico 3D PerspectiveCamera (always smooth 24fps!)
    const camEval = evalRicoCamera(camMode, {
      beatU,
      t: tSmooth,
      speaker,
      leftPos: leftWorld,
      rightPos: rightWorld,
      propPos: primaryPropPos,
      shakeAmp,
      isPortrait: height > width,
    });

    st.camera.fov = camEval.fov;
    st.camera.position.copy(camEval.position);
    st.camera.up.set(Math.sin(camEval.rollRad), Math.cos(camEval.rollRad), 0);
    st.camera.lookAt(camEval.lookAt);
    st.camera.updateProjectionMatrix();

    st.renderer.render(st.scene, st.camera);
  }, [activeBeat, beatU, frame, fps, durationInFrames, width, height, blueprint.primary_room, blueprint.primary_prop, physicsEvents, prosodyFrames]);

  // Show red SUBSCRIBE pill strictly at top: 10% during the final 2.5 seconds of the last scene!
  const remainingSec = (durationInFrames - frame) / Math.max(1, fps);
  const showSubscribe = Boolean(isFinalScene) && remainingSec <= 2.5;
  const ctaText = lang === 'hi' ? '▶ SUBSCRIBE · डेली कॉमेडी' : '▶ SUBSCRIBE · DAILY COMEDY';

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden' }}>
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        style={{ width: '100%', height: '100%', display: 'block' }}
      />
      {showSubscribe ? (
        <div
          style={{
            position: 'absolute',
            top: '10%',
            left: '50%',
            transform: 'translateX(-50%)',
            backgroundColor: '#DC2626',
            color: '#FFFFFF',
            fontWeight: 900,
            fontSize: width < height ? 20 : 22,
            letterSpacing: 0.8,
            padding: '10px 22px',
            borderRadius: 999,
            border: '3px solid #0E1016',
            boxShadow: '0 5px 0 #0E1016',
            whiteSpace: 'nowrap',
            zIndex: 20,
          }}
        >
          {ctaText}
        </div>
      ) : null}
    </div>
  );
};
