import React, { useMemo, useState } from 'react';
import { Filter, RotateCcw, Search, Shield, Swords } from 'lucide-react';
import type {
  AbilityClass,
  ManifestTeam,
  TeamBundle,
  TeamMapData,
  WeaponFilter,
  WorkbenchMode,
} from '../types/scouting';
import {
  ABILITY_CLASS_META,
  type OperatorFilterState,
  type UtilityFilterState,
} from '../lib/scouting';

interface FilterConsoleProps {
  mode: WorkbenchMode;
  teams: ManifestTeam[];
  selectedTeamId: string;
  onSelectTeam: (teamId: string) => void;
  teamBundle: TeamBundle | null;
  selectedMap: string;
  onSelectMap: (mapId: string) => void;
  mapData: TeamMapData | null;
  utilFilters: UtilityFilterState;
  onChangeUtilFilters: (next: UtilityFilterState) => void;
  opFilters: OperatorFilterState;
  onChangeOpFilters: (next: OperatorFilterState) => void;
  onResetFilters: () => void;
}

export const FilterConsole: React.FC<FilterConsoleProps> = ({
  mode,
  teams,
  selectedTeamId,
  onSelectTeam,
  teamBundle,
  selectedMap,
  onSelectMap,
  mapData,
  utilFilters,
  onChangeUtilFilters,
  opFilters,
  onChangeOpFilters,
  onResetFilters,
}) => {
  const [teamQuery, setTeamQuery] = useState('');
  const [circuitFilter, setCircuitFilter] = useState<'all' | 'vct' | 'gc'>('all');

  const filteredTeams = useMemo(() => {
    const q = teamQuery.trim().toLowerCase();
    return teams.filter((t) => {
      if (circuitFilter === 'vct' && !t.circuit.includes('VCT')) return false;
      if (circuitFilter === 'gc' && !t.circuit.includes('Game Changers')) return false;
      return !q || t.name.toLowerCase().includes(q);
    });
  }, [teams, teamQuery, circuitFilter]);

  const availableAbilities = useMemo(() => {
    if (!mapData) return [];
    const seen = new Map<string, string>();
    for (const c of mapData.utilityClusters) {
      if (utilFilters.abilityClass !== 'all' && c.abilityClass !== utilFilters.abilityClass) {
        continue;
      }
      if (!seen.has(c.abilityId)) {
        seen.set(c.abilityId, c.abilityName);
      }
    }
    return Array.from(seen.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  }, [mapData, utilFilters.abilityClass]);

  const mapEntries = useMemo(() => {
    if (!teamBundle) return [];
    return Object.values(teamBundle.maps).sort((a, b) => b.games - a.games);
  }, [teamBundle]);

  const currentSide = mode === 'operator' ? opFilters.side : utilFilters.side;
  const setSide = (side: 'all' | 'defender' | 'attacker') => {
    if (mode === 'operator') {
      onChangeOpFilters({ ...opFilters, side });
    } else {
      onChangeUtilFilters({ ...utilFilters, side });
    }
  };

  return (
    <aside className="rail-left" aria-label="Scouting filter console">
      {/* Team & Opponent Selector */}
      <div className="panel-block">
        <div className="section-heading">
          <span>Target team</span>
          <span className="section-meta">{filteredTeams.length} teams</span>
        </div>

        <div className="segmented" role="group" aria-label="Circuit filter">
          <button
            type="button"
            className="seg-btn"
            aria-pressed={circuitFilter === 'all'}
            onClick={() => setCircuitFilter('all')}
          >
            All
          </button>
          <button
            type="button"
            className="seg-btn"
            aria-pressed={circuitFilter === 'vct'}
            onClick={() => setCircuitFilter('vct')}
          >
            VCT
          </button>
          <button
            type="button"
            className="seg-btn"
            aria-pressed={circuitFilter === 'gc'}
            onClick={() => setCircuitFilter('gc')}
          >
            GC
          </button>
        </div>

        <label className="field-label" htmlFor="team-search-input">
          <span className="visually-hidden">Search teams</span>
          <div style={{ position: 'relative' }}>
            <Search
              size={14}
              aria-hidden="true"
              style={{
                position: 'absolute',
                insetInlineStart: 10,
                insetBlockStart: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--ink-muted)',
                pointerEvents: 'none',
              }}
            />
            <input
              id="team-search-input"
              type="search"
              className="search-input"
              style={{ paddingInlineStart: 30 }}
              placeholder="Search Cloud9, G2, Sentinels..."
              value={teamQuery}
              onChange={(e) => setTeamQuery(e.target.value)}
            />
          </div>
        </label>

        <div className="team-scroll" role="group" aria-label="Select team to scout">
          {filteredTeams.map((t) => (
            <button
              key={t.teamId}
              type="button"
              className={`team-option ${t.isCloud9 ? 'team-option--c9' : ''}`}
              aria-pressed={selectedTeamId === t.teamId}
              onClick={() => onSelectTeam(t.teamId)}
            >
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {t.name}
                {t.isCloud9 && <span className="c9-tag">Self</span>}
              </span>
              <span className="team-badge">{t.totalGames}g</span>
            </button>
          ))}
        </div>
      </div>

      {/* Map Selector */}
      <div className="panel-block">
        <div className="section-heading">
          <span>Map pool</span>
          <span className="section-meta">{mapEntries.length} maps</span>
        </div>
        <div className="map-grid" role="group" aria-label="Select VALORANT map">
          {mapEntries.map((m) => (
            <button
              key={m.map}
              type="button"
              className="map-chip"
              aria-pressed={selectedMap === m.map}
              onClick={() => onSelectMap(m.map)}
            >
              <span>{m.displayName}</span>
              <span className="map-chip-count">{m.games}g</span>
            </button>
          ))}
        </div>
      </div>

      {/* Side Toggle */}
      <div className="panel-block">
        <div className="section-heading">
          <span>Side focus</span>
          <button
            type="button"
            className="btn-ghost"
            style={{ minBlockSize: 26, paddingInline: 7, fontSize: '0.73rem' }}
            onClick={onResetFilters}
          >
            <RotateCcw size={12} aria-hidden="true" />
            Reset
          </button>
        </div>

        <div className="segmented" role="group" aria-label="Side filter">
          <button
            type="button"
            className="seg-btn seg-btn--def"
            aria-pressed={currentSide === 'defender'}
            onClick={() => setSide('defender')}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <Shield size={12} aria-hidden="true" />
              Defense
            </span>
          </button>
          <button
            type="button"
            className="seg-btn seg-btn--atk"
            aria-pressed={currentSide === 'attacker'}
            onClick={() => setSide('attacker')}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <Swords size={12} aria-hidden="true" />
              Attack
            </span>
          </button>
          <button
            type="button"
            className="seg-btn"
            aria-pressed={currentSide === 'all'}
            onClick={() => setSide('all')}
          >
            Both
          </button>
        </div>
      </div>

      {/* Mode-Specific Filters */}
      {mode === 'operator' ? (
        <div className="panel-block">
          <div className="section-heading">
            <span>Heavy weapon filters</span>
            <Filter size={13} color="var(--ink-muted)" aria-hidden="true" />
          </div>

          <div className="segmented" role="group" aria-label="Weapon filter">
            {(['operator', 'odin', 'all'] as WeaponFilter[]).map((w) => (
              <button
                key={w}
                type="button"
                className="seg-btn"
                aria-pressed={opFilters.weapon === w}
                onClick={() => onChangeOpFilters({ ...opFilters, weapon: w })}
              >
                {w === 'all' ? 'Both' : w === 'operator' ? 'Operator' : 'Odin'}
              </button>
            ))}
          </div>

          <div className="segmented" role="group" aria-label="Hold style filter">
            <button
              type="button"
              className="seg-btn"
              aria-pressed={opFilters.style === 'all'}
              onClick={() => onChangeOpFilters({ ...opFilters, style: 'all' })}
            >
              All angles
            </button>
            <button
              type="button"
              className="seg-btn seg-btn--atk"
              aria-pressed={opFilters.style === 'aggressive_forward'}
              onClick={() => onChangeOpFilters({ ...opFilters, style: 'aggressive_forward' })}
            >
              Aggressive
            </button>
            <button
              type="button"
              className="seg-btn seg-btn--def"
              aria-pressed={opFilters.style === 'passive_pixel'}
              onClick={() => onChangeOpFilters({ ...opFilters, style: 'passive_pixel' })}
            >
              Passive
            </button>
          </div>

          <label className="field-label" htmlFor="op-player-select">
            Player
            <select
              id="op-player-select"
              className="tactical-select"
              value={opFilters.player}
              onChange={(e) => onChangeOpFilters({ ...opFilters, player: e.target.value })}
            >
              <option value="all">All players</option>
              {(mapData?.players ?? []).map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : (
        <div className="panel-block">
          <div className="section-heading">
            <span>Utility class</span>
            <span className="section-meta">Placeables first</span>
          </div>

          <div className="pill-cloud" role="group" aria-label="Ability class filter">
            {ABILITY_CLASS_META.map((cls) => (
              <button
                key={cls.id}
                type="button"
                className={`ability-pill ${cls.priority ? 'ability-pill--priority' : ''}`}
                aria-pressed={utilFilters.abilityClass === cls.id}
                onClick={() =>
                  onChangeUtilFilters({
                    ...utilFilters,
                    abilityClass: cls.id as AbilityClass,
                    abilityId: 'all',
                  })
                }
              >
                <span
                  className="swatch-dot"
                  style={{ backgroundColor: cls.color }}
                  aria-hidden="true"
                />
                {cls.label}
              </button>
            ))}
          </div>

          <label className="field-label" htmlFor="ability-select">
            Specific ability
            <select
              id="ability-select"
              className="tactical-select"
              value={utilFilters.abilityId}
              onChange={(e) =>
                onChangeUtilFilters({ ...utilFilters, abilityId: e.target.value })
              }
            >
              <option value="all">All matching abilities ({availableAbilities.length})</option>
              {availableAbilities.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <div className="field-grid-2">
            <label className="field-label" htmlFor="agent-select">
              Agent
              <select
                id="agent-select"
                className="tactical-select"
                value={utilFilters.agent}
                onChange={(e) => onChangeUtilFilters({ ...utilFilters, agent: e.target.value })}
              >
                <option value="all">All agents</option>
                {(mapData?.agents ?? []).map((a) => (
                  <option key={a} value={a}>
                    {a}
                  </option>
                ))}
              </select>
            </label>

            <label className="field-label" htmlFor="player-select">
              Player
              <select
                id="player-select"
                className="tactical-select"
                value={utilFilters.player}
                onChange={(e) => onChangeUtilFilters({ ...utilFilters, player: e.target.value })}
              >
                <option value="all">All players</option>
                {(mapData?.players ?? []).map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="field-label" htmlFor="patch-select">
            Patch version
            <select
              id="patch-select"
              className="tactical-select"
              value={utilFilters.patch}
              onChange={(e) => onChangeUtilFilters({ ...utilFilters, patch: e.target.value })}
            >
              <option value="all">All patches ({mapData?.patches.length ?? 0})</option>
              {(mapData?.patches ?? []).map((p) => (
                <option key={p} value={p}>
                  Patch {p}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
    </aside>
  );
};
