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
    renderer: THREE.WebGLRenderer;
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    update: (t: number, u: number) => void;
  } | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, preserveDrawingBuffer: true });
    renderer.setSize(width, height, false);
    renderer.setPixelRatio(1);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b101b);
    scene.fog = new THREE.FogExp2(0x0b101b, 0.045);

    const fov = Math.max(24, Math.min(68, (35 / Math.max(18, lensMm || 35)) * 45));
    const camera = new THREE.PerspectiveCamera(fov, width / height, 0.1, 100);

    // 3-Point Cinematic Studio Lighting
    scene.add(new THREE.AmbientLight(0x8aa4c8, 0.55));
    const keyLight = new THREE.DirectionalLight(0xfff1dc, 2.4);
    keyLight.position.set(6, 10, 7);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
    rimLight.position.set(-7, 5, -6);
    scene.add(rimLight);

    // Reflective studio floor & subtle grid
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

    // Atmospheric floating particles
    const partGeo = new THREE.BufferGeometry();
    const pCount = 120;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      pPos[i * 3] = Math.sin(i * 12.9898) * 9;
      pPos[i * 3 + 1] = ((Math.cos(i * 78.233) + 1) * 0.5) * 6 - 1;
      pPos[i * 3 + 2] = Math.sin(i * 45.164) * 9;
    }
    partGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
    const particles = new THREE.Points(
      partGeo,
      new THREE.PointsMaterial({ color: 0x7dd3fc, size: 0.06, transparent: true, opacity: 0.55 }),
    );
    scene.add(particles);

    let updateFn = (_t: number, _u: number) => {};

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

      for (const sz of [-0.62, 0.62]) {
        const skid = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 2.3, 12), darkMat);
        skid.rotation.z = Math.PI / 2;
        skid.position.set(0.1, -0.92, sz);
        skid.castShadow = true;
        rig.add(skid);
      }

      const mainRotor = new THREE.Group();
      mainRotor.position.set(0, 0.92, 0);
      for (let b = 0; b < 4; b++) {
        const blade = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.03, 0.15), darkMat);
        blade.rotation.y = (b * Math.PI) / 2;
        blade.castShadow = true;
        mainRotor.add(blade);
      }
      rig.add(mainRotor);

      const tailRotor = new THREE.Group();
      tailRotor.position.set(-3.15, 0.25, 0.22);
      for (let b = 0; b < 2; b++) {
        const tb = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.75, 0.08), darkMat);
        tb.rotation.x = (b * Math.PI) / 2;
        tailRotor.add(tb);
      }
      rig.add(tailRotor);

      rig.add(buildArrow(0x22c55e, new THREE.Vector3(0, 1.05, 0), new THREE.Vector3(0, 2.65, 0)));
      rig.add(buildArrow(0xf97316, new THREE.Vector3(-3.15, 0.25, 0.25), new THREE.Vector3(-3.15, 0.25, 1.45)));

      updateFn = (t, u) => {
        mainRotor.rotation.y = t * 18.0;
        tailRotor.rotation.z = t * 24.0;
        rig.position.y = -0.45 + Math.sin(u * Math.PI * 0.5) * 1.15;
        rig.rotation.z = -0.04 * Math.sin(u * Math.PI);
      };
    } else if (rigType === 'planetary_orbit') {
      const planet = new THREE.Mesh(
        new THREE.SphereGeometry(1.45, 48, 32),
        new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.55, metalness: 0.1 }),
      );
      planet.castShadow = true;
      scene.add(planet);

      const atmo = new THREE.Mesh(
        new THREE.SphereGeometry(1.56, 48, 32),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.18, side: THREE.BackSide }),
      );
      scene.add(atmo);

      const orbitRing = new THREE.Mesh(
        new THREE.TorusGeometry(2.55, 0.025, 12, 96),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.7 }),
      );
      orbitRing.rotation.x = Math.PI / 2 - 0.28;
      scene.add(orbitRing);

      const pivot = new THREE.Group();
      pivot.rotation.x = -0.28;
      scene.add(pivot);

      const bus = new THREE.Mesh(
        new THREE.BoxGeometry(0.42, 0.42, 0.42),
        new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.25, metalness: 0.85 }),
      );
      bus.position.set(2.55, 0, 0);
      pivot.add(bus);

      for (const sz of [-0.6, 0.6]) {
        const panel = new THREE.Mesh(
          new THREE.BoxGeometry(0.28, 0.03, 0.55),
          new THREE.MeshStandardMaterial({ color: 0x1e40af, roughness: 0.2, metalness: 0.65 }),
        );
        panel.position.set(2.55, 0, sz);
        pivot.add(panel);
      }

      updateFn = (t) => {
        planet.rotation.y = t * 0.22;
        pivot.rotation.y = t * 0.75;
      };
    } else if (rigType === 'mechanical_gears') {
      const makeGear = (radius: number, teeth: number, color: number) => {
        const g = new THREE.Group();
        const mat = new THREE.MeshStandardMaterial({ color, roughness: 0.3, metalness: 0.82 });
        const disc = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, 0.24, 36), mat);
        disc.rotation.x = Math.PI / 2;
        disc.castShadow = true;
        g.add(disc);
        for (let i = 0; i < teeth; i++) {
          const a = (i / teeth) * Math.PI * 2;
          const tooth = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.16, 0.22), mat);
          tooth.position.set(Math.cos(a) * (radius + 0.09), Math.sin(a) * (radius + 0.09), 0);
          tooth.rotation.z = a;
          tooth.castShadow = true;
          g.add(tooth);
        }
        return g;
      };

      const g1 = makeGear(1.1, 18, 0xd97706);
      g1.position.set(-1.1, 0.2, 0);
      scene.add(g1);

      const g2 = makeGear(0.76, 12, 0x14b8a6);
      g2.position.set(0.95, 0.2, 0);
      scene.add(g2);

      scene.add(buildArrow(0xf59e0b, new THREE.Vector3(-1.1, 1.7, 0), new THREE.Vector3(0.95, 1.7, 0)));

      updateFn = (t) => {
        g1.rotation.z = t * 0.9;
        g2.rotation.z = -t * 1.35 + 0.12;
      };
    } else if (rigType === 'ancient_monument') {
      const stoneMat = new THREE.MeshStandardMaterial({ color: 0xd6c39c, roughness: 0.8, metalness: 0.05 });
      const goldMat = new THREE.MeshStandardMaterial({ color: 0xfbbf24, roughness: 0.25, metalness: 0.85, emissive: 0x78350f, emissiveIntensity: 0.25 });
      let cutaway: THREE.Mesh | null = null;
      for (let lvl = 0; lvl < 6; lvl++) {
        const w = 3.2 - lvl * 0.48;
        const tier = new THREE.Mesh(new THREE.BoxGeometry(w, 0.42, w), lvl === 5 ? goldMat : stoneMat);
        tier.position.set(0, -1.2 + lvl * 0.44, 0);
        tier.castShadow = true;
        tier.receiveShadow = true;
        scene.add(tier);
        if (lvl === 2) cutaway = tier;
      }
      updateFn = (_t, u) => {
        if (cutaway) cutaway.position.x = Math.sin(Math.min(1, u * 1.4) * Math.PI * 0.5) * 0.95;
      };
    } else if (rigType === 'geopolitical_globe') {
      const globe = new THREE.Group();
      scene.add(globe);
      const sphere = new THREE.Mesh(
        new THREE.SphereGeometry(1.5, 40, 24),
        new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4, metalness: 0.2 }),
      );
      sphere.castShadow = true;
      globe.add(sphere);

      for (const tilt of [0, 0.8, -0.8]) {
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(1.56, 0.02, 10, 80),
          new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.75 }),
        );
        ring.rotation.set(tilt, 0.35, 0);
        globe.add(ring);
      }

      const pinMat = new THREE.MeshStandardMaterial({ color: 0xef4444, emissive: 0xef4444, emissiveIntensity: 0.7 });
      for (const [px, py, pz] of [[1.55, 0.35, 0.35], [-1.45, 0.5, 0.45], [0.25, 0.6, -1.45]]) {
        const pin = new THREE.Mesh(new THREE.ConeGeometry(0.13, 0.42, 14), pinMat);
        pin.position.set(px, py, pz);
        globe.add(pin);
      }

      updateFn = (t) => {
        globe.rotation.y = t * 0.45;
      };
    } else {
      // science_atom_wave
      const core = new THREE.Mesh(
        new THREE.SphereGeometry(0.48, 32, 20),
        new THREE.MeshStandardMaterial({ color: 0xf97316, emissive: 0xea580c, emissiveIntensity: 0.75, roughness: 0.25 }),
      );
      core.position.y = 0.25;
      scene.add(core);

      const orbs: THREE.Mesh[] = [];
      const orbMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.7, roughness: 0.2 });
      for (let i = 0; i < 18; i++) {
        const orb = new THREE.Mesh(new THREE.SphereGeometry(0.14, 18, 14), orbMat);
        orb.position.set(-2.7 + i * 0.32, 0.25, 0);
        orb.castShadow = true;
        scene.add(orb);
        orbs.push(orb);
      }

      updateFn = (t) => {
        core.scale.setScalar(1 + Math.sin(t * 4) * 0.08);
        orbs.forEach((o, i) => {
          o.position.y = 0.25 + Math.sin(t * 3.5 + i * 0.55) * 0.85;
        });
      };
    }

    stateRef.current = { renderer, scene, camera, update: updateFn };

    return () => {
      renderer.dispose();
      stateRef.current = null;
    };
  }, [rigType, lensMm, width, height]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st) return;
    const t = frame / Math.max(1, fps);
    const u = frame / Math.max(1, durationInFrames - 1);

    st.update(t, u);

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
    st.renderer.render(st.scene, st.camera);
  }, [frame, fps, durationInFrames, cameraAngle]);

  return <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />;
};
