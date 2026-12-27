import React from 'react';
import { interpolate, spring } from 'remotion';

interface DiagramOverlayProps {
  rigType: string;
  keyLabels: string[];
  metricBadge: string;
  customSvg?: string;
  frame: number;
  fps: number;
  width: number;
  height: number;
}

export const DiagramOverlay: React.FC<DiagramOverlayProps> = ({
  rigType,
  keyLabels,
  metricBadge,
  customSvg = '',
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
          <marker id="arrowGreen" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L0,6 L7,3 z" fill="#34d399" />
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
          fill="rgba(8, 13, 26, 0.18)"
          stroke="rgba(56, 189, 248, 0.28)"
          strokeWidth="1.2"
        />

        {customSvg ? (
          <g dangerouslySetInnerHTML={{ __html: customSvg }} />
        ) : (
          <>
            {rigType === 'stickman_desk_burnout' && (
              <g>
                <rect x="24" y="24" width="128" height="28" rx="6" fill="rgba(239, 68, 68, 0.2)" stroke="#ef4444" strokeWidth="1.5" />
                <text x="34" y="42" fill="#fca5a5" fontSize="11" fontWeight="800">UNREAD: 1,482</text>
                <line x1="280" y1="68" x2="365" y2="68" stroke="#fbbf24" strokeWidth="2.5" strokeDasharray="6 4" strokeDashoffset={dashOffset} />
                <text x="276" y="58" fill="#fde68a" fontSize="11" fontWeight="700">SOUL: DRAINING</text>
              </g>
            )}

            {rigType === 'stickman_meeting_pain' && (
              <g>
                <rect x="24" y="24" width="152" height="28" rx="6" fill="rgba(56, 189, 248, 0.18)" stroke="#38bdf8" strokeWidth="1.5" />
                <text x="34" y="42" fill="#e0f2fe" fontSize="11" fontWeight="800">5 MIN = 47 MIN</text>
                <text x="256" y="44" fill="#fde68a" fontSize="11" fontWeight="700">&quot;LET&apos;S CIRCLE BACK&quot;</text>
              </g>
            )}

            {rigType === 'stickman_wallet_cry' && (
              <g>
                <text x="30" y="44" fill="#fca5a5" fontSize="12" fontWeight="800">BANK: $0.12</text>
                <text x="270" y="44" fill="#fde68a" fontSize="12" fontWeight="800">COFFEE: $9.00</text>
                <path d="M 90 52 Q 200 22 300 52" fill="none" stroke="#fbbf24" strokeWidth="2.2" strokeDasharray="6 4" strokeDashoffset={dashOffset} markerEnd="url(#arrowGold)" />
              </g>
            )}

            {rigType === 'stickman_brain_overthink' && (
              <g>
                <text x="30" y="44" fill="#f472b6" fontSize="12" fontWeight="800">03:00 AM · 37 TABS OPEN</text>
                <text x="252" y="44" fill="#7dd3fc" fontSize="11" fontWeight="700">SLEEP: DENIED</text>
              </g>
            )}

            {rigType === 'stickman_phone_doomscroll' && (
              <g>
                <text x="28" y="44" fill="#7dd3fc" fontSize="12" fontWeight="800">SCREEN TIME: 9H 42M</text>
                <text x="260" y="44" fill="#fca5a5" fontSize="11" fontWeight="700">DOPAMINE: -99%</text>
              </g>
            )}

            {rigType === 'stickman_treadmill_ratrace' && (
              <g>
                <text x="28" y="44" fill="#86efac" fontSize="12" fontWeight="800">HUSTLE: 100%</text>
                <text x="250" y="44" fill="#fde68a" fontSize="11" fontWeight="700">REWARD: PIZZA</text>
              </g>
            )}

            {rigType === 'hydrothermal_vent' && (
              <g>
                {/* Depth scale on left */}
                <line x1="36" y1="62" x2="36" y2="215" stroke="#38bdf8" strokeWidth="1.8" strokeDasharray="4 4" />
                <text x="44" y="72" fill="#7dd3fc" fontSize="11" fontWeight="700">0 m</text>
                <text x="44" y="212" fill="#fbbf24" fontSize="11" fontWeight="700">2,500 m</text>
                {/* Thermal heat arrow */}
                <line x1="205" y1="195" x2="205" y2="75" stroke="#f97316" strokeWidth="3" markerEnd="url(#arrowGold)" strokeDasharray="8 5" strokeDashoffset={dashOffset} />
                <text x="218" y="92" fill="#fdba74" fontSize="12" fontWeight="700">380°C VENT PLUME</text>
              </g>
            )}

            {rigType === 'microbe_chemosynthesis' && (
              <g>
                <text x="122" y="64" fill="#6ee7b7" fontSize="13" fontWeight="800">CHEMOSYNTHESIS</text>
                <rect x="44" y="122" width="76" height="32" rx="8" fill="rgba(16, 185, 129, 0.2)" stroke="#34d399" strokeWidth="1.8" />
                <text x="58" y="142" fill="#ecfdf5" fontSize="12" fontWeight="700">H₂S + CO₂</text>
                <line x1="126" y1="138" x2="178" y2="138" stroke="#34d399" strokeWidth="2.8" markerEnd="url(#arrowGreen)" />
                <line x1="222" y1="138" x2="274" y2="138" stroke="#fbbf24" strokeWidth="2.8" markerEnd="url(#arrowGold)" />
                <rect x="280" y="122" width="84" height="32" rx="8" fill="rgba(251, 191, 36, 0.2)" stroke="#fbbf24" strokeWidth="1.8" />
                <text x="292" y="142" fill="#fef3c7" fontSize="12" fontWeight="700">SUGARS + ATP</text>
              </g>
            )}

            {rigType === 'pressure_vessel' && (
              <g>
                <text x="58" y="76" fill="#7dd3fc" fontSize="12" fontWeight="700">PRESSURE ↓</text>
                <text x="242" y="76" fill="#fde68a" fontSize="12" fontWeight="700">BOILING PT ↑</text>
                <path d="M 60 200 Q 170 190 330 88" fill="none" stroke="#f97316" strokeWidth="3" filter="url(#glow)" />
                <circle cx={60 + ((t * 40) % 270)} cy={198 - ((t * 40) % 270) * 0.4} r="5" fill="#fbbf24" />
              </g>
            )}

            {rigType === 'deep_sea_trench' && (
              <g>
                <line x1="40" y1="72" x2="360" y2="72" stroke="#38bdf8" strokeWidth="1.5" strokeDasharray="6 4" />
                <text x="255" y="66" fill="#7dd3fc" fontSize="11" fontWeight="700">SEA LEVEL</text>
                <line x1="200" y1="75" x2="200" y2="215" stroke="#fbbf24" strokeWidth="2.5" markerEnd="url(#arrowGold)" />
                <text x="212" y="195" fill="#fde68a" fontSize="12" fontWeight="700">10,935 m DEPTH</text>
              </g>
            )}

            {rigType === 'subsea_cable' && (
              <g>
                <line x1="40" y1="140" x2="360" y2="140" stroke="#38bdf8" strokeWidth="3" strokeDasharray="10 6" strokeDashoffset={dashOffset} />
                <text x="115" y="96" fill="#e0f2fe" fontSize="12" fontWeight="700">OPTICAL FIBER DATA STREAM →</text>
              </g>
            )}

            {(rigType === 'space_telescope' || rigType === 'voyager_spacecraft' || rigType === 'gps_relativity_sat') && (
              <g>
                <circle cx="200" cy="140" r={54 + pulse * 6} fill="none" stroke="rgba(56, 189, 248, 0.35)" strokeWidth="1.5" strokeDasharray="6 5" strokeDashoffset={dashOffset} />
                <text x="242" y="72" fill="#fde68a" fontSize="11" fontWeight="700">TELEMETRY LOCK</text>
              </g>
            )}

            {rigType === 'helicopter_lift' && (
              <g>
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
                <line x1="200" y1="120" x2="200" y2="46" stroke="#38bdf8" strokeWidth="3.5" markerEnd="url(#arrowCyan)" filter="url(#glow)" />
                <text x="212" y="64" fill="#7dd3fc" fontSize="13" fontWeight="700">LIFT ↑</text>
                <line x1="200" y1="142" x2="200" y2="216" stroke="#fbbf24" strokeWidth="3" markerEnd="url(#arrowGold)" />
                <text x="212" y="208" fill="#fde68a" fontSize="12" fontWeight="700">DOWNWASH / WEIGHT ↓</text>
              </g>
            )}

            {rigType === 'planetary_orbit' && (
              <g>
                <ellipse cx="200" cy="140" rx="132" ry="74" fill="none" stroke="rgba(56, 189, 248, 0.45)" strokeWidth="1.8" strokeDasharray="8 6" strokeDashoffset={dashOffset} />
                <circle cx="200" cy="140" r={18 + pulse * 3} fill="rgba(251, 191, 36, 0.25)" />
                <circle cx="200" cy="140" r="14" fill="#fbbf24" filter="url(#glow)" />
              </g>
            )}

            {rigType === 'mechanical_gears' && (
              <g>
                <g transform={`translate(154, 140) rotate(${rotDeg})`}>
                  <circle cx="0" cy="0" r="46" fill="rgba(56, 189, 248, 0.14)" stroke="#38bdf8" strokeWidth="3" strokeDasharray="10 6" />
                </g>
                <g transform={`translate(248, 140) rotate(${-rotDeg * 1.35})`}>
                  <circle cx="0" cy="0" r="34" fill="rgba(251, 191, 36, 0.14)" stroke="#fbbf24" strokeWidth="3" strokeDasharray="8 5" />
                </g>
              </g>
            )}

            {rigType === 'ancient_monument' && (
              <g>
                <polygon points="100,205 200,72 300,205" fill="rgba(251, 191, 36, 0.14)" stroke="#fbbf24" strokeWidth="2.4" />
                <line x1="200" y1="72" x2="200" y2="205" stroke="#38bdf8" strokeWidth="1.8" strokeDasharray="6 4" />
              </g>
            )}

            {rigType === 'geopolitical_globe' && (
              <g>
                <circle cx="200" cy="140" r="76" fill="rgba(56, 189, 248, 0.08)" stroke="#38bdf8" strokeWidth="2" />
                <path d="M 150 132 Q 200 76 254 128" fill="none" stroke="#fbbf24" strokeWidth="2.5" strokeDasharray="7 5" strokeDashoffset={dashOffset} markerEnd="url(#arrowGold)" />
              </g>
            )}
          </>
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
