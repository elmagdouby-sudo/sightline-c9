import type {
  AbilityClass,
  OperatorHoldCluster,
  PhaseFilter,
  SideFilter,
  TeamBundle,
  TeamMapData,
  UtilityCluster,
  WeaponFilter,
} from '../types/scouting';

export interface UtilityFilterState {
  side: SideFilter;
  phase: PhaseFilter;
  abilityClass: AbilityClass;
  abilityId: string;
  agent: string;
  player: string;
  patch: string;
}

export interface OperatorFilterState {
  side: SideFilter;
  weapon: WeaponFilter;
  style: 'all' | 'aggressive_forward' | 'passive_pixel';
  player: string;
}

export interface FilteredCalloutStat {
  callout: string;
  rounds: number;
  casts: number;
  denomRounds: number;
  pct: number;
  buyPhasePct: number;
  u: number;
  v: number;
  topAbility: string;
  topAgent: string;
  topPlayer: string;
}

export const ABILITY_CLASS_META: {
  id: AbilityClass;
  label: string;
  color: string;
  priority?: boolean;
}[] = [
  { id: 'placeable', label: 'Placeables', color: '#f5b841', priority: true },
  { id: 'recon', label: 'Recon', color: '#00aeef' },
  { id: 'smoke', label: 'Smokes', color: '#94a3b8' },
  { id: 'stall', label: 'Stall / Molly', color: '#ff4655' },
  { id: 'flash', label: 'Flashes', color: '#fde047' },
  { id: 'mobility_ult', label: 'Mobility & Ults', color: '#a78bfa' },
  { id: 'all', label: 'All Utility', color: '#e2e8f0' },
];

export const PHASE_LABELS: { id: PhaseFilter; label: string; window: string }[] = [
  { id: 'all', label: 'Full Round', window: 'All' },
  { id: 'buy_phase', label: 'Buy Phase', window: 'Pre-Barrier' },
  { id: 'early', label: 'Early', window: '0–25s' },
  { id: 'mid', label: 'Mid', window: '25–55s' },
  { id: 'late', label: 'Late / Post', window: '55s+' },
];

export function filterUtilityClusters(
  mapData: TeamMapData | null,
  f: UtilityFilterState
): UtilityCluster[] {
  if (!mapData) return [];
  return mapData.utilityClusters.filter((c) => {
    if (f.side !== 'all' && c.side !== f.side) return false;
    if (f.phase !== 'all' && c.phase !== f.phase) return false;
    if (f.abilityClass !== 'all' && c.abilityClass !== f.abilityClass) return false;
    if (f.abilityId !== 'all' && c.abilityId !== f.abilityId) return false;
    if (f.agent !== 'all' && c.agent !== f.agent) return false;
    if (f.player !== 'all' && c.player !== f.player) return false;
    return f.patch === 'all' || c.patch === f.patch;
  });
}

export function aggregateCalloutsFromClusters(
  clusters: UtilityCluster[],
  mapData: TeamMapData | null,
  filters: UtilityFilterState
): FilteredCalloutStat[] {
  if (!mapData) return [];
  const side = filters.side;

  // Use exact distinct-round pre-computed calloutRollups whenever phase/agent/player/patch/abilityId are unfiltered
  const canUseExactRollup =
    side !== 'all' &&
    filters.abilityClass !== 'all' &&
    filters.phase === 'all' &&
    filters.abilityId === 'all' &&
    filters.agent === 'all' &&
    filters.player === 'all' &&
    filters.patch === 'all';

  if (canUseExactRollup) {
    const exact = mapData.calloutRollups
      .filter((r) => r.side === side && r.abilityClass === filters.abilityClass)
      .map((r) => ({
        callout: r.callout,
        rounds: r.rounds,
        casts: r.count,
        denomRounds: r.totalSideRounds,
        pct: Math.round(r.roundPct * 100),
        buyPhasePct: r.buyPhasePct,
        u: r.u,
        v: r.v,
        topAbility: r.topAbilityName,
        topAgent: r.topAgent,
        topPlayer: r.topPlayer,
      }));
    if (exact.length > 0) return exact;
  }

  if (clusters.length === 0) return [];
  const denom =
    side === 'defender'
      ? mapData.defenseRounds
      : side === 'attacker'
        ? mapData.attackRounds
        : mapData.defenseRounds + mapData.attackRounds;

  const grouped = new Map<
    string,
    {
      casts: number;
      maxRounds: number;
      sumRounds: number;
      buyCasts: number;
      sumU: number;
      sumV: number;
      abilities: Map<string, number>;
      agents: Map<string, number>;
      players: Map<string, number>;
    }
  >();

  for (const c of clusters) {
    let g = grouped.get(c.callout);
    if (!g) {
      g = {
        casts: 0,
        maxRounds: 0,
        sumRounds: 0,
        buyCasts: 0,
        sumU: 0,
        sumV: 0,
        abilities: new Map(),
        agents: new Map(),
        players: new Map(),
      };
      grouped.set(c.callout, g);
    }
    g.casts += c.count;
    g.maxRounds = Math.max(g.maxRounds, c.rounds);
    g.sumRounds += c.rounds;
    if (c.phase === 'buy_phase') g.buyCasts += c.count;
    g.sumU += c.u * c.count;
    g.sumV += c.v * c.count;
    g.abilities.set(c.abilityName, (g.abilities.get(c.abilityName) ?? 0) + c.count);
    g.agents.set(c.agent, (g.agents.get(c.agent) ?? 0) + c.count);
    g.players.set(c.player, (g.players.get(c.player) ?? 0) + c.count);
  }

  const pickTop = (m: Map<string, number>) => {
    let best = 'Unknown';
    let bestV = -1;
    for (const [k, v] of m.entries()) {
      if (v > bestV) {
        best = k;
        bestV = v;
      }
    }
    return best;
  };

  const out: FilteredCalloutStat[] = [];
  for (const [callout, g] of grouped.entries()) {
    // Cap conservatively by denominator rounds (exact rollup used when unfiltered by agent/player)
    const estRounds = Math.min(denom, Math.max(g.maxRounds, Math.round(g.sumRounds * 0.72)));
    out.push({
      callout,
      rounds: estRounds,
      casts: g.casts,
      denomRounds: denom,
      pct: denom > 0 ? Math.min(100, Math.round((estRounds / denom) * 100)) : 0,
      buyPhasePct: g.casts > 0 ? Math.round((g.buyCasts / g.casts) * 100) : 0,
      u: g.sumU / g.casts,
      v: g.sumV / g.casts,
      topAbility: pickTop(g.abilities),
      topAgent: pickTop(g.agents),
      topPlayer: pickTop(g.players),
    });
  }

  out.sort((a, b) => b.casts - a.casts || b.rounds - a.rounds);
  return out;
}

export function filterOperatorHolds(
  mapData: TeamMapData | null,
  f: OperatorFilterState
): OperatorHoldCluster[] {
  if (!mapData) return [];
  return mapData.operatorProfile.holdClusters.filter((h) => {
    if (f.side !== 'all' && h.side !== f.side) return false;
    if (f.weapon !== 'all' && h.weapon !== f.weapon) return false;
    if (f.style !== 'all' && h.style !== f.style) return false;
    return f.player === 'all' || h.player === f.player;
  });
}

export function buildCoachDossierMarkdown(
  team: TeamBundle,
  mapData: TeamMapData,
  topCallouts: FilteredCalloutStat[]
): string {
  const opDef = mapData.operatorProfile.defense;
  const opDefPct =
    opDef.fullBuyRounds > 0 ? Math.round((opDef.opRounds / opDef.fullBuyRounds) * 100) : 0;
  const opStyleTot = opDef.aggressiveCount + opDef.passiveCount;
  const aggPct = opStyleTot > 0 ? Math.round((opDef.aggressiveCount / opStyleTot) * 100) : 50;

  const lines: string[] = [
    `# Cloud9 Tactical Scouting Dossier — ${team.name} on ${mapData.displayName}`,
    ``,
    `**Circuit:** ${team.circuit}  `,
    `**Sample:** ${mapData.games} official games (${mapData.defenseRounds} defense rounds, ${mapData.attackRounds} attack rounds)  `,
    `**Map Record:** ${mapData.wins}W–${mapData.games - mapData.wins}L (${Math.round(mapData.winRate * 100)}%)  `,
    `**Patches Covered:** ${mapData.patches.join(', ') || 'N/A'}`,
    ``,
    `## 1. Priority Utility & Placeable Hotspots`,
  ];

  if (topCallouts.length === 0) {
    lines.push(`- No utility casts matched the active filter.`);
  } else {
    for (const c of topCallouts.slice(0, 6)) {
      lines.push(
        `- **${c.callout}**: ${c.rounds}/${c.denomRounds} rounds (${c.pct}%) — Primary: **${c.topAgent} ${c.topAbility}** (${c.topPlayer}), ${c.buyPhasePct}% deployed in Buy Phase`
      );
    }
  }

  lines.push(
    ``,
    `## 2. Operator & Heavy Weapon Profile (Defense)`,
    `- **Operator Possession Rate:** ${opDef.opRounds}/${opDef.fullBuyRounds} full-buy defense rounds (${opDefPct}%)`,
    `- **Odin Defense Rounds:** ${opDef.odinRounds}/${mapData.defenseRounds}`,
    `- **Defense Hold Style:** ${aggPct}% Aggressive Forward Angles vs ${100 - aggPct}% Passive Pixel-Angles`,
    `- **Operator Impact:** ${opDef.opKills} kills (${opDef.opFirstKills} first bloods) / ${opDef.opDeaths} deaths`
  );

  if (mapData.operatorProfile.holders.length > 0) {
    lines.push(``, `### Primary Snipers`);
    for (const h of mapData.operatorProfile.holders.slice(0, 4)) {
      lines.push(
        `- **${h.player}** (${h.agent}, ${h.weapon.toUpperCase()}, ${h.side}): ${h.rounds} rounds, ${h.kills}K/${h.deaths}D, ${h.aggressivePct}% aggressive, avg duel ${h.avgDistM}m`
      );
    }
  }

  lines.push(``, `## 3. Cloud9 Anti-Strat Recommendations`);
  if (mapData.antiStrats.length === 0) {
    lines.push(`- Sample size is small on this map; expand filter or inspect additional maps.`);
  } else {
    for (const a of mapData.antiStrats) {
      lines.push(`- **[${a.severity.toUpperCase()}] ${a.title}** (${a.evidence}): ${a.action}`);
    }
  }

  lines.push(
    ``,
    `---`,
    `_Generated by Sightline (Cloud9 x JetBrains Sky's The Limit 2026) from official GRID match telemetry and ability spatial supplements._`
  );

  return lines.join('\n');
}
