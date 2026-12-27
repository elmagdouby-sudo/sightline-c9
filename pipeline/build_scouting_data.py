"""
Sightline — VALORANT & Game Changers Tactical Scouting ETL Pipeline
Sky's The Limit 2026: Cloud9 x JetBrains Hackathon (Category 1)

Reads licensed GRID series feeds and val-ability-supplements from an external
STL_DATA_DIR (never committed to this repository) and emits compact,
non-reconstructible aggregate scouting summaries to public/data/ for the live
coaches' workbench.

Usage:
    STL_DATA_DIR=../stl-hackathon-2026-grid-starter python pipeline/build_scouting_data.py
"""

from __future__ import annotations

import collections
import csv
import datetime as dt
import json
import math
import os
import pathlib
import re
import sys
import time
from typing import Any

import zstandard

# ---------------------------------------------------------------------------
# Paths & Environment
# ---------------------------------------------------------------------------
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CALIBRATION_PATH = REPO_ROOT / "pipeline" / "map_calibration.json"
OUT_DIR = REPO_ROOT / "public" / "data"
OUT_TEAMS_DIR = OUT_DIR / "teams"


def resolve_data_dir() -> pathlib.Path:
    candidates = [
        os.environ.get("STL_DATA_DIR"),
        str(REPO_ROOT.parent / "stl-hackathon-2026-grid-starter"),
        str(REPO_ROOT.parent / "grid-starter-data"),
        r"c:\work\grid-starter-data",
    ]
    for c in candidates:
        if not c:
            continue
        p = pathlib.Path(c)
        if (p / "val" / "series.csv").exists() and (p / "meta" / "games.csv").exists():
            return p
    raise FileNotFoundError(
        "Could not locate GRID data directory. Set STL_DATA_DIR to your local clone of "
        "stl-hackathon-2026-grid-starter (kept OUTSIDE this repository)."
    )


# ---------------------------------------------------------------------------
# VALORANT Ability Taxonomy (Priority: Placeable Utility first per C9 brief)
# ---------------------------------------------------------------------------
PLACEABLE_ABILITIES = {
    "trapwire", "cyber-cage", "spycam",
    "alarmbot", "turret", "nanoswarm",
    "shear", "arc-rose", "razorvine",
    "trademark", "rendezvous",
    "sonic-sensor", "barrier-mesh",
    "barrier-orb",
    "poison-cloud", "toxic-screen",
    "stars", "gravity-well", "nova-pulse",
    "gatecrash", "cove",
}

RECON_ABILITIES = {
    "recon-bolt", "owl-drone", "haunt", "prowler", "trailblazer",
    "guiding-light", "zero-point", "stealth-drone", "seek", "seekers",
    "nightfall", "neural-theft", "dizzy", "wingman", "thrash", "regrowth",
}

SMOKE_ABILITIES = {
    "dark-cover", "sky-smoke", "nebula", "nebula-dissipate",
    "ruse", "high-tide", "cascade", "fast-lane", "cloudburst",
    "cosmic-divide", "viper's-pit", "vipers-pit", "orbital-strike",
}

STALL_ABILITIES = {
    "snake-bite", "incendiary", "hot-hands", "mosh-pit", "slow-orb",
    "gravnet", "aftershock", "frag-ment", "fragment", "paint-shells",
    "guided-salvo", "shock-bolt", "seize", "meddle", "blast-pack",
    "blaze", "armageddon", "special-delivery", "cascade", "annihilation",
}

FLASH_ABILITIES = {
    "blindside", "flashpoint", "curveball", "paranoia", "flash-drive",
    "flash/drive", "leer", "fakeout", "q-flash", "blinding-light",
}

ABILITY_DISPLAY_NAMES = {
    "trapwire": "Trapwire",
    "cyber-cage": "Cyber Cage",
    "spycam": "Spycam",
    "alarmbot": "Alarmbot",
    "turret": "Turret",
    "nanoswarm": "Nanoswarm",
    "shear": "Shear (Wall)",
    "arc-rose": "Arc Rose",
    "razorvine": "Razorvine",
    "trademark": "Trademark",
    "rendezvous": "Rendezvous",
    "sonic-sensor": "Sonic Sensor",
    "barrier-mesh": "Barrier Mesh",
    "barrier-orb": "Barrier Orb",
    "poison-cloud": "Poison Cloud",
    "toxic-screen": "Toxic Screen",
    "stars": "Astra Stars",
    "recon-bolt": "Recon Bolt",
    "owl-drone": "Owl Drone",
    "haunt": "Haunt",
    "prowler": "Prowler",
    "trailblazer": "Trailblazer",
    "zero-point": "ZERO/point",
    "stealth-drone": "Stealth Drone",
    "dark-cover": "Dark Cover",
    "sky-smoke": "Sky Smoke",
    "nebula": "Nebula Smoke",
    "nebula-dissipate": "Nebula Dissipate",
    "ruse": "Ruse Smoke",
    "high-tide": "High Tide",
    "cove": "Cove",
    "snake-bite": "Snake Bite",
    "incendiary": "Incendiary",
    "mosh-pit": "Mosh Pit",
    "slow-orb": "Slow Orb",
    "gravnet": "GravNet",
    "aftershock": "Aftershock",
    "paint-shells": "Paint Shells",
    "shock-bolt": "Shock Bolt",
    "seize": "Seize",
    "meddle": "Meddle",
    "guided-salvo": "Guided Salvo",
    "blindside": "Blindside",
    "flashpoint": "Flashpoint",
    "curveball": "Curveball",
    "paranoia": "Paranoia",
    "flash-drive": "FLASH/drive",
    "dizzy": "Dizzy",
    "leer": "Leer",
    "fakeout": "Fakeout",
    "gatecrash": "Gatecrash",
}


def classify_ability(ability_id: str | None) -> str:
    if not ability_id:
        return "other"
    a = ability_id.lower().strip()
    if a in PLACEABLE_ABILITIES:
        return "placeable"
    if a in RECON_ABILITIES:
        return "recon"
    if a in SMOKE_ABILITIES:
        return "smoke"
    if a in STALL_ABILITIES:
        return "stall"
    if a in FLASH_ABILITIES:
        return "flash"
    return "mobility_ult"


def pretty_ability(ability_id: str) -> str:
    a = ability_id.lower().strip()
    if a in ABILITY_DISPLAY_NAMES:
        return ABILITY_DISPLAY_NAMES[a]
    return " ".join(w.capitalize() for w in a.replace("_", "-").split("-"))


def pretty_agent(agent_id: str) -> str:
    if not agent_id:
        return "Unknown"
    a = agent_id.lower().strip()
    if a == "kayo" or a == "kay/o":
        return "KAY/O"
    return a.capitalize()


def parse_iso_ms(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        if ts.endswith("Z"):
            ts = ts[:-1] + "+00:00"
        return dt.datetime.fromisoformat(ts).timestamp()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Coordinate & Callout Mapping (Verified pixel-exact against valorant-api)
# ---------------------------------------------------------------------------
class MapProjector:
    def __init__(self, cal_data: dict[str, Any]):
        self.by_lower: dict[str, dict[str, Any]] = {}
        for display_name, info in cal_data.items():
            key = display_name.lower().strip()
            callouts = info.get("callouts") or []
            site_pts = []
            atk_spawn = None
            def_spawn = None
            for c in callouts:
                reg = (c.get("regionName") or "").lower()
                sreg = (c.get("superRegionName") or "").lower()
                if reg == "site" or "site" in reg:
                    site_pts.append((c["x"], c["y"]))
                if "attacker" in sreg and "spawn" in reg:
                    atk_spawn = (c["x"], c["y"])
                if "defender" in sreg and "spawn" in reg:
                    def_spawn = (c["x"], c["y"])
            self.by_lower[key] = {
                **info,
                "displayName": display_name,
                "site_pts": site_pts,
                "atk_spawn": atk_spawn,
                "def_spawn": def_spawn,
            }

    def has_map(self, map_name: str) -> bool:
        return (map_name or "").lower().strip() in self.by_lower

    def project(self, map_name: str, x: float, y: float) -> tuple[float, float] | None:
        m = self.by_lower.get((map_name or "").lower().strip())
        if not m:
            return None
        u = y * m["xMultiplier"] + m["xScalarToAdd"]
        v = x * m["yMultiplier"] + m["yScalarToAdd"]
        if not (-0.08 <= u <= 1.08 and -0.08 <= v <= 1.08):
            return None
        return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))

    def project_view(self, map_name: str, vx: float, vy: float) -> tuple[float, float]:
        m = self.by_lower.get((map_name or "").lower().strip())
        if not m:
            return (0.0, 0.0)
        du = vy * m["xMultiplier"]
        dv = vx * m["yMultiplier"]
        mag = math.hypot(du, dv)
        if mag < 1e-9:
            return (0.0, 0.0)
        return (du / mag, dv / mag)

    def nearest_callout(self, map_name: str, x: float, y: float) -> str:
        m = self.by_lower.get((map_name or "").lower().strip())
        if not m or not m["callouts"]:
            return "Mid"
        best_name = "Mid"
        best_d2 = float("inf")
        for c in m["callouts"]:
            dx = x - c["x"]
            dy = y - c["y"]
            d2 = dx * dx + dy * dy
            if d2 < best_d2:
                best_d2 = d2
                sreg = c.get("superRegionName") or ""
                reg = c.get("regionName") or ""
                if sreg and reg and sreg.lower() not in reg.lower():
                    best_name = f"{sreg} {reg}"
                else:
                    best_name = reg or sreg or "Mid"
        return best_name

    def classify_op_hold(
        self,
        map_name: str,
        x: float,
        y: float,
        side: str,
        elapsed_sec: float,
        callout: str,
    ) -> str:
        """
        Classify an Operator/Odin hold as 'aggressive_forward' vs 'passive_pixel'
        using map geometry (distance to attacker/defender spawns and bomb sites),
        callout region semantics, and elapsed round time.
        """
        m = self.by_lower.get((map_name or "").lower().strip())
        c_low = callout.lower()
        passive_keywords = ("site", "spawn", "heaven", "rafters", "back", "ct", "nest", "tower", "screens", "hell", "generator", "dice", "elbow")
        aggressive_keywords = ("main", "lobby", "long", "mid", "link", "ramp", "garage", "arcade", "dish", "rubble", "showers", "hookah", "bath", "tiles", "catwalk", "art", "tree", "short", "water", "mound")

        if side == "defender":
            if m and m["atk_spawn"] and m["def_spawn"]:
                d_atk = math.hypot(x - m["atk_spawn"][0], y - m["atk_spawn"][1])
                d_def = math.hypot(x - m["def_spawn"][0], y - m["def_spawn"][1])
                if d_atk < d_def * 0.92:
                    return "aggressive_forward"
                if elapsed_sec <= 26.0 and any(k in c_low for k in aggressive_keywords) and not any(k in c_low for k in passive_keywords):
                    return "aggressive_forward"
                if elapsed_sec <= 20.0 and d_atk < d_def * 1.15:
                    return "aggressive_forward"
                return "passive_pixel"
            return "aggressive_forward" if elapsed_sec <= 24.0 else "passive_pixel"
        else:
            # Attacker side: aggressive entry peek vs passive post-plant/lurk hold
            if elapsed_sec <= 28.0:
                return "aggressive_forward"
            return "passive_pixel"


# ---------------------------------------------------------------------------
# Supplement Loader (respects gap_exceeded & 1Hz/5Hz quality rules)
# ---------------------------------------------------------------------------
def load_supplement(path: pathlib.Path) -> tuple[dict[str, dict], dict[tuple[str, str], list[dict]], int, int]:
    """
    Returns:
      by_event_id: {grid_event_id -> cast_record}
      off_grid_by_game_player: {(game_id, player_id) -> [cast_records with in_grid=False]}
      high_rate_count: count of 5Hz casts
      total_rate_checked: count of casts with both frames
    """
    by_event_id: dict[str, dict] = {}
    off_grid: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    high_rate = 0
    rate_checked = 0

    if not path.exists():
        return by_event_id, off_grid, 0, 0

    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            quality = rec.get("quality")
            fb = rec.get("frame_before")
            fa = rec.get("frame_after")
            interp = rec.get("interpolated")

            if fb and fa:
                rate_checked += 1
                span = abs((fa.get("offset_ms") or 0) - (fb.get("offset_ms") or 0))
                if span <= 450:
                    high_rate += 1

            # Per val-ability-supplements/README.md: on gap_exceeded, do NOT use interpolated
            chosen = None
            if quality == "gap_exceeded":
                if fb and fa:
                    chosen = fb if abs(fb.get("offset_ms", 99999)) <= abs(fa.get("offset_ms", 99999)) else fa
                else:
                    chosen = fb or fa
            else:
                chosen = interp or fb or fa

            if not chosen or not chosen.get("position"):
                continue

            pos = chosen["position"]
            view = chosen.get("view") or {"x": 0.0, "y": 0.0, "z": 0.0}
            compact = {
                "x": float(pos["x"]),
                "y": float(pos["y"]),
                "vx": float(view.get("x", 0.0)),
                "vy": float(view.get("y", 0.0)),
                "ability": rec.get("ability"),
                "ts": parse_iso_ms(rec.get("occurred_at")),
                "game_id": str(rec.get("game_id") or ""),
                "player_id": str(rec.get("player_id") or ""),
                "quality": quality,
            }
            if rec.get("in_grid") and rec.get("grid_event_id"):
                by_event_id[str(rec["grid_event_id"])] = compact
            elif not rec.get("in_grid") and compact["ability"]:
                off_grid[(compact["game_id"], compact["player_id"])].append(compact)

    return by_event_id, off_grid, high_rate, rate_checked


# ---------------------------------------------------------------------------
# Anti-Strat Synthesizer (Data-Backed Coach Playbook for Cloud9)
# ---------------------------------------------------------------------------
def synthesize_anti_strats(
    team_name: str,
    map_display: str,
    def_rounds: int,
    atk_rounds: int,
    callout_rollups: list[dict[str, Any]],
    op_profile: dict[str, Any],
    is_cloud9: bool,
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []

    # 1. Placeable sentinel trap clusters on Defense
    placeable_def = [
        c for c in callout_rollups
        if c["side"] == "defender" and c["abilityClass"] == "placeable" and c["rounds"] >= 3
    ]
    placeable_def.sort(key=lambda c: (-c["roundPct"], -c["rounds"]))
    for c in placeable_def[:2]:
        pct = round(c["roundPct"] * 100)
        if pct < 18:
            continue
        sev = "critical" if pct >= 55 else ("high" if pct >= 35 else "medium")
        ab_label = pretty_ability(c["topAbility"])
        ag_label = pretty_agent(c["topAgent"])
        if is_cloud9:
            title = f"Self-scout risk: predictable {ag_label} {ab_label} at {c['callout']}"
            action = (
                f"Cloud9 places {ab_label} around {c['callout']} in {c['rounds']}/{def_rounds} defense rounds ({pct}%). "
                f"Vary setup elevation/timing or rotate sentinel anchor to the opposite lane on gun rounds so opponents cannot pre-nade or shock-dart your trap."
            )
        else:
            title = f"Pre-clear {ag_label} {ab_label} cluster at {c['callout']}"
            action = (
                f"{team_name} deploys {ab_label} at {c['callout']} in {c['rounds']}/{def_rounds} defense rounds ({pct}%), "
                f"with {c['buyPhasePct']}% committed before barrier drop. Open with early Sova Shock Bolt / Raze Paint Shells / KAY/O knife on {c['callout']} before committing execute utility."
            )
        recs.append({
            "id": f"util-{c['callout'].lower().replace(' ', '-')}-{c['topAbility']}",
            "category": "placeable_counter",
            "severity": sev,
            "side": "defender",
            "callout": c["callout"],
            "u": c["u"],
            "v": c["v"],
            "title": title,
            "evidence": f"{c['rounds']}/{def_rounds} defense rounds ({pct}%)",
            "action": action,
            "tags": [ag_label, ab_label, f"{c['buyPhasePct']}% buy-phase"],
        })

    # 2. Recon / Info utility timing on Defense or Attack
    recon_hot = [
        c for c in callout_rollups
        if c["abilityClass"] in ("recon", "smoke") and c["rounds"] >= 3
    ]
    recon_hot.sort(key=lambda c: (-c["roundPct"], -c["rounds"]))
    if recon_hot:
        c = recon_hot[0]
        denom = def_rounds if c["side"] == "defender" else atk_rounds
        pct = round(c["roundPct"] * 100)
        if pct >= 22 and denom >= 4:
            ab_label = pretty_ability(c["topAbility"])
            ag_label = pretty_agent(c["topAgent"])
            side_word = "defense" if c["side"] == "defender" else "attack"
            if is_cloud9:
                title = f"Telegraphed {ag_label} {ab_label} protocol near {c['callout']}"
                action = (
                    f"Cloud9 casts {ab_label} from {c['callout']} in {c['rounds']}/{denom} {side_word} rounds ({pct}%). "
                    f"Mix delayed recasts or fake-contact protocols so enemy lurkers cannot read site commitments from early info utility."
                )
            else:
                title = f"Punish habitual {ag_label} {ab_label} at {c['callout']}"
                action = (
                    f"{team_name} relies on {ab_label} around {c['callout']} in {c['rounds']}/{denom} {side_word} rounds ({pct}%). "
                    f"Assign an anchor to pre-aim/break the info cast immediately, or bait the cooldown before accelerating the opposite site."
                )
            recs.append({
                "id": f"info-{c['callout'].lower().replace(' ', '-')}-{c['topAbility']}",
                "category": "utility_timing",
                "severity": "high" if pct >= 45 else "medium",
                "side": c["side"],
                "callout": c["callout"],
                "u": c["u"],
                "v": c["v"],
                "title": title,
                "evidence": f"{c['rounds']}/{denom} {side_word} rounds ({pct}%)",
                "action": action,
                "tags": [ag_label, ab_label, side_word.capitalize()],
            })

    # 3. Operator Defense Profile Anti-Strat
    op_def = op_profile["defense"]
    if op_def["opRounds"] >= 2 and op_def["fullBuyRounds"] >= 3:
        fb_pct = round(100 * op_def["opRounds"] / max(1, op_def["fullBuyRounds"]))
        total_style = op_def["aggressiveCount"] + op_def["passiveCount"]
        agg_pct = round(100 * op_def["aggressiveCount"] / max(1, total_style)) if total_style else 50
        top_holder = next((h for h in op_profile["holders"] if h["side"] == "defender" and h["weapon"] == "operator"), None)
        top_cluster = next((hc for hc in op_profile["holdClusters"] if hc["side"] == "defender" and hc["weapon"] == "operator"), None)
        holder_str = f"{top_holder['player']} ({pretty_agent(top_holder['agent'])})" if top_holder else "primary AWPer"
        zone_str = top_cluster["callout"] if top_cluster else f"{map_display} primary lane"
        u_pt = top_cluster["u"] if top_cluster else 0.5
        v_pt = top_cluster["v"] if top_cluster else 0.5

        if agg_pct >= 52:
            style_label = "Aggressive forward angles"
            counter = (
                f"Expect early forward Operator peeks from {holder_str} near {zone_str} ({agg_pct}% aggressive holds). "
                f"Default jump-spot or drone before dry-swinging in the first 25s, and smoke off the forward choke to force an early retreat."
            )
        else:
            style_label = "Passive site-anchor pixel holds"
            counter = (
                f"{holder_str} favors deep passive holds near {zone_str} ({100 - agg_pct}% passive pixel angles). "
                f"Save flash/stun utility for site hit rather than barrier drop, and split-execute from two lanes to break the single-angle crossfire."
            )

        recs.append({
            "id": f"op-def-{zone_str.lower().replace(' ', '-')}",
            "category": "operator_counter",
            "severity": "critical" if fb_pct >= 40 else "high",
            "side": "defender",
            "callout": zone_str,
            "u": u_pt,
            "v": v_pt,
            "title": (
                f"Self-scout Op profile: {holder_str} ({style_label})"
                if is_cloud9
                else f"Counter {holder_str}'s Operator at {zone_str}"
            ),
            "evidence": f"{op_def['opRounds']}/{op_def['fullBuyRounds']} full-buy defense rounds ({fb_pct}%)",
            "action": counter,
            "tags": ["Operator", style_label, holder_str],
        })

    # 4. Odin anti-strat if notable usage
    if op_def["odinRounds"] >= 2:
        odin_holder = next((h for h in op_profile["holders"] if h["weapon"] == "odin"), None)
        h_label = f"{odin_holder['player']} ({pretty_agent(odin_holder['agent'])})" if odin_holder else "defense anchor"
        recs.append({
            "id": "odin-def-alert",
            "category": "heavy_weapon",
            "severity": "medium",
            "side": "defender",
            "callout": map_display,
            "u": 0.5,
            "v": 0.5,
            "title": f"Odin spam threat on defense ({h_label})",
            "evidence": f"{op_def['odinRounds']}/{def_rounds} defense rounds",
            "action": (
                f"{team_name} invests in Odin spam setups via {h_label} across {op_def['odinRounds']} defense rounds. "
                f"Avoid clumping behind wallbangable chokes during early round contact; use displacement utility (molotovs/stuns) to push the anchor off spam lines."
            ),
            "tags": ["Odin", "Wallbang alert", h_label],
        })

    return recs[:5]


# ---------------------------------------------------------------------------
# Main ETL Pipeline
# ---------------------------------------------------------------------------
def main() -> None:
    t0 = time.time()
    data_dir = resolve_data_dir()
    print(f"[Sightline ETL] Using GRID data dir: {data_dir}", flush=True)

    cal_data = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
    projector = MapProjector(cal_data)

    # 1. Load metadata lookup tables (never copied to git!)
    series_meta: dict[str, dict] = {}
    with (data_dir / "val" / "series.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            series_meta[r["series_id"]] = r

    teams_meta: dict[str, dict] = {}
    with (data_dir / "meta" / "teams.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] == "val":
                teams_meta[r["team_id"]] = r

    valid_games_by_series: dict[str, dict[str, dict]] = collections.defaultdict(dict)
    invalid_series_ids: set[str] = set()
    with (data_dir / "meta" / "games.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            sid = r["series_id"]
            if r.get("session_valid") != "True":
                invalid_series_ids.add(sid)
                continue
            if r.get("finished") != "True":
                continue
            valid_games_by_series[sid][r["game_id"]] = r

    # Discover locally available .jsonl.zst series files
    val_dir = data_dir / "val"
    supp_dir = data_dir / "val-ability-supplements"
    available_series = []
    for sid, sm in series_meta.items():
        fpath = data_dir / sm["file"]
        if fpath.exists() and fpath.stat().st_size > 0 and sid in valid_games_by_series:
            available_series.append((sid, fpath, supp_dir / f"{sid}.jsonl.zst", sm))

    print(f"[Sightline ETL] Found {len(available_series)} valid local VALORANT series to process...", flush=True)

    # Accumulators keyed by team_id -> map_name
    # Structure holds ONLY aggregate counters and quantized 40x40 spatial bins!
    GRID_RES = 40

    def new_map_acc() -> dict[str, Any]:
        return {
            "games": set(),
            "wins": 0,
            "patches": set(),
            "events": set(),
            "def_rounds": 0,
            "atk_rounds": 0,
            "players": collections.Counter(),
            "agents": collections.Counter(),
            "compositions": collections.Counter(),
            # key: (gx, gy, side, phase, ability_class, ability_id, agent, player, patch, callout)
            "util_bins": collections.defaultdict(lambda: {
                "count": 0, "rounds": set(), "sum_u": 0.0, "sum_v": 0.0, "sum_du": 0.0, "sum_dv": 0.0
            }),
            # key: (callout, side, ability_class)
            "callout_agg": collections.defaultdict(lambda: {
                "rounds": set(), "count": 0, "buy_phase_count": 0, "sum_u": 0.0, "sum_v": 0.0,
                "abilities": collections.Counter(), "agents": collections.Counter(), "players": collections.Counter()
            }),
            # Operator / Odin stats
            "op_side": {
                "defender": {"opRounds": 0, "fullBuyRounds": 0, "totalRounds": 0, "odinRounds": 0, "opKills": 0, "opDeaths": 0, "opFirstKills": 0, "aggressiveCount": 0, "passiveCount": 0},
                "attacker": {"opRounds": 0, "fullBuyRounds": 0, "totalRounds": 0, "odinRounds": 0, "opKills": 0, "opDeaths": 0, "opFirstKills": 0, "aggressiveCount": 0, "passiveCount": 0},
            },
            # key: (player, agent, weapon, side)
            "op_holders": collections.defaultdict(lambda: {
                "rounds": 0, "kills": 0, "deaths": 0, "firstKills": 0,
                "aggressive": 0, "passive": 0, "dist_sum": 0.0, "dist_n": 0
            }),
            # key: (gx, gy, side, weapon, style, callout, player, agent)
            "op_holds": collections.defaultdict(lambda: {
                "engagements": 0, "kills": 0, "sum_u": 0.0, "sum_v": 0.0,
                "sum_tu": 0.0, "sum_tv": 0.0, "target_n": 0, "dist_sum": 0.0, "elapsed_sum": 0.0
            }),
            # key: patch -> {defOp, defFB, atkOp, atkFB, topHolders: Counter}
            "op_patches": collections.defaultdict(lambda: {
                "defOp": 0, "defFB": 0, "atkOp": 0, "atkFB": 0, "holders": collections.Counter()
            }),
            # Recent match evidence ledger (aggregate game scorelines only)
            "match_ledger": [],
        }

    team_acc: dict[str, dict[str, Any]] = collections.defaultdict(lambda: collections.defaultdict(new_map_acc))
    team_names: dict[str, str] = {}
    team_events: dict[str, set[str]] = collections.defaultdict(set)

    # Global telemetry provenance stats
    stats_total_games = 0
    stats_total_rounds = 0
    stats_total_casts = 0
    stats_buy_phase_casts = 0
    stats_op_rounds = 0
    stats_high_rate_casts = 0
    stats_rate_checked = 0
    stats_rolled_back_games = 0
    all_events_seen: set[str] = set()
    all_patches_seen: set[str] = set()

    for idx, (sid, fpath, spath, sm) in enumerate(available_series, 1):
        valid_games = valid_games_by_series[sid]
        event_name = sm.get("event") or "VCT"
        scheduled_date = (sm.get("scheduled_start") or "")[:10]
        all_events_seen.add(event_name)

        supp_by_ev, off_grid_casts, hr_c, rc_c = load_supplement(spath)
        stats_high_rate_casts += hr_c
        stats_rate_checked += rc_c

        # Per-series state trackers
        rolled_back: set[str] = set()
        # game_id -> info
        game_context: dict[str, dict[str, Any]] = {}
        for gid, gm in valid_games.items():
            mname = (gm.get("map") or "").lower().strip()
            if not projector.has_map(mname):
                continue
            patch = (gm.get("patch") or "unknown").strip()
            all_patches_seen.add(patch)
            t1, t2 = gm["team1_id"], gm["team2_id"]
            clean_t = lambda n: re.sub(r"\s*\(\d+\)$", "", n).strip()
            team_names[t1] = clean_t(teams_meta.get(t1, {}).get("name") or gm["team1_name"])
            team_names[t2] = clean_t(teams_meta.get(t2, {}).get("name") or gm["team2_name"])
            team_events[t1].add(event_name)
            team_events[t2].add(event_name)

            game_context[gid] = {
                "map": mname,
                "patch": patch,
                "teams": {t1: gm["team1_name"], t2: gm["team2_name"]},
                "winner": gm.get("winner_team_id"),
                "score": {t1: int(gm.get("team1_score") or 0), t2: int(gm.get("team2_score") or 0)},
                "round_num": 0,
                "round_start_ts": None,
                "freezetime_end_ts": None,
                "in_freezetime": False,
                "round_sides": {},       # team_id -> 'attacker' | 'defender'
                "player_team": {},       # player_id -> team_id
                "player_name": {},       # player_id -> name
                "player_agent": {},      # player_id -> agent_id
                "round_op_holders": {},  # player_id -> ('operator'|'odin', start_pos)
                "round_op_duel_logged": set(),  # player_ids whose combat hold was logged this round
                "round_windows": [],     # list of (round_num, start_ts, freeze_end_ts, end_ts, sides_copy)
                "counted": False,
            }

        if not game_context:
            continue

        cur_game_id: str | None = None

        try:
            with zstandard.open(fpath, "rt", encoding="utf-8") as f:
                for line in f:
                    # Fast C-level pre-filter: skip non-relevant high-frequency envelopes before json.loads
                    if (
                        "player-used-ability" not in line
                        and "player-killed-player" not in line
                        and "freezetime" not in line
                        and "series-!started-game" not in line
                    ):
                        continue
                    env = json.loads(line)
                    env_ts = parse_iso_ms(env.get("occurredAt"))
                    for ev in env.get("events") or []:
                        etype = ev.get("type")
                        if etype == "series-!started-game":
                            tid = str((ev.get("target") or {}).get("id") or "")
                            if tid:
                                rolled_back.add(tid)
                                stats_rolled_back_games += 1
                            continue

                        # Determine active game from seriesState when available
                        ss = ev.get("seriesState")
                        if ss and ss.get("games"):
                            for g in ss["games"]:
                                gid_str = str(g.get("id") or "")
                                if gid_str in game_context and not g.get("finished"):
                                    cur_game_id = gid_str
                                    break
                            else:
                                # Fallback to last matching game in seriesState
                                for g in reversed(ss["games"]):
                                    gid_str = str(g.get("id") or "")
                                    if gid_str in game_context:
                                        cur_game_id = gid_str
                                        break

                        if not cur_game_id or cur_game_id not in game_context or cur_game_id in rolled_back:
                            continue

                        gc = game_context[cur_game_id]
                        mname = gc["map"]
                        patch = gc["patch"]

                        if etype == "round-started-freezetime":
                            gc["in_freezetime"] = True
                            gc["round_start_ts"] = env_ts
                            gc["round_op_holders"] = {}
                            gc["round_op_duel_logged"] = set()
                            if ev.get("includesFullState") and ss:
                                g_obj = next((g for g in ss.get("games", []) if str(g.get("id")) == cur_game_id), None)
                                if g_obj:
                                    segs = g_obj.get("segments") or []
                                    gc["round_num"] = int(segs[-1].get("sequenceNumber", gc["round_num"] + 1)) if segs else gc["round_num"] + 1
                                    for tm in g_obj.get("teams") or []:
                                        tid = str(tm.get("id"))
                                        gc["round_sides"][tid] = tm.get("side") or "defender"
                                        for pl in tm.get("players") or []:
                                            pid = str(pl.get("id"))
                                            gc["player_team"][pid] = tid
                                            gc["player_name"][pid] = pl.get("name") or pid
                                            ch = pl.get("character") or {}
                                            if ch.get("id"):
                                                gc["player_agent"][pid] = str(ch["id"]).lower()

                        elif etype == "round-ended-freezetime":
                            gc["in_freezetime"] = False
                            gc["freezetime_end_ts"] = env_ts
                            if ev.get("includesFullState") and ss:
                                g_obj = next((g for g in ss.get("games", []) if str(g.get("id")) == cur_game_id), None)
                                if g_obj:
                                    segs = g_obj.get("segments") or []
                                    if segs:
                                        gc["round_num"] = int(segs[-1].get("sequenceNumber", gc["round_num"] or 1))
                                    elif gc["round_num"] == 0:
                                        gc["round_num"] = 1
                                    stats_total_rounds += 1

                                    # Record game meta once
                                    if not gc["counted"]:
                                        gc["counted"] = True
                                        stats_total_games += 1
                                        for tid in gc["teams"]:
                                            ma = team_acc[tid][mname]
                                            ma["games"].add(cur_game_id)
                                            ma["patches"].add(patch)
                                            ma["events"].add(event_name)
                                            if gc["winner"] == tid:
                                                ma["wins"] += 1
                                            opp_ids = [o for o in gc["teams"] if o != tid]
                                            opp_name = team_names.get(opp_ids[0], "Opponent") if opp_ids else "Opponent"
                                            ma["match_ledger"].append({
                                                "date": scheduled_date,
                                                "event": event_name,
                                                "opponent": opp_name,
                                                "score": f"{gc['score'].get(tid, 0)}-{gc['score'].get(opp_ids[0], 0) if opp_ids else 0}",
                                                "won": gc["winner"] == tid,
                                                "patch": patch,
                                            })

                                    for tm in g_obj.get("teams") or []:
                                        tid = str(tm.get("id"))
                                        if tid not in gc["teams"]:
                                            continue
                                        side = tm.get("side") or gc["round_sides"].get(tid, "defender")
                                        gc["round_sides"][tid] = side
                                        ma = team_acc[tid][mname]
                                        if side == "defender":
                                            ma["def_rounds"] += 1
                                        else:
                                            ma["atk_rounds"] += 1
                                        ma["op_side"][side]["totalRounds"] += 1

                                        pls = tm.get("players") or []
                                        loadouts = [float(p.get("loadoutValue") or 0) for p in pls]
                                        avg_loadout = sum(loadouts) / max(1, len(loadouts))
                                        is_full_buy = avg_loadout >= 3800

                                        # Record team comp once per game (round 1)
                                        if gc["round_num"] == 1:
                                            comp_agents = sorted(
                                                pretty_agent((p.get("character") or {}).get("id", ""))
                                                for p in pls if (p.get("character") or {}).get("id")
                                            )
                                            if len(comp_agents) == 5:
                                                ma["compositions"][", ".join(comp_agents)] += 1

                                        team_has_op = False
                                        team_has_odin = False
                                        for pl in pls:
                                            pid = str(pl.get("id"))
                                            pname = pl.get("name") or gc["player_name"].get(pid, pid)
                                            ch = pl.get("character") or {}
                                            agent = str(ch.get("id") or gc["player_agent"].get(pid, "")).lower()
                                            gc["player_team"][pid] = tid
                                            gc["player_name"][pid] = pname
                                            if agent:
                                                gc["player_agent"][pid] = agent
                                            ma["players"][pname] += 1
                                            if agent:
                                                ma["agents"][agent] += 1

                                            items = [str(it.get("id") or "").lower() for it in ((pl.get("inventory") or {}).get("items") or [])]
                                            has_op = "operator" in items
                                            has_odin = "odin" in items
                                            if has_op:
                                                team_has_op = True
                                                is_full_buy = True
                                                gc["round_op_holders"][pid] = ("operator", pl.get("position"))
                                                ma["op_holders"][(pname, agent, "operator", side)]["rounds"] += 1
                                                ma["op_patches"][patch]["holders"][f"{pname} ({pretty_agent(agent)})"] += 1
                                            elif has_odin:
                                                team_has_odin = True
                                                is_full_buy = True
                                                gc["round_op_holders"][pid] = ("odin", pl.get("position"))
                                                ma["op_holders"][(pname, agent, "odin", side)]["rounds"] += 1

                                        if is_full_buy:
                                            ma["op_side"][side]["fullBuyRounds"] += 1
                                            if side == "defender":
                                                ma["op_patches"][patch]["defFB"] += 1
                                            else:
                                                ma["op_patches"][patch]["atkFB"] += 1
                                        if team_has_op:
                                            stats_op_rounds += 1
                                            ma["op_side"][side]["opRounds"] += 1
                                            if side == "defender":
                                                ma["op_patches"][patch]["defOp"] += 1
                                            else:
                                                ma["op_patches"][patch]["atkOp"] += 1
                                        if team_has_odin:
                                            ma["op_side"][side]["odinRounds"] += 1

                                    gc["round_windows"].append((
                                        gc["round_num"],
                                        gc["round_start_ts"] or (env_ts - 30.0 if env_ts else 0.0),
                                        env_ts or 0.0,
                                        dict(gc["round_sides"]),
                                    ))

                        elif etype == "player-used-ability":
                            actor = ev.get("actor") or {}
                            pid = str(actor.get("id") or "")
                            tid = str((actor.get("state") or {}).get("teamId") or gc["player_team"].get(pid, ""))
                            if tid not in gc["teams"]:
                                continue
                            side = (actor.get("state") or {}).get("side") or gc["round_sides"].get(tid, "defender")
                            pname = (actor.get("state") or {}).get("name") or gc["player_name"].get(pid, pid)
                            agent = gc["player_agent"].get(pid, "")
                            ab_id = str((ev.get("target") or {}).get("id") or "").lower()
                            if not ab_id:
                                continue

                            supp = supp_by_ev.get(str(ev.get("id") or ""))
                            if supp:
                                wx, wy = supp["x"], supp["y"]
                                du, dv = projector.project_view(mname, supp["vx"], supp["vy"])
                            else:
                                pos = ((actor.get("state") or {}).get("game") or {}).get("position")
                                if not pos:
                                    continue
                                wx, wy = float(pos["x"]), float(pos["y"])
                                du, dv = (0.0, 0.0)

                            uv = projector.project(mname, wx, wy)
                            if not uv:
                                continue
                            u, v = uv
                            gx = min(GRID_RES - 1, int(u * GRID_RES))
                            gy = min(GRID_RES - 1, int(v * GRID_RES))
                            callout = projector.nearest_callout(mname, wx, wy)
                            ab_cls = classify_ability(ab_id)

                            # Determine tactical round phase
                            if gc["in_freezetime"] or (gc["freezetime_end_ts"] and env_ts and env_ts <= gc["freezetime_end_ts"]):
                                phase = "buy_phase"
                                stats_buy_phase_casts += 1
                            else:
                                elapsed = (env_ts - gc["freezetime_end_ts"]) if (env_ts and gc["freezetime_end_ts"]) else 30.0
                                if elapsed <= 25.0:
                                    phase = "early"
                                elif elapsed <= 55.0:
                                    phase = "mid"
                                else:
                                    phase = "late"

                            stats_total_casts += 1
                            rkey = f"{cur_game_id}:{gc['round_num']}"
                            ma = team_acc[tid][mname]
                            bkey = (gx, gy, side, phase, ab_cls, ab_id, agent, pname, patch, callout)
                            b = ma["util_bins"][bkey]
                            b["count"] += 1
                            b["rounds"].add(rkey)
                            b["sum_u"] += u
                            b["sum_v"] += v
                            b["sum_du"] += du
                            b["sum_dv"] += dv

                            ckey = (callout, side, ab_cls)
                            ca = ma["callout_agg"][ckey]
                            ca["rounds"].add(rkey)
                            ca["count"] += 1
                            if phase == "buy_phase":
                                ca["buy_phase_count"] += 1
                            ca["sum_u"] += u
                            ca["sum_v"] += v
                            ca["abilities"][ab_id] += 1
                            if agent:
                                ca["agents"][agent] += 1
                            ca["players"][pname] += 1

                        elif etype == "player-killed-player":
                            actor = ev.get("actor") or {}
                            target = ev.get("target") or {}
                            k_pid = str(actor.get("id") or "")
                            v_pid = str(target.get("id") or "")
                            k_st = actor.get("state") or {}
                            v_st = target.get("state") or {}
                            k_delta = (actor.get("stateDelta") or {}).get("round") or {}
                            wk = k_delta.get("weaponKills") or {}
                            is_first_kill = bool(k_delta.get("firstKill"))
                            elapsed = (env_ts - gc["freezetime_end_ts"]) if (env_ts and gc["freezetime_end_ts"]) else 35.0

                            # Check killer Operator / Odin kills
                            for wname in ("operator", "odin"):
                                if wk.get(wname):
                                    ktid = str(k_st.get("teamId") or gc["player_team"].get(k_pid, ""))
                                    if ktid in gc["teams"]:
                                        kside = k_st.get("side") or gc["round_sides"].get(ktid, "defender")
                                        kname = k_st.get("name") or gc["player_name"].get(k_pid, k_pid)
                                        kagent = gc["player_agent"].get(k_pid, "")
                                        ma = team_acc[ktid][mname]
                                        if wname == "operator":
                                            ma["op_side"][kside]["opKills"] += 1
                                            if is_first_kill:
                                                ma["op_side"][kside]["opFirstKills"] += 1
                                        h = ma["op_holders"][(kname, kagent, wname, kside)]
                                        h["kills"] += 1
                                        if is_first_kill:
                                            h["firstKills"] += 1

                                        kpos = (k_st.get("game") or {}).get("position")
                                        vpos = (v_st.get("game") or {}).get("position")
                                        if kpos:
                                            kx, ky = float(kpos["x"]), float(kpos["y"])
                                            kuv = projector.project(mname, kx, ky)
                                            if kuv:
                                                ku, kv = kuv
                                                callout = projector.nearest_callout(mname, kx, ky)
                                                style = projector.classify_op_hold(mname, kx, ky, kside, elapsed, callout)
                                                if k_pid not in gc["round_op_duel_logged"]:
                                                    gc["round_op_duel_logged"].add(k_pid)
                                                    if wname == "operator":
                                                        ma["op_side"][kside]["aggressiveCount" if style == "aggressive_forward" else "passiveCount"] += 1
                                                    h["aggressive" if style == "aggressive_forward" else "passive"] += 1

                                                dist_m = 0.0
                                                tuv = None
                                                if vpos:
                                                    vx, vy = float(vpos["x"]), float(vpos["y"])
                                                    dist_m = math.hypot(kx - vx, ky - vy) / 100.0
                                                    tuv = projector.project(mname, vx, vy)
                                                    h["dist_sum"] += dist_m
                                                    h["dist_n"] += 1

                                                gx = min(GRID_RES - 1, int(ku * GRID_RES))
                                                gy = min(GRID_RES - 1, int(kv * GRID_RES))
                                                hkey = (gx, gy, kside, wname, style, callout, kname, kagent)
                                                hc = ma["op_holds"][hkey]
                                                hc["engagements"] += 1
                                                hc["kills"] += 1
                                                hc["sum_u"] += ku
                                                hc["sum_v"] += kv
                                                hc["dist_sum"] += dist_m
                                                hc["elapsed_sum"] += max(0.0, elapsed)
                                                if tuv:
                                                    hc["sum_tu"] += tuv[0]
                                                    hc["sum_tv"] += tuv[1]
                                                    hc["target_n"] += 1

                            # Check victim dying while holding Operator / Odin
                            if v_pid in gc["round_op_holders"]:
                                wname, _ = gc["round_op_holders"][v_pid]
                                vtid = str(v_st.get("teamId") or gc["player_team"].get(v_pid, ""))
                                if vtid in gc["teams"]:
                                    vside = v_st.get("side") or gc["round_sides"].get(vtid, "defender")
                                    vname = v_st.get("name") or gc["player_name"].get(v_pid, v_pid)
                                    vagent = gc["player_agent"].get(v_pid, "")
                                    ma = team_acc[vtid][mname]
                                    if wname == "operator":
                                        ma["op_side"][vside]["opDeaths"] += 1
                                    h = ma["op_holders"][(vname, vagent, wname, vside)]
                                    h["deaths"] += 1
                                    vpos = (v_st.get("game") or {}).get("position")
                                    kpos = (k_st.get("game") or {}).get("position")
                                    if vpos and v_pid not in gc["round_op_duel_logged"]:
                                        vx, vy = float(vpos["x"]), float(vpos["y"])
                                        vuv = projector.project(mname, vx, vy)
                                        if vuv:
                                            vu, vv = vuv
                                            callout = projector.nearest_callout(mname, vx, vy)
                                            style = projector.classify_op_hold(mname, vx, vy, vside, elapsed, callout)
                                            gc["round_op_duel_logged"].add(v_pid)
                                            if wname == "operator":
                                                ma["op_side"][vside]["aggressiveCount" if style == "aggressive_forward" else "passiveCount"] += 1
                                            h["aggressive" if style == "aggressive_forward" else "passive"] += 1
                                            gx = min(GRID_RES - 1, int(vu * GRID_RES))
                                            gy = min(GRID_RES - 1, int(vv * GRID_RES))
                                            hkey = (gx, gy, vside, wname, style, callout, vname, vagent)
                                            hc = ma["op_holds"][hkey]
                                            hc["engagements"] += 1
                                            hc["sum_u"] += vu
                                            hc["sum_v"] += vv
                                            hc["elapsed_sum"] += max(0.0, elapsed)
                                            if kpos:
                                                kx, ky = float(kpos["x"]), float(kpos["y"])
                                                dist_m = math.hypot(vx - kx, vy - ky) / 100.0
                                                hc["dist_sum"] += dist_m
                                                kuv = projector.project(mname, kx, ky)
                                                if kuv:
                                                    hc["sum_tu"] += kuv[0]
                                                    hc["sum_tv"] += kuv[1]
                                                    hc["target_n"] += 1

            # Post-pass: attach in_grid=False Buy-Phase sentinel setups from val-ability-supplements!
            for gid, gc in game_context.items():
                if gid in rolled_back or not gc["round_windows"]:
                    continue
                mname = gc["map"]
                patch = gc["patch"]
                for pid, tid in gc["player_team"].items():
                    if tid not in gc["teams"]:
                        continue
                    casts = off_grid_casts.get((gid, pid))
                    if not casts:
                        continue
                    pname = gc["player_name"].get(pid, pid)
                    agent = gc["player_agent"].get(pid, "")
                    ma = team_acc[tid][mname]
                    for c in casts:
                        cts = c["ts"]
                        if cts is None:
                            continue
                        ab_id = (c["ability"] or "").lower()
                        ab_cls = classify_ability(ab_id)
                        # Focus off-grid capture on Buy-Phase setups (placeables, smokes, recon)
                        if ab_cls not in ("placeable", "smoke", "recon"):
                            continue
                        # Match round freezetime window
                        matched_round = None
                        matched_side = None
                        for rnum, rstart, rfreeze_end, rsides in gc["round_windows"]:
                            if rstart - 5.0 <= cts <= rfreeze_end + 1.5:
                                matched_round = rnum
                                matched_side = rsides.get(tid, "defender")
                                break
                        if matched_round is None:
                            continue
                        uv = projector.project(mname, c["x"], c["y"])
                        if not uv:
                            continue
                        u, v = uv
                        du, dv = projector.project_view(mname, c["vx"], c["vy"])
                        gx = min(GRID_RES - 1, int(u * GRID_RES))
                        gy = min(GRID_RES - 1, int(v * GRID_RES))
                        callout = projector.nearest_callout(mname, c["x"], c["y"])
                        rkey = f"{gid}:{matched_round}"
                        stats_total_casts += 1
                        stats_buy_phase_casts += 1

                        bkey = (gx, gy, matched_side, "buy_phase", ab_cls, ab_id, agent, pname, patch, callout)
                        b = ma["util_bins"][bkey]
                        b["count"] += 1
                        b["rounds"].add(rkey)
                        b["sum_u"] += u
                        b["sum_v"] += v
                        b["sum_du"] += du
                        b["sum_dv"] += dv

                        ckey = (callout, matched_side, ab_cls)
                        ca = ma["callout_agg"][ckey]
                        ca["rounds"].add(rkey)
                        ca["count"] += 1
                        ca["buy_phase_count"] += 1
                        ca["sum_u"] += u
                        ca["sum_v"] += v
                        ca["abilities"][ab_id] += 1
                        if agent:
                            ca["agents"][agent] += 1
                        ca["players"][pname] += 1

        except Exception as exc:
            print(f"  [warn] series {sid}: {exc}", flush=True)

        if idx % 10 == 0 or idx == len(available_series):
            print(f"  Processed {idx}/{len(available_series)} series ({stats_total_games} games, {stats_total_casts} casts, {time.time()-t0:.1f}s)", flush=True)

    # -----------------------------------------------------------------------
    # Emit Compact Pre-Aggregated JSON Bundles
    # -----------------------------------------------------------------------
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_TEAMS_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_TEAMS_DIR.glob("*.json"):
        old.unlink()

    # Rank teams by total games played (always keep Cloud9 & Cloud9 GC + top 28 teams)
    team_totals = []
    for tid, maps_dict in team_acc.items():
        total_g = sum(len(m["games"]) for m in maps_dict.values())
        tname = team_names.get(tid, tid)
        is_c9 = "cloud9" in tname.lower()
        if total_g >= 2 or is_c9:
            team_totals.append((is_c9, total_g, tid, tname))

    team_totals.sort(key=lambda x: (not x[0], -x[1], x[3]))
    selected_teams = team_totals[:32]

    manifest_teams = []
    all_maps_summary: dict[str, dict[str, Any]] = {}

    for is_c9, total_g, tid, tname in selected_teams:
        maps_dict = team_acc[tid]
        # Determine circuit tier badge
        ev_list = sorted(team_events.get(tid, set()))
        if any("VCT Americas" in e or "Masters" in e for e in ev_list):
            circuit = "VCT Americas / Masters"
        else:
            circuit = "Game Changers"

        team_maps_out: dict[str, Any] = {}
        total_rounds_team = 0
        total_op_rounds_team = 0
        total_fb_rounds_team = 0
        total_wins_team = 0

        for mname, ma in sorted(maps_dict.items(), key=lambda kv: -len(kv[1]["games"])):
            g_count = len(ma["games"])
            if g_count == 0:
                continue
            def_r = ma["def_rounds"]
            atk_r = ma["atk_rounds"]
            total_rounds_team += def_r + atk_r
            total_wins_team += ma["wins"]
            total_op_rounds_team += ma["op_side"]["defender"]["opRounds"] + ma["op_side"]["attacker"]["opRounds"]
            total_fb_rounds_team += ma["op_side"]["defender"]["fullBuyRounds"] + ma["op_side"]["attacker"]["fullBuyRounds"]

            # Build utility clusters (sorted by density, compact)
            util_clusters = []
            for (gx, gy, side, phase, ab_cls, ab_id, agent, pname, patch, callout), b in ma["util_bins"].items():
                cnt = b["count"]
                u = round(b["sum_u"] / cnt, 4)
                v = round(b["sum_v"] / cnt, 4)
                du = b["sum_du"] / cnt
                dv = b["sum_dv"] / cnt
                mag = math.hypot(du, dv)
                if mag > 1e-4:
                    du, dv = round(du / mag, 3), round(dv / mag, 3)
                else:
                    du, dv = 0.0, 0.0
                util_clusters.append({
                    "u": u,
                    "v": v,
                    "du": du,
                    "dv": dv,
                    "count": cnt,
                    "rounds": len(b["rounds"]),
                    "side": side,
                    "phase": phase,
                    "abilityClass": ab_cls,
                    "abilityId": ab_id,
                    "abilityName": pretty_ability(ab_id),
                    "agent": pretty_agent(agent),
                    "player": pname,
                    "patch": patch,
                    "callout": callout,
                })
            util_clusters.sort(key=lambda x: (-x["rounds"], -x["count"]))

            # Callout rollups
            callout_rollups = []
            for (callout, side, ab_cls), ca in ma["callout_agg"].items():
                denom = def_r if side == "defender" else atk_r
                if denom == 0:
                    continue
                rcnt = len(ca["rounds"])
                top_ab = ca["abilities"].most_common(1)[0][0] if ca["abilities"] else "unknown"
                top_ag = ca["agents"].most_common(1)[0][0] if ca["agents"] else "unknown"
                top_pl = ca["players"].most_common(1)[0][0] if ca["players"] else "Unknown"
                callout_rollups.append({
                    "callout": callout,
                    "side": side,
                    "abilityClass": ab_cls,
                    "rounds": rcnt,
                    "totalSideRounds": denom,
                    "roundPct": round(rcnt / denom, 3),
                    "count": ca["count"],
                    "buyPhasePct": round(100 * ca["buy_phase_count"] / max(1, ca["count"])),
                    "u": round(ca["sum_u"] / ca["count"], 4),
                    "v": round(ca["sum_v"] / ca["count"], 4),
                    "topAbility": top_ab,
                    "topAbilityName": pretty_ability(top_ab),
                    "topAgent": pretty_agent(top_ag),
                    "topPlayer": top_pl,
                })
            callout_rollups.sort(key=lambda x: (-x["roundPct"], -x["rounds"]))

            # Operator holders
            op_holders = []
            for (pname, agent, weapon, side), h in ma["op_holders"].items():
                denom = ma["op_side"][side]["fullBuyRounds"] or ma["op_side"][side]["totalRounds"] or 1
                style_tot = h["aggressive"] + h["passive"]
                op_holders.append({
                    "player": pname,
                    "agent": pretty_agent(agent),
                    "weapon": weapon,
                    "side": side,
                    "rounds": h["rounds"],
                    "fullBuyShare": round(h["rounds"] / max(1, denom), 3),
                    "kills": h["kills"],
                    "deaths": h["deaths"],
                    "firstKills": h["firstKills"],
                    "aggressivePct": round(100 * h["aggressive"] / style_tot) if style_tot else 50,
                    "avgDistM": round(h["dist_sum"] / h["dist_n"], 1) if h["dist_n"] else 0.0,
                })
            op_holders.sort(key=lambda x: (-x["rounds"], -x["kills"]))

            # Operator hold clusters
            op_holds = []
            for (gx, gy, side, weapon, style, callout, pname, agent), hc in ma["op_holds"].items():
                n = hc["engagements"]
                tu = round(hc["sum_tu"] / hc["target_n"], 4) if hc["target_n"] else None
                tv = round(hc["sum_tv"] / hc["target_n"], 4) if hc["target_n"] else None
                op_holds.append({
                    "u": round(hc["sum_u"] / n, 4),
                    "v": round(hc["sum_v"] / n, 4),
                    "tu": tu,
                    "tv": tv,
                    "side": side,
                    "weapon": weapon,
                    "style": style,
                    "callout": callout,
                    "player": pname,
                    "agent": pretty_agent(agent),
                    "engagements": n,
                    "kills": hc["kills"],
                    "avgDistM": round(hc["dist_sum"] / n, 1),
                    "avgElapsedSec": round(hc["elapsed_sum"] / n, 1),
                })
            op_holds.sort(key=lambda x: (-x["engagements"], -x["kills"]))

            # Patch shifts
            patch_shifts = []
            for p_str, pd in sorted(ma["op_patches"].items()):
                top_h = pd["holders"].most_common(1)[0][0] if pd["holders"] else "None"
                patch_shifts.append({
                    "patch": p_str,
                    "defOpRounds": pd["defOp"],
                    "defFullBuyRounds": pd["defFB"],
                    "defOpRate": round(pd["defOp"] / max(1, pd["defFB"]), 3),
                    "atkOpRounds": pd["atkOp"],
                    "atkFullBuyRounds": pd["atkFB"],
                    "atkOpRate": round(pd["atkOp"] / max(1, pd["atkFB"]), 3),
                    "primaryHolder": top_h,
                })

            op_profile = {
                "defense": ma["op_side"]["defender"],
                "attack": ma["op_side"]["attacker"],
                "holders": op_holders,
                "holdClusters": op_holds,
                "patchShifts": patch_shifts,
            }

            m_display = projector.by_lower[mname]["displayName"]
            anti_strats = synthesize_anti_strats(
                tname, m_display, def_r, atk_r, callout_rollups, op_profile, is_c9
            )

            team_maps_out[mname] = {
                "map": mname,
                "displayName": m_display,
                "games": g_count,
                "wins": ma["wins"],
                "winRate": round(ma["wins"] / g_count, 3),
                "defenseRounds": def_r,
                "attackRounds": atk_r,
                "patches": sorted(ma["patches"]),
                "events": sorted(ma["events"]),
                "players": [p for p, _ in ma["players"].most_common(10)],
                "agents": [pretty_agent(a) for a, _ in ma["agents"].most_common(16)],
                "compositions": [{"agents": k, "games": v} for k, v in ma["compositions"].most_common(4)],
                "utilityClusters": util_clusters,
                "calloutRollups": callout_rollups[:60],
                "operatorProfile": op_profile,
                "antiStrats": anti_strats,
                "matchLedger": sorted(ma["match_ledger"], key=lambda x: x["date"], reverse=True)[:12],
            }

            if mname not in all_maps_summary:
                m_cal = projector.by_lower[mname]
                # Project callout coordinates onto minimap for overlay labels
                proj_callouts = []
                for c in m_cal["callouts"]:
                    uv = projector.project(mname, c["x"], c["y"])
                    if uv:
                        sreg = c.get("superRegionName") or ""
                        reg = c.get("regionName") or ""
                        label = f"{sreg} {reg}".strip() if (sreg and sreg.lower() not in reg.lower()) else (reg or sreg)
                        proj_callouts.append({"name": label, "u": round(uv[0], 4), "v": round(uv[1], 4), "isSite": reg.lower() == "site"})
                all_maps_summary[mname] = {
                    "id": mname,
                    "displayName": m_display,
                    "image": f"/maps/{m_cal['slug']}.png",
                    "callouts": proj_callouts,
                }

        team_bundle = {
            "teamId": tid,
            "name": tname,
            "isCloud9": is_c9,
            "circuit": circuit,
            "events": ev_list,
            "totalGames": total_g,
            "totalWins": total_wins_team,
            "totalRounds": total_rounds_team,
            "maps": team_maps_out,
        }
        (OUT_TEAMS_DIR / f"{tid}.json").write_text(
            json.dumps(team_bundle, separators=(",", ":")), encoding="utf-8"
        )

        manifest_teams.append({
            "teamId": tid,
            "name": tname,
            "isCloud9": is_c9,
            "circuit": circuit,
            "totalGames": total_g,
            "totalWins": total_wins_team,
            "totalRounds": total_rounds_team,
            "opBuyRate": round(total_op_rounds_team / max(1, total_fb_rounds_team), 3),
            "maps": list(team_maps_out.keys()),
            "events": ev_list[:4],
        })

    manifest = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "provenance": {
            "source": "GRID Official Match Telemetry + Cloud9 VALORANT Ability Spatial Supplements (2025–2026)",
            "seriesAnalyzed": len(available_series),
            "gamesAnalyzed": stats_total_games,
            "roundsAnalyzed": stats_total_rounds,
            "utilityCastsAnalyzed": stats_total_casts,
            "buyPhaseSetupsCaptured": stats_buy_phase_casts,
            "operatorRoundsTracked": stats_op_rounds,
            "highRate5HzPct": round(100 * stats_high_rate_casts / max(1, stats_rate_checked), 1),
            "invalidSeriesExcluded": len(invalid_series_ids),
            "rolledBackGamesExcluded": stats_rolled_back_games,
            "events": sorted(all_events_seen),
            "patches": sorted(all_patches_seen),
        },
        "maps": all_maps_summary,
        "teams": manifest_teams,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    total_kb = sum(p.stat().st_size for p in OUT_DIR.rglob("*.json")) / 1024
    print(
        f"[Sightline ETL] DONE in {time.time()-t0:.1f}s! "
        f"Teams={len(manifest_teams)}, Games={stats_total_games}, Rounds={stats_total_rounds}, "
        f"Casts={stats_total_casts} (Buy-Phase={stats_buy_phase_casts}), OpRounds={stats_op_rounds}, "
        f"Output={total_kb:.1f} KB across {len(manifest_teams)+1} aggregate JSON files.",
        flush=True,
    )


if __name__ == "__main__":
    main()
