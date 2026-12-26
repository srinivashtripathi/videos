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
  // Deep cinema gradient background
  const grad = ctx.createLinearGradient(0, 0, 0, height);
  grad.addColorStop(0, '#070b14');
  grad.addColorStop(0.65, '#0f172a');
  grad.addColorStop(1, '#162238');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, width, height);

  // Stars / atmospheric dust
  for (let i = 0; i < 90; i++) {
    const sx = ((Math.sin(i * 12.9898) * 0.5 + 0.5) * width + t * 4) % width;
    const sy = (Math.cos(i * 78.233) * 0.5 + 0.5) * (height * 0.65);
    ctx.fillStyle = `rgba(125, 211, 252, ${0.25 + (i % 5) * 0.1})`;
    ctx.beginPath();
    ctx.arc(sx, sy, i % 4 === 0 ? 2 : 1.1, 0, Math.PI * 2);
    ctx.fill();
  }

  // 3D perspective studio floor grid
  ctx.strokeStyle = 'rgba(56, 189, 248, 0.16)';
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

  if (rigType === 'helicopter_lift') {
    const yOff = -0.45 + Math.sin(u * Math.PI * 0.5) * 1.15;
    const bodyC = project3D(new THREE.Vector3(0, yOff, 0), camera, width, height);
    const tailEnd = project3D(new THREE.Vector3(-2.9, yOff + 0.15, 0), camera, width, height);
    const rotorHub = project3D(new THREE.Vector3(0, yOff + 0.92, 0), camera, width, height);

    // Ground shadow
    const sh = project3D(new THREE.Vector3(0, -1.58, 0), camera, width, height);
    ctx.fillStyle = 'rgba(0, 0, 0, 0.45)';
    ctx.beginPath();
    ctx.ellipse(sh.x, sh.y, width * 0.11, height * 0.04, 0, 0, Math.PI * 2);
    ctx.fill();

    // Tail boom
    ctx.strokeStyle = '#1d70b8';
    ctx.lineWidth = Math.max(8, width * 0.014);
    ctx.beginPath();
    ctx.moveTo(bodyC.x, bodyC.y);
    ctx.lineTo(tailEnd.x, tailEnd.y);
    ctx.stroke();

    // Fuselage with 3D specular highlight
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

    // Spinning 3D rotor blades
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

    // Atmospheric halo & orbital rings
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
    // science_atom_wave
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

    const fov = Math.max(24, Math.min(68, (35 / Math.max(18, lensMm || 35)) * 45));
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
      scene.background = new THREE.Color(0x0b101b);
      scene.fog = new THREE.FogExp2(0x0b101b, 0.045);

      scene.add(new THREE.AmbientLight(0x8aa4c8, 0.55));
      const keyLight = new THREE.DirectionalLight(0xfff1dc, 2.4);
      keyLight.position.set(6, 10, 7);
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.set(1024, 1024);
      scene.add(keyLight);

      const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
      rimLight.position.set(-7, 5, -6);
      scene.add(rimLight);

      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(40, 40),
        new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.55, metalness: 0.25 }),
      );
      floor.rotation.x = -Math.PI / 2;
      floor.position.y = -1.6;
      floor.receiveShadow = true;
      scene.add(floor);

      const grid = new THREE.GridHelper(30, 30, 0x1e3a5f, 0x162238);
      grid.position.y = -1.58;
      scene.add(grid);

      if (rigType === 'helicopter_lift') {
        const rig = new THREE.Group();
        scene.add(rig);
        const bodyMat = new THREE.MeshStandardMaterial({ color: 0x1d70b8, roughness: 0.28, metalness: 0.45 });
        const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.4, metalness: 0.65 });
        const glassMat = new THREE.MeshStandardMaterial({ color: 0x67e8f9, roughness: 0.1, metalness: 0.15, transparent: true, opacity: 0.85 });

        const body = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), bodyMat);
        body.scale.set(1.55, 0.78, 0.85);
        body.castShadow = true;
        rig.add(body);

        const canopy = new THREE.Mesh(new THREE.SphereGeometry(0.7, 24, 16), glassMat);
        canopy.position.set(0.62, 0.18, 0);
        canopy.scale.set(1.05, 0.65, 0.75);
        rig.add(canopy);

        const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.18, 2.6, 16), bodyMat);
        tail.rotation.z = Math.PI / 2;
        tail.position.set(-1.95, 0.15, 0);
        tail.castShadow = true;
        rig.add(tail);

        const mainRotor = new THREE.Group();
        mainRotor.position.set(0, 0.92, 0);
        for (let b = 0; b < 4; b++) {
          const blade = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.03, 0.15), darkMat);
          blade.rotation.y = (b * Math.PI) / 2;
          mainRotor.add(blade);
        }
        rig.add(mainRotor);

        rig.add(buildArrow(0x22c55e, new THREE.Vector3(0, 1.05, 0), new THREE.Vector3(0, 2.65, 0)));
        rig.add(buildArrow(0xf97316, new THREE.Vector3(-3.15, 0.25, 0.25), new THREE.Vector3(-3.15, 0.25, 1.45)));

        updateFn = (t, u) => {
          mainRotor.rotation.y = t * 18.0;
          rig.position.y = -0.45 + Math.sin(u * Math.PI * 0.5) * 1.15;
        };
      } else if (rigType === 'planetary_orbit') {
        const planet = new THREE.Mesh(
          new THREE.SphereGeometry(1.45, 48, 32),
          new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.55, metalness: 0.1 }),
        );
        scene.add(planet);
        const pivot = new THREE.Group();
        pivot.rotation.x = -0.28;
        scene.add(pivot);
        const bus = new THREE.Mesh(
          new THREE.BoxGeometry(0.42, 0.42, 0.42),
          new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.25, metalness: 0.85 }),
        );
        bus.position.set(2.55, 0, 0);
        pivot.add(bus);
        updateFn = (t) => {
          planet.rotation.y = t * 0.22;
          pivot.rotation.y = t * 0.75;
        };
      } else if (rigType === 'mechanical_gears') {
        const mat1 = new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.3, metalness: 0.82 });
        const g1 = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 0.24, 36), mat1);
        g1.rotation.x = Math.PI / 2;
        g1.position.set(-1.1, 0.2, 0);
        scene.add(g1);
        const g2 = new THREE.Mesh(new THREE.CylinderGeometry(0.76, 0.76, 0.24, 24), new THREE.MeshStandardMaterial({ color: 0x14b8a6, roughness: 0.3, metalness: 0.82 }));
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
      } else if (rigType === 'geopolitical_globe') {
        const globe = new THREE.Mesh(
          new THREE.SphereGeometry(1.5, 40, 24),
          new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4, metalness: 0.2 }),
        );
        scene.add(globe);
        updateFn = (t) => {
          globe.rotation.y = t * 0.45;
        };
      } else {
        const core = new THREE.Mesh(
          new THREE.SphereGeometry(0.48, 32, 20),
          new THREE.MeshStandardMaterial({ color: 0xf97316, emissive: 0xea580c, emissiveIntensity: 0.75 }),
        );
        core.position.y = 0.25;
        scene.add(core);
        updateFn = (t) => {
          core.scale.setScalar(1 + Math.sin(t * 4) * 0.08);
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

    const ang = (cameraAngle || '').toLowerCase();
    let p0 = new THREE.Vector3(-3.2, 2.2, 8.6);
    let p1 = new THREE.Vector3(2.4, 2.0, 7.8);
    if (ang.includes('low-angle')) {
      p0 = new THREE.Vector3(-2.4, -0.1, 7.6);
      p1 = new THREE.Vector3(2.0, 0.5, 7.0);
    } else if (ang.includes('high-angle') || ang.includes('dutch')) {
      p0 = new THREE.Vector3(-2.6, 4.6, 7.8);
      p1 = new THREE.Vector3(2.2, 4.0, 7.2);
    } else if (ang.includes('macro')) {
      p0 = new THREE.Vector3(-1.0, 0.9, 5.2);
      p1 = new THREE.Vector3(1.0, 0.7, 4.8);
    } else if (ang.includes('over-the-shoulder')) {
      p0 = new THREE.Vector3(-3.6, 1.9, 6.8);
      p1 = new THREE.Vector3(-1.4, 1.7, 7.2);
    }

    st.camera.position.lerpVectors(p0, p1, u);
    st.camera.lookAt(0, 0.25, 0);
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
