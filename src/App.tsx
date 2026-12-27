import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Compass,
  Crosshair,
  Database,
  Eye,
  FileText,
  Flame,
  GitCompare,
  ShieldAlert,
  Tag,
} from 'lucide-react';
import type {
  PhaseFilter,
  ScoutingManifest,
  TeamBundle,
  WorkbenchMode,
} from './types/scouting';
import {
  aggregateCalloutsFromClusters,
  filterOperatorHolds,
  filterUtilityClusters,
  PHASE_LABELS,
  type OperatorFilterState,
  type UtilityFilterState,
} from './lib/scouting';
import { FilterConsole } from './components/FilterConsole';
import { TacticalMapCanvas } from './components/TacticalMapCanvas';
import { CoachBriefingRail } from './components/CoachBriefingRail';
import { AntiStratWorkspace } from './components/AntiStratWorkspace';
import { EvidenceLedgerView } from './components/EvidenceLedgerView';
import { DossierDialog } from './components/DossierDialog';

const DEFAULT_UTIL_FILTERS: UtilityFilterState = {
  side: 'defender',
  phase: 'all',
  abilityClass: 'placeable',
  abilityId: 'all',
  agent: 'all',
  player: 'all',
  patch: 'all',
};

const DEFAULT_OP_FILTERS: OperatorFilterState = {
  side: 'defender',
  weapon: 'operator',
  style: 'all',
  player: 'all',
};

const MODE_META: { id: WorkbenchMode; label: string; icon: React.ReactNode }[] = [
  { id: 'utility', label: 'Utility & Placeables', icon: <Flame size={15} aria-hidden="true" /> },
  { id: 'operator', label: 'Operator Profiler', icon: <Crosshair size={15} aria-hidden="true" /> },
  { id: 'antistrat', label: 'Anti-Strat & Self-Scout', icon: <ShieldAlert size={15} aria-hidden="true" /> },
  { id: 'ledger', label: 'Evidence Ledger', icon: <Database size={15} aria-hidden="true" /> },
];

export default function App() {
  const [manifest, setManifest] = useState<ScoutingManifest | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<WorkbenchMode>('utility');

  const [selectedTeamId, setSelectedTeamId] = useState<string>('');
  const [selectedMap, setSelectedMap] = useState<string>('');
  const [teamBundle, setTeamBundle] = useState<TeamBundle | null>(null);
  const [c9Bundle, setC9Bundle] = useState<TeamBundle | null>(null);

  const [utilFilters, setUtilFilters] = useState<UtilityFilterState>(DEFAULT_UTIL_FILTERS);
  const [opFilters, setOpFilters] = useState<OperatorFilterState>(DEFAULT_OP_FILTERS);

  const [selectedZone, setSelectedZone] = useState<string | null>(null);
  const [showVectors, setShowVectors] = useState(true);
  const [showCalloutLabels, setShowCalloutLabels] = useState(true);
  const [showC9Overlay, setShowC9Overlay] = useState(false);
  const [heatIntensity, setHeatIntensity] = useState(1.1);
  const [dossierOpen, setDossierOpen] = useState(false);

  const cacheRef = useRef<Map<string, TeamBundle>>(new Map());

  const loadTeamBundle = useCallback(async (teamId: string): Promise<TeamBundle | null> => {
    const cached = cacheRef.current.get(teamId);
    if (cached) return cached;
    const res = await fetch(`/data/teams/${teamId}.json`);
    if (!res.ok) return null;
    const data = (await res.json()) as TeamBundle;
    cacheRef.current.set(teamId, data);
    return data;
  }, []);

  // Load manifest on boot
  useEffect(() => {
    let active = true;
    fetch('/data/manifest.json')
      .then((r) => {
        if (!r.ok) throw new Error('Scouting manifest not found. Run `npm run data:build` first.');
        return r.json() as Promise<ScoutingManifest>;
      })
      .then(async (data) => {
        if (!active) return;
        setManifest(data);
        // Default to G2 Esports (VCT Americas top rival, 72 maps, 27% Op rate) so both Utility & Operator views shine immediately
        const c9Main = data.teams.find((t) => t.name === 'Cloud9') ?? data.teams.find((t) => t.isCloud9);
        const defaultOpponent =
          data.teams.find((t) => t.name === 'G2 Esports') ??
          data.teams.find((t) => !t.isCloud9 && t.circuit.includes('VCT')) ??
          data.teams[0];
        if (c9Main) {
          const cb = await loadTeamBundle(c9Main.teamId);
          if (active && cb) setC9Bundle(cb);
        }
        if (defaultOpponent) {
          setSelectedTeamId(defaultOpponent.teamId);
        }
      })
      .catch((e: Error) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [loadTeamBundle]);

  // Load selected team bundle
  useEffect(() => {
    if (!selectedTeamId) return;
    let active = true;
    loadTeamBundle(selectedTeamId).then((b) => {
      if (!active || !b) return;
      setTeamBundle(b);
      setSelectedZone(null);
      const mapKeys = Object.keys(b.maps);
      setSelectedMap((prev) => (prev && b.maps[prev] ? prev : mapKeys[0] ?? ''));
      setUtilFilters((prev) => ({ ...prev, agent: 'all', player: 'all', patch: 'all', abilityId: 'all' }));
      setOpFilters((prev) => ({ ...prev, player: 'all' }));
    });
    return () => {
      active = false;
    };
  }, [selectedTeamId, loadTeamBundle]);

  // Also switch C9 benchmark bundle cleanly between Cloud9 (VCT) and Cloud9 GC (Game Changers)
  useEffect(() => {
    if (!manifest || !teamBundle) return;
    const wantGC = teamBundle.circuit.includes('Game Changers');
    const c9Target =
      manifest.teams.find((t) => t.isCloud9 && (wantGC ? t.name.includes('GC') : t.name === 'Cloud9')) ??
      manifest.teams.find((t) => t.isCloud9);
    if (c9Target && c9Target.teamId !== c9Bundle?.teamId) {
      loadTeamBundle(c9Target.teamId).then((b) => {
        if (b) setC9Bundle(b);
      });
    }
  }, [manifest, teamBundle, c9Bundle?.teamId, loadTeamBundle]);

  // Keep page title synchronized with active view (accessibility best practice)
  useEffect(() => {
    const modeLabel = MODE_META.find((m) => m.id === mode)?.label ?? 'Sightline';
    const teamPart = teamBundle ? ` — ${teamBundle.name}` : '';
    document.title = `${modeLabel}${teamPart} | Sightline Cloud9 Scouting`;
  }, [mode, teamBundle]);

  // Keyboard shortcuts for coach war-room speed
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
      if (e.key === '1') setMode('utility');
      else if (e.key === '2') setMode('operator');
      else if (e.key === '3') setMode('antistrat');
      else if (e.key === '4') setMode('ledger');
      else if (e.key.toLowerCase() === 'v') setShowVectors((s) => !s);
      else if (e.key.toLowerCase() === 'c') setShowCalloutLabels((s) => !s);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const mapData = useMemo(
    () => (teamBundle && selectedMap ? teamBundle.maps[selectedMap] ?? null : null),
    [teamBundle, selectedMap]
  );

  const mapMeta = useMemo(
    () => (manifest && selectedMap ? manifest.maps[selectedMap] ?? null : null),
    [manifest, selectedMap]
  );

  const filteredClusters = useMemo(
    () => filterUtilityClusters(mapData, utilFilters),
    [mapData, utilFilters]
  );

  const compareClusters = useMemo(() => {
    if (!showC9Overlay || !c9Bundle || !selectedMap || teamBundle?.isCloud9) return null;
    const c9MapData = c9Bundle.maps[selectedMap] ?? null;
    if (!c9MapData) return null;
    return filterUtilityClusters(c9MapData, {
      ...utilFilters,
      agent: 'all',
      player: 'all',
      patch: 'all',
    });
  }, [showC9Overlay, c9Bundle, selectedMap, teamBundle?.isCloud9, utilFilters]);

  const filteredCallouts = useMemo(
    () => aggregateCalloutsFromClusters(filteredClusters, mapData, utilFilters),
    [filteredClusters, mapData, utilFilters]
  );

  const filteredOpHolds = useMemo(
    () => filterOperatorHolds(mapData, opFilters),
    [mapData, opFilters]
  );

  const totalCasts = useMemo(
    () => filteredClusters.reduce((acc, c) => acc + c.count, 0),
    [filteredClusters]
  );

  const buyPhaseShare = useMemo(() => {
    if (totalCasts === 0) return 0;
    const buy = filteredClusters
      .filter((c) => c.phase === 'buy_phase')
      .reduce((acc, c) => acc + c.count, 0);
    return Math.round((buy / totalCasts) * 100);
  }, [filteredClusters, totalCasts]);

  const handleResetFilters = () => {
    setUtilFilters(DEFAULT_UTIL_FILTERS);
    setOpFilters(DEFAULT_OP_FILTERS);
    setSelectedZone(null);
  };

  if (error) {
    return (
      <div className="loading-screen">
        <div>
          <h1 style={{ fontFamily: 'var(--font-display)' }}>Scouting dataset unavailable</h1>
          <p style={{ color: 'var(--ink-secondary)', maxInlineSize: 480 }}>{error}</p>
        </div>
      </div>
    );
  }

  if (!manifest || !teamBundle || !mapData) {
    return (
      <div className="loading-screen">
        <div>
          <div className="pulse-ring" aria-hidden="true" />
          <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.1rem' }}>
            Loading Sightline telemetry...
          </div>
        </div>
      </div>
    );
  }

  const isMapWorkspace = mode === 'utility' || mode === 'operator';

  return (
    <div className="app-shell">
      <a href="#main-workbench" className="skip-link visually-hidden">
        Skip to tactical workbench
      </a>

      <header className="command-bar">
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">
            <Compass size={20} strokeWidth={2.2} />
          </div>
          <div className="brand-text">
            <h1>Sightline</h1>
            <div className="brand-subtitle">Cloud9 VALORANT &amp; GC Scouting</div>
          </div>
        </div>

        <div className="mode-tabs" role="tablist" aria-label="Scouting workbench views">
          {MODE_META.map((m) => (
            <button
              key={m.id}
              type="button"
              role="tab"
              aria-selected={mode === m.id}
              className="mode-tab"
              onClick={() => {
                setMode(m.id);
                setSelectedZone(null);
              }}
            >
              {m.icon}
              {m.label}
            </button>
          ))}
        </div>

        <div className="header-actions">
          <div className="telemetry-pill" title="Official GRID 2025–2026 VALORANT Telemetry">
            <span className="telemetry-dot" aria-hidden="true" />
            <span>
              GRID {manifest.provenance.gamesAnalyzed} maps ·{' '}
              {(manifest.provenance.utilityCastsAnalyzed / 1000).toFixed(0)}k casts
            </span>
          </div>
          <button type="button" className="btn-primary" onClick={() => setDossierOpen(true)}>
            <FileText size={15} aria-hidden="true" />
            Coach brief
          </button>
        </div>
      </header>

      <main
        id="main-workbench"
        tabIndex={-1}
        className={`war-room ${isMapWorkspace ? '' : 'war-room--wide'}`}
      >
        <FilterConsole
          mode={mode}
          teams={manifest.teams}
          selectedTeamId={selectedTeamId}
          onSelectTeam={setSelectedTeamId}
          teamBundle={teamBundle}
          selectedMap={selectedMap}
          onSelectMap={(m) => {
            setSelectedMap(m);
            setSelectedZone(null);
          }}
          mapData={mapData}
          utilFilters={utilFilters}
          onChangeUtilFilters={setUtilFilters}
          opFilters={opFilters}
          onChangeOpFilters={setOpFilters}
          onResetFilters={handleResetFilters}
        />

        {isMapWorkspace ? (
          <>
            <section className="stage-center" aria-label="Interactive tactical map stage">
              <div className="stage-header">
                <div className="stage-title-group">
                  <h2 className="stage-title">
                    {teamBundle.name} on {mapData.displayName}
                  </h2>
                  <div className="stage-sub">
                    <span className="evidence-chip">
                      {mapData.games} games ({mapData.wins}W–{mapData.games - mapData.wins}L)
                    </span>
                    <span className="evidence-chip">
                      {mapData.defenseRounds}D / {mapData.attackRounds}A rounds
                    </span>
                    {mode === 'utility' ? (
                      <span className="evidence-chip" style={{ color: 'var(--signal-amber)' }}>
                        {totalCasts.toLocaleString()} casts matched
                      </span>
                    ) : (
                      <span className="evidence-chip" style={{ color: '#ff8e97' }}>
                        {filteredOpHolds.length} sniper holds mapped
                      </span>
                    )}
                  </div>
                </div>

                <div className="stage-toolbar">
                  <button
                    type="button"
                    className="btn-ghost"
                    aria-pressed={showVectors}
                    onClick={() => setShowVectors((s) => !s)}
                  >
                    <Eye size={13} aria-hidden="true" />
                    {mode === 'operator' ? 'Sightlines' : 'Aim vectors'}
                  </button>
                  <button
                    type="button"
                    className="btn-ghost"
                    aria-pressed={showCalloutLabels}
                    onClick={() => setShowCalloutLabels((s) => !s)}
                  >
                    <Tag size={13} aria-hidden="true" />
                    Callouts
                  </button>
                  {mode === 'utility' && !teamBundle.isCloud9 && c9Bundle?.maps[selectedMap] && (
                    <button
                      type="button"
                      className="btn-ghost"
                      aria-pressed={showC9Overlay}
                      onClick={() => setShowC9Overlay((s) => !s)}
                    >
                      <GitCompare size={13} aria-hidden="true" />
                      Overlay {c9Bundle.name}
                    </button>
                  )}
                </div>
              </div>

              <TacticalMapCanvas
                mode={mode}
                mapMeta={mapMeta}
                clusters={filteredClusters}
                compareClusters={mode === 'utility' ? compareClusters : null}
                compareTeamName={
                  mode === 'utility' && showC9Overlay && !teamBundle.isCloud9
                    ? c9Bundle?.name
                    : null
                }
                callouts={filteredCallouts}
                operatorHolds={filteredOpHolds}
                selectedZone={selectedZone}
                onSelectZone={setSelectedZone}
                showVectors={showVectors}
                showCalloutLabels={showCalloutLabels}
                heatIntensity={heatIntensity}
                teamName={teamBundle.name}
                isCloud9={teamBundle.isCloud9}
              />

              {/* Round Phase Scrubber & Heat Intensity Strip */}
              <div className="phase-strip">
                {mode === 'utility' ? (
                  <div className="phase-buttons" role="group" aria-label="Round phase timing filter">
                    {PHASE_LABELS.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        className="btn-ghost"
                        aria-pressed={utilFilters.phase === p.id}
                        onClick={() =>
                          setUtilFilters((prev) => ({ ...prev, phase: p.id as PhaseFilter }))
                        }
                      >
                        {p.label}{' '}
                        <span style={{ color: 'var(--ink-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem' }}>
                          {p.window}
                        </span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <span style={{ fontSize: '0.8rem', color: 'var(--ink-secondary)' }}>
                    Click any red (aggressive forward) or blue (passive pixel) ring to inspect duel distance and angle.
                  </span>
                )}

                <label
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: '0.76rem',
                    color: 'var(--ink-muted)',
                    fontFamily: 'var(--font-mono)',
                  }}
                >
                  Heat gain
                  <input
                    type="range"
                    min={0.6}
                    max={1.7}
                    step={0.1}
                    value={heatIntensity}
                    onChange={(e) => setHeatIntensity(Number(e.target.value))}
                    style={{ inlineSize: 78, accentColor: 'var(--c9-azure)' }}
                  />
                </label>
              </div>
            </section>

            <CoachBriefingRail
              mode={mode}
              team={teamBundle}
              mapData={mapData}
              callouts={filteredCallouts}
              totalCasts={totalCasts}
              buyPhaseShare={buyPhaseShare}
              selectedZone={selectedZone}
              onSelectZone={setSelectedZone}
              opFilters={opFilters}
              filteredOpHolds={filteredOpHolds}
            />
          </>
        ) : mode === 'antistrat' ? (
          <AntiStratWorkspace
            team={teamBundle}
            mapData={mapData}
            c9CompareBundle={c9Bundle}
            onJumpToMapZone={(zone, targetMode) => {
              setMode(targetMode);
              setSelectedZone(zone);
            }}
            onOpenDossier={() => setDossierOpen(true)}
          />
        ) : (
          <EvidenceLedgerView
            team={teamBundle}
            mapData={mapData}
            provenance={manifest.provenance}
          />
        )}
      </main>

      <DossierDialog
        open={dossierOpen}
        onClose={() => setDossierOpen(false)}
        team={teamBundle}
        mapData={mapData}
        callouts={filteredCallouts}
      />
    </div>
  );
}
