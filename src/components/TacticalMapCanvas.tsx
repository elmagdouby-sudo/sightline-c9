import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Crosshair, Eye, Layers, Sparkles, Target, X } from 'lucide-react';
import type {
  MapMeta,
  OperatorHoldCluster,
  UtilityCluster,
  WorkbenchMode,
} from '../types/scouting';
import type { FilteredCalloutStat } from '../lib/scouting';

interface TacticalMapCanvasProps {
  mode: WorkbenchMode;
  mapMeta: MapMeta | null;
  clusters: UtilityCluster[];
  compareClusters?: UtilityCluster[] | null;
  compareTeamName?: string | null;
  callouts: FilteredCalloutStat[];
  operatorHolds: OperatorHoldCluster[];
  selectedZone: string | null;
  onSelectZone: (zone: string | null) => void;
  showVectors: boolean;
  showCalloutLabels: boolean;
  heatIntensity: number;
  teamName: string;
  isCloud9: boolean;
}

const HEAT_RES = 260;

// Broadcast-grade thermal ramp: transparent -> Cloud9 Azure -> Signal Amber -> VALORANT Crimson
function sampleThermalLUT(t: number, isC9Overlay = false): [number, number, number, number] {
  const v = Math.max(0, Math.min(1, t));
  if (v < 0.04) return [0, 0, 0, 0];

  if (isC9Overlay) {
    // Self-Scout / Comparison Cloud9 Cyan-Mint ramp
    const stops: [number, [number, number, number, number]][] = [
      [0.04, [0, 174, 239, 0]],
      [0.25, [0, 174, 239, 105]],
      [0.6, [44, 232, 162, 175]],
      [1.0, [215, 255, 245, 230]],
    ];
    return lerpStops(v, stops);
  }

  const stops: [number, [number, number, number, number]][] = [
    [0.04, [0, 145, 220, 0]],
    [0.22, [0, 174, 239, 118]],
    [0.52, [245, 184, 65, 182]],
    [0.82, [255, 70, 85, 224]],
    [1.0, [255, 226, 212, 245]],
  ];
  return lerpStops(v, stops);
}

function lerpStops(
  v: number,
  stops: [number, [number, number, number, number]][]
): [number, number, number, number] {
  for (let i = 0; i < stops.length - 1; i++) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (v <= t1) {
      const f = Math.max(0, Math.min(1, (v - t0) / Math.max(1e-6, t1 - t0)));
      return [
        Math.round(c0[0] + (c1[0] - c0[0]) * f),
        Math.round(c0[1] + (c1[1] - c0[1]) * f),
        Math.round(c0[2] + (c1[2] - c0[2]) * f),
        Math.round(c0[3] + (c1[3] - c0[3]) * f),
      ];
    }
  }
  return stops[stops.length - 1][1];
}

function paintDensityField(
  points: { u: number; v: number; weight: number }[],
  intensity: number,
  sigmaCells: number,
  isC9Overlay = false
): HTMLCanvasElement {
  const off = document.createElement('canvas');
  off.width = HEAT_RES;
  off.height = HEAT_RES;
  const ctx = off.getContext('2d');
  if (!ctx || points.length === 0) return off;

  const grid = new Float32Array(HEAT_RES * HEAT_RES);
  const radius = Math.ceil(sigmaCells * 2.8);
  const twoSigma2 = 2 * sigmaCells * sigmaCells;

  let maxVal = 0;
  for (const pt of points) {
    const cx = Math.round(pt.u * (HEAT_RES - 1));
    const cy = Math.round(pt.v * (HEAT_RES - 1));
    const x0 = Math.max(0, cx - radius);
    const x1 = Math.min(HEAT_RES - 1, cx + radius);
    const y0 = Math.max(0, cy - radius);
    const y1 = Math.min(HEAT_RES - 1, cy + radius);
    const w = pt.weight;
    for (let y = y0; y <= y1; y++) {
      const dy = y - cy;
      const dy2 = dy * dy;
      const row = y * HEAT_RES;
      for (let x = x0; x <= x1; x++) {
        const dx = x - cx;
        const d2 = dx * dx + dy2;
        if (d2 > radius * radius) continue;
        const val = w * Math.exp(-d2 / twoSigma2);
        const next = grid[row + x] + val;
        grid[row + x] = next;
        if (next > maxVal) maxVal = next;
      }
    }
  }

  if (maxVal <= 0) return off;
  const img = ctx.createImageData(HEAT_RES, HEAT_RES);
  const data = img.data;
  // Mild power compression so secondary setups remain legible alongside mega-clusters
  const scale = intensity / Math.pow(maxVal, 0.78);

  for (let i = 0; i < grid.length; i++) {
    const raw = grid[i];
    if (raw <= 1e-4) continue;
    const norm = Math.min(1, Math.pow(raw, 0.78) * scale);
    const [r, g, b, a] = sampleThermalLUT(norm, isC9Overlay);
    const o = i * 4;
    data[o] = r;
    data[o + 1] = g;
    data[o + 2] = b;
    data[o + 3] = a;
  }

  ctx.putImageData(img, 0, 0);
  return off;
}

export const TacticalMapCanvas: React.FC<TacticalMapCanvasProps> = ({
  mode,
  mapMeta,
  clusters,
  compareClusters,
  compareTeamName,
  callouts,
  operatorHolds,
  selectedZone,
  onSelectZone,
  showVectors,
  showCalloutLabels,
  heatIntensity,
  teamName,
  isCloud9,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [imgLoadedKey, setImgLoadedKey] = useState('');
  const [cursorInfo, setCursorInfo] = useState<{
    u: number;
    v: number;
    callout: string;
  } | null>(null);

  // Load official calibrated minimap blueprint
  useEffect(() => {
    if (!mapMeta?.image) return;
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      imgRef.current = img;
      setImgLoadedKey(`${mapMeta.id}:${Date.now()}`);
    };
    img.src = mapMeta.image;
  }, [mapMeta?.id, mapMeta?.image]);

  // Top aim vectors (cleanly decimated so the canvas stays razor-sharp, never muddy)
  const topVectors = useMemo(() => {
    if (mode === 'operator') return [];
    return clusters
      .filter((c) => Math.hypot(c.du, c.dv) > 0.2)
      .slice(0, 65);
  }, [clusters, mode]);

  const topOpHolds = useMemo(() => {
    if (mode !== 'operator') return [];
    return operatorHolds.slice(0, 48);
  }, [operatorHolds, mode]);

  // Active zone detail card
  const focusedZoneInfo = useMemo(() => {
    if (!selectedZone) return null;
    if (mode === 'operator') {
      const matching = operatorHolds.filter((h) => h.callout === selectedZone);
      if (matching.length === 0) return null;
      const kills = matching.reduce((s, x) => s + x.kills, 0);
      const eng = matching.reduce((s, x) => s + x.engagements, 0);
      const agg = matching.filter((x) => x.style === 'aggressive_forward').length;
      const avgDist =
        matching.reduce((s, x) => s + x.avgDistM * x.engagements, 0) / Math.max(1, eng);
      const primary = matching[0];
      return {
        callout: selectedZone,
        headline: `${eng} duels · ${kills} kills`,
        sub1: `Primary: ${primary.player} (${primary.agent}) — ${primary.weapon.toUpperCase()}`,
        sub2: `Style: ${Math.round((agg / matching.length) * 100)}% Aggressive · Avg range ${avgDist.toFixed(1)}m`,
        u: primary.u,
        v: primary.v,
      };
    }

    const match = callouts.find((c) => c.callout === selectedZone);
    if (!match) return null;
    return {
      callout: match.callout,
      headline: `${match.rounds}/${match.denomRounds} rounds (${match.pct}%)`,
      sub1: `Top ability: ${match.topAgent} ${match.topAbility} (${match.topPlayer})`,
      sub2: `${match.casts} total casts · ${match.buyPhasePct}% deployed in Buy Phase`,
      u: match.u,
      v: match.v,
    };
  }, [selectedZone, mode, operatorHolds, callouts]);

  // Paint high-DPI Canvas (blueprint + smooth KDE thermal field + optional C9 Ghost overlay)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const size = 660;
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size, size);

    // 1. Subtle blueprint grid
    ctx.strokeStyle = 'rgba(135, 195, 255, 0.045)';
    ctx.lineWidth = 1;
    const step = size / 10;
    for (let i = 1; i < 10; i++) {
      ctx.beginPath();
      ctx.moveTo(i * step, 0);
      ctx.lineTo(i * step, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i * step);
      ctx.lineTo(size, i * step);
      ctx.stroke();
    }

    // 2. Calibrated VALORANT tactical minimap blueprint (crisp cool-slate tint)
    if (imgRef.current && imgLoadedKey) {
      ctx.save();
      ctx.globalAlpha = 0.88;
      ctx.filter = 'brightness(0.84) contrast(1.16) saturate(0.55) hue-rotate(8deg)';
      ctx.drawImage(imgRef.current, 0, 0, size, size);
      ctx.restore();
    }

    // 3. Primary KDE Density Field
    const pts =
      mode === 'operator'
        ? operatorHolds.map((h) => ({ u: h.u, v: h.v, weight: h.engagements + h.kills * 0.6 }))
        : clusters.map((c) => ({ u: c.u, v: c.v, weight: c.count }));

    if (pts.length > 0) {
      const heatLayer = paintDensityField(
        pts,
        heatIntensity,
        mode === 'operator' ? 11.5 : 10.0,
        isCloud9 && !compareClusters
      );
      ctx.save();
      ctx.globalCompositeOperation = 'screen';
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(heatLayer, 0, 0, size, size);
      ctx.restore();
    }

    // 4. Optional Cloud9 Head-to-Head Ghost Overlay
    if (compareClusters && compareClusters.length > 0 && mode !== 'operator') {
      const c9Pts = compareClusters.map((c) => ({ u: c.u, v: c.v, weight: c.count }));
      const c9Layer = paintDensityField(c9Pts, heatIntensity * 0.9, 9.5, true);
      ctx.save();
      ctx.globalCompositeOperation = 'screen';
      ctx.globalAlpha = 0.78;
      ctx.drawImage(c9Layer, 0, 0, size, size);
      ctx.restore();
    }
  }, [
    imgLoadedKey,
    clusters,
    compareClusters,
    operatorHolds,
    mode,
    heatIntensity,
    isCloud9,
  ]);

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!mapMeta) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const u = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const v = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
    let nearest = 'Mid';
    let best = Infinity;
    for (const c of mapMeta.callouts) {
      const d = (c.u - u) ** 2 + (c.v - v) ** 2;
      if (d < best) {
        best = d;
        nearest = c.name;
      }
    }
    setCursorInfo({ u, v, callout: nearest });
  };

  return (
    <div className="map-viewport-frame">
      {/* Top-Left Live Map Identity HUD */}
      <div className="map-hud-topleft" aria-hidden="true">
        <span
          style={{
            fontFamily: 'var(--font-display)',
            fontSize: '1.15rem',
            fontWeight: 700,
            letterSpacing: '0.04em',
            color: 'var(--ink-primary)',
            textShadow: '0 2px 10px rgba(0,0,0,0.8)',
          }}
        >
          {mapMeta?.displayName ?? 'Select Map'}
        </span>
        <span
          style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.72rem',
            color: isCloud9 ? 'var(--c9-azure)' : 'var(--ink-secondary)',
          }}
        >
          {teamName}
          {compareTeamName ? ` vs ${compareTeamName} overlay` : ''}
        </span>
      </div>

      {/* Focused Zone Evidence Callout HUD */}
      {focusedZoneInfo && (
        <div className="zone-hud-card" role="status" aria-live="polite">
          <div className="zone-hud-header">
            <h3 className="zone-hud-title">{focusedZoneInfo.callout}</h3>
            <button
              type="button"
              className="btn-ghost"
              style={{ minBlockSize: 24, paddingInline: 6 }}
              onClick={() => onSelectZone(null)}
              aria-label="Clear focused callout"
            >
              <X size={13} aria-hidden="true" />
            </button>
          </div>
          <div className="zone-hud-stat">{focusedZoneInfo.headline}</div>
          <div className="zone-hud-meta">
            <span>{focusedZoneInfo.sub1}</span>
            <span>{focusedZoneInfo.sub2}</span>
          </div>
        </div>
      )}

      {/* Center Calibrated Square Minimap Stage */}
      <div className="map-square-stage">
        <canvas
          ref={canvasRef}
          className="map-canvas"
          aria-label={`Tactical heatmap for ${teamName} on ${mapMeta?.displayName ?? 'map'}`}
        />

        <svg
          viewBox="0 0 1000 1000"
          className="map-svg-overlay"
          role="img"
          aria-label={`Interactive tactical markers for ${mapMeta?.displayName ?? 'VALORANT map'}`}
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setCursorInfo(null)}
        >
          <defs>
            <marker
              id="arrow-amber"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="5.5"
              markerHeight="5.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#f5b841" />
            </marker>
            <marker
              id="arrow-crimson"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#ff4655" />
            </marker>
            <marker
              id="arrow-azure"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#00aeef" />
            </marker>
          </defs>

          {/* Subtle VALORANT Map Callout Reference Labels */}
          {showCalloutLabels &&
            mapMeta?.callouts.map((c) => (
              <g key={`${c.name}-${c.u}-${c.v}`} pointerEvents="none">
                <text
                  x={c.u * 1000}
                  y={c.v * 1000}
                  textAnchor="middle"
                  fill={c.isSite ? 'rgba(241, 246, 252, 0.72)' : 'rgba(180, 198, 220, 0.36)'}
                  fontFamily="Chakra Petch, sans-serif"
                  fontWeight={c.isSite ? 700 : 500}
                  fontSize={c.isSite ? 19 : 12}
                  stroke="rgba(10, 16, 26, 0.85)"
                  strokeWidth={c.isSite ? 4 : 2.5}
                  paintOrder="stroke"
                >
                  {c.name}
                </text>
              </g>
            ))}

          {/* Directional Aim Vectors from val-ability-supplements */}
          {showVectors &&
            mode !== 'operator' &&
            topVectors.map((c, idx) => {
              const x1 = c.u * 1000;
              const y1 = c.v * 1000;
              const len = Math.min(54, 24 + c.count * 3.5);
              const x2 = x1 + c.du * len;
              const y2 = y1 + c.dv * len;
              const isPlaceable = c.abilityClass === 'placeable';
              return (
                <g key={`vec-${idx}`} pointerEvents="none" opacity={0.84}>
                  <line
                    x1={x1}
                    y1={y1}
                    x2={x2}
                    y2={y2}
                    stroke={isPlaceable ? '#f5b841' : '#00aeef'}
                    strokeWidth={isPlaceable ? 2.4 : 1.7}
                    markerEnd={isPlaceable ? 'url(#arrow-amber)' : 'url(#arrow-azure)'}
                  />
                  <circle
                    cx={x1}
                    cy={y1}
                    r={isPlaceable ? 4 : 3}
                    fill={isPlaceable ? '#f5b841' : '#00aeef'}
                    stroke="#0a101a"
                    strokeWidth={1.2}
                  />
                </g>
              );
            })}

          {/* Operator / Odin Sightline Rays (Aggressive Crimson vs Passive Azure) */}
          {mode === 'operator' &&
            topOpHolds.map((h, idx) => {
              const x1 = h.u * 1000;
              const y1 = h.v * 1000;
              const isAgg = h.style === 'aggressive_forward';
              const strokeCol = isAgg ? '#ff4655' : '#00aeef';
              const isSelected = selectedZone === h.callout;
              return (
                <g
                  key={`op-${idx}`}
                  style={{ cursor: 'pointer' }}
                  onClick={() => onSelectZone(isSelected ? null : h.callout)}
                >
                  {showVectors && h.tu !== null && h.tv !== null && (
                    <line
                      x1={x1}
                      y1={y1}
                      x2={h.tu * 1000}
                      y2={h.tv * 1000}
                      stroke={strokeCol}
                      strokeWidth={isSelected ? 3.2 : 2}
                      strokeDasharray={isAgg ? undefined : '7 5'}
                      opacity={isSelected ? 0.98 : 0.72}
                      markerEnd={isAgg ? 'url(#arrow-crimson)' : 'url(#arrow-azure)'}
                    />
                  )}
                  <circle
                    cx={x1}
                    cy={y1}
                    r={Math.min(18, 7 + h.engagements * 2.1)}
                    fill={isAgg ? 'rgba(255, 70, 85, 0.34)' : 'rgba(0, 174, 239, 0.3)'}
                    stroke={strokeCol}
                    strokeWidth={isSelected ? 3 : 1.8}
                  />
                  {h.kills > 0 && (
                    <text
                      x={x1}
                      y={y1 + 4}
                      textAnchor="middle"
                      fill="#ffffff"
                      fontFamily="JetBrains Mono, monospace"
                      fontSize="11"
                      fontWeight="700"
                      pointerEvents="none"
                    >
                      {h.kills}
                    </text>
                  )}
                </g>
              );
            })}

          {/* Interactive Top Callout Cluster Pins (Utility Mode) */}
          {mode !== 'operator' &&
            callouts.slice(0, 7).map((c, idx) => {
              const x = c.u * 1000;
              const y = c.v * 1000;
              const isSel = selectedZone === c.callout;
              return (
                <g
                  key={`pin-${c.callout}`}
                  style={{ cursor: 'pointer' }}
                  onClick={() => onSelectZone(isSel ? null : c.callout)}
                >
                  <circle
                    cx={x}
                    cy={y}
                    r={isSel ? 22 : idx === 0 ? 17 : 13}
                    fill={isSel ? 'rgba(0, 174, 239, 0.28)' : 'rgba(10, 16, 26, 0.65)'}
                    stroke={isSel ? '#00aeef' : idx === 0 ? '#ff4655' : '#f5b841'}
                    strokeWidth={isSel ? 3 : 2}
                  />
                  <text
                    x={x}
                    y={y + 4}
                    textAnchor="middle"
                    fill="#f8fbff"
                    fontFamily="JetBrains Mono, monospace"
                    fontSize={idx === 0 ? 11.5 : 10.5}
                    fontWeight="700"
                    pointerEvents="none"
                  >
                    {c.pct}%
                  </text>
                </g>
              );
            })}

          {/* Pulsing Target Reticle on Selected Zone */}
          {focusedZoneInfo && (
            <g pointerEvents="none">
              <circle
                cx={focusedZoneInfo.u * 1000}
                cy={focusedZoneInfo.v * 1000}
                r={30}
                fill="none"
                stroke="#00aeef"
                strokeWidth={2}
                strokeDasharray="6 6"
              />
            </g>
          )}
        </svg>
      </div>

      {/* Bottom-Left Legend */}
      <div className="map-hud-bottomleft" aria-label="Map visualization legend">
        {mode === 'operator' ? (
          <>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Target size={13} color="#ff4655" aria-hidden="true" />
              Solid red: Aggressive forward
            </span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Eye size={13} color="#00aeef" aria-hidden="true" />
              Dashed blue: Passive pixel-angle
            </span>
          </>
        ) : (
          <>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <Layers size={13} color="#00aeef" aria-hidden="true" />
              Density
              <span className={`legend-ramp ${isCloud9 && !compareClusters ? 'legend-ramp--c9' : ''}`} />
            </span>
            {compareTeamName && (
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Sparkles size={13} color="#2ce8a2" aria-hidden="true" />
                {compareTeamName}
                <span className="legend-ramp legend-ramp--c9" style={{ inlineSize: 38 }} />
              </span>
            )}
            {showVectors && (
              <span style={{ color: '#f5b841' }}>Arrows: supplement aim vectors</span>
            )}
          </>
        )}
      </div>

      {/* Bottom-Right Live Coordinate & Callout Inspector */}
      <div className="map-hud-bottomright" aria-live="off">
        <Crosshair size={13} color="#00aeef" aria-hidden="true" />
        {cursorInfo ? (
          <span>
            {cursorInfo.callout} ({cursorInfo.u.toFixed(2)}, {cursorInfo.v.toFixed(2)})
          </span>
        ) : (
          <span>Hover map to inspect callout</span>
        )}
      </div>
    </div>
  );
};
