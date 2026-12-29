import React, { useEffect, useRef } from 'react';
import { eases } from 'animejs/easings/eases';
import { BeatBlueprint, drawVfxLayer, drawWorldBackground, VisualBlueprint, WorldPalette } from './dynamicVisuals';
import { drawHeroVisual } from './dynamicHeroIcons';

interface DynamicExplainerSceneProps {
  title: string;
  categoryLabel: string;
  blueprint: VisualBlueprint;
  frame: number;
  fps: number;
  durationInFrames: number;
  width: number;
  height: number;
  customSvg?: string;
}

const DEFAULT_PAL: WorldPalette = {
  bgTop: '#080d24',
  bgBottom: '#162447',
  accent: '#38bdf8',
  secondary: '#c084fc',
  highlight: '#fde047',
  ink: '#f8fafc',
};

function easeOutBack(x: number): number {
  return eases.outBack()(Math.max(0, Math.min(1, x)));
}
function easeOutExpo(x: number): number {
  return eases.outExpo(Math.max(0, Math.min(1, x)));
}
function easeInOutCubic(x: number): number {
  return eases.inOutCubic(Math.max(0, Math.min(1, x)));
}

function computeCamera(mode: string, p: number, framesSinceCut: number, t: number) {
  const cutE = easeOutExpo(Math.min(1, framesSinceCut / 7));
  const d = easeInOutCubic(p);
  let zoom = 1.0 + d * 0.06;
  let panX = 0;
  let panY = 0;
  let rot = 0;

  switch (mode) {
    case 'push_zoom':
      zoom = 1.0 + d * 0.14;
      break;
    case 'pan_lr':
      zoom = 1.1;
      panX = -0.055 + d * 0.11;
      break;
    case 'pan_rl':
      zoom = 1.1;
      panX = 0.055 - d * 0.11;
      break;
    case 'dutch_shock':
      zoom = 1.08 + d * 0.07;
      rot = -0.045 + Math.sin(p * Math.PI) * 0.015;
      panX = framesSinceCut < 5 ? Math.sin(t * 28) * 0.012 : 0;
      break;
    case 'low_heroic':
      zoom = 1.06 + d * 0.08;
      panY = 0.04 - d * 0.05;
      break;
    case 'high_overview':
      zoom = 0.98 + d * 0.06;
      panY = -0.03 + d * 0.04;
      break;
    case 'macro_insert':
      zoom = 1.14 + d * 0.08;
      panY = 0.02;
      break;
    default:
      zoom = 1.0 + d * 0.05;
      panX = Math.sin(t * 0.45) * 0.015;
  }

  const punch = framesSinceCut < 6 ? (1 - cutE) * 0.1 : 0;
  const flash = framesSinceCut < 3 ? 0.34 * (1 - framesSinceCut / 3) : 0;
  return { zoom: zoom + punch, panX, panY, rot, flash };
}

export const DynamicExplainerScene: React.FC<DynamicExplainerSceneProps> = ({
  title,
  categoryLabel,
  blueprint,
  frame,
  fps,
  durationInFrames,
  width,
  height,
  customSvg = '',
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const beats: BeatBlueprint[] =
    Array.isArray(blueprint?.beats) && blueprint.beats.length > 0
      ? blueprint.beats
      : [
          {
            beat_idx: 0,
            line_text: title,
            start_frac: 0,
            end_frac: 1,
            setting: blueprint?.primary_setting || 'cosmos_nebula',
            palette: blueprint?.palette || DEFAULT_PAL,
            hero_icon: 'atom',
            vfx: 'star_twinkle',
            camera_mode: 'wide',
            transition: 'zoom_through',
            headline_tag: title.toUpperCase().slice(0, 22),
            stat_callout: '',
          },
        ];

  const u = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  const t = frame / fps;

  // Locate exact active beat matching the spoken line timing!
  let activeIdx = 0;
  for (let i = 0; i < beats.length; i++) {
    if (u >= beats[i].start_frac) activeIdx = i;
  }
  const activeBeat = beats[activeIdx];
  const prevBeat = activeIdx > 0 ? beats[activeIdx - 1] : activeBeat;
  const beatSpan = Math.max(0.05, activeBeat.end_frac - activeBeat.start_frac);
  const beatProgress = Math.max(0, Math.min(1, (u - activeBeat.start_frac) / beatSpan));
  const beatStartFrame = Math.floor(activeBeat.start_frac * durationInFrames);
  const framesSinceCut = Math.max(0, frame - beatStartFrame);
  const pal: WorldPalette = activeBeat.palette || blueprint?.palette || DEFAULT_PAL;
  const activeCustomSvg = (activeBeat.custom_svg || (activeIdx === 0 ? customSvg : '') || '').trim();

  // Compute global retention progress bar position across entire video
  const sceneIdx = Number(blueprint?.scene_index ?? 0);
  const totalScenes = Math.max(1, Number(blueprint?.total_scenes ?? 1));
  const globalProg = Math.max(0.02, Math.min(1, (sceneIdx + u) / totalScenes));

  const showHookBanner = Boolean(blueprint?.is_first_scene) && t < 2.5;
  const hookPop = showHookBanner ? easeOutBack(Math.min(1, t / 0.32)) : 0;
  const hookOpacity = showHookBanner ? (t < 2.0 ? 1 : Math.max(0, 1 - (t - 2.0) / 0.5)) : 0;

  const remainingSec = (durationInFrames - frame) / fps;
  const showSubPill = Boolean(blueprint?.is_last_scene) && remainingSec < 3.0;
  const subPop = showSubPill ? easeOutBack(Math.min(1, (3.0 - remainingSec) / 0.35)) : 0;

  const tagPop = easeOutBack(Math.min(1, framesSinceCut / 8));

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const cam = computeCamera(activeBeat.camera_mode, beatProgress, framesSinceCut, t);
    const transP = Math.min(1, framesSinceCut / 6);

    ctx.clearRect(0, 0, width, height);

    // Subtle cross-dissolve background from previous line's world on the first 6 frames of a line cut
    if (framesSinceCut < 6 && activeIdx > 0) {
      drawWorldBackground(ctx, prevBeat.setting, prevBeat.palette || pal, width, height, t, cam.panX);
      ctx.save();
      ctx.globalAlpha = easeInOutCubic(transP);
    } else {
      ctx.save();
    }

    // Apply virtual camera choreography
    ctx.save();
    ctx.translate(width / 2 + cam.panX * width, height / 2 + cam.panY * height);
    ctx.rotate(cam.rot);
    ctx.scale(cam.zoom, cam.zoom);
    ctx.translate(-width / 2, -height / 2);

    // 1. Line-matched full-bleed world background (24 worlds!)
    drawWorldBackground(ctx, activeBeat.setting, pal, width, height, t, cam.panX);

    // 2. Dynamic atmospheric VFX layer
    drawVfxLayer(ctx, activeBeat.vfx, pal, width, height, t, beatProgress);

    // 3. Focal Hero Motion Graphic (when no custom Qwen SVG takes center stage)
    if (!activeCustomSvg) {
      const heroPop = easeOutBack(Math.min(1, framesSinceCut / 10));
      const heroScale = (width < height ? 1.18 : 1.05) * (0.45 + heroPop * 0.55);
      drawHeroVisual(ctx, activeBeat.hero_icon, pal, width * 0.5, height * 0.44, heroScale, t, beatProgress);
    }

    ctx.restore();
    ctx.restore();

    // Soft cinema vignette preserving bright focal center
    const vig = ctx.createRadialGradient(width * 0.5, height * 0.44, width * 0.24, width * 0.5, height * 0.5, height * 0.72);
    vig.addColorStop(0, 'rgba(0,0,0,0)');
    vig.addColorStop(1, 'rgba(2,6,23,0.48)');
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, width, height);

    // Brief 3-frame transition flash for crisp Shorts pacing
    if (cam.flash > 0.01) {
      ctx.fillStyle = `rgba(255,255,255,${cam.flash.toFixed(3)})`;
      ctx.fillRect(0, 0, width, height);
    }
  }, [activeBeat, prevBeat, activeIdx, activeCustomSvg, pal, beatProgress, framesSinceCut, t, width, height]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', overflow: 'hidden', backgroundColor: pal.bgTop }}>
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />

      {/* Top retention progress bar */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 6,
          backgroundColor: 'rgba(255,255,255,0.18)',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${(globalProg * 100).toFixed(2)}%`,
            background: `linear-gradient(90deg, ${pal.accent}, ${pal.highlight})`,
            boxShadow: `0 0 12px ${pal.accent}`,
          }}
        />
      </div>

      {/* Category & Line-Matched Headline Tag (top safe zone) */}
      <div
        style={{
          position: 'absolute',
          top: Math.round(height * 0.055),
          left: Math.round(width * 0.05),
          right: Math.round(width * 0.05),
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 10,
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            flexWrap: 'wrap',
            justifyContent: 'center',
          }}
        >
          <span
            style={{
              backgroundColor: 'rgba(15, 23, 42, 0.72)',
              border: `1.5px solid ${pal.accent}`,
              color: pal.accent,
              fontSize: 12,
              fontWeight: 800,
              letterSpacing: 1.4,
              padding: '4px 12px',
              borderRadius: 999,
              textTransform: 'uppercase',
            }}
          >
            {categoryLabel}
          </span>
          {activeBeat.stat_callout ? (
            <span
              style={{
                backgroundColor: pal.highlight,
                color: '#0f172a',
                fontSize: 13,
                fontWeight: 900,
                padding: '4px 12px',
                borderRadius: 999,
                boxShadow: '0 4px 14px rgba(0,0,0,0.35)',
                transform: `scale(${(0.75 + tagPop * 0.25).toFixed(3)})`,
              }}
            >
              {activeBeat.stat_callout}
            </span>
          ) : null}
        </div>

        {/* Crisp Line Headline Tag synced directly to each spoken line */}
        <div
          style={{
            color: '#ffffff',
            fontSize: width < height ? 26 : 30,
            fontWeight: 900,
            textAlign: 'center',
            letterSpacing: 0.4,
            textShadow: '0 3px 0 rgba(15,23,42,0.85), 0 8px 24px rgba(0,0,0,0.55)',
            transform: `scale(${(0.86 + tagPop * 0.14).toFixed(3)})`,
            lineHeight: 1.15,
            maxWidth: '94%',
          }}
        >
          {activeBeat.headline_tag}
        </div>
      </div>

      {/* Optional LLM-Authored Custom Animated SVG Focal Stage */}
      {activeCustomSvg ? (
        <div
          style={{
            position: 'absolute',
            top: Math.round(height * 0.25),
            left: Math.round(width * 0.08),
            right: Math.round(width * 0.08),
            height: Math.round(height * 0.36),
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            pointerEvents: 'none',
            transform: `scale(${(0.82 + easeOutBack(Math.min(1, framesSinceCut / 10)) * 0.18).toFixed(3)})`,
          }}
        >
          <svg
            viewBox="0 0 400 280"
            width="100%"
            height="100%"
            preserveAspectRatio="xMidYMid meet"
            dangerouslySetInnerHTML={{ __html: activeCustomSvg }}
          />
        </div>
      ) : null}

      {/* Frame-0 High-CTR Hook Banner (first 2.5s of Scene 1 only) */}
      {showHookBanner ? (
        <div
          style={{
            position: 'absolute',
            top: Math.round(height * 0.625),
            left: Math.round(width * 0.07),
            right: Math.round(width * 0.07),
            display: 'flex',
            justifyContent: 'center',
            pointerEvents: 'none',
            opacity: hookOpacity,
            transform: `scale(${(0.7 + hookPop * 0.3).toFixed(3)})`,
          }}
        >
          <div
            style={{
              background: `linear-gradient(135deg, ${pal.accent}, ${pal.secondary})`,
              color: '#0f172a',
              fontSize: 16,
              fontWeight: 900,
              padding: '8px 18px',
              borderRadius: 12,
              boxShadow: '0 8px 24px rgba(0,0,0,0.45)',
              textAlign: 'center',
              letterSpacing: 0.6,
              textTransform: 'uppercase',
            }}
          >
            WAIT FOR IT → {blueprint.hook_banner || title}
          </div>
        </div>
      ) : null}

      {/* Subtle Subscribe CTA End Pill (final 3s of last scene) */}
      {showSubPill ? (
        <div
          style={{
            position: 'absolute',
            top: Math.round(height * 0.64),
            left: Math.round(width * 0.1),
            right: Math.round(width * 0.1),
            display: 'flex',
            justifyContent: 'center',
            pointerEvents: 'none',
            transform: `scale(${(0.6 + subPop * 0.4).toFixed(3)})`,
          }}
        >
          <div
            style={{
              backgroundColor: '#ef4444',
              color: '#ffffff',
              border: '3px solid #ffffff',
              fontSize: 15,
              fontWeight: 900,
              padding: '8px 20px',
              borderRadius: 999,
              boxShadow: '0 8px 24px rgba(0,0,0,0.5)',
              letterSpacing: 0.8,
              textTransform: 'uppercase',
            }}
          >
            ▶ SUBSCRIBE · DAILY EXPLAINERS
          </div>
        </div>
      ) : null}
    </div>
  );
};
