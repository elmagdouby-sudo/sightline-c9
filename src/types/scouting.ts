export type SideFilter = 'all' | 'defender' | 'attacker';
export type PhaseFilter = 'all' | 'buy_phase' | 'early' | 'mid' | 'late';
export type AbilityClass =
  | 'all'
  | 'placeable'
  | 'recon'
  | 'smoke'
  | 'stall'
  | 'flash'
  | 'mobility_ult';
export type WorkbenchMode = 'utility' | 'operator' | 'antistrat' | 'ledger';
export type WeaponFilter = 'all' | 'operator' | 'odin';

export interface MapCalloutPoint {
  name: string;
  u: number;
  v: number;
  isSite: boolean;
}

export interface MapMeta {
  id: string;
  displayName: string;
  image: string;
  callouts: MapCalloutPoint[];
}

export interface ManifestTeam {
  teamId: string;
  name: string;
  isCloud9: boolean;
  circuit: string;
  totalGames: number;
  totalWins: number;
  totalRounds: number;
  opBuyRate: number;
  maps: string[];
  events: string[];
}

export interface DataProvenance {
  source: string;
  seriesAnalyzed: number;
  gamesAnalyzed: number;
  roundsAnalyzed: number;
  utilityCastsAnalyzed: number;
  buyPhaseSetupsCaptured: number;
  operatorRoundsTracked: number;
  highRate5HzPct: number;
  invalidSeriesExcluded: number;
  rolledBackGamesExcluded: number;
  events: string[];
  patches: string[];
}

export interface ScoutingManifest {
  generatedAt: string;
  provenance: DataProvenance;
  maps: Record<string, MapMeta>;
  teams: ManifestTeam[];
}

export interface UtilityCluster {
  u: number;
  v: number;
  du: number;
  dv: number;
  count: number;
  rounds: number;
  side: 'defender' | 'attacker';
  phase: 'buy_phase' | 'early' | 'mid' | 'late';
  abilityClass: Exclude<AbilityClass, 'all'>;
  abilityId: string;
  abilityName: string;
  agent: string;
  player: string;
  patch: string;
  callout: string;
}

export interface CalloutRollup {
  callout: string;
  side: 'defender' | 'attacker';
  abilityClass: Exclude<AbilityClass, 'all'>;
  rounds: number;
  totalSideRounds: number;
  roundPct: number;
  count: number;
  buyPhasePct: number;
  u: number;
  v: number;
  topAbility: string;
  topAbilityName: string;
  topAgent: string;
  topPlayer: string;
}

export interface OperatorSideStats {
  opRounds: number;
  fullBuyRounds: number;
  totalRounds: number;
  odinRounds: number;
  opKills: number;
  opDeaths: number;
  opFirstKills: number;
  aggressiveCount: number;
  passiveCount: number;
}

export interface OperatorHolder {
  player: string;
  agent: string;
  weapon: 'operator' | 'odin';
  side: 'defender' | 'attacker';
  rounds: number;
  fullBuyShare: number;
  kills: number;
  deaths: number;
  firstKills: number;
  aggressivePct: number;
  avgDistM: number;
}

export interface OperatorHoldCluster {
  u: number;
  v: number;
  tu: number | null;
  tv: number | null;
  side: 'defender' | 'attacker';
  weapon: 'operator' | 'odin';
  style: 'aggressive_forward' | 'passive_pixel';
  callout: string;
  player: string;
  agent: string;
  engagements: number;
  kills: number;
  avgDistM: number;
  avgElapsedSec: number;
}

export interface PatchOpShift {
  patch: string;
  defOpRounds: number;
  defFullBuyRounds: number;
  defOpRate: number;
  atkOpRounds: number;
  atkFullBuyRounds: number;
  atkOpRate: number;
  primaryHolder: string;
}

export interface OperatorProfile {
  defense: OperatorSideStats;
  attack: OperatorSideStats;
  holders: OperatorHolder[];
  holdClusters: OperatorHoldCluster[];
  patchShifts: PatchOpShift[];
}

export interface AntiStratItem {
  id: string;
  category: 'placeable_counter' | 'utility_timing' | 'operator_counter' | 'heavy_weapon';
  severity: 'critical' | 'high' | 'medium';
  side: 'defender' | 'attacker';
  callout: string;
  u: number;
  v: number;
  title: string;
  evidence: string;
  action: string;
  tags: string[];
}

export interface MatchLedgerRow {
  date: string;
  event: string;
  opponent: string;
  score: string;
  won: boolean;
  patch: string;
}

export interface TeamMapData {
  map: string;
  displayName: string;
  games: number;
  wins: number;
  winRate: number;
  defenseRounds: number;
  attackRounds: number;
  patches: string[];
  events: string[];
  players: string[];
  agents: string[];
  compositions: { agents: string; games: number }[];
  utilityClusters: UtilityCluster[];
  calloutRollups: CalloutRollup[];
  operatorProfile: OperatorProfile;
  antiStrats: AntiStratItem[];
  matchLedger: MatchLedgerRow[];
}

export interface TeamBundle {
  teamId: string;
  name: string;
  isCloud9: boolean;
  circuit: string;
  events: string[];
  totalGames: number;
  totalWins: number;
  totalRounds: number;
  maps: Record<string, TeamMapData>;
}
