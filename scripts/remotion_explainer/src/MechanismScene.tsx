import React, { useEffect, useRef } from 'react';
import { AbsoluteFill, interpolate, spring } from 'remotion';
import { PALETTES, Palette, RigCtx, TAU, clamp, hexA, lerp, smooth, hash01, roundRect, glowDot } from './mechanismCore';
import { resolveRig } from './mechanismRigs';

export type MechanismSceneRole = 'hook' | 'parts' | 'disassemble' | 'part_focus' | 'motion' | 'reassemble' | 'section' | 'payoff';

export type MechanismSpec = {
  rig: string;
  mode?: string;
  palette?: string;
  role: MechanismSceneRole;
  title: string;
  kicker?: string;
  parts?: Array<{ id: string; label: string; detail?: string; fact?: string }>;
  callouts?: Array<{ part: string; text: string }>;
  focus_part?: string | null;
  part_index?: number | null;
  part_total?: number | null;
  principle?: string;
  stat?: { value: string; label: string } | null;
  everywhere?: string[];
  category_label?: string;
  scene_start_sec?: number;
  scene_index?: number;
  scene_count?: number;
  sfx_cues?: number[];
  is_final?: boolean;
};

type WordTiming = { word: string; start: number; end: number };

type Props = {
  spec: MechanismSpec;
  words: WordTiming[];
  narration: string;
  watermarkText: string;
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
};

const VW = 1080;
const VH = 1920;
const FONT = "Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

const ROLE_KICKER: Record<MechanismSceneRole, string> = {
  hook: 'HOW IT WORKS',
  parts: '01 · THE PARTS',
  disassemble: 'TEARDOWN · EVERY PART',
  part_focus: 'PART',
  motion: '02 · IN MOTION',
  reassemble: 'REASSEMBLY · IN MOTION',
  section: 'CROSS-SECTION',
  payoff: 'WHY IT MATTERS',
};

function captionWindow(words: WordTiming[], narration: string, tSec: number, totalSec: number, chunk = 5) {
  let list = (Array.isArray(words) ? words : []).filter((w) => w && w.word && Number.isFinite(Number(w.start)));
  if (list.length === 0 && narration.trim()) {
    const tokens = narration.trim().split(/\s+/);
    const step = totalSec / Math.max(1, tokens.length);
    list = tokens.map((word, i) => ({ word, start: i * step, end: (i + 1) * step }));
  }
  if (!list.length) return [] as Array<{ text: string; active: boolean; done: boolean }>;
  let active = list.findIndex((w) => tSec >= Number(w.start) && tSec <= Number(w.end));
  if (active < 0) {
    active = 0;
    for (let i = list.length - 1; i >= 0; i--) if (tSec >= Number(list[i].start)) { active = i; break; }
  }
  const s = Math.floor(active / chunk) * chunk;
  return list.slice(s, s + chunk).map((w, i) => ({ text: w.word, active: s + i === active, done: s + i < active }));
}

function drawBackground(ctx: CanvasRenderingContext2D, t: number, pal: Palette) {
  const g = ctx.createRadialGradient(VW / 2, VH * 0.42, 80, VW / 2, VH * 0.5, VH * 0.75);
  g.addColorStop(0, '#141A2E');
  g.addColorStop(0.6, '#0B1020');
  g.addColorStop(1, '#05070E');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, VW, VH);
  // blueprint grid with slow parallax drift
  const drift = (t * 12) % 60;
  ctx.save();
  ctx.strokeStyle = 'rgba(148,163,184,0.07)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let x = -60 + drift; x < VW + 60; x += 60) { ctx.moveTo(x, 0); ctx.lineTo(x, VH); }
  for (let y = -60 + drift * 0.5; y < VH + 60; y += 60) { ctx.moveTo(0, y); ctx.lineTo(VW, y); }
  ctx.stroke();
  ctx.strokeStyle = 'rgba(148,163,184,0.14)';
  ctx.beginPath();
  for (let x = -300 + drift; x < VW + 300; x += 300) { ctx.moveTo(x, 0); ctx.lineTo(x, VH); }
  for (let y = -300 + drift * 0.5; y < VH + 300; y += 300) { ctx.moveTo(0, y); ctx.lineTo(VW, y); }
  ctx.stroke();
  ctx.restore();
  // accent halo behind the mechanism
  const halo = ctx.createRadialGradient(VW / 2, VH * 0.47, 10, VW / 2, VH * 0.47, 620);
  halo.addColorStop(0, hexA(pal.accent, 0.16));
  halo.addColorStop(1, hexA(pal.accent, 0));
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, VW, VH);
  // floating dust
  for (let i = 0; i < 34; i++) {
    const x = (hash01(i, 1) * VW + t * (6 + 10 * hash01(i, 2))) % VW;
    const y = (hash01(i, 3) * VH - t * (4 + 8 * hash01(i, 4)) + VH * 10) % VH;
    glowDot(ctx, x, y, 1.5 + 2 * hash01(i, 5), pal.accent2, 0.12 + 0.18 * hash01(i, 6));
  }
}

function drawVignette(ctx: CanvasRenderingContext2D) {
  const v = ctx.createRadialGradient(VW / 2, VH / 2, VH * 0.3, VW / 2, VH / 2, VH * 0.78);
  v.addColorStop(0, 'rgba(0,0,0,0)');
  v.addColorStop(1, 'rgba(0,0,0,0.55)');
  ctx.fillStyle = v;
  ctx.fillRect(0, 0, VW, VH);
}

function drawCallouts(
  ctx: CanvasRenderingContext2D,
  callouts: Array<{ part: string; text: string }>,
  anchors: Record<string, { x: number; y: number }>,
  toScreen: (x: number, y: number) => { x: number; y: number },
  progressFor: (i: number) => number,
  pal: Palette,
) {
  const items = callouts
    .map((c, i) => ({ ...c, i, a: anchors[c.part] }))
    .filter((c) => c.a)
    .map((c) => ({ ...c, s: toScreen(c.a.x, c.a.y) }))
    .sort((a, b) => a.s.y - b.s.y);
  const leftSlots: number[] = [];
  const rightSlots: number[] = [];
  items.forEach((c, idx) => {
    const pr = progressFor(c.i);
    if (pr <= 0) return;
    const side = c.s.x < VW / 2 ? -1 : 1;
    const slots = side < 0 ? leftSlots : rightSlots;
    ctx.save();
    ctx.font = `700 30px ${FONT}`;
    const tw = ctx.measureText(c.text).width + 44;
    const margin = 36;
    const gap = 64;
    let ly = clamp(c.s.y, 420, 1380);
    // Keep the box clear of its own anchor: pull it toward the edge, and if
    // there is no room, dodge vertically so the label never covers the part.
    let boxX: number;
    if (side < 0) {
      boxX = Math.min(margin, c.s.x - gap - tw);
      if (boxX < margin) {
        boxX = margin;
        if (Math.abs(ly - c.s.y) < 80) ly = clamp(c.s.y + (c.s.y < VH * 0.55 ? -120 : 120), 420, 1380);
      }
    } else {
      boxX = Math.max(VW - margin - tw, c.s.x + gap);
      if (boxX + tw > VW - margin) {
        boxX = VW - margin - tw;
        if (Math.abs(ly - c.s.y) < 80) ly = clamp(c.s.y + (c.s.y < VH * 0.55 ? -120 : 120), 420, 1380);
      }
    }
    while (slots.some((y) => Math.abs(y - ly) < 96)) ly += 96;
    slots.push(ly);
    const boxNear = side < 0 ? boxX + tw : boxX;
    const elbowX = side < 0 ? Math.min(boxNear + 40, c.s.x - 16) : Math.max(boxNear - 40, c.s.x + 16);
    // leader line: anchor → elbow → box (draw-on)
    const p1 = c.s, p2 = { x: elbowX, y: ly }, p3 = { x: boxNear, y: ly };
    const l1 = Math.hypot(p2.x - p1.x, p2.y - p1.y), l2 = Math.hypot(p3.x - p2.x, p3.y - p2.y);
    const total = l1 + l2;
    const reach = smooth(pr) * total;
    ctx.strokeStyle = pal.accent;
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.shadowColor = hexA(pal.accent, 0.8);
    ctx.shadowBlur = 8;
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y);
    if (reach <= l1) {
      const f = reach / Math.max(1, l1);
      ctx.lineTo(lerp(p1.x, p2.x, f), lerp(p1.y, p2.y, f));
    } else {
      ctx.lineTo(p2.x, p2.y);
      const f = (reach - l1) / Math.max(1, l2);
      ctx.lineTo(lerp(p2.x, p3.x, f), lerp(p2.y, p3.y, f));
    }
    ctx.stroke();
    ctx.shadowBlur = 0;
    // anchor dot
    glowDot(ctx, p1.x, p1.y, 7, pal.accent, 1);
    ctx.fillStyle = pal.ink;
    ctx.beginPath(); ctx.arc(p1.x, p1.y, 3, 0, TAU); ctx.fill();
    // label box pops after line arrives
    const bp = clamp((pr - 0.55) / 0.45, 0, 1);
    if (bp > 0) {
      const sc = 0.7 + 0.3 * (1 - Math.pow(1 - bp, 3)) + 0.08 * Math.sin(bp * Math.PI);
      ctx.translate(boxX + tw / 2, ly);
      ctx.scale(sc, sc);
      ctx.globalAlpha = bp;
      roundRect(ctx, -tw / 2, -30, tw, 60, 14);
      ctx.fillStyle = 'rgba(11,16,32,0.92)';
      ctx.fill();
      ctx.strokeStyle = pal.accent;
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.fillStyle = '#F8FAFC';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(c.text, 0, 1);
      ctx.restore();
      ctx.save();
      // accent tick on the box edge
      ctx.fillStyle = pal.accent;
      roundRect(ctx, side < 0 ? boxX - 2 : boxX + tw - 6, ly - 20, 8, 40, 4);
      ctx.globalAlpha = bp;
      ctx.fill();
    }
    ctx.restore();
    void idx;
  });
}

type RigBox = { minX: number; minY: number; maxX: number; maxY: number; w: number; h: number; cx: number; cy: number };
const RIG_BOX_CACHE = new Map<string, RigBox>();

// Measure a rig's drawn extents (union over several phases of motion) on a
// small offscreen canvas so every mechanism can be auto-fitted to the stage.
function measureRig(rigName: string, mode: string, explode: number, pal: Palette): RigBox {
  const key = `${rigName}|${mode}|${explode > 0.5 ? 1 : 0}`;
  const cached = RIG_BOX_CACHE.get(key);
  if (cached) return cached;
  const fallback: RigBox = { minX: -420, minY: -420, maxX: 420, maxY: 420, w: 840, h: 840, cx: 0, cy: 0 };
  if (typeof document === 'undefined') return fallback;
  const S = 480, k = 0.18; // covers ±1333 virtual units
  const off = document.createElement('canvas');
  off.width = S; off.height = S;
  const octx = off.getContext('2d');
  if (!octx) return fallback;
  const rig = resolveRig(rigName);
  // Sample across ~9 s so slow periodic motions (e.g. 7 s zipper slider cycle) contribute their full extents
  for (const tt of [0, 0.37, 0.81, 1.29, 2.05, 3.1, 3.9, 4.7, 5.6, 6.5, 7.4, 8.3, 9.1, 11.8]) {
    octx.save();
    octx.translate(S / 2, S / 2);
    octx.scale(k, k);
    rig({ ctx: octx, t: tt, explode, xray: false, highlight: null, palette: pal, mode, anchors: {}, offsets: {} });
    octx.restore();
  }
  const data = octx.getImageData(0, 0, S, S).data;
  let minX = S, minY = S, maxX = -1, maxY = -1;
  for (let y = 0; y < S; y++) {
    for (let x = 0; x < S; x++) {
      if (data[(y * S + x) * 4 + 3] > 40) {
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
      }
    }
  }
  if (maxX < 0) { RIG_BOX_CACHE.set(key, fallback); return fallback; }
  const box: RigBox = {
    minX: (minX - S / 2) / k, minY: (minY - S / 2) / k, maxX: (maxX - S / 2) / k, maxY: (maxY - S / 2) / k,
    w: 0, h: 0, cx: 0, cy: 0,
  };
  box.w = Math.max(120, box.maxX - box.minX);
  box.h = Math.max(120, box.maxY - box.minY);
  box.cx = (box.minX + box.maxX) / 2;
  box.cy = (box.minY + box.maxY) / 2;
  RIG_BOX_CACHE.set(key, box);
  return box;
}

export const MechanismScene: React.FC<Props> = ({ spec, words, narration, watermarkText, frame, fps, durationInFrames, width, height }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pal = PALETTES[spec.palette || 'amber'] || PALETTES.amber;
  const local = frame / fps;
  const total = durationInFrames / fps;
  const t = Number(spec.scene_start_sec || 0) + local;
  const role = spec.role || 'motion';
  const sceneIndex = Number(spec.scene_index || 0);
  const sceneCount = Number(spec.scene_count || 5);
  const isPortrait = height >= width;
  const scale = isPortrait ? width / VW : height / VH;
  const offX = isPortrait ? 0 : (width - VW * scale) / 2;

  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 110, mass: 0.9 } });
  const exitFade = interpolate(frame, [durationInFrames - 8, durationInFrames - 1], [1, 0.2], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#05070E';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.translate(offX, 0);
    ctx.scale(scale, scale);

    drawBackground(ctx, t, pal);

    // ---- camera per scene role (auto-fit to the measured rig extents) ----
    let camMul = 1;
    let stageTop = 560, stageBottom = 1520;
    let panX = 0;
    let explode = 0;
    let cutX = Infinity; // x (virtual px) right of which the rig is drawn in x-ray
    const camEase = smooth(clamp(local / Math.max(0.6, total - 0.4), 0, 1));
    if (role === 'hook') {
      camMul = lerp(0.88, 1.0, camEase);
      stageTop = 620; stageBottom = 1560;
      panX = Math.sin(t * 0.5) * 14;
    } else if (role === 'parts' || role === 'disassemble') {
      camMul = 1;
      stageTop = 560; stageBottom = 1560;
      explode = spring({ frame: Math.max(0, frame - Math.round(fps * 0.35)), fps, config: { damping: 13, stiffness: 70, mass: 1.1 } });
      panX = Math.sin(t * 0.4) * 10;
    } else if (role === 'part_focus') {
      // Stay exploded (continuity from the teardown) and push in on the focused part.
      camMul = lerp(1.04, 1.16, camEase);
      stageTop = 560; stageBottom = 1300;
      explode = 1;
    } else if (role === 'reassemble') {
      // Parts fly back together over the first ~1.6 s, then the mechanism runs.
      camMul = lerp(1.0, 1.08, camEase);
      stageTop = 560; stageBottom = 1470;
      explode = 1 - spring({ frame: Math.max(0, frame - Math.round(fps * 0.2)), fps, config: { damping: 14, stiffness: 60, mass: 1.2 } });
      panX = Math.sin(t * 0.7) * 22;
    } else if (role === 'motion') {
      camMul = lerp(1.0, 1.08, camEase);
      stageTop = 560; stageBottom = 1470;
      panX = Math.sin(t * 0.7) * 22;
    } else if (role === 'section') {
      camMul = lerp(1.0, 1.1, camEase);
      stageTop = 560; stageBottom = spec.stat ? 1270 : 1470;
      const wipe = smooth(clamp((local - 0.45) / 1.3, 0, 1));
      cutX = lerp(VW + 60, 140, wipe);
    } else {
      camMul = lerp(0.96, 0.9, camEase);
      stageTop = 560; stageBottom = 1340;
      panX = Math.sin(t * 0.5) * 12;
    }
    const box = measureRig(spec.rig, spec.mode || 'default', (role === 'parts' || role === 'disassemble' || role === 'part_focus') ? 1 : 0, pal);
    const stageW = VW - 150;
    const stageH = stageBottom - stageTop;
    const fit = clamp(Math.min(stageW / box.w, stageH / box.h), 0.5, 1.8);
    // hit-shake on SFX cues
    let shakeX = 0, shakeY = 0;
    for (const c of spec.sfx_cues || []) {
      const d = local - Number(c);
      if (d >= 0 && d < 0.28) {
        const k = (1 - d / 0.28) * 9;
        shakeX += Math.sin(d * 80) * k;
        shakeY += Math.cos(d * 95) * k * 0.7;
      }
    }
    const enterScale = lerp(0.86, 1, enter);
    const camScale = fit * camMul * enterScale;
    const focusPart = role === 'part_focus' ? (spec.focus_part || null) : null;
    const focusLift = role === 'part_focus' ? spring({ frame: Math.max(0, frame - Math.round(fps * 0.25)), fps, config: { damping: 12, stiffness: 90 } }) : 0;
    // Pre-pass (clipped to nothing) to learn the focused part's rig-space anchor so the camera can drift toward it.
    let focusOff = { x: 0, y: 0 };
    if (focusPart) {
      const probe: RigCtx = { ctx, t, explode, xray: false, highlight: null, palette: pal, mode: spec.mode || 'default', anchors: {}, offsets: {} };
      ctx.save();
      ctx.beginPath(); ctx.rect(0, 0, 0, 0); ctx.clip();
      resolveRig(spec.rig)(probe);
      ctx.restore();
      const a = probe.anchors[focusPart];
      if (a) {
        const k = 0.38 * focusLift; // partial pan keeps the whole machine in view for context
        focusOff = { x: -(a.x - box.cx) * camScale * k, y: -(a.y - box.cy) * camScale * k };
      }
    }
    const cx = VW / 2 - box.cx * camScale + panX + shakeX + focusOff.x;
    const cy = (stageTop + stageBottom) / 2 - box.cy * camScale + shakeY + focusOff.y;
    const toScreen = (x: number, y: number) => ({ x: cx + x * camScale, y: cy + y * camScale });

    const motionLike = role === 'motion' || role === 'reassemble';
    const highlight = (role === 'section' || motionLike) && spec.callouts?.length ? spec.callouts[0].part : null;
    const runRig = (xray: boolean): Record<string, { x: number; y: number }> => {
      const rc: RigCtx = { ctx, t, explode, xray, highlight: xray ? highlight : (motionLike && explode < 0.05 ? highlight : null), focus: focusPart, focusLift, palette: pal, mode: spec.mode || 'default', anchors: {}, offsets: {} };
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(camScale, camScale);
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      if (focusPart) ctx.globalAlpha = 0.3; // housings/static geometry drawn outside part() get ghosted too
      resolveRig(spec.rig)(rc);
      ctx.restore();
      return rc.anchors;
    };

    // ground shadow ellipse
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    ctx.beginPath();
    ctx.ellipse(cx + box.cx * camScale, cy + (box.maxY + 50) * camScale, box.w * 0.55 * camScale, 34 * camScale, 0, 0, TAU);
    ctx.fill();
    ctx.restore();

    let anchors: Record<string, { x: number; y: number }> = {};
    if (role === 'section' && cutX < VW + 50) {
      ctx.save();
      ctx.beginPath(); ctx.rect(-200, 0, cutX + 200, VH); ctx.clip();
      anchors = runRig(false);
      ctx.restore();
      ctx.save();
      ctx.beginPath(); ctx.rect(cutX, 0, VW + 400, VH); ctx.clip();
      ctx.fillStyle = 'rgba(8,12,24,0.78)';
      ctx.fillRect(cutX, 0, VW, VH);
      runRig(true);
      ctx.restore();
      // cut plane line
      ctx.save();
      ctx.strokeStyle = pal.accent2;
      ctx.lineWidth = 4;
      ctx.shadowColor = pal.accent2;
      ctx.shadowBlur = 24;
      ctx.beginPath(); ctx.moveTo(cutX, 300); ctx.lineTo(cutX, VH - 420); ctx.stroke();
      ctx.restore();
    } else {
      anchors = runRig(false);
    }

    // callouts
    const callouts = (spec.callouts || []).filter((c) => c && c.part && c.text);
    let partCallouts = callouts;
    if ((role === 'parts' || role === 'disassemble') && callouts.length === 0 && spec.parts?.length) partCallouts = spec.parts.map((p) => ({ part: p.id, text: p.label }));
    if (role === 'hook') partCallouts = [];
    if (role === 'part_focus' && focusPart) partCallouts = partCallouts.filter((c) => c.part === focusPart).slice(0, 1);
    const stagger = (role === 'parts' || role === 'disassemble') ? 0.42 : 0.8;
    const startAt = (role === 'parts' || role === 'disassemble') ? 1.1 : role === 'section' ? 1.9 : role === 'reassemble' ? 2.1 : role === 'part_focus' ? 0.5 : 0.8;
    drawCallouts(ctx, partCallouts, anchors, toScreen, (i) => clamp((local - startAt - i * stagger) / 0.7, 0, 1), pal);

    drawVignette(ctx);
  }, [frame, fps, durationInFrames, width, height, spec, pal, t, local, total, role, scale, offX, enter]);

  const captions = captionWindow(words, narration, local, total);
  const kicker = spec.kicker || (role === 'part_focus' && spec.part_index ? `PART ${spec.part_index} OF ${spec.part_total || spec.parts?.length || ''}`.trim() : ROLE_KICKER[role]);
  const titleWords = String(spec.title || '').split(/\s+/).filter(Boolean);
  const statIn = role === 'section' ? spring({ frame: Math.max(0, frame - Math.round(fps * Math.min(2.4, total * 0.45))), fps, config: { damping: 12, stiffness: 140 } }) : 0;
  const chipsIn = role === 'payoff' ? spring({ frame: Math.max(0, frame - Math.round(fps * 0.6)), fps, config: { damping: 14, stiffness: 120 } }) : 0;
  const endCardIn = role === 'payoff' && spec.is_final ? spring({ frame: Math.max(0, frame - Math.max(0, durationInFrames - Math.round(fps * 2.4))), fps, config: { damping: 14, stiffness: 120 } }) : 0;
  const focusInfo = role === 'part_focus' && spec.focus_part ? ((spec.parts || []).find((p) => p.id === spec.focus_part) || { id: spec.focus_part, label: spec.callouts?.[0]?.text || spec.focus_part }) : null;
  const cardIn = role === 'part_focus' ? spring({ frame: Math.max(0, frame - Math.round(fps * 0.45)), fps, config: { damping: 14, stiffness: 120 } }) : 0;
  const progress = frame / Math.max(1, durationInFrames - 1);
  const px = (v: number) => `${v * scale}px`;

  return (
    <AbsoluteFill style={{ backgroundColor: '#05070E', fontFamily: FONT, overflow: 'hidden' }}>
      <canvas ref={canvasRef} width={width} height={height} style={{ position: 'absolute', inset: 0, width, height }} />
      <div style={{ position: 'absolute', left: offX, top: 0, width: VW * scale, height: VH * scale, opacity: exitFade }}>
        {/* category chip */}
        <div style={{ position: 'absolute', left: px(56), top: px(84), display: 'flex', alignItems: 'center', gap: px(14), transform: `translateY(${(1 - enter) * -40 * scale}px)`, opacity: enter }}>
          <div style={{ width: px(14), height: px(14), borderRadius: '50%', background: pal.accent, boxShadow: `0 0 ${px(18)} ${pal.accent}` }} />
          <div style={{ color: '#CBD5E1', fontSize: px(26), fontWeight: 800, letterSpacing: px(4), textTransform: 'uppercase' }}>{spec.category_label || 'Mechanics'}</div>
        </div>
        {/* scene progress dots */}
        <div style={{ position: 'absolute', right: px(56), top: px(90), display: 'flex', gap: px(10) }}>
          {Array.from({ length: sceneCount }).map((_, i) => (
            <div key={i} style={{ width: px(i === sceneIndex ? 44 : 14), height: px(14), borderRadius: px(7), background: i <= sceneIndex ? pal.accent : 'rgba(148,163,184,0.35)', transition: 'none' }} />
          ))}
        </div>
        {/* kicker + title */}
        <div style={{ position: 'absolute', left: px(56), right: px(56), top: px(160) }}>
          <div style={{ color: pal.accent2, fontSize: px(28), fontWeight: 800, letterSpacing: px(5), opacity: enter, transform: `translateX(${(1 - enter) * -30 * scale}px)` }}>{kicker}</div>
          {role === 'hook' ? (
            <div style={{ marginTop: px(18), color: '#F8FAFC', fontSize: px(titleWords.length > 9 ? 66 : 78), lineHeight: 1.04, fontWeight: 900, letterSpacing: px(-1.5), textShadow: '0 6px 30px rgba(0,0,0,0.6)' }}>
              {titleWords.map((w, i) => {
                const s = spring({ frame: Math.max(0, frame - Math.round(fps * (0.12 + i * 0.07))), fps, config: { damping: 13, stiffness: 160 } });
                const isKey = /^[A-Z0-9]/.test(w) && i > 0 && w.length > 3;
                return (
                  <span key={i} style={{ display: 'inline-block', marginRight: px(18), opacity: s, transform: `translateY(${(1 - s) * 40 * scale}px) scale(${0.8 + 0.2 * s})`, color: isKey ? pal.accent : '#F8FAFC' }}>{w}</span>
                );
              })}
              <div style={{ marginTop: px(22), height: px(10), width: px(interpolate(enter, [0, 1], [0, 260])), background: `linear-gradient(90deg, ${pal.accent}, ${pal.accent2})`, borderRadius: px(5) }} />
            </div>
          ) : (
            <div style={{ marginTop: px(12), color: '#E2E8F0', fontSize: px(40), lineHeight: 1.12, fontWeight: 800, opacity: enter, transform: `translateY(${(1 - enter) * 20 * scale}px)` }}>{spec.title}</div>
          )}
        </div>
        {/* stat badge (cross-section) */}
        {role === 'section' && spec.stat && statIn > 0.01 && (
          <div style={{ position: 'absolute', left: px(56), bottom: px(470), transform: `scale(${0.6 + 0.4 * statIn}) rotate(${(1 - statIn) * -6}deg)`, transformOrigin: 'left bottom', opacity: statIn, background: `linear-gradient(135deg, ${pal.accent}, ${pal.accent2})`, color: '#0B1020', borderRadius: px(26), padding: `${px(18)} ${px(30)}`, boxShadow: `0 ${px(14)} ${px(40)} rgba(0,0,0,0.5)` }}>
            <div style={{ fontSize: px(74), fontWeight: 900, lineHeight: 1, letterSpacing: px(-2) }}>{spec.stat.value}</div>
            <div style={{ fontSize: px(24), fontWeight: 800, marginTop: px(6), maxWidth: px(520), opacity: 0.85 }}>{spec.stat.label}</div>
          </div>
        )}
        {/* principle strip (section + motion) */}
        {(role === 'section' || role === 'motion' || role === 'reassemble') && spec.principle && (
          <div style={{ position: 'absolute', left: px(56), right: px(56), bottom: px(330), opacity: interpolate(local, [total * 0.55, total * 0.55 + 0.5], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }), borderLeft: `${px(8)} solid ${pal.accent2}`, paddingLeft: px(22), color: '#CBD5E1', fontSize: px(27), lineHeight: 1.3, fontWeight: 600, display: role === 'section' && spec.stat ? 'none' : 'block' }}>{spec.principle}</div>
        )}
        {/* where-else chips (payoff) */}
        {role === 'payoff' && (spec.everywhere || []).length > 0 && (
          <div style={{ position: 'absolute', left: px(56), right: px(56), bottom: px(440) }}>
            <div style={{ color: '#94A3B8', fontSize: px(26), fontWeight: 800, letterSpacing: px(4), marginBottom: px(16), opacity: chipsIn }}>SAME IDEA IN</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: px(14) }}>
              {(spec.everywhere || []).map((e, i) => {
                const s = spring({ frame: Math.max(0, frame - Math.round(fps * (0.8 + i * 0.22))), fps, config: { damping: 12, stiffness: 150 } });
                return (
                  <div key={i} style={{ opacity: s, transform: `translateY(${(1 - s) * 30 * scale}px) scale(${0.8 + 0.2 * s})`, border: `${px(3)} solid ${pal.accent}`, color: '#F8FAFC', background: 'rgba(11,16,32,0.85)', borderRadius: px(999), padding: `${px(12)} ${px(26)}`, fontSize: px(30), fontWeight: 800 }}>{e}</div>
                );
              })}
            </div>
          </div>
        )}
        {/* part info card (part_focus) */}
        {role === 'part_focus' && focusInfo && (
          <div style={{ position: 'absolute', left: px(56), right: px(56), bottom: px(400), opacity: cardIn, transform: `translateY(${(1 - cardIn) * 40 * scale}px)` }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: px(16), marginBottom: px(14) }}>
              <div style={{ display: 'flex', gap: px(8) }}>
                {Array.from({ length: Math.max(1, Number(spec.part_total || spec.parts?.length || 1)) }).map((_, i) => (
                  <div key={i} style={{ width: px(i + 1 === Number(spec.part_index) ? 34 : 12), height: px(12), borderRadius: px(6), background: i + 1 <= Number(spec.part_index) ? pal.accent : 'rgba(148,163,184,0.35)' }} />
                ))}
              </div>
              <div style={{ color: '#94A3B8', fontSize: px(24), fontWeight: 800, letterSpacing: px(4) }}>ISOLATED</div>
            </div>
            <div style={{ color: '#F8FAFC', fontSize: px(64), fontWeight: 900, lineHeight: 1.02, letterSpacing: px(-1.5), textShadow: '0 6px 30px rgba(0,0,0,0.6)' }}>{focusInfo.label}</div>
            {focusInfo.fact ? (
              <div style={{ display: 'inline-block', marginTop: px(16), background: `linear-gradient(135deg, ${pal.accent}, ${pal.accent2})`, color: '#0B1020', borderRadius: px(999), padding: `${px(10)} ${px(24)}`, fontSize: px(30), fontWeight: 900 }}>{focusInfo.fact}</div>
            ) : null}
          </div>
        )}
        {/* captions */}
        {captions.length > 0 && (
          <div style={{ position: 'absolute', left: px(40), right: px(40), bottom: px(200), display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: `${px(6)} ${px(14)}`, textAlign: 'center' }}>
            {captions.map((c, i) => (
              <span key={i} style={{ fontSize: px(46), fontWeight: 900, lineHeight: 1.15, color: c.active ? pal.accent : c.done ? '#F8FAFC' : 'rgba(248,250,252,0.55)', transform: c.active ? 'scale(1.08)' : 'scale(1)', textShadow: '0 4px 18px rgba(0,0,0,0.9), 0 0 2px rgba(0,0,0,1)', padding: `0 ${px(4)}` }}>{c.text}</span>
            ))}
          </div>
        )}
        {/* end card */}
        {endCardIn > 0.01 && (
          <div style={{ position: 'absolute', left: px(56), right: px(56), bottom: px(290), opacity: endCardIn, transform: `translateY(${(1 - endCardIn) * 40 * scale}px)`, background: 'rgba(11,16,32,0.9)', border: `${px(3)} solid ${pal.accent2}`, borderRadius: px(28), padding: `${px(22)} ${px(30)}`, color: '#F8FAFC', fontSize: px(34), fontWeight: 800, textAlign: 'center' }}>
            Which machine should we open next? <span style={{ color: pal.accent }}>Comment it</span> 🔧
          </div>
        )}
        {/* watermark + progress bar */}
        {watermarkText ? (
          <div style={{ position: 'absolute', right: px(56), bottom: px(110), color: 'rgba(226,232,240,0.7)', fontSize: px(26), fontWeight: 800, letterSpacing: px(1) }}>{watermarkText}</div>
        ) : null}
        <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: px(10), background: 'rgba(148,163,184,0.15)' }}>
          <div style={{ width: `${progress * 100}%`, height: '100%', background: `linear-gradient(90deg, ${pal.accent}, ${pal.accent2})` }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};
