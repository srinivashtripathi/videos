import React from 'react';

export interface RicoSlapstickOverlayProps {
  vfx: string;
  x: number;
  y: number;
  frame: number;
  triggerFrame?: number;
  fps: number;
  width: number;
  height: number;
}

const INK = '#1A1A18';

export const RicoSlapstickOverlay: React.FC<RicoSlapstickOverlayProps> = ({
  vfx,
  x,
  y,
  frame,
  triggerFrame = 0,
  fps,
  width,
  height,
}) => {
  const kind = String(vfx || 'none').toLowerCase();
  if (kind === 'none' || !kind) return null;

  const localFrame = frame - triggerFrame;
  // 12fps slapstick animation on 2s
  const f2 = Math.floor(frame / 2) * 2;
  const t = f2 / Math.max(1, fps);

  if (kind === 'brawl_dust_cloud') {
    const pulse = 1 + Math.sin(t * 16) * 0.08;
    const rot = Math.sin(t * 11) * 8;
    const lobes = [
      [-68, -22, 54],
      [-26, -62, 62],
      [38, -56, 56],
      [76, -12, 50],
      [42, 34, 52],
      [-32, 36, 54],
      [0, -10, 74],
    ];
    return (
      <g transform={`translate(${x}, ${y}) rotate(${rot.toFixed(1)}) scale(${pulse.toFixed(3)})`}>
        {/* Pass 1: seamless outer charcoal ink silhouette */}
        {lobes.map(([cx, cy, r], i) => (
          <circle
            key={`o-${i}`}
            cx={cx + Math.sin(t * 14 + i) * 6}
            cy={cy + Math.cos(t * 12 + i) * 5}
            r={r + 5}
            fill={INK}
          />
        ))}
        {/* Pass 2: smooth interior airbrushed cloud fill (zero overlapping inner lines!) */}
        {lobes.map(([cx, cy, r], i) => (
          <circle
            key={`f-${i}`}
            cx={cx + Math.sin(t * 14 + i) * 6}
            cy={cy + Math.cos(t * 12 + i) * 5}
            r={r}
            fill="#EDEAD8"
          />
        ))}
        {/* Ejecting D-shoe & peeking shocked eyes */}
        <path
          d={`M ${88 + Math.sin(t * 10) * 18} ${-70 + Math.cos(t * 12) * 12} l 26 0 c 2 -14 -24 -14 -26 0 z`}
          fill="#262623"
          stroke={INK}
          strokeWidth={3.2}
        />
        <ellipse cx={-28} cy={-20} rx={12} ry={14} fill="#FBFBF4" stroke={INK} strokeWidth={3.0} />
        <ellipse cx={-2} cy={-20} rx={12} ry={14} fill="#FBFBF4" stroke={INK} strokeWidth={3.0} />
        <circle cx={-26} cy={-20} r={3.5} fill={INK} />
        <circle cx={-4} cy={-20} r={3.5} fill={INK} />
        {/* Impact starburst & # scribbles */}
        <path d="M 38 -30 L 48 -46 L 52 -28 L 70 -32 L 54 -18 L 64 -2 L 46 -12 L 36 4 L 38 -14 L 22 -18 Z" fill="#D4B45A" stroke={INK} strokeWidth={2.8} />
        <text x={-62} y={24} fontSize={30} fontWeight={900} fill={INK} fontFamily="sans-serif">
          #
        </text>
        <text x={18} y={38} fontSize={26} fontWeight={900} fill="#8E4B4B" fontFamily="sans-serif">
          !
        </text>
      </g>
    );
  }

  // Strictly clamped 3-frame (0.125s) motion smear ribbon anchored to swinging hand arc!
  if (kind === 'crescent_smear') {
    if (localFrame < 0 || localFrame >= 3) return null;
    const p = localFrame / 3;
    const op = 0.85 * (1 - p * 0.55);
    const shift = p * 22;
    return (
      <path
        d={`M ${x - 62 + shift} ${y - 18} Q ${x - 4 + shift} ${y - 54} ${x + 48 + shift} ${y - 4} Q ${x + 2 + shift} ${y - 26} ${x - 62 + shift} ${y - 18} Z`}
        fill="#F5F3E8"
        opacity={op}
        stroke={INK}
        strokeWidth={2.6}
      />
    );
  }

  // Strictly 6-frame expanding hand-inked smoke puff burst (NO dashed oval ring artifact!)
  if (kind === 'morph_puff_rings') {
    if (localFrame < 0 || localFrame >= 6) return null;
    const p = localFrame / 6;
    const op = Math.max(0.15, 1.0 - p * 0.85);
    const puffs = [
      [-1.0, -0.25, 22],
      [-0.45, -0.9, 26],
      [0.45, -0.85, 24],
      [1.0, -0.15, 22],
      [0.55, 0.72, 20],
      [-0.55, 0.75, 21],
    ];
    const dist = 28 + p * 68;
    const radScale = 0.65 + p * 0.55;
    return (
      <g transform={`translate(${x}, ${y})`} opacity={op}>
        {/* Outer charcoal silhouette pass */}
        {puffs.map(([dx, dy, r], i) => (
          <circle
            key={`po-${i}`}
            cx={dx * dist}
            cy={dy * dist * 0.72}
            r={r * radScale + 4}
            fill={INK}
          />
        ))}
        {/* Smooth cream puff fill pass */}
        {puffs.map(([dx, dy, r], i) => (
          <circle
            key={`pf-${i}`}
            cx={dx * dist}
            cy={dy * dist * 0.72}
            r={r * radScale}
            fill="#F2EFE0"
          />
        ))}
      </g>
    );
  }

  if (kind === 'impact_stars') {
    return (
      <g transform={`translate(${x}, ${y - 78})`}>
        {[0, 1, 2].map((i) => {
          const ang = t * 5 + (i * Math.PI * 2) / 3;
          const sx = Math.cos(ang) * 44;
          const sy = Math.sin(ang) * 14;
          return (
            <polygon
              key={i}
              points="0,-12 4,-4 12,-4 6,2 8,10 0,5 -8,10 -6,2 -12,-4 -4,-4"
              transform={`translate(${sx.toFixed(1)}, ${sy.toFixed(1)})`}
              fill="#D4B45A"
              stroke={INK}
              strokeWidth={2.4}
            />
          );
        })}
      </g>
    );
  }

  if (kind === 'sweat_drops') {
    return (
      <g transform={`translate(${x + 48}, ${y - 72 + ((t * 28) % 24)})`}>
        <path d="M 0 -16 C -10 -4, -10 8, 0 12 C 10 8, 10 -4, 0 -16 Z" fill="#7D9BB0" stroke={INK} strokeWidth={2.8} />
      </g>
    );
  }

  if (kind === 'shock_speed_lines') {
    const cx = width * 0.5;
    const cy = height * 0.45;
    const baseR = Math.max(width, height) * 0.44;
    const outerR = Math.max(width, height) * 0.85;
    return (
      <g opacity={0.55}>
        {Array.from({ length: 24 }).map((_, i) => {
          const a = (i / 24) * Math.PI * 2 + (f2 % 2) * 0.04;
          const rStart = baseR + ((i % 3) * 0.04) * Math.max(width, height);
          const halfSpread = (i % 2 === 0 ? 0.011 : 0.006);
          const xTip = cx + Math.cos(a) * rStart;
          const yTip = cy + Math.sin(a) * rStart;
          const xO1 = cx + Math.cos(a - halfSpread) * outerR;
          const yO1 = cy + Math.sin(a - halfSpread) * outerR;
          const xO2 = cx + Math.cos(a + halfSpread) * outerR;
          const yO2 = cy + Math.sin(a + halfSpread) * outerR;
          return (
            <polygon
              key={i}
              points={`${xTip.toFixed(1)},${yTip.toFixed(1)} ${xO1.toFixed(1)},${yO1.toFixed(1)} ${xO2.toFixed(1)},${yO2.toFixed(1)}`}
              fill={INK}
            />
          );
        })}
      </g>
    );
  }

  return null;
};
