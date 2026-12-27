import React from 'react';
import { interpolate, spring } from 'remotion';

interface DiagramOverlayProps {
  rigType: string;
  keyLabels: string[];
  metricBadge: string;
  frame: number;
  fps: number;
  width: number;
  height: number;
}

export const DiagramOverlay: React.FC<DiagramOverlayProps> = ({
  rigType,
  keyLabels,
  metricBadge,
  frame,
  fps,
  width,
  height,
}) => {
  const enter = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 14, stiffness: 100 } });
  const t = frame / fps;
  const pulse = 0.65 + 0.35 * Math.sin(t * 3.2);
  const dashOffset = -(frame * 2.2) % 40;
  const rotDeg = (frame * 3.0) % 360;

  const isPortrait = height > width;
  const boxTop = isPortrait ? Math.round(height * 0.25) : Math.round(height * 0.22);
  const boxHeight = isPortrait ? Math.round(height * 0.38) : Math.round(height * 0.54);
  const primaryLabel = (keyLabels[0] || 'KEY MECHANISM').slice(0, 28);
  const secondaryLabel = (keyLabels[1] || metricBadge || 'VERIFIED DATA').slice(0, 28);

  return (
    <div
      style={{
        position: 'absolute',
        top: boxTop,
        left: Math.round(width * 0.05),
        right: Math.round(width * 0.05),
        height: boxHeight,
        pointerEvents: 'none',
        opacity: interpolate(enter, [0, 1], [0, 0.96]),
        transform: `scale(${interpolate(enter, [0, 1], [0.94, 1])})`,
      }}
    >
      <svg
        viewBox="0 0 400 280"
        width="100%"
        height="100%"
        preserveAspectRatio="xMidYMid meet"
        style={{ overflow: 'visible' }}
      >
        <defs>
          <marker id="arrowCyan" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L0,6 L7,3 z" fill="#38bdf8" />
          </marker>
          <marker id="arrowGold" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L0,6 L7,3 z" fill="#fbbf24" />
          </marker>
          <filter id="glow">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Subtle technical HUD frame */}
        <rect
          x="8"
          y="8"
          width="384"
          height="264"
          rx="14"
          fill="rgba(8, 13, 26, 0.24)"
          stroke="rgba(56, 189, 248, 0.28)"
          strokeWidth="1.2"
        />

        {rigType === 'helicopter_lift' && (
          <g>
            {/* Airfoil / rotor disc */}
            <ellipse
              cx="200"
              cy="126"
              rx="118"
              ry="20"
              fill="rgba(56, 189, 248, 0.14)"
              stroke="#38bdf8"
              strokeWidth="2"
              strokeDasharray="10 6"
              strokeDashoffset={dashOffset}
            />
            {/* Upward lift vector */}
            <line
              x1="200"
              y1="120"
              x2="200"
              y2="46"
              stroke="#38bdf8"
              strokeWidth="3.5"
              markerEnd="url(#arrowCyan)"
              filter="url(#glow)"
            />
            <text x="212" y="64" fill="#7dd3fc" fontSize="13" fontWeight="700">
              LIFT ↑
            </text>
            {/* Downwash / weight */}
            <line
              x1="200"
              y1="142"
              x2="200"
              y2="216"
              stroke="#fbbf24"
              strokeWidth="3"
              markerEnd="url(#arrowGold)"
            />
            <text x="212" y="208" fill="#fde68a" fontSize="12" fontWeight="700">
              DOWNWASH / WEIGHT ↓
            </text>
            {/* Anti-torque tail vector */}
            <path
              d="M 308 175 A 30 30 0 1 1 325 148"
              fill="none"
              stroke="#22c55e"
              strokeWidth="2.5"
              markerEnd="url(#arrowCyan)"
            />
            <text x="275" y="226" fill="#86efac" fontSize="11" fontWeight="700">
              ANTI-TORQUE
            </text>
          </g>
        )}

        {rigType === 'planetary_orbit' && (
          <g>
            {/* Concentric orbits */}
            <ellipse
              cx="200"
              cy="140"
              rx="132"
              ry="74"
              fill="none"
              stroke="rgba(56, 189, 248, 0.45)"
              strokeWidth="1.8"
              strokeDasharray="8 6"
              strokeDashoffset={dashOffset}
            />
            <ellipse
              cx="200"
              cy="140"
              rx="82"
              ry="44"
              fill="none"
              stroke="rgba(251, 191, 36, 0.38)"
              strokeWidth="1.4"
            />
            {/* Central star */}
            <circle cx="200" cy="140" r={18 + pulse * 3} fill="rgba(251, 191, 36, 0.25)" />
            <circle cx="200" cy="140" r="14" fill="#fbbf24" filter="url(#glow)" />
            {/* Orbiting body + velocity vector */}
            {(() => {
              const ang = t * 1.1;
              const px = 200 + Math.cos(ang) * 132;
              const py = 140 + Math.sin(ang) * 74;
              const vx = px - Math.sin(ang) * 42;
              const vy = py + Math.cos(ang) * 24;
              return (
                <g>
                  <line x1={px} y1={py} x2={200} y2={140} stroke="rgba(251, 191, 36, 0.65)" strokeWidth="1.5" strokeDasharray="4 4" />
                  <line x1={px} y1={py} x2={vx} y2={vy} stroke="#38bdf8" strokeWidth="2.5" markerEnd="url(#arrowCyan)" />
                  <circle cx={px} cy={py} r="10" fill="#38bdf8" stroke="#f8fafc" strokeWidth="2" />
                </g>
              );
            })()}
          </g>
        )}

        {rigType === 'mechanical_gears' && (
          <g>
            <g transform={`translate(154, 140) rotate(${rotDeg})`}>
              <circle cx="0" cy="0" r="46" fill="rgba(56, 189, 248, 0.14)" stroke="#38bdf8" strokeWidth="3" strokeDasharray="10 6" />
              <circle cx="0" cy="0" r="16" fill="#0f172a" stroke="#7dd3fc" strokeWidth="2.5" />
            </g>
            <g transform={`translate(248, 140) rotate(${-rotDeg * 1.35})`}>
              <circle cx="0" cy="0" r="34" fill="rgba(251, 191, 36, 0.14)" stroke="#fbbf24" strokeWidth="3" strokeDasharray="8 5" />
              <circle cx="0" cy="0" r="11" fill="#0f172a" stroke="#fde68a" strokeWidth="2.5" />
            </g>
            <text x="128" y="210" fill="#7dd3fc" fontSize="12" fontWeight="700">
              DRIVE TORQUE ↻
            </text>
            <text x="220" y="210" fill="#fde68a" fontSize="12" fontWeight="700">
              OUTPUT RATIO ↺
            </text>
          </g>
        )}

        {rigType === 'ancient_monument' && (
          <g>
            {/* Stepped monument elevation + measurement lines */}
            <polygon
              points="100,205 200,72 300,205"
              fill="rgba(251, 191, 36, 0.14)"
              stroke="#fbbf24"
              strokeWidth="2.4"
            />
            <line x1="200" y1="72" x2="200" y2="205" stroke="#38bdf8" strokeWidth="1.8" strokeDasharray="6 4" />
            <line x1="92" y1="218" x2="308" y2="218" stroke="#7dd3fc" strokeWidth="1.6" />
            <path d="M 135 205 A 35 35 0 0 0 124 176" fill="none" stroke="#22c55e" strokeWidth="2" />
            <text x="140" y="190" fill="#86efac" fontSize="12" fontWeight="700">
              GEOMETRY
            </text>
            <text x="208" y="140" fill="#7dd3fc" fontSize="12" fontWeight="700">
              AXIS
            </text>
          </g>
        )}

        {(rigType === 'science_atom_wave' || rigType === 'geopolitical_globe' || !['helicopter_lift', 'planetary_orbit', 'mechanical_gears', 'ancient_monument'].includes(rigType)) && (
          <g>
            {rigType === 'geopolitical_globe' ? (
              <g>
                <circle cx="200" cy="140" r="76" fill="rgba(56, 189, 248, 0.08)" stroke="#38bdf8" strokeWidth="2" />
                <ellipse cx="200" cy="140" rx="76" ry="28" fill="none" stroke="rgba(125, 211, 252, 0.45)" strokeWidth="1.3" />
                <ellipse cx="200" cy="140" rx="30" ry="76" fill="none" stroke="rgba(125, 211, 252, 0.45)" strokeWidth="1.3" />
                <path
                  d="M 150 132 Q 200 76 254 128"
                  fill="none"
                  stroke="#fbbf24"
                  strokeWidth="2.5"
                  strokeDasharray="7 5"
                  strokeDashoffset={dashOffset}
                  markerEnd="url(#arrowGold)"
                />
                <circle cx="150" cy="132" r={5 + pulse * 2} fill="#38bdf8" />
                <circle cx="254" cy="128" r={5 + pulse * 2} fill="#fbbf24" />
              </g>
            ) : (
              <g>
                {/* Wave + Energy/Atomic schematic */}
                <path
                  d={Array.from({ length: 28 }, (_, i) => {
                    const x = 64 + i * 10;
                    const y = 148 + Math.sin(i * 0.45 - t * 4.5) * 34;
                    return `${i === 0 ? 'M' : 'L'} ${x} ${y.toFixed(1)}`;
                  }).join(' ')}
                  fill="none"
                  stroke="#38bdf8"
                  strokeWidth="3"
                  filter="url(#glow)"
                />
                <path
                  d={Array.from({ length: 28 }, (_, i) => {
                    const x = 64 + i * 10;
                    const y = 148 + Math.cos(i * 0.45 + t * 3.5) * 20;
                    return `${i === 0 ? 'M' : 'L'} ${x} ${y.toFixed(1)}`;
                  }).join(' ')}
                  fill="none"
                  stroke="rgba(251, 191, 36, 0.78)"
                  strokeWidth="2"
                  strokeDasharray="6 4"
                />
                <circle cx="200" cy="148" r={10 + pulse * 3} fill="rgba(56, 189, 248, 0.3)" stroke="#7dd3fc" strokeWidth="2" />
              </g>
            )}
          </g>
        )}

      </svg>

      {/* Auto-sizing top-left & bottom-right callout pills */}
      <div
        style={{
          position: 'absolute',
          top: 10,
          left: 12,
          backgroundColor: 'rgba(15, 23, 42, 0.9)',
          border: '1px solid rgba(56, 189, 248, 0.8)',
          color: '#e0f2fe',
          padding: '4px 10px',
          borderRadius: 6,
          fontSize: 11,
          fontWeight: 700,
          maxWidth: '88%',
          whiteSpace: 'nowrap',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
        }}
      >
        ● {primaryLabel}
      </div>
      <div
        style={{
          position: 'absolute',
          bottom: 10,
          right: 12,
          backgroundColor: 'rgba(15, 23, 42, 0.9)',
          border: '1px solid rgba(251, 191, 36, 0.8)',
          color: '#fef3c7',
          padding: '4px 10px',
          borderRadius: 6,
          fontSize: 11,
          fontWeight: 700,
          maxWidth: '88%',
          whiteSpace: 'nowrap',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
        }}
      >
        ◆ {secondaryLabel}
      </div>
    </div>
  );
};
