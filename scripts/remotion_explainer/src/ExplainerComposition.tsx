import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeScene } from './ThreeScene';
import { DiagramOverlay } from './DiagramOverlay';
import { CartoonStickmanScene } from './CartoonStickmanScene';
import { DynamicExplainerScene } from './DynamicExplainerScene';
import { VisualBlueprint } from './dynamicVisuals';
import { DailyComedyScene } from './DailyComedyScene';
import { ThreeDailyStage } from './ThreeDailyStage';
import { RicoCameraStage } from './RicoCameraStage';
import { FableCutawayStage } from './FableCutawayStage';
import { MechanismScene, MechanismSpec } from './MechanismScene';
import { ComedyBlueprint } from './dailyComedyRooms';

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface CitationItem {
  claim?: string;
  source?: string;
  date_or_metric?: string;
}

export interface ExplainerProps {
  sceneId: string;
  title: string;
  categoryLabel: string;
  rigType: string;
  keyLabels: string[];
  cameraAngle: string;
  lensMm: number;
  narration?: string;
  citations?: CitationItem[];
  words?: WordTiming[];
  aspectRatio?: string;
  customSvg?: string;
  visualBlueprint?: VisualBlueprint | null;
  comedyBlueprint?: ComedyBlueprint | null;
  fableCutaway?: { mode: string; title: string; principle: string; labels: string[]; simplified_note?: string } | null;
  mechanism?: MechanismSpec | null;
  physicsFrames?: any[] | null;
  physicsEvents?: any[] | null;
  prosodyFrames?: any[] | null;
  lipsyncTracks?: Record<string, Array<{ frame: number; shape: string; open?: number }>> | null;
  skillTokens?: Record<string, any> | null;
  styleProfile?: string;
  rendererBackend?: string;
  burnCaptions?: boolean;
  showSubscribePill?: boolean;
  watermarkText?: string;
  castRegistry?: Record<string, any> | null;
  force2d?: boolean;
  isFinalScene?: boolean;
  lang?: string;
}

function buildActiveWordWindow(
  words: WordTiming[],
  narration: string,
  currentTimeSec: number,
  totalDurSec: number,
  chunkSize = 4,
): { items: Array<{ text: string; active: boolean }> } {
  let list: WordTiming[] = Array.isArray(words) ? words.filter((w) => w && w.word) : [];
  if (list.length === 0 && narration.trim()) {
    const tokens = narration.trim().split(/\s+/);
    const step = Math.max(0.15, totalDurSec / Math.max(1, tokens.length));
    list = tokens.map((word, idx) => ({
      word,
      start: idx * step,
      end: (idx + 1) * step,
    }));
  }
  if (list.length === 0) {
    return { items: [] };
  }

  let activeIdx = list.findIndex((w) => currentTimeSec >= w.start && currentTimeSec <= w.end);
  if (activeIdx === -1) {
    // Pick last word that already started, or first word if before start
    for (let i = list.length - 1; i >= 0; i--) {
      if (currentTimeSec >= list[i].start) {
        activeIdx = i;
        break;
      }
    }
    if (activeIdx === -1) activeIdx = 0;
  }

  const chunkStart = Math.floor(activeIdx / chunkSize) * chunkSize;
  const slice = list.slice(chunkStart, chunkStart + chunkSize);
  return {
    items: slice.map((w, idx) => ({
      text: w.word,
      active: chunkStart + idx === activeIdx,
    })),
  };
}

export const ExplainerComposition: React.FC<ExplainerProps> = ({
  title,
  categoryLabel,
  rigType,
  keyLabels,
  cameraAngle,
  lensMm,
  narration = '',
  citations = [],
  words = [],
  customSvg = '',
  visualBlueprint = null,
  comedyBlueprint = null,
  fableCutaway = null,
  mechanism = null,
  physicsFrames = null,
  physicsEvents = null,
  prosodyFrames = null,
  lipsyncTracks = null,
  skillTokens = null,
  styleProfile = '',
  rendererBackend = '',
  burnCaptions = false,
  showSubscribePill = false,
  watermarkText = '@sri1994-x5r',
  castRegistry = null,
  force2d = false,
  isFinalScene = false,
  lang = 'en',
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();

  const isPortrait = height > width;
  const currentTimeSec = frame / fps;
  const totalDurSec = durationInFrames / fps;

  const titleEnter = spring({ frame, fps, config: { damping: 14, stiffness: 120 } });
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));

  const primaryCitation = Array.isArray(citations) && citations.length > 0 ? citations[0] : {};
  const metricBadge = String(primaryCitation?.date_or_metric || '').trim();
  const sourceBadge = String(primaryCitation?.source || '').trim();
  const captionWindow = buildActiveWordWindow(words, narration, currentTimeSec, totalDurSec);

  const pillFont = isPortrait ? 13 : 15;
  const titleFont = isPortrait ? 23 : 28;
  const captionFont = isPortrait ? 24 : 26;

  // Millbrook 2D Animated Physics Cross-Section Cutaway renderer
  const resolvedStyle = String(styleProfile || (comedyBlueprint as any)?.style_profile || '');
  const resolvedBackend = String(rendererBackend || (comedyBlueprint as any)?.renderer_backend || '');
  // Mechanics-of-everything: deterministic Canvas2D mechanism motion graphics
  if (resolvedStyle === 'mechanism_motion' || resolvedBackend === 'remotion_mechanism' || mechanism) {
    const spec: MechanismSpec = mechanism || {
      rig: rigType || 'gear_train',
      role: 'motion',
      title,
      category_label: categoryLabel,
      parts: [],
      callouts: [],
    };
    return (
      <AbsoluteFill style={{ backgroundColor: '#0d1117', fontFamily: "'Inter', 'Noto Sans', sans-serif" }}>
        <MechanismScene
          spec={spec}
          words={words}
          narration={narration}
          watermarkText={watermarkText}
          frame={frame}
          fps={fps}
          durationInFrames={durationInFrames}
          width={width}
          height={height}
        />
      </AbsoluteFill>
    );
  }
  if (resolvedStyle === 'fable_cutaway_2d' || resolvedBackend === 'fable_cutaway_2d' || fableCutaway) {
    return (
      <AbsoluteFill style={{ backgroundColor: '#F5EBD0', fontFamily: "'Inter', 'Noto Sans', sans-serif" }}>
        <FableCutawayStage
          mode={fableCutaway?.mode || 'thermal_transfer'}
          title={fableCutaway?.title || title}
          principle={fableCutaway?.principle || narration}
          labels={fableCutaway?.labels || []}
          simplifiedNote={fableCutaway?.simplified_note}
          watermarkText={watermarkText}
          frame={frame}
          fps={fps}
          durationInFrames={durationInFrames}
          width={width}
          height={height}
        />
      </AbsoluteFill>
    );
  }

  // Primary path: Authentic 95% Rico 2.5D hand-inked puppet comedy engine (clean-screen defaults!)
  if (resolvedStyle === 'rico_authentic_25d' || resolvedBackend === 'rico_25d_puppet') {
    if (!comedyBlueprint || !Array.isArray(comedyBlueprint.beats) || comedyBlueprint.beats.length === 0) {
      throw new Error('rico_authentic_25d requested with empty comedyBlueprint.beats — refusing silent white-void fallback.');
    }
    return (
      <AbsoluteFill style={{ backgroundColor: '#9B9E89', fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif" }}>
        <RicoCameraStage
          title={title}
          blueprint={comedyBlueprint}
          words={words}
          frame={frame}
          fps={fps}
          durationInFrames={durationInFrames}
          width={width}
          height={height}
          physicsEvents={physicsEvents || undefined}
          prosodyFrames={prosodyFrames || undefined}
          lipsyncTracks={lipsyncTracks}
          burnCaptions={Boolean(burnCaptions)}
          showSubscribePill={Boolean(showSubscribePill)}
          watermarkText={watermarkText}
          castRegistry={castRegistry}
          isFinalScene={Boolean(isFinalScene || comedyBlueprint.is_last_scene)}
          lang={String(lang || comedyBlueprint.lang || 'en')}
        />
      </AbsoluteFill>
    );
  }

  // Secondary path for legacy Rico-style 3D cel-shaded stickman comedy (Three.js + SwiftShader WebGL)
  if (comedyBlueprint && Array.isArray(comedyBlueprint.beats) && comedyBlueprint.beats.length > 0) {
    const ricoWindow = buildActiveWordWindow(words, narration, currentTimeSec, totalDurSec, 2);
    const resolvedFinal = Boolean(isFinalScene || comedyBlueprint.is_last_scene);
    const resolvedLang = String(lang || comedyBlueprint.lang || 'en');
    return (
      <AbsoluteFill style={{ backgroundColor: '#2B3A55', fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif" }}>
        {force2d ? (
          <DailyComedyScene
            title={title}
            blueprint={comedyBlueprint}
            words={words}
            frame={frame}
            fps={fps}
            durationInFrames={durationInFrames}
            width={width}
            height={height}
            physicsFrames={physicsFrames || undefined}
            physicsEvents={physicsEvents || undefined}
            prosodyFrames={prosodyFrames || undefined}
            skillTokens={skillTokens || comedyBlueprint.skill_tokens || undefined}
          />
        ) : (
          <ThreeDailyStage
            title={title}
            blueprint={comedyBlueprint}
            words={words}
            frame={frame}
            fps={fps}
            durationInFrames={durationInFrames}
            width={width}
            height={height}
            physicsFrames={physicsFrames || undefined}
            physicsEvents={physicsEvents || undefined}
            prosodyFrames={prosodyFrames || undefined}
            isFinalScene={resolvedFinal}
            lang={resolvedLang}
          />
        )}

        {ricoWindow.items.length > 0 ? (
          <div
            style={{
              position: 'absolute',
              bottom: isPortrait ? '14.5%' : '9%',
              left: '5%',
              right: '5%',
              display: 'flex',
              flexWrap: 'nowrap',
              justifyContent: 'center',
              alignItems: 'center',
              gap: '0 14px',
              zIndex: 15,
            }}
          >
            {ricoWindow.items.map((item, idx) => (
              <span
                key={idx}
                style={{
                  fontSize: isPortrait ? 38 : 42,
                  fontWeight: 900,
                  lineHeight: 1.08,
                  letterSpacing: 0.4,
                  color: item.active ? '#FFE135' : '#FFFFFF',
                  WebkitTextStroke: '3px #0E1016',
                  paintOrder: 'stroke fill',
                  textShadow: '0 4px 0 #0E1016',
                  transform: item.active ? 'scale(1.12)' : 'scale(1)',
                  display: 'inline-block',
                }}
              >
                {item.text}
              </span>
            ))}
          </div>
        ) : null}
      </AbsoluteFill>
    );
  }

  // Primary path: LLM / deterministic line-by-line dynamic explainer worlds
  if (visualBlueprint && Array.isArray(visualBlueprint.beats) && visualBlueprint.beats.length > 0) {
    return (
      <AbsoluteFill style={{ backgroundColor: visualBlueprint.palette?.bgTop || '#080d24', fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif" }}>
        <DynamicExplainerScene
          title={title}
          categoryLabel={categoryLabel}
          blueprint={visualBlueprint}
          frame={frame}
          fps={fps}
          durationInFrames={durationInFrames}
          width={width}
          height={height}
          customSvg={customSvg}
        />

        {/* High-CTR word-by-word kinetic captions (active word pop + bright yellow highlight) */}
        {captionWindow.items.length > 0 ? (
          <div
            style={{
              position: 'absolute',
              bottom: isPortrait ? Math.round(height * 0.14) : Math.round(height * 0.1),
              left: Math.round(width * 0.05),
              right: Math.round(width * 0.05),
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              gap: '4px 14px',
            }}
          >
            {captionWindow.items.map((item, idx) => (
              <span
                key={idx}
                style={{
                  fontSize: isPortrait ? 28 : 30,
                  fontWeight: 900,
                  lineHeight: 1.15,
                  color: item.active ? '#fde047' : '#ffffff',
                  WebkitTextStroke: '2px #0f172a',
                  paintOrder: 'stroke fill',
                  textShadow: '0 3px 0 #0f172a, 0 6px 16px rgba(0,0,0,0.65)',
                  transform: item.active ? 'scale(1.07)' : 'scale(1)',
                  display: 'inline-block',
                }}
              >
                {item.text}
              </span>
            ))}
          </div>
        ) : null}
      </AbsoluteFill>
    );
  }

  const isStickmanCartoon = String(rigType || '').startsWith('stickman_');
  if (isStickmanCartoon) {
    return (
      <AbsoluteFill style={{ backgroundColor: '#cbe7f7', fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif" }}>
        <CartoonStickmanScene
          rigType={rigType}
          title={title}
          keyLabels={keyLabels || []}
          metricBadge={metricBadge}
          cameraAngle={cameraAngle}
          lensMm={lensMm}
          narration={narration}
          words={words}
          frame={frame}
          fps={fps}
          durationInFrames={durationInFrames}
          width={width}
          height={height}
        />

        {/* Clean cartoon-outlined kinetic captions (no dark HUD box blocking the art) */}
        {captionWindow.items.length > 0 ? (
          <div
            style={{
              position: 'absolute',
              bottom: isPortrait ? Math.round(height * 0.14) : Math.round(height * 0.1),
              left: Math.round(width * 0.05),
              right: Math.round(width * 0.05),
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              gap: '4px 10px',
            }}
          >
            {captionWindow.items.map((item, idx) => (
              <span
                key={idx}
                style={{
                  fontSize: isPortrait ? 28 : 30,
                  fontWeight: 900,
                  lineHeight: 1.15,
                  color: item.active ? '#fde047' : '#ffffff',
                  WebkitTextStroke: '2px #0f0f0f',
                  paintOrder: 'stroke fill',
                  textShadow: '0 3px 0 #0f0f0f, 0 5px 12px rgba(0,0,0,0.4)',
                  transform: item.active ? 'scale(1.08)' : 'scale(1)',
                }}
              >
                {item.text}
              </span>
            ))}
          </div>
        ) : null}
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill style={{ backgroundColor: '#0b101b', fontFamily: "'Inter', 'Noto Sans Devanagari', 'Noto Sans', sans-serif" }}>
      <ThreeScene
        rigType={rigType}
        cameraAngle={cameraAngle}
        lensMm={lensMm}
        frame={frame}
        fps={fps}
        durationInFrames={durationInFrames}
        width={width}
        height={height}
      />

      {/* Cinema vignette */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background: 'radial-gradient(circle at 50% 44%, rgba(0,0,0,0) 46%, rgba(4,8,18,0.68) 100%)',
        }}
      />

      {/* Top Safe Zone: Category, Verified Metric Badge, and Scene Headline */}
      <div
        style={{
          position: 'absolute',
          top: isPortrait ? Math.round(height * 0.055) : Math.round(height * 0.05),
          left: Math.round(width * 0.05),
          right: Math.round(width * 0.05),
          transform: `translateY(${interpolate(titleEnter, [0, 1], [-18, 0])}px)`,
          opacity: titleEnter,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <div
            style={{
              backgroundColor: 'rgba(56, 189, 248, 0.2)',
              border: '1px solid rgba(56, 189, 248, 0.65)',
              color: '#7dd3fc',
              padding: '4px 12px',
              borderRadius: 6,
              fontSize: pillFont,
              fontWeight: 700,
              letterSpacing: 1.2,
              textTransform: 'uppercase',
            }}
          >
            {categoryLabel}
          </div>
          {metricBadge ? (
            <div
              style={{
                backgroundColor: 'rgba(251, 191, 36, 0.18)',
                border: '1px solid rgba(251, 191, 36, 0.68)',
                color: '#fde68a',
                padding: '4px 12px',
                borderRadius: 6,
                fontSize: pillFont,
                fontWeight: 700,
              }}
            >
              {metricBadge}
            </div>
          ) : null}
        </div>
        <div
          style={{
            color: '#f8fafc',
            fontSize: titleFont,
            fontWeight: 800,
            textShadow: '0 2px 16px rgba(0,0,0,0.85)',
            lineHeight: 1.2,
          }}
        >
          {title}
        </div>
      </div>

      {/* Center Stage: Script-matched SVG Explainer Diagram */}
      <DiagramOverlay
        rigType={rigType}
        keyLabels={keyLabels || []}
        metricBadge={metricBadge}
        customSvg={customSvg}
        frame={frame}
        fps={fps}
        width={width}
        height={height}
      />

      {/* Lower-Middle Safe Zone: Active Word-by-Word Kinetic Captions */}
      {captionWindow.items.length > 0 ? (
        <div
          style={{
            position: 'absolute',
            bottom: isPortrait ? Math.round(height * 0.13) : Math.round(height * 0.12),
            left: Math.round(width * 0.06),
            right: Math.round(width * 0.06),
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              backgroundColor: 'rgba(8, 13, 26, 0.86)',
              border: '1px solid rgba(148, 163, 184, 0.35)',
              borderRadius: 12,
              padding: '10px 16px',
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'center',
              gap: '6px 10px',
              boxShadow: '0 8px 24px rgba(0,0,0,0.55)',
            }}
          >
            {captionWindow.items.map((item, idx) => (
              <span
                key={idx}
                style={{
                  fontSize: captionFont,
                  fontWeight: 800,
                  lineHeight: 1.22,
                  color: item.active ? '#fbbf24' : '#f8fafc',
                  transform: item.active ? 'scale(1.06)' : 'scale(1)',
                  textShadow: item.active ? '0 0 12px rgba(251, 191, 36, 0.55)' : 'none',
                }}
              >
                {item.text}
              </span>
            ))}
          </div>
        </div>
      ) : null}

      {/* Bottom Verified Source Attribution */}
      {sourceBadge ? (
        <div
          style={{
            position: 'absolute',
            bottom: Math.round(height * 0.045),
            left: Math.round(width * 0.05),
            right: Math.round(width * 0.05),
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              backgroundColor: 'rgba(15, 23, 42, 0.8)',
              border: '1px solid rgba(56, 189, 248, 0.35)',
              color: '#cbd5e1',
              padding: '4px 12px',
              borderRadius: 6,
              fontSize: 11,
              fontWeight: 600,
              letterSpacing: 0.4,
            }}
          >
            SOURCE: {sourceBadge}
          </div>
        </div>
      ) : null}

      {/* Bottom Progress Bar */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          height: 5,
          width: `${Math.round(progress * 1000) / 10}%`,
          backgroundColor: '#38bdf8',
        }}
      />
    </AbsoluteFill>
  );
};
