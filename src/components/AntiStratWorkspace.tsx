import React from 'react';
import { ArrowUpRight, ShieldAlert, ShieldCheck, Target, Users } from 'lucide-react';
import type { TeamBundle, TeamMapData } from '../types/scouting';

interface AntiStratWorkspaceProps {
  team: TeamBundle;
  mapData: TeamMapData;
  c9CompareBundle: TeamBundle | null;
  onJumpToMapZone: (zone: string, targetMode: 'utility' | 'operator') => void;
  onOpenDossier: () => void;
}

export const AntiStratWorkspace: React.FC<AntiStratWorkspaceProps> = ({
  team,
  mapData,
  c9CompareBundle,
  onJumpToMapZone,
  onOpenDossier,
}) => {
  const c9Map = c9CompareBundle?.maps[mapData.map] ?? null;

  const oppOpDef = mapData.operatorProfile.defense;
  const oppOpRate =
    oppOpDef.fullBuyRounds > 0
      ? Math.round((oppOpDef.opRounds / oppOpDef.fullBuyRounds) * 100)
      : 0;
  const oppAggTotal = oppOpDef.aggressiveCount + oppOpDef.passiveCount;
  const oppAggPct =
    oppAggTotal > 0 ? Math.round((oppOpDef.aggressiveCount / oppAggTotal) * 100) : 50;

  const c9OpDef = c9Map?.operatorProfile.defense ?? null;
  const c9OpRate =
    c9OpDef && c9OpDef.fullBuyRounds > 0
      ? Math.round((c9OpDef.opRounds / c9OpDef.fullBuyRounds) * 100)
      : null;

  const oppPlaceables = mapData.calloutRollups
    .filter((c) => c.side === 'defender' && c.abilityClass === 'placeable')
    .slice(0, 5);

  const c9Placeables = c9Map
    ? c9Map.calloutRollups
        .filter((c) => c.side === 'defender' && c.abilityClass === 'placeable')
        .slice(0, 5)
    : [];

  return (
    <section className="workspace-scroll" aria-label="Anti-Strat and Cloud9 Self-Scout Playbook">
      <div className="stage-header">
        <div className="stage-title-group">
          <h2 className="stage-title">
            {team.isCloud9
              ? `${team.name} self-scouting audit on ${mapData.displayName}`
              : `Cloud9 anti-strat playbook vs ${team.name} on ${mapData.displayName}`}
          </h2>
          <div className="stage-sub">
            <span className="evidence-chip">{mapData.games} games analyzed</span>
            <span className="evidence-chip">
              {mapData.defenseRounds} defense / {mapData.attackRounds} attack rounds
            </span>
            <span className="evidence-chip">Win rate {Math.round(mapData.winRate * 100)}%</span>
          </div>
        </div>
        <button type="button" className="btn-primary" onClick={onOpenDossier}>
          Export printable brief
        </button>
      </div>

      {/* Automated Actionable Counter-Strategies */}
      <div className="surface-box">
        <div className="section-heading">
          <span>
            {team.isCloud9 ? 'Predictable habits opponents can punish' : 'Actionable counter-strategies for Cloud9'}
          </span>
          <ShieldAlert size={16} color="var(--val-crimson)" aria-hidden="true" />
        </div>

        {mapData.antiStrats.length === 0 ? (
          <p style={{ margin: 0, color: 'var(--ink-muted)' }}>
            Limited sample size on this map. Switch to another map with 2+ official games for high-confidence counter-play.
          </p>
        ) : (
          <div className="grid-2-col">
            {mapData.antiStrats.map((a) => (
              <article
                key={a.id}
                className={`antistrat-card antistrat-card--${a.severity}`}
                style={{ cursor: 'default' }}
              >
                <div className="antistrat-head">
                  <span className={`sev-pill sev-pill--${a.severity}`}>
                    {a.severity === 'critical'
                      ? 'High priority'
                      : a.severity === 'high'
                        ? 'Priority'
                        : 'Watch'}
                  </span>
                  <span className="section-meta">{a.evidence}</span>
                </div>
                <h3 className="antistrat-title">{a.title}</h3>
                <p className="antistrat-action">{a.action}</p>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                    marginBlockStart: 4,
                  }}
                >
                  <div className="tag-row">
                    {a.tags.map((t) => (
                      <span key={t} className="micro-tag">
                        {t}
                      </span>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="btn-ghost"
                    onClick={() =>
                      onJumpToMapZone(
                        a.callout,
                        a.category === 'operator_counter' || a.category === 'heavy_weapon'
                          ? 'operator'
                          : 'utility'
                      )
                    }
                  >
                    Inspect zone
                    <ArrowUpRight size={13} aria-hidden="true" />
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {/* Head-to-Head Benchmark vs Cloud9 */}
      <div className="grid-2-col">
        <div className="surface-box">
          <div className="section-heading">
            <span>{team.name} — Placeable defense anchors</span>
            <Target size={15} color="var(--signal-amber)" aria-hidden="true" />
          </div>
          {oppPlaceables.length === 0 ? (
            <p style={{ margin: 0, color: 'var(--ink-muted)', fontSize: '0.84rem' }}>
              No recurring defense placeables recorded on {mapData.displayName}.
            </p>
          ) : (
            <div className="evidence-list">
              {oppPlaceables.map((c) => (
                <button
                  key={`${c.callout}-${c.topAbility}`}
                  type="button"
                  className="evidence-row"
                  onClick={() => onJumpToMapZone(c.callout, 'utility')}
                >
                  <div className="evidence-row-top">
                    <span className="evidence-zone">{c.callout}</span>
                    <span className="evidence-ratio">
                      {c.rounds}/{c.totalSideRounds} rds ({Math.round(c.roundPct * 100)}%)
                    </span>
                  </div>
                  <div className="evidence-bar-track">
                    <div
                      className="evidence-bar-fill evidence-bar-fill--crimson"
                      style={{ inlineSize: `${Math.round(c.roundPct * 100)}%` }}
                    />
                  </div>
                  <div className="evidence-row-sub">
                    <span>
                      {c.topAgent} {c.topAbilityName} ({c.topPlayer})
                    </span>
                    <span>{c.buyPhasePct}% buy phase</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="surface-box">
          <div className="section-heading">
            <span>
              {c9CompareBundle
                ? `${c9CompareBundle.name} benchmark on ${mapData.displayName}`
                : 'Cloud9 benchmark comparison'}
            </span>
            <ShieldCheck size={15} color="var(--c9-azure)" aria-hidden="true" />
          </div>

          {!c9Map ? (
            <p style={{ margin: 0, color: 'var(--ink-muted)', fontSize: '0.84rem' }}>
              {c9CompareBundle?.name ?? 'Cloud9'} has no recorded official matches on {mapData.displayName} in this dataset.
            </p>
          ) : (
            <>
              <div className="kpi-row">
                <div className="kpi-tile">
                  <div className="kpi-label">Defense Op rate (Target vs C9)</div>
                  <div className="kpi-value">
                    <span style={{ color: 'var(--val-crimson)' }}>{oppOpRate}%</span>{' '}
                    <span style={{ fontSize: '0.9rem', color: 'var(--ink-muted)' }}>vs</span>{' '}
                    <span style={{ color: 'var(--c9-azure)' }}>{c9OpRate ?? 0}%</span>
                  </div>
                  <div className="kpi-sub">
                    Target {oppAggPct}% aggressive holds
                  </div>
                </div>
                <div className="kpi-tile">
                  <div className="kpi-label">{c9CompareBundle?.name} map record</div>
                  <div className="kpi-value kpi-value--azure">
                    {Math.round(c9Map.winRate * 100)}%
                  </div>
                  <div className="kpi-sub">
                    {c9Map.wins}W–{c9Map.games - c9Map.wins}L ({c9Map.defenseRounds}D/{c9Map.attackRounds}A)
                  </div>
                </div>
              </div>

              <div className="evidence-list">
                {c9Placeables.slice(0, 3).map((c) => (
                  <div key={`c9-${c.callout}-${c.topAbility}`} className="evidence-row" style={{ cursor: 'default' }}>
                    <div className="evidence-row-top">
                      <span className="evidence-zone">C9: {c.callout}</span>
                      <span className="evidence-ratio" style={{ color: 'var(--c9-azure)' }}>
                        {c.rounds}/{c.totalSideRounds} rds ({Math.round(c.roundPct * 100)}%)
                      </span>
                    </div>
                    <div className="evidence-row-sub">
                      <span>
                        {c.topAgent} {c.topAbilityName} ({c.topPlayer})
                      </span>
                      <span>{c.buyPhasePct}% buy phase</span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Observed Team Compositions */}
      {mapData.compositions.length > 0 && (
        <div className="surface-box">
          <div className="section-heading">
            <span>{team.name} agent compositions on {mapData.displayName}</span>
            <Users size={15} color="var(--c9-azure)" aria-hidden="true" />
          </div>
          <div className="evidence-list">
            {mapData.compositions.map((comp) => (
              <div key={comp.agents} className="evidence-row" style={{ cursor: 'default' }}>
                <div className="evidence-row-top">
                  <span className="evidence-zone">{comp.agents}</span>
                  <span className="evidence-ratio">
                    {comp.games}/{mapData.games} games ({Math.round((comp.games / Math.max(1, mapData.games)) * 100)}%)
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
};
