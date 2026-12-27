# Sightline — Cloud9 VALORANT & Game Changers Tactical Scouting Workbench

**Sky's The Limit 2026: Cloud9 x JetBrains Hackathon — Category 1 (VALORANT / Game Changers Tactical Scouting, Utility Placement & Operator Profiler)**

Sightline is a broadcast-grade tactical scouting and pre-match coaching workbench built for **Cloud9 (VCT Americas)** and **Cloud9 GC (Game Changers)**. Powered by official 2025–2026 **GRID** match telemetry and Cloud9's **VALORANT Ability Spatial Supplements**, Sightline replaces hours of manual VOD review with calibrated map heatmaps, directional aim vectors, Operator angle classification, and evidence-backed Anti-Strat playbooks.

---

## Live Demo & Verified Corpus Coverage

- **Live Hosted Demo (Cloudflare Workers Edge):** https://sightline.wood-vertebra-d37.workers.dev
- **Demo Video Walkthrough (YouTube, 2:08):** https://youtu.be/_vWvz5QAkZ0
- **Premier Corpus Indexed:** **155 official GRID VALORANT series** (**389 valid finished maps**, **8,188 rounds**) spanning VCT Americas 2025 (Kickoff, Stage 1, Stage 2), VALORANT Masters Toronto 2025, Game Changers Championship 2025, and Game Changers NA Split 2 2026 — featuring **Cloud9** (45 maps) and **Cloud9 GC** (21 maps) alongside 30 top opponents.
- **Spatial Telemetry:** **306,340 mapped utility casts**, including **84,941 pre-barrier Buy-Phase setups** recovered from `val-ability-supplements` (`in_grid: false`), plus **2,256 tracked Operator rounds** across patches `10.00` through `13.05`.

---

## Core Capabilities

### 1. Utility Placement & Ability Analysis Engine
- **Placeables-First Tactical Filtering:** Prioritizes sentinel setups (`Cypher Trapwire`, `Killjoy Alarmbot & Turret`, `Vyse Shear & Arc Rose`, `Chamber Trademark & Rendezvous`, `Deadlock Sonic Sensor`, `Astra Stars`, `Viper Poison Cloud`) alongside Recon, Smokes, Stall/Mollies, and Flashes.
- **Pre-Barrier Buy-Phase Setup Recovery:** Captures pre-round sentinel placements from `val-ability-supplements` (`in_grid: false` casts during freezetime) — surfacing defensive trap setups placed before barriers drop that naive `in_grid: true` parsers miss.
- **Directional Aim Vectors:** Projects interpolated 3D `view` unit vectors onto calibrated VALORANT minimaps so coaches see both *where* utility is cast and *where* the caster aimed.
- **Hard Numbers & Sample Confidence:** Every hotspot and callout displays exact round ratios (e.g., `14/18 defense rounds (78%)`), Buy-Phase percentage, primary agent/player, and click-to-focus zone HUD inspection.
- **Dynamic Multi-Axis Filters:** Filter live by team, circuit (`VCT Americas / Masters` vs `Game Changers`), map, side (`Defense` / `Attack`), round phase (`Buy Phase`, `Early 0–25s`, `Mid 25–55s`, `Late 55s+`), ability class, specific ability, agent, player, and patch.

### 2. Operator & Heavy Weapon Sniper Profiler
- **Defense & Attack Economy Tracking:** Tracks Operator and Odin buy/possession rates as a share of eligible full-buy rounds, plus opening kills (`FK`), K/D impact, and patch-by-patch sniper holder shifts.
- **Aggressive Forward vs. Passive Pixel-Angle Classification:** Combines map geometry (distance to bomb sites vs. attacker/defender spawns), callout semantics, and round elapsed timing to classify Operator holds into **Aggressive Forward** (solid crimson beams) vs. **Passive Pixel-Angles** (dashed Cloud9 azure beams), complete with kill-to-victim sightlines and engagement range in meters.

### 3. Next-Level Coaching Workflows
- **Automated Cloud9 Anti-Strat Playbook:** Synthesizes concrete counter-utility and anti-Operator actions cited directly to round evidence, with one-click map zone jump-to inspection.
- **Cloud9 & Cloud9 GC Self-Scouting + Ghost Overlay:** Inspect Cloud9's own matches to flag predictable habits, or toggle **Overlay Cloud9** directly over any opponent's minimap to compare space control side-by-side.
- **Pre-Match Coach Dossier Export:** Native accessible `<dialog>` generating a copy-ready Markdown brief or `.md` download for Cloud9 match-prep Notion/Discord channels.

---

## JetBrains Tooling Integration

Sightline was engineered, type-checked, and inspected using **JetBrains WebStorm 2026.3.2**:
- Shared IDE project definitions and run configurations are committed under `.idea/` (`Sightline Dev Server (Vite)`, `Sightline Production Build`, `GRID VALORANT Scouting ETL`) alongside `.idea/inspectionProfiles/Project_Default.xml`.
- WebStorm's TypeScript type validation, unused import inspection, ARIA accessibility checks, and npm/Python run configurations were used end-to-end across both the React/Canvas frontend and the Python GRID ETL pipeline.
- See **[AI_SHOWCASE.md](AI_SHOWCASE.md)** for the complete **Best AI-Powered Workflow Story** bonus submission.

---

## Architecture & Data Hygiene (GRID License Compliance)

```text
External Local Clone (NEVER committed)              Sightline Repository (Open Source, MIT)
────────────────────────────────────────            ─────────────────────────────────────────
$STL_DATA_DIR/                                      pipeline/
 ├── val/events_*_grid.jsonl.zst       ──stream──▶   ├── build_scouting_data.py
 ├── val-ability-supplements/*.zst     ──join────▶   └── map_calibration.json
 └── meta/{games,teams,rosters}.csv                       │
                                                          ▼ (non-reconstructible aggregates only)
                                                    public/data/
                                                     ├── manifest.json
                                                     └── teams/{team_id}.json
                                                          │
                                                          ▼
                                                    React 19 + TypeScript + High-DPI Canvas/SVG
                                                    Deployed live on Cloudflare Workers Edge
```

**Strict Data Compliance:**
- **Zero raw GRID data** (`.zst`, `.jsonl`, `meta/`, `series.csv`, or database extracts) is committed to this repository; `.gitignore` explicitly excludes all licensed GRID artifacts.
- `pipeline/build_scouting_data.py` reads directly from `STL_DATA_DIR` via streaming Zstandard decompression (`zstandard.open`), never decompressing the ~160 GB raw corpus to disk.
- Excludes GRID-invalidated series (`session_valid: false`), drops rolled-back games (`series-!started-game`), handles dual-session feeds, and respects `val-ability-supplements` `gap_exceeded` frame selection and 5 Hz vs. 1 Hz precision telemetry.
- Only compact, non-reconstructible aggregate tactical summaries (quantized 40×40 spatial bins, callout frequencies, and Operator aggregate metrics) are served to power the instant live judging demo.

---

## Local Setup & Reproducing the Data Pipeline

### Prerequisites
- **Node.js 20+** and **npm**
- **Python 3.12+** (`pip install zstandard`)
- **JetBrains WebStorm** (recommended; open this folder to load `.idea/` run configurations automatically)
- *(Optional, to regenerate aggregates locally)* A local clone of [`cloud9esports/stl-hackathon-2026-grid-starter`](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) placed **outside** this directory

### Quick Start (Uses Pre-Aggregated Coaching Snapshot)
```bash
npm install
npm run dev
```
Open `http://localhost:5173` (or launch the **Sightline Dev Server (Vite)** run configuration directly inside **JetBrains WebStorm**).

### Regenerate Aggregates from Your Local GRID Clone
```bash
# Point STL_DATA_DIR at your external clone of stl-hackathon-2026-grid-starter
export STL_DATA_DIR=../stl-hackathon-2026-grid-starter   # PowerShell: $env:STL_DATA_DIR="..\stl-hackathon-2026-grid-starter"
pip install zstandard
npm run data:build
npm run build
```

### Keyboard Shortcuts
- `1`–`4`: Switch between Utility & Placeables, Operator Profiler, Anti-Strat & Self-Scout, and Evidence Ledger
- `V`: Toggle directional aim vectors / Operator sightlines
- `C`: Toggle VALORANT map callout labels

---

## Attribution & License

- Sightline source code is licensed under the **MIT License** ([LICENSE](LICENSE)).
- Match telemetry is provided by **GRID** (`grid.gg`) via the Sky's The Limit 2026 Cloud9 x JetBrains Hackathon starter dataset.
- Map minimap blueprints and callout calibration constants are sourced from the community VALORANT API (`valorant-api.com`).
- VALORANT is a trademark of Riot Games, Inc. Match data is provided by GRID. This project is not endorsed by Riot Games.
