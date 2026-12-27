import React, { useMemo, useState } from 'react';
import { ArrowUpDown, CheckCircle2, Database } from 'lucide-react';
import type { DataProvenance, TeamBundle, TeamMapData } from '../types/scouting';

interface EvidenceLedgerViewProps {
  team: TeamBundle;
  mapData: TeamMapData;
  provenance: DataProvenance;
}

export const EvidenceLedgerView: React.FC<EvidenceLedgerViewProps> = ({
  team,
  mapData,
  provenance,
}) => {
  const [sortCol, setSortCol] = useState<'date' | 'opponent' | 'patch'>('date');
  const [sortAsc, setSortAsc] = useState(false);

  const sortedLedger = useMemo(() => {
    const copy = [...mapData.matchLedger];
    copy.sort((a, b) => {
      const av = a[sortCol] ?? '';
      const bv = b[sortCol] ?? '';
      return sortAsc ? av.localeCompare(bv) : bv.localeCompare(av);
    });
    return copy;
  }, [mapData.matchLedger, sortCol, sortAsc]);

  const toggleSort = (col: 'date' | 'opponent' | 'patch') => {
    if (sortCol === col) {
      setSortAsc(!sortAsc);
    } else {
      setSortCol(col);
      setSortAsc(false);
    }
  };

  return (
    <section className="workspace-scroll" aria-label="Match evidence ledger and GRID telemetry audit">
      <div className="stage-header">
        <div className="stage-title-group">
          <h2 className="stage-title">
            Evidence ledger — {team.name} on {mapData.displayName}
          </h2>
          <div className="stage-sub">
            Every tendency ratio in Sightline is backed by verified GRID series telemetry and spatial supplements.
          </div>
        </div>
      </div>

      {/* Match Ledger Responsive Table */}
      <div className="surface-box">
        <div
          className="table-wrapper"
          tabIndex={0}
          role="region"
          aria-labelledby="match-ledger-caption"
        >
          <table className="data-table">
            <caption id="match-ledger-caption">
              Official matches included for {team.name} on {mapData.displayName} ({sortedLedger.length} maps)
            </caption>
            <thead>
              <tr>
                <th scope="col">
                  <button
                    type="button"
                    className="btn-ghost"
                    style={{ border: 0, paddingInline: 0, background: 'transparent' }}
                    onClick={() => toggleSort('opponent')}
                  >
                    Opponent <ArrowUpDown size={12} aria-hidden="true" />
                  </button>
                </th>
                <th scope="col">Score</th>
                <th scope="col">Result</th>
                <th scope="col">
                  <button
                    type="button"
                    className="btn-ghost"
                    style={{ border: 0, paddingInline: 0, background: 'transparent' }}
                    onClick={() => toggleSort('patch')}
                  >
                    Patch <ArrowUpDown size={12} aria-hidden="true" />
                  </button>
                </th>
                <th scope="col">Event</th>
                <th scope="col">
                  <button
                    type="button"
                    className="btn-ghost"
                    style={{ border: 0, paddingInline: 0, background: 'transparent' }}
                    onClick={() => toggleSort('date')}
                  >
                    Date <ArrowUpDown size={12} aria-hidden="true" />
                  </button>
                </th>
              </tr>
            </thead>
            <tbody>
              {sortedLedger.map((row, idx) => (
                <tr key={`${row.date}-${row.opponent}-${idx}`}>
                  <th scope="row">{row.opponent}</th>
                  <td data-label="Score" style={{ fontFamily: 'var(--font-mono)' }}>
                    {row.score}
                  </td>
                  <td data-label="Result">
                    <span className={row.won ? 'result-win' : 'result-loss'}>
                      {row.won ? 'WIN' : 'LOSS'}
                    </span>
                  </td>
                  <td data-label="Patch" style={{ fontFamily: 'var(--font-mono)' }}>
                    {row.patch}
                  </td>
                  <td data-label="Event">{row.event}</td>
                  <td data-label="Date" style={{ fontFamily: 'var(--font-mono)' }}>
                    {row.date}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* GRID Telemetry Quality & Provenance Audit */}
      <div className="surface-box">
        <div className="section-heading">
          <span>GRID corpus &amp; spatial supplement quality audit</span>
          <Database size={16} color="var(--c9-azure)" aria-hidden="true" />
        </div>

        <div className="kpi-row" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))' }}>
          <div className="kpi-tile">
            <div className="kpi-label">Series ingested</div>
            <div className="kpi-value kpi-value--azure">{provenance.seriesAnalyzed}</div>
            <div className="kpi-sub">{provenance.gamesAnalyzed} valid finished maps</div>
          </div>
          <div className="kpi-tile">
            <div className="kpi-label">Rounds indexed</div>
            <div className="kpi-value">{provenance.roundsAnalyzed.toLocaleString()}</div>
            <div className="kpi-sub">{provenance.operatorRoundsTracked.toLocaleString()} Op rounds tracked</div>
          </div>
          <div className="kpi-tile">
            <div className="kpi-label">Utility casts mapped</div>
            <div className="kpi-value kpi-value--amber">
              {provenance.utilityCastsAnalyzed.toLocaleString()}
            </div>
            <div className="kpi-sub">
              {provenance.buyPhaseSetupsCaptured.toLocaleString()} Buy-Phase setups captured
            </div>
          </div>
          <div className="kpi-tile">
            <div className="kpi-label">5 Hz precision coverage</div>
            <div className="kpi-value" style={{ color: 'var(--signal-mint)' }}>
              {provenance.highRate5HzPct}%
            </div>
            <div className="kpi-sub">Remaining VCT 2025 at 1 Hz</div>
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            padding: 12,
            borderRadius: 'var(--radius-sm)',
            background: 'var(--bg-inset)',
            border: '1px solid var(--border-subtle)',
            fontSize: '0.82rem',
            color: 'var(--ink-secondary)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 7, color: 'var(--ink-primary)', fontWeight: 600 }}>
            <CheckCircle2 size={15} color="var(--signal-mint)" aria-hidden="true" />
            Data hygiene &amp; GRID license compliance
          </div>
          <span>
            • Excluded {provenance.invalidSeriesExcluded} GRID-invalidated series (<code>session_valid: false</code>) and dropped {provenance.rolledBackGamesExcluded} rolled-back games (<code>series-!started-game</code>).
          </span>
          <span>
            • Captured pre-round sentinel placements from <code>val-ability-supplements</code> (<code>in_grid: false</code> during freezetime) and corrected <code>gap_exceeded</code> records by selecting the nearest valid movement frame.
          </span>
          <span>
            • Zero raw GRID <code>.jsonl.zst</code> feeds or metadata tables are stored in this application; only non-reconstructible aggregate tactical statistics are served for live judging. VALORANT is a trademark of Riot Games, Inc. Match data provided by GRID. Not endorsed by Riot Games.
          </span>
        </div>
      </div>
    </section>
  );
};
