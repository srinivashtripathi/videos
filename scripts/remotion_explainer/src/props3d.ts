import * as THREE from 'three';

const INK_COLOR = 0x0e1016;

export function createToonGradientMap(): THREE.DataTexture {
  // Crisp 3-band Rico cel-shading gradient (shadow -> mid -> bright key highlight)
  const data = new Uint8Array([
    132, 132, 132, 255,
    212, 212, 212, 255,
    255, 255, 255, 255,
  ]);
  const tex = new THREE.DataTexture(data, 3, 1, THREE.RGBAFormat);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

export function addOutlineMesh(
  geo: THREE.BufferGeometry,
  scale = 1.07,
  color = INK_COLOR,
): THREE.Mesh {
  const mat = new THREE.MeshBasicMaterial({ color, side: THREE.BackSide });
  const m = new THREE.Mesh(geo, mat);
  m.scale.setScalar(scale);
  return m;
}

function toonBox(
  w: number,
  h: number,
  d: number,
  color: number,
  grad: THREE.DataTexture,
  outlineScale = 1.06,
): THREE.Group {
  const g = new THREE.Group();
  const geo = new THREE.BoxGeometry(w, h, d);
  const mesh = new THREE.Mesh(geo, new THREE.MeshToonMaterial({ color, gradientMap: grad }));
  g.add(mesh);
  g.add(addOutlineMesh(geo, outlineScale));
  return g;
}

function toonCyl(
  rt: number,
  rb: number,
  h: number,
  color: number,
  grad: THREE.DataTexture,
  seg = 16,
  outlineScale = 1.07,
): THREE.Group {
  const g = new THREE.Group();
  const geo = new THREE.CylinderGeometry(rt, rb, h, seg);
  const mesh = new THREE.Mesh(geo, new THREE.MeshToonMaterial({ color, gradientMap: grad }));
  g.add(mesh);
  g.add(addOutlineMesh(geo, outlineScale));
  return g;
}

function toonSphere(
  r: number,
  color: number,
  grad: THREE.DataTexture,
  outlineScale = 1.08,
): THREE.Group {
  const g = new THREE.Group();
  const geo = new THREE.SphereGeometry(r, 18, 14);
  const mesh = new THREE.Mesh(geo, new THREE.MeshToonMaterial({ color, gradientMap: grad }));
  g.add(mesh);
  g.add(addOutlineMesh(geo, outlineScale));
  return g;
}

export function buildProp3D(propName: string, grad: THREE.DataTexture): THREE.Group {
  const key = String(propName || 'phone').toLowerCase();
  const root = new THREE.Group();
  root.name = `prop_${key}`;

  switch (key) {
    case 'grocery_bag_stack':
    case 'grocery_bag': {
      const colors = [0xef4444, 0x3b82f6, 0x22c55e, 0xf59e0b, 0xec4899, 0x06b6d4];
      const count = key === 'grocery_bag_stack' ? 6 : 2;
      for (let i = 0; i < count; i++) {
        const bag = new THREE.Group();
        const bx = ((i % 3) - 1) * 0.16;
        const by = Math.floor(i / 3) * 0.22;
        const bz = (i % 2 === 0 ? 1 : -1) * 0.08;
        const body = toonBox(0.22, 0.26, 0.16, colors[i % colors.length], grad, 1.08);
        bag.add(body);
        // Handle loop
        const handleGeo = new THREE.TorusGeometry(0.065, 0.015, 8, 14, Math.PI);
        const handle = new THREE.Mesh(handleGeo, new THREE.MeshToonMaterial({ color: 0xf8fafc, gradientMap: grad }));
        handle.position.y = 0.13;
        bag.add(handle);
        bag.add(addOutlineMesh(handleGeo, 1.15).translateY(0.13));
        // Peeking baguette or leafy greens in top bag
        if (i === count - 1) {
          const leaf = toonSphere(0.075, 0x4ade80, grad, 1.10);
          leaf.position.set(0.04, 0.16, 0);
          bag.add(leaf);
        }
        bag.position.set(bx, by + 0.13, bz);
        bag.rotation.z = (i - (count - 1) * 0.5) * 0.08;
        root.add(bag);
      }
      break;
    }
    case 'orange_fruit': {
      const o = toonSphere(0.12, 0xf97316, grad, 1.09);
      const leaf = toonBox(0.08, 0.025, 0.04, 0x16a34a, grad, 1.12);
      leaf.position.set(0.05, 0.12, 0);
      leaf.rotation.z = 0.45;
      o.add(leaf);
      root.add(o);
      break;
    }
    case 'front_stairs': {
      for (let s = 0; s < 3; s++) {
        const step = toonBox(1.5, 0.18, 0.42, s % 2 === 0 ? 0xcbd5e1 : 0xb8c4d4, grad, 1.03);
        step.position.set(0, 0.09 + s * 0.18, -s * 0.36);
        root.add(step);
      }
      break;
    }
    case 'fries_tray': {
      const tray = toonBox(0.46, 0.06, 0.30, 0xdc2626, grad, 1.07);
      tray.position.y = 0.03;
      root.add(tray);
      for (let f = 0; f < 9; f++) {
        const fry = toonBox(0.035, 0.22 + (f % 3) * 0.04, 0.035, 0xfacc15, grad, 1.14);
        fry.position.set(-0.15 + (f % 5) * 0.075, 0.14, (f >= 5 ? -0.05 : 0.05));
        fry.rotation.z = ((f % 3) - 1) * 0.18;
        root.add(fry);
      }
      break;
    }
    case 'burger_box': {
      const base = toonBox(0.32, 0.10, 0.32, 0xf59e0b, grad, 1.06);
      base.position.y = 0.05;
      const lid = toonBox(0.32, 0.08, 0.32, 0xfbbf24, grad, 1.06);
      lid.position.set(0, 0.16, -0.09);
      lid.rotation.x = -0.55;
      const patty = toonCyl(0.11, 0.11, 0.05, 0x7c2d12, grad, 14, 1.08);
      patty.position.y = 0.12;
      const bunTop = toonSphere(0.115, 0xd97706, grad, 1.07);
      bunTop.scale.set(1, 0.55, 1);
      bunTop.position.y = 0.16;
      root.add(base, lid, patty, bunTop);
      break;
    }
    case 'alarm_clock': {
      const body = toonCyl(0.17, 0.17, 0.12, 0xef4444, grad, 20, 1.07);
      body.rotation.x = Math.PI / 2;
      body.position.y = 0.20;
      const face = toonCyl(0.135, 0.135, 0.13, 0xfff8eb, grad, 20, 1.02);
      face.rotation.x = Math.PI / 2;
      face.position.y = 0.20;
      const hand1 = toonBox(0.018, 0.09, 0.02, 0x111827, grad, 1.0);
      hand1.position.set(0, 0.23, 0.075);
      const hand2 = toonBox(0.08, 0.018, 0.02, 0x111827, grad, 1.0);
      hand2.position.set(0.035, 0.20, 0.075);
      for (const s of [-1, 1]) {
        const bell = toonSphere(0.065, 0xfbbf24, grad, 1.12);
        bell.position.set(s * 0.13, 0.36, 0);
        root.add(bell);
      }
      root.add(body, face, hand1, hand2);
      break;
    }
    case 'coffee_mug': {
      const mug = toonCyl(0.11, 0.095, 0.22, 0x38bdf8, grad, 16, 1.08);
      mug.position.y = 0.11;
      const coffee = toonCyl(0.095, 0.095, 0.03, 0x451a03, grad, 14, 1.0);
      coffee.position.y = 0.21;
      const handle = new THREE.Mesh(
        new THREE.TorusGeometry(0.065, 0.018, 8, 12),
        new THREE.MeshToonMaterial({ color: 0x38bdf8, gradientMap: grad }),
      );
      handle.position.set(0.11, 0.11, 0);
      root.add(mug, coffee, handle);
      break;
    }
    case 'phone': {
      const frame = toonBox(0.14, 0.26, 0.028, 0x1e293b, grad, 1.09);
      const screen = toonBox(0.118, 0.22, 0.032, 0x38bdf8, grad, 1.0);
      root.add(frame, screen);
      root.position.y = 0.13;
      break;
    }
    case 'wallet': {
      const body = toonBox(0.24, 0.16, 0.06, 0x78350f, grad, 1.08);
      body.position.y = 0.08;
      const cash = toonBox(0.18, 0.08, 0.02, 0x22c55e, grad, 1.06);
      cash.position.set(0.03, 0.16, 0);
      root.add(body, cash);
      break;
    }
    case 'power_drill': {
      const barrel = toonCyl(0.07, 0.08, 0.26, 0xfacc15, grad, 14, 1.08);
      barrel.rotation.z = Math.PI / 2;
      barrel.position.set(0.02, 0.22, 0);
      const handle = toonBox(0.07, 0.20, 0.07, 0x1e293b, grad, 1.08);
      handle.position.set(-0.04, 0.10, 0);
      handle.rotation.z = -0.22;
      const bit = toonCyl(0.012, 0.02, 0.20, 0x94a3b8, grad, 8, 1.15);
      bit.rotation.z = Math.PI / 2;
      bit.position.set(0.24, 0.22, 0);
      root.add(barrel, handle, bit);
      break;
    }
    case 'sofa': {
      const seat = toonBox(1.55, 0.34, 0.68, 0x3b82f6, grad, 1.03);
      seat.position.y = 0.28;
      const back = toonBox(1.55, 0.56, 0.18, 0x2563eb, grad, 1.03);
      back.position.set(0, 0.62, -0.26);
      const armL = toonBox(0.18, 0.44, 0.68, 0x1d4ed8, grad, 1.04);
      armL.position.set(-0.74, 0.40, 0);
      const armR = armL.clone();
      armR.position.x = 0.74;
      root.add(seat, back, armL, armR);
      break;
    }
    case 'frying_pan': {
      const pan = toonCyl(0.22, 0.19, 0.07, 0x334155, grad, 18, 1.07);
      pan.position.y = 0.05;
      const handle = toonBox(0.26, 0.04, 0.045, 0x0f172a, grad, 1.08);
      handle.position.set(0.32, 0.07, 0);
      handle.rotation.z = 0.18;
      root.add(pan, handle);
      break;
    }
    case 'salt_shaker': {
      const glass = toonCyl(0.065, 0.075, 0.18, 0xe0f2fe, grad, 14, 1.09);
      glass.position.y = 0.09;
      const cap = toonCyl(0.065, 0.068, 0.045, 0x94a3b8, grad, 14, 1.08);
      cap.position.y = 0.20;
      root.add(glass, cap);
      break;
    }
    case 'sandwich': {
      const b1 = toonBox(0.28, 0.04, 0.22, 0xfde68a, grad, 1.08);
      b1.position.y = 0.03;
      const letLeaf = toonBox(0.30, 0.025, 0.24, 0x22c55e, grad, 1.06);
      letLeaf.position.y = 0.065;
      const tom = toonBox(0.26, 0.025, 0.20, 0xef4444, grad, 1.06);
      tom.position.y = 0.09;
      const b2 = toonBox(0.28, 0.04, 0.22, 0xfcd34d, grad, 1.08);
      b2.position.y = 0.12;
      root.add(b1, letLeaf, tom, b2);
      break;
    }
    case 'hot_sauce': {
      const bottle = toonCyl(0.055, 0.07, 0.24, 0xdc2626, grad, 14, 1.09);
      bottle.position.y = 0.12;
      const neck = toonCyl(0.025, 0.045, 0.10, 0xb91c1c, grad, 12, 1.09);
      neck.position.y = 0.28;
      const cap = toonCyl(0.028, 0.028, 0.04, 0x111827, grad, 12, 1.08);
      cap.position.y = 0.34;
      const label = toonCyl(0.066, 0.068, 0.09, 0xfef08a, grad, 14, 1.01);
      label.position.y = 0.12;
      root.add(bottle, neck, cap, label);
      break;
    }
    case 'laptop': {
      const base = toonBox(0.42, 0.03, 0.28, 0x475569, grad, 1.06);
      const scr = toonBox(0.42, 0.28, 0.025, 0x1e293b, grad, 1.06);
      scr.position.set(0, 0.14, -0.13);
      scr.rotation.x = -0.18;
      const glow = toonBox(0.36, 0.22, 0.028, 0x38bdf8, grad, 1.0);
      glow.position.set(0, 0.14, -0.128);
      glow.rotation.x = -0.18;
      root.add(base, scr, glow);
      break;
    }
    case 'umbrella': {
      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(0.28, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.52),
        new THREE.MeshToonMaterial({ color: 0x2563eb, gradientMap: grad, side: THREE.DoubleSide }),
      );
      dome.position.y = 0.32;
      const stem = toonCyl(0.015, 0.015, 0.42, 0x111827, grad, 8, 1.15);
      stem.position.y = 0.21;
      root.add(dome, stem);
      break;
    }
    case 'chart_monitor': {
      const frame = toonBox(0.54, 0.36, 0.06, 0x1e293b, grad, 1.05);
      frame.position.y = 0.26;
      const bar1 = toonBox(0.08, 0.18, 0.07, 0x22c55e, grad, 1.0);
      bar1.position.set(-0.14, 0.20, 0.01);
      const bar2 = toonBox(0.08, 0.06, 0.07, 0xef4444, grad, 1.0);
      bar2.position.set(0.0, 0.14, 0.01);
      const bar3 = toonBox(0.08, 0.24, 0.07, 0xf59e0b, grad, 1.0);
      bar3.position.set(0.14, 0.23, 0.01);
      root.add(frame, bar1, bar2, bar3);
      break;
    }
    case 'credit_card': {
      const card = toonBox(0.28, 0.18, 0.02, 0x0ea5e9, grad, 1.08);
      card.position.y = 0.09;
      root.add(card);
      break;
    }
    case 'crown': {
      const band = toonCyl(0.16, 0.14, 0.12, 0xfacc15, grad, 12, 1.08);
      band.position.y = 0.08;
      root.add(band);
      for (let i = 0; i < 5; i++) {
        const ang = (i / 5) * Math.PI * 2;
        const spike = toonBox(0.05, 0.10, 0.05, 0xfbbf24, grad, 1.1);
        spike.position.set(Math.cos(ang) * 0.13, 0.16, Math.sin(ang) * 0.13);
        root.add(spike);
      }
      break;
    }
    case 'toast': {
      const slice = toonBox(0.22, 0.22, 0.04, 0xd97706, grad, 1.08);
      slice.position.y = 0.12;
      const butter = toonBox(0.08, 0.08, 0.05, 0xfef08a, grad, 1.06);
      butter.position.y = 0.14;
      root.add(slice, butter);
      break;
    }
    case 'bowl': {
      const bowl = toonCyl(0.18, 0.10, 0.14, 0xf8fafc, grad, 16, 1.07);
      bowl.position.y = 0.07;
      const soup = toonCyl(0.16, 0.16, 0.03, 0xf97316, grad, 16, 1.0);
      soup.position.y = 0.13;
      root.add(bowl, soup);
      break;
    }
    case 'briefcase': {
      const caseBody = toonBox(0.38, 0.26, 0.10, 0x451a03, grad, 1.06);
      caseBody.position.y = 0.13;
      root.add(caseBody);
      break;
    }
    case 'server_rack': {
      const rack = toonBox(0.46, 1.2, 0.36, 0x1e293b, grad, 1.04);
      rack.position.y = 0.6;
      const light = toonSphere(0.04, 0xef4444, grad, 1.0);
      light.position.set(0.12, 0.92, 0.20);
      root.add(rack, light);
      break;
    }
    default: {
      const fallback = toonBox(0.22, 0.22, 0.22, 0xf59e0b, grad, 1.08);
      fallback.position.y = 0.11;
      root.add(fallback);
      break;
    }
  }
  return root;
}
