import React, { useEffect, useRef } from 'react';
import { interpolate, spring } from 'remotion';
import rough from 'roughjs';

export interface CutawayStyleTokens {
  bg_hex?: string;
  surface_hex?: string;
  ink_hex?: string;
  accent_hex?: string;
  danger_hex?: string;
  line_boil_fps?: number;
  stroke_width?: number;
  paper_grain?: number;
  drop_shadow_depth?: number;
  spring_stiffness?: number;
  spring_damping?: number;
  style_seed?: number;
}

export interface CutawayDataPoint {
  label: string;
  value: number;
  color_role?: 'muted' | 'danger' | 'accent';
}

export interface CutawayContent {
  headline?: string;
  metric_formula?: string;
  data_points?: CutawayDataPoint[];
  left_title?: string;
  left_body?: string;
  right_title?: string;
  right_body?: string;
  callout_badge?: string;
}

export interface CutawaySpec {
  enabled: boolean;
  skill_id: string;
  archetype:
    | 'papercut_diorama'
    | 'manim_chart_gag'
    | 'diagram_breakdown'
    | 'kinetic_typographic_card'
    | 'split_reality_vs_expectation'
    | 'spotlight_hud_overlay'
    | string;
  display_mode?: 'full_cutaway' | 'hud_overlay' | string;
  enter_transition?: 'whip_pan_left' | 'slide_up_pop' | 'iris_snap' | 'paper_flip' | string;
  exit_transition?: string;
  duration_frames?: number;
  content?: CutawayContent;
  style_tokens?: CutawayStyleTokens;
}

interface CutawayStageProps {
  cutaway: CutawaySpec;
  localFrame: number;
  beatFrames: number;
  fps: number;
  width: number;
  height: number;
}

/**
 * Parametric <CutawayStage/> supporting all 6 visual archetypes driven 100% by
 * auto-discovered skill style_tokens + RoughJS 8fps line boil + Remotion springs.
 */
export const CutawayStage: React.FC<CutawayStageProps> = ({
  cutaway,
  localFrame,
  beatFrames,
  fps,
  width,
  height,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const tokens = cutaway.style_tokens || {};
  const content = cutaway.content || {};
  const bg = tokens.bg_hex || '#0F172A';
  const surface = tokens.surface_hex || '#1E293B';
  const ink = tokens.ink_hex || '#F8FAFC';
  const accent = tokens.accent_hex || '#38BDF8';
  const danger = tokens.danger_hex || '#EF4444';
  const boilFps = tokens.line_boil_fps || 8;
  const strokeW = tokens.stroke_width || 3;
  const seedBase = Number(tokens.style_seed || 17);
  const boilStep = Math.floor((localFrame * boilFps) / Math.max(1, fps));
  const roughSeed = (seedBase + boilStep * 31) % 99991;

  const isOverlay = cutaway.display_mode === 'hud_overlay' || cutaway.archetype === 'spotlight_hud_overlay';
  const enter = spring({
    frame: localFrame,
    fps,
    config: { stiffness: tokens.spring_stiffness || 210, damping: tokens.spring_damping || 19 },
  });
  const exitFrames = 8;
  const exitProg = localFrame > beatFrames - exitFrames ? (localFrame - (beatFrames - exitFrames)) / exitFrames : 0;
  const vis = Math.max(0, Math.min(1, enter * (1 - exitProg)));

  // Transition transform based on enter_transition
  let transformStyle = `scale(${(0.88 + 0.12 * vis).toFixed(3)})`;
  let clipPathStyle: string | undefined;
  if (cutaway.enter_transition === 'whip_pan_left') {
    const tx = interpolate(vis, [0, 1], [width * 0.9, 0]);
    transformStyle = `translateX(${tx.toFixed(1)}px)`;
  } else if (cutaway.enter_transition === 'slide_up_pop') {
    const ty = interpolate(vis, [0, 1], [height * 0.6, 0]);
    transformStyle = `translateY(${ty.toFixed(1)}px) scale(${(0.92 + 0.08 * vis).toFixed(3)})`;
  } else if (cutaway.enter_transition === 'paper_flip') {
    const rx = interpolate(vis, [0, 1], [70, 0]);
    transformStyle = `perspective(900px) rotateY(${rx.toFixed(1)}deg)`;
  } else if (cutaway.enter_transition === 'iris_snap') {
    const pct = interpolate(vis, [0, 1], [8, 120]);
    clipPathStyle = `circle(${pct.toFixed(1)}% at 50% 50%)`;
    transformStyle = 'scale(1)';
  }

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);

    const rc = rough.canvas(canvas);
    const padX = Math.round(width * 0.08);
    const cardW = width - padX * 2;
    const cardY = isOverlay ? Math.round(height * 0.065) : Math.round(height * 0.17);
    const cardH = isOverlay ? Math.round(height * 0.255) : Math.round(height * 0.56);

    if (!isOverlay) {
      // Backdrop fill + subtle papercut/grid motif
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, width, height);
      if (cutaway.archetype === 'manim_chart_gag' || cutaway.archetype === 'diagram_breakdown') {
        ctx.strokeStyle = `${accent}24`;
        ctx.lineWidth = 1;
        for (let x = 0; x < width; x += 36) {
          ctx.beginPath();
          ctx.moveTo(x, 0);
          ctx.lineTo(x, height);
          ctx.stroke();
        }
        for (let y = 0; y < height; y += 36) {
          ctx.beginPath();
          ctx.moveTo(0, y);
          ctx.lineTo(width, y);
          ctx.stroke();
        }
      }
      if (cutaway.archetype === 'papercut_diorama') {
        // Layered diagonal cut-paper strips with hard drop shadows
        ctx.save();
        ctx.shadowColor = 'rgba(0,0,0,0.28)';
        ctx.shadowBlur = Number(tokens.drop_shadow_depth || 10);
        ctx.shadowOffsetY = 8;
        rc.rectangle(-20, height * 0.72, width + 40, height * 0.34, {
          fill: accent,
          fillStyle: 'solid',
          stroke: ink,
          strokeWidth: 3,
          roughness: 2.0,
          seed: roughSeed + 5,
        });
        rc.rectangle(-20, height * 0.80, width + 40, height * 0.26, {
          fill: danger,
          fillStyle: 'solid',
          stroke: ink,
          strokeWidth: 3,
          roughness: 2.0,
          seed: roughSeed + 11,
        });
        ctx.restore();
      }
    }

    // Main hand-inked card frame with RoughJS 8fps line boil
    ctx.save();
    if (cutaway.archetype === 'papercut_diorama') {
      ctx.shadowColor = 'rgba(0,0,0,0.35)';
      ctx.shadowBlur = 14;
      ctx.shadowOffsetY = 9;
    }
    rc.rectangle(padX, cardY, cardW, cardH, {
      fill: isOverlay ? `${bg}E8` : surface,
      fillStyle: 'solid',
      stroke: isOverlay ? accent : ink,
      strokeWidth: strokeW,
      roughness: cutaway.archetype === 'manim_chart_gag' ? 0.9 : 1.7,
      seed: roughSeed,
    });
    ctx.restore();

    const dataPoints = Array.isArray(content.data_points) ? content.data_points : [];
    if (dataPoints.length > 0 && cutaway.archetype !== 'split_reality_vs_expectation' && cutaway.archetype !== 'kinetic_typographic_card') {
      const barTop = isOverlay ? cardY + 136 : cardY + 188;
      const rowGap = isOverlay ? 40 : 68;
      const maxBarW = cardW - 76;
      dataPoints.slice(0, 4).forEach((dp, i) => {
        const y = barTop + i * rowGap;
        const val = Math.max(0, Math.min(100, Number(dp.value || 0)));
        const animW = maxBarW * (val / 100) * Math.min(1, localFrame / 16 + 0.15);
        const col = dp.color_role === 'danger' ? danger : dp.color_role === 'accent' ? accent : '#94A3B8';

        ctx.fillStyle = ink;
        ctx.font = `800 ${isOverlay ? 14 : 18}px "Inter", "Noto Sans Devanagari", "Noto Sans", sans-serif`;
        ctx.textAlign = 'left';
        ctx.fillText(String(dp.label || '').toUpperCase(), padX + 38, y - 8);
        ctx.textAlign = 'right';
        ctx.fillText(`${Math.round(val)}%`, padX + cardW - 38, y - 8);

        rc.rectangle(padX + 38, y, maxBarW, isOverlay ? 16 : 26, {
          fill: `${ink}18`,
          fillStyle: 'solid',
          stroke: ink,
          strokeWidth: 2,
          roughness: 1.1,
          seed: roughSeed + i * 7,
        });
        if (animW > 4) {
          rc.rectangle(padX + 38, y, animW, isOverlay ? 16 : 26, {
            fill: col,
            fillStyle: 'solid',
            stroke: ink,
            strokeWidth: 2,
            roughness: 1.3,
            seed: roughSeed + i * 13 + 3,
          });
        }
      });
    }

    if (cutaway.archetype === 'split_reality_vs_expectation') {
      const midX = width / 2;
      rc.line(midX, cardY + 92, midX, cardY + cardH - 36, {
        stroke: accent,
        strokeWidth: 3.5,
        roughness: 1.6,
        seed: roughSeed + 23,
      });
      rc.rectangle(padX + 22, cardY + 108, cardW / 2 - 36, cardH - 150, {
        fill: `${accent}22`,
        fillStyle: 'solid',
        stroke: accent,
        strokeWidth: 2.5,
        roughness: 1.4,
        seed: roughSeed + 29,
      });
      rc.rectangle(midX + 14, cardY + 108, cardW / 2 - 36, cardH - 150, {
        fill: `${danger}22`,
        fillStyle: 'solid',
        stroke: danger,
        strokeWidth: 2.5,
        roughness: 1.4,
        seed: roughSeed + 37,
      });
    }

    if (cutaway.archetype === 'diagram_breakdown') {
      // Parabolic gravity curve + arrow vector inside bottom of card
      const gx0 = padX + 54;
      const gy0 = cardY + cardH - 54;
      const pts: [number, number][] = [];
      for (let s = 0; s <= 12; s++) {
        const p = s / 12;
        const x = gx0 + p * (cardW - 108);
        const y = gy0 - Math.sin(p * Math.PI) * 76 * Math.min(1, localFrame / 18 + 0.1);
        pts.push([x, y]);
      }
      rc.curve(pts, { stroke: accent, strokeWidth: 4, roughness: 1.2, seed: roughSeed + 41 });
    }
  }, [cutaway, localFrame, roughSeed, width, height, bg, surface, ink, accent, danger, strokeW, isOverlay, content, tokens]);

  const padX = Math.round(width * 0.08);
  const cardY = isOverlay ? Math.round(height * 0.065) : Math.round(height * 0.17);
  const cardH = isOverlay ? Math.round(height * 0.255) : Math.round(height * 0.56);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        opacity: vis,
        transform: transformStyle,
        clipPath: clipPathStyle,
        fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif",
      }}
    >
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />

      {/* Skill attribution pill + Headline + Formula */}
      <div
        style={{
          position: 'absolute',
          top: cardY + 20,
          left: padX + 24,
          right: padX + 24,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: 8,
        }}
      >
        <div
          style={{
            backgroundColor: accent,
            color: '#0F172A',
            fontSize: 11,
            fontWeight: 900,
            padding: '3px 10px',
            borderRadius: 999,
            border: `2px solid ${ink}`,
            letterSpacing: 1,
            textTransform: 'uppercase',
          }}
        >
          {String(cutaway.archetype || '').replace(/_/g, ' ')} · {cutaway.skill_id}
        </div>
        <div
          style={{
            color: ink,
            fontSize: isOverlay ? 22 : cutaway.archetype === 'kinetic_typographic_card' ? 38 : 30,
            fontWeight: 900,
            lineHeight: 1.08,
            textTransform: 'uppercase',
          }}
        >
          {content.headline || 'REALITY CHECK'}
        </div>
        {content.metric_formula ? (
          <div
            style={{
              color: danger,
              fontSize: isOverlay ? 16 : 22,
              fontWeight: 900,
              fontFamily: 'monospace',
              backgroundColor: `${danger}18`,
              border: `2px solid ${danger}`,
              borderRadius: 8,
              padding: '4px 12px',
            }}
          >
            {content.metric_formula}
          </div>
        ) : null}
      </div>

      {/* Split Reality vs Expectation labels */}
      {cutaway.archetype === 'split_reality_vs_expectation' ? (
        <div
          style={{
            position: 'absolute',
            top: cardY + 130,
            left: padX + 28,
            right: padX + 28,
            display: 'flex',
            justifyContent: 'space-between',
            gap: 24,
            color: ink,
            textAlign: 'center',
          }}
        >
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 18, fontWeight: 900, color: accent }}>{content.left_title || 'EXPECTATION'}</div>
            <div style={{ fontSize: 15, marginTop: 14, lineHeight: 1.35 }}>{content.left_body || 'Smooth and effortless'}</div>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 18, fontWeight: 900, color: danger }}>{content.right_title || 'REALITY'}</div>
            <div style={{ fontSize: 15, marginTop: 14, lineHeight: 1.35 }}>{content.right_body || 'Total physics chaos'}</div>
          </div>
        </div>
      ) : null}

      {/* Bottom Callout Badge */}
      {content.callout_badge ? (
        <div
          style={{
            position: 'absolute',
            top: cardY + cardH - (isOverlay ? 24 : 34),
            left: 0,
            right: 0,
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              backgroundColor: '#FDE047',
              color: '#0F172A',
              border: '3px solid #0F172A',
              borderRadius: 10,
              padding: '5px 18px',
              fontSize: 18,
              fontWeight: 900,
              transform: 'rotate(-2deg)',
              boxShadow: '3px 4px 0 #0F172A',
            }}
          >
            {content.callout_badge}
          </div>
        </div>
      ) : null}
    </div>
  );
};
