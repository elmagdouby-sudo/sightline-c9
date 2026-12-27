import React from 'react';
import { Crosshair, Flame, ShieldAlert, TrendingUp } from 'lucide-react';
import type {
  AntiStratItem,
  OperatorHoldCluster,
  TeamBundle,
  TeamMapData,
  WorkbenchMode,
} from '../types/scouting';
import type { FilteredCalloutStat, OperatorFilterState } from '../lib/scouting';

interface CoachBriefingRailProps {
  mode: WorkbenchMode;
  team: TeamBundle;
  mapData: TeamMapData;
  callouts: FilteredCalloutStat[];
  totalCasts: number;
  buyPhaseShare: number;
  selectedZone: string | null;
  onSelectZone: (zone: string | null) => void;
  opFilters: OperatorFilterState;
  filteredOpHolds: OperatorHoldCluster[];
}

export const CoachBriefingRail: React.FC<CoachBriefingRailProps> = ({
  mode,
  team,
  mapData,
  callouts,
  totalCasts,
  buyPhaseShare,
  selectedZone,
  onSelectZone,
  opFilters,
  filteredOpHolds,
}) => {
  const opProfile = mapData.operatorProfile;
  const activeSideOp = opFilters.side === 'attacker' ? opProfile.attack : opProfile.defense;
  const opBuyPct =
    activeSideOp.fullBuyRounds > 0
      ? Math.round((activeSideOp.opRounds / activeSideOp.fullBuyRounds) * 100)
      : 0;
  const styleTotal = activeSideOp.aggressiveCount + activeSideOp.passiveCount;
  const aggPct =
    styleTotal > 0 ? Math.round((activeSideOp.aggressiveCount / styleTotal) * 100) : 50;
  const pasPct = 100 - aggPct;

  const filteredHolders = opProfile.holders.filter((h) => {
    if (opFilters.side !== 'all' && h.side !== opFilters.side) return false;
    if (opFilters.weapon !== 'all' && h.weapon !== opFilters.weapon) return false;
    return opFilters.player === 'all' || h.player === opFilters.player;
  });

  const renderAntiStratCard = (a: AntiStratItem) => (
    <button
      key={a.id}
      type="button"
      className={`antistrat-card antistrat-card--${a.severity}`}
      onClick={() => onSelectZone(a.callout)}
    >
      <div className="antistrat-head">
        <span className={`sev-pill sev-pill--${a.severity}`}>
          {a.severity === 'critical' ? 'High priority' : a.severity === 'high' ? 'Priority' : 'Watch'}
        </span>
        <span className="section-meta">{a.evidence}</span>
      </div>
      <h4 className="antistrat-title">{a.title}</h4>
      <p className="antistrat-action">{a.action}</p>
      <div className="tag-row">
        {a.tags.map((t) => (
          <span key={t} className="micro-tag">
            {t}
          </span>
        ))}
      </div>
    </button>
  );

  if (mode === 'operator') {
    return (
      <aside className="rail-right" aria-label="Operator and sniper profiler briefing">
        <div className="panel-block">
          <div className="section-heading">
            <span>
              {opFilters.side === 'attacker' ? 'Attack' : 'Defense'} Operator economy
            </span>
            <Crosshair size={14} color="var(--val-crimson)" aria-hidden="true" />
          </div>

          <div className="kpi-row">
            <div className="kpi-tile">
              <div className="kpi-label">Op full-buy rate</div>
              <div className="kpi-value kpi-value--crimson">{opBuyPct}%</div>
              <div className="kpi-sub">
                {activeSideOp.opRounds}/{activeSideOp.fullBuyRounds} full-buy rds
              </div>
            </div>
            <div className="kpi-tile">
              <div className="kpi-label">Op impact (K / D)</div>
              <div className="kpi-value kpi-value--azure">
                {activeSideOp.opKills}/{activeSideOp.opDeaths}
              </div>
              <div className="kpi-sub">{activeSideOp.opFirstKills} opening bloods</div>
            </div>
          </div>

          <div className="kpi-row">
            <div className="kpi-tile">
              <div className="kpi-label">Odin rounds</div>
              <div className="kpi-value kpi-value--amber">{activeSideOp.odinRounds}</div>
              <div className="kpi-sub">of {activeSideOp.totalRounds} side rounds</div>
            </div>
            <div className="kpi-tile">
              <div className="kpi-label">Mapped duels</div>
              <div className="kpi-value">{filteredOpHolds.length}</div>
              <div className="kpi-sub">click red/blue pins</div>
            </div>
          </div>
        </div>

        {/* Aggressive Forward vs Passive Pixel-Angle Split */}
        <div className="panel-block">
          <div className="section-heading">
            <span>Hold posture profile</span>
            <span className="section-meta">{styleTotal} classified duels</span>
          </div>
          <div className="split-meter" role="img" aria-label={`${aggPct}% aggressive forward holds, ${pasPct}% passive pixel-angle holds`}>
            <div className="split-agg" style={{ inlineSize: `${aggPct}%` }} />
            <div className="split-pas" style={{ inlineSize: `${pasPct}%` }} />
          </div>
          <div className="split-legend">
            <span style={{ color: '#ff8e97' }}>{aggPct}% Aggressive forward</span>
            <span style={{ color: '#79dcff' }}>{pasPct}% Passive pixel</span>
          </div>
        </div>

        {/* Primary Holders & Agent Shifts */}
        <div className="panel-block">
          <div className="section-heading">
            <span>Primary sniper holders</span>
            <span className="section-meta">{filteredHolders.length} profiles</span>
          </div>
          {filteredHolders.length === 0 ? (
            <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--ink-muted)' }}>
              No Operator or Odin buys matched this side and weapon filter on {mapData.displayName}.
            </p>
          ) : (
            <div className="evidence-list">
              {filteredHolders.slice(0, 6).map((h, i) => (
                <div key={`${h.player}-${h.agent}-${h.weapon}-${h.side}-${i}`} className="evidence-row" style={{ cursor: 'default' }}>
                  <div className="evidence-row-top">
                    <span className="evidence-zone">
                      {h.player}{' '}
                      <span style={{ color: 'var(--c9-azure)', fontWeight: 500 }}>({h.agent})</span>
                    </span>
                    <span className="evidence-ratio">
                      {h.rounds} rds ({Math.round(h.fullBuyShare * 100)}%)
                    </span>
                  </div>
                  <div className="evidence-bar-track">
                    <div
                      className="evidence-bar-fill evidence-bar-fill--crimson"
                      style={{ inlineSize: `${Math.min(100, Math.round(h.fullBuyShare * 100))}%` }}
                    />
                  </div>
                  <div className="evidence-row-sub">
                    <span>
                      {h.weapon.toUpperCase()} · {h.kills}K/{h.deaths}D ({h.firstKills} FK)
                    </span>
                    <span>
                      {h.aggressivePct}% agg{h.avgDistM > 0 ? ` · ${h.avgDistM}m` : ''}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Patch Shifts */}
        {opProfile.patchShifts.length > 0 && (
          <div className="panel-block">
            <div className="section-heading">
              <span>Operator shift across patches</span>
              <TrendingUp size={14} color="var(--c9-azure)" aria-hidden="true" />
            </div>
            <div className="evidence-list">
              {opProfile.patchShifts.map((ps) => (
                <div key={ps.patch} className="evidence-row" style={{ cursor: 'default' }}>
                  <div className="evidence-row-top">
                    <span className="evidence-zone">Patch {ps.patch}</span>
                    <span className="evidence-ratio">
                      Def {ps.defOpRounds}/{ps.defFullBuyRounds} ({Math.round(ps.defOpRate * 100)}%)
                    </span>
                  </div>
                  <div className="evidence-row-sub">
                    <span>Primary holder: {ps.primaryHolder}</span>
                    <span>
                      Atk {ps.atkOpRounds}/{ps.atkFullBuyRounds}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </aside>
    );
  }

  return (
    <aside className="rail-right" aria-label="Coach utility evidence and anti-strat briefing">
      {/* Sample & Evidence Header KPIs */}
      <div className="panel-block">
        <div className="section-heading">
          <span>Sample &amp; confidence</span>
          <span className="section-meta">{mapData.games} official games</span>
        </div>

        <div className="kpi-row">
          <div className="kpi-tile">
            <div className="kpi-label">Filtered utility casts</div>
            <div className="kpi-value kpi-value--azure">{totalCasts.toLocaleString()}</div>
            <div className="kpi-sub">{buyPhaseShare}% pre-barrier setups</div>
          </div>
          <div className="kpi-tile">
            <div className="kpi-label">Map win rate</div>
            <div className="kpi-value">
              {Math.round(mapData.winRate * 100)}%
            </div>
            <div className="kpi-sub">
              {mapData.wins}W–{mapData.games - mapData.wins}L ({mapData.defenseRounds}D/{mapData.attackRounds}A)
            </div>
          </div>
        </div>
      </div>

      {/* Top Ranked Callout Hotspots (Hard Numbers) */}
      <div className="panel-block">
        <div className="section-heading">
          <span>Top utility hotspots</span>
          <Flame size={14} color="var(--signal-amber)" aria-hidden="true" />
        </div>

        {callouts.length === 0 ? (
          <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--ink-muted)' }}>
            No casts matched the active filters. Try widening the phase, agent, or ability class filter.
          </p>
        ) : (
          <div className="evidence-list">
            {callouts.slice(0, 7).map((c) => (
              <button
                key={c.callout}
                type="button"
                className="evidence-row"
                aria-pressed={selectedZone === c.callout}
                onClick={() => onSelectZone(selectedZone === c.callout ? null : c.callout)}
              >
                <div className="evidence-row-top">
                  <span className="evidence-zone">{c.callout}</span>
                  <span className="evidence-ratio">
                    {c.rounds}/{c.denomRounds} rds ({c.pct}%)
                  </span>
                </div>
                <div className="evidence-bar-track">
                  <div
                    className={`evidence-bar-fill ${c.pct >= 55 ? 'evidence-bar-fill--crimson' : ''}`}
                    style={{ inlineSize: `${Math.max(4, c.pct)}%` }}
                  />
                </div>
                <div className="evidence-row-sub">
                  <span>
                    {c.topAgent} {c.topAbility} ({c.topPlayer})
                  </span>
                  <span>
                    {c.casts} casts · {c.buyPhasePct}% buy
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Cloud9 Anti-Strat / Self-Scout Playbook */}
      <div className="panel-block">
        <div className="section-heading">
          <span>{team.isCloud9 ? 'Cloud9 self-scout alerts' : 'Cloud9 anti-strat playbook'}</span>
          <ShieldAlert size={14} color="var(--val-crimson)" aria-hidden="true" />
        </div>

        {mapData.antiStrats.length === 0 ? (
          <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--ink-muted)' }}>
            Select a map with more defense rounds to unlock automated counter-utility briefings.
          </p>
        ) : (
          <div className="antistrat-list">
            {mapData.antiStrats.map(renderAntiStratCard)}
          </div>
        )}
      </div>
    </aside>
  );
};
