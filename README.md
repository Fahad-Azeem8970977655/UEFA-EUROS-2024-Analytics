# ⚽ UEFA EURO 2024 — Analytics Hub (Streamlit)

**22 pages · 154 charts (7 per page)** · data read from one Excel master workbook (`data/fotmob_euro2024_full_UPDATED.xlsx`, 48 sheets).

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
The package ships with a fast Parquet copy of every sheet (`data/cache/`), so the first start takes seconds.
If you replace the workbook with a newer one, the cache rebuilds itself on the next start (about 2-3 minutes, once).
`data/viewer/` holds the freeze-frame positions behind the line-breaking-pass and shot viewers.

## Pages
| | Page | What it shows |
|---|---|---|
| 🏠 | Tournament Overview | KPIs, goals by stage/minute, xG vs goals, top scorers, passing, pass-origin heat map |
| 📋 | Standings & Journey | group points, GD, points race, furthest stage, margins, attack vs defence |
| 🎯 | Player Pass Map | any player's passes as arrows + direction rose, length, receivers, zone accuracy |
| 🕸️ | Team Pass Networks | pass network, passer→receiver matrix, hubs, lanes, tempo |
| 🚀 | Progression & Verticality | progressive passes, directness, final-third and box entries |
| 🧠 | Chance Creation | key passes, creators, assists vs xA, sources of shots |
| 🔥 | Shots & Finishing | shot maps, xG by distance, goal-mouth, over/under-performers |
| 🛡️ | Defence & Pressing | defensive workload, PPDA-style proxy, duels, goalkeepers, discipline |
| 🧬 | Team Style DNA | clustering of playing styles, radar, similar teams |
| ⭐ | Player Explorer | percentile radar, rating form, shot map, traits, career |
| 👥 | Squads & Demographics | age, value, club supply, minutes concentration |
| 🆚 | Team Head-to-Head | any two teams across 7 lenses |
| 🔬 | Match Deep-Dive | all 51 matches: xG race, shot map, territory, tempo |
| 💡 | Insights Lab | luck table, fatigue curve, set-piece reliance, finishing split, risk map |
| **🧊 360 Insights (new)** | | *StatsBomb 360 freeze-frames: visible players at every event* |
| 🔥 | Real Pressing | 14,534 pressure events: classic PPDA, counter-presses, regains, pressing height |
| 🧱 | Line-Breaking Passes | passes beating 3+ opponents + **freeze-frame viewer** |
| 😤 | Passing Under Pressure | completion free vs pressed, by team, player, distance and zone |
| 🧭 | Team Shape | width, depth and defensive-line height with and without the ball |
| 🎯 | Shot Context | defenders in the shooting triangle, open chances, keeper position + **shot viewer** |
| 🏃 | Carries & Receiving | progressive carries, carry-vs-pass split, receptions between the lines |
| 🧊 | Match 360 Report | any match through the 360 lens |
| 🧪 | Tactical Lab 360 | seven original analyses combining 360 data with xG, possession and results |

## About the 360 data
* Freeze-frames show only the players inside the camera view (about 8 outfield players per frame on average) - they are snapshots at event time, not tracking data, so there is no running speed. Team-shape numbers use visible players only.
* Definitions (also in sheet `360_Definitions`): line-breaking pass = completed forward open-play pass bypassing 3+ visible opponents within 8 units of the pass line; open chance = no defender in the shooting triangle and nearest defender 3+ units away (penalties excluded); progressive pass = 10+ units closer to goal and ending beyond x = 40; progressive carry = 5+ units closer and ending beyond x = 40.
* Pitch coordinates are StatsBomb units (120 x 80); FotMob shots are rescaled to the same pitch.
* `frames_360` (164,530 rows) and `positions_360` (2.7 M rows) are too large for Excel; the workbook has a per-match summary (`360_Frames_Summary`) and the dashboard viewers use `data/viewer/`.

## Look & overlap handling
White main area, dark navy sidebar, dark KPI cards (`lib/theme.py`, `lib/ui.py`, `.streamlit/config.toml`).
Every chart passes through `lib/layout.py`: scatter labels are placed by a repulsion step with leader lines, bubble sizes are capped, wrapped legends get extra margin. The engine assumes a page at least ~880 px wide; collapse the sidebar on a narrow window. Labels with no room stay available on hover.

## Credits and use
Data: FotMob (stats, shots, profiles) and StatsBomb Open Data (events and 360 data - please credit StatsBomb). Personal / educational use only.
