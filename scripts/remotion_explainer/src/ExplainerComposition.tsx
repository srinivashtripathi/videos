import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeScene } from './ThreeScene';

export interface ExplainerProps {
  sceneId: string;
  title: string;
  categoryLabel: string;
  rigType: string;
  keyLabels: string[];
  cameraAngle: string;
  lensMm: number;
}

export const ExplainerComposition: React.FC<ExplainerProps> = ({
  title,
  categoryLabel,
  rigType,
  keyLabels,
  cameraAngle,
  lensMm,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();

  const titleEnter = spring({ frame, fps, config: { damping: 14, stiffness: 120 } });
  const labelEnter = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 15, stiffness: 110 } });
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));

  return (
    <AbsoluteFill style={{ backgroundColor: '#0b101b', fontFamily: 'DejaVu Sans, Arial, sans-serif' }}>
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

      {/* Subtle cinema vignette */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background: 'radial-gradient(circle at 50% 45%, rgba(0,0,0,0) 52%, rgba(4,8,18,0.62) 100%)',
        }}
      />

      {/* Top-left Category & Scene Title Overlay (video-talkcraft / Vox style) */}
      <div
        style={{
          position: 'absolute',
          top: Math.round(height * 0.055),
          left: Math.round(width * 0.045),
          right: Math.round(width * 0.045),
          transform: `translateY(${interpolate(titleEnter, [0, 1], [-18, 0])}px)`,
          opacity: titleEnter,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
        }}
      >
        <div
          style={{
            alignSelf: 'flex-start',
            backgroundColor: 'rgba(56, 189, 248, 0.16)',
            border: '1px solid rgba(56, 189, 248, 0.55)',
            color: '#7dd3fc',
            padding: '5px 14px',
            borderRadius: 6,
            fontSize: Math.round(width * 0.014),
            fontWeight: 700,
            letterSpacing: 1.4,
            textTransform: 'uppercase',
          }}
        >
          {categoryLabel}
        </div>
        <div
          style={{
            color: '#f8fafc',
            fontSize: Math.round(width * 0.026),
            fontWeight: 700,
            textShadow: '0 2px 14px rgba(0,0,0,0.75)',
            maxWidth: '75%',
            lineHeight: 1.2,
          }}
        >
          {title}
        </div>
      </div>

      {/* Animated 3D Callout Badges from narration */}
      <div
        style={{
          position: 'absolute',
          bottom: Math.round(height * 0.11),
          left: Math.round(width * 0.045),
          display: 'flex',
          gap: 14,
          flexWrap: 'wrap',
          transform: `translateY(${interpolate(labelEnter, [0, 1], [16, 0])}px)`,
          opacity: labelEnter,
        }}
      >
        {(keyLabels || []).slice(0, 2).map((lbl, idx) => (
          <div
            key={idx}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              backgroundColor: 'rgba(15, 23, 42, 0.82)',
              border: '1px solid rgba(251, 191, 36, 0.55)',
              color: '#fef3c7',
              padding: '8px 14px',
              borderRadius: 8,
              fontSize: Math.round(width * 0.015),
              fontWeight: 600,
              boxShadow: '0 4px 16px rgba(0,0,0,0.45)',
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: '50%',
                backgroundColor: idx === 0 ? '#22c55e' : '#f59e0b',
                display: 'inline-block',
              }}
            />
            {lbl}
          </div>
        ))}
      </div>

      {/* Thin bottom progress bar */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          height: 4,
          width: `${Math.round(progress * 1000) / 10}%`,
          backgroundColor: '#38bdf8',
        }}
      />
    </AbsoluteFill>
  );
};
