import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import heat, pitch
from lib.theme import C, DIV, SEQ, STAGE_ORDER, style

ROOT = Path(__file__).resolve().parents[1]
f, tm, p, sh, pl = D.fixtures(), D.team_match(), D.passes(), D.shots(), D.players()
final = f[f["stage"] == "Final"].iloc[0]
champ = final["winner"]

# ---------------------------------------------------------------- hero (logo + title)
c1, c2 = st.columns([1, 2.3], gap="large")
with c1:
    st.image(str(ROOT / "assets" / "euro2024_logo.gif"), width=300)
with c2:
    st.markdown(f"""
<div style="padding-top:.6rem">
<div style="font-size:.95rem;letter-spacing:3px;color:{C['gold']};font-weight:700">UEFA EURO 2024 • GERMANY • 14 JUN – 14 JUL</div>
<div style="font-size:3rem;font-weight:900;line-height:1.05;margin:.3rem 0;color:#0B1A52">Tournament Analytics Hub</div>
<div style="font-size:1.12rem;color:{C['muted']};max-width:820px">51 matches, 24 teams, 620 players and <b style="color:#0B1A52">53,888 passes with start and end
coordinates</b> — plus StatsBomb 360 freeze-frames - explored through 22 pages and 154 charts. Use the sidebar to move between pages.</div>
<div style="margin-top:1rem;display:inline-block;background:rgba(255,194,26,.12);border:1px solid {C['yellow']};border-radius:14px;padding:.6rem 1rem">
🏆 <b>Champion: {champ}</b> &nbsp;•&nbsp; Final: {final['label']} ({final['decided_by']})</div>
</div>""", unsafe_allow_html=True)
st.write("")

# ---------------------------------------------------------------- KPIs
goals = int(f.total_goals.sum())
cards = int(tm["Yellow cards"].sum() + tm["Red cards"].sum())
ui.kpis([
    ("⚽", "Matches", len(f), "24 teams • 6 groups"),
    ("🥅", "Goals", goals, f"{goals / len(f):.2f} per match"),
    ("🎯", "Shots", f"{len(sh):,}", f"{int(sh.goal.sum())} goals • xG {sh.xg.sum():.0f}"),
    ("➡️", "Passes", f"{len(p):,}", f"{p.done.mean() * 100:.1f}% completed"),
    ("🚀", "Progressive passes", f"{int(p.progressive.sum()):,}", f"{int(p.box_entry.sum())} box entries"),
    ("🟨", "Cards", cards, f"{int(tm['Red cards'].sum())} red"),
    ("🥅", "Penalty shootouts", int((f.decided_by == "Pen").sum()), "of 15 knockout games"),
])

# ---------------------------------------------------------------- what is different
ui.section("🧭 Analyses built into this dashboard")
a, b, c, d = st.columns(4)
for col, (e, t, s) in zip((a, b, c, d), [
    ("🧊", "360 freeze-frames", "See every visible player at the moment of a line-breaking pass or a shot, drawn on the pitch."),
    ("🔥", "Real pressing", "14,534 pressure events: PPDA, counter-presses, regains and how high each team presses."),
    ("🍀", "Luck vs skill", "Expected points from match xG, finishing over/under-performance and set-piece reliance."),
    ("🧬", "Style & shape", "24 teams clustered on 14 style metrics, plus width, depth and defensive-line height from 360 data."),
]):
    col.markdown(f'<div class="kpi kpi-wide"><div class="e">{e}</div><div class="l" style="color:#FFC21A">{t}</div>'
                 f'<div class="s" style="margin-top:6px">{s}</div></div>', unsafe_allow_html=True)
st.write("")

# ---------------------------------------------------------------- charts
charts = []

# 1 goals by stage
g = f.groupby("stage_grp").agg(goals=("total_goals", "sum"), n=("match_id", "count")).reindex(STAGE_ORDER)
fig = go.Figure(go.Bar(x=g.index, y=g["goals"], marker_color=[C["sky"], C["green"], C["yellow"], C["orange"], C["red"]],
                       text=[f"{a:.0f} goals<br>{a / b:.2f}/match" for a, b in zip(g["goals"], g["n"])], textposition="outside", name="Goals",
                       hovertemplate="%{x}<br>%{y} goals in %{customdata} matches<extra></extra>", customdata=g["n"]))
style(fig, x="Stage", y="Goals scored", legend=False).update_yaxes(range=[0, g["goals"].max() * 1.22])
ko_ = g.drop("Group Stage")
charts.append(("Goals by stage", f"Total goals per stage; the label above each bar gives goals per match. Group stage {g.loc['Group Stage', 'goals'] / g.loc['Group Stage', 'n']:.2f} per match vs {ko_.goals.sum() / ko_.n.sum():.2f} in the knockouts.", fig))

# 2 goal timing
mg = D.raw()["Match_Goals"].dropna(subset=["minute"]).copy()
mg["bin"] = pd.cut(mg["minute"], [0, 15, 30, 45, 60, 75, 90, 200], labels=["1-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"])
t = mg.groupby("bin", observed=False).size()
fig = go.Figure(go.Bar(x=t.index.astype(str), y=t.values, marker_color=[C["sky"]] * 5 + [C["red"], C["orange"]], text=t.values, textposition="outside",
                       hovertemplate="Minutes %{x}: %{y} goals<extra></extra>"))
style(fig, x="Match minute", y="Goals", legend=False).update_yaxes(range=[0, t.max() * 1.2])
late = t.iloc[5:].sum() / t.sum() * 100
charts.append(("When goals arrive", f"{late:.0f}% of all goals came after minute 75 (red/orange bars); the busiest window is minutes {t.idxmax()}.", fig))

# 3 xG vs goals per team
tt = tm.groupby("team").agg(goals=("gf", "sum"), xg=("xg", "sum")).reset_index()
tt["diff"] = tt["goals"] - tt["xg"]
mx = max(tt.goals.max(), tt.xg.max()) + 1
fig = go.Figure()
fig.add_trace(go.Scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(color=C["muted"], dash="dash"), name="Goals = xG", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=tt.xg, y=tt.goals, mode="markers+text", text=tt.team, textposition="top center", textfont=dict(size=9),
                         marker=dict(size=11, color=tt["diff"], colorscale=DIV, cmid=0, colorbar=dict(title=dict(text="Goals − xG", side="right"), thickness=10, len=0.8)),
                         name="Teams", hovertemplate="%{text}<br>xG %{x:.1f} • goals %{y}<extra></extra>"))
style(fig, x="Expected goals (xG)", y="Goals scored")
charts.append(("Who beat their xG", "Above the dashed line = scored more than their chances deserved (green); below = wasteful (red).", fig))

# 4 how goals were scored
gs = sh[sh.goal].copy()
gs["how"] = gs["situation"].map({"RegularPlay": "Open play", "FromCorner": "Corner", "FastBreak": "Fast break", "SetPiece": "Set piece",
                                 "FreeKick": "Free kick", "Penalty": "Penalty", "ThrowInSetPiece": "Throw-in", "IndividualPlay": "Individual play"}).fillna("Other")
t = gs["how"].value_counts()
fig = go.Figure(go.Pie(labels=t.index, values=t.values, hole=0.55, sort=False, textinfo="percent", textposition="inside", insidetextorientation="horizontal",
                       marker=dict(colors=[C["yellow"], C["sky"], C["green"], C["red"], C["violet"], C["orange"], C["cyan"], C["pink"]], line=dict(color=C["bg"], width=2))))
style(fig, legend=True).update_layout(margin=dict(l=10, r=10, t=10, b=10), uniformtext=dict(minsize=11, mode="hide"), legend=dict(orientation="v", x=1.0, xanchor="left", y=0.5, yanchor="middle"),
                                      annotations=[dict(text=f"{len(gs)}<br>goals", showarrow=False, font=dict(size=18), x=0.5, y=0.5, xref="paper", yref="paper")])
charts.append(("How goals were scored", f"{t.index[0]} accounts for {t.iloc[0] / t.sum() * 100:.0f}% of goals, followed by {t.index[1]} ({t.iloc[1] / t.sum() * 100:.0f}%) - the Insights Lab shows set-piece reliance by team.", fig))

# 5 top scorers vs xG
top = pl.sort_values(["euro_goals", "Expected goals (xG)"], ascending=False).head(10).iloc[::-1]
fig = go.Figure()
fig.add_trace(go.Bar(y=top["name"] + " (" + top["team"] + ")", x=top["euro_goals"], orientation="h", name="Goals", marker_color=C["yellow"],
                     text=top["euro_goals"].astype(int), textposition="inside"))
fig.add_trace(go.Scatter(y=top["name"] + " (" + top["team"] + ")", x=top["Expected goals (xG)"], mode="markers", name="xG",
                         marker=dict(symbol="diamond", size=12, color=C["cyan"], line=dict(color="white", width=1))))
style(fig, x="Goals / expected goals", y=None).update_layout(margin=dict(l=150))
charts.append(("Top scorers vs their xG", "Diamonds show the xG each scorer 'deserved' - a diamond far right of the bar means a missed bounty.", fig))

# 6 passing volume + accuracy
q = tm.groupby("team").agg(passes=("Passes", "mean"), acc=("Accurate passes", "sum"), tot=("Passes", "sum")).reset_index()
q["acc"] = q["acc"] / q["tot"] * 100
q = q.sort_values("passes", ascending=False)
fig = go.Figure(go.Bar(x=q["team"], y=q["passes"], marker=dict(color=q["acc"], colorscale=SEQ, colorbar=dict(title=dict(text="Pass acc. %", side="right"), thickness=10, len=0.8)),
                       hovertemplate="%{x}<br>%{y:.0f} passes/match<br>accuracy %{marker.color:.1f}%<extra></extra>"))
style(fig, x=None, y="Passes per match", legend=False, xangle=-45)
r_ = np.corrcoef(q["passes"], q["acc"])[0, 1]
charts.append(("Passing volume and accuracy", f"Bar height = passes per match, colour = completion %. Across the 24 teams, volume and accuracy are correlated at r = {r_:.2f}.", fig))

# 7 pass origin heat map
fig = pitch()
heat(fig, p["x"].values, p["y"].values, bins=(24, 16))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where the ball is played from", f"Brighter = more passes start there. {(p.x < 40).mean() * 100:.0f}% of passes start in the defensive third, {((p.x >= 40) & (p.x < 80)).mean() * 100:.0f}% in the middle third and {(p.x >= 80).mean() * 100:.0f}% in the final third.", fig))

ui.render(charts, [([1, 1], 390), ([1, 1], 390), ([1, 1, 1], 390)], "home")

ui.section("🗺️ Page guide")
st.markdown("""
| Page | What you will find |
|---|---|
| 📋 **Standings & Journey** | group tables, goal difference, points race, knockout path, margins of victory |
| 🎯 **Player Pass Map** | any player's passes as arrows on a pitch + direction, length, recipients, zones |
| 🕸️ **Team Pass Networks** | who connects whom: pass network, hubs, lanes and tempo |
| 🚀 **Progression & Verticality** | progressive passes, directness, final-third and box entries |
| 🧠 **Chance Creation** | key passes, creators, assists vs xA, sources of shots |
| 🔥 **Shots & Finishing** | shot maps, xG by distance, goal-mouth, over/under-performers |
| 🛡️ **Defence & Pressing** | defensive actions, press intensity proxy, duels, goalkeepers, discipline |
| 🧬 **Team Style DNA** | clustering of playing styles, radar, similar teams |
| ⭐ **Player Explorer** | radar percentiles, rating by match, shot map, traits, career |
| 👥 **Squads & Demographics** | age, value, club supply, minutes concentration |
| 🆚 **Team Head-to-Head** | compare any two teams across 7 lenses |
| 🔬 **Match Deep-Dive** | all 51 matches analysed in detail |
| 💡 **Insights Lab** | luck table, fatigue curve, set-piece reliance, finishing split, counters, risk map |
| 🔥 **Real Pressing** | 14,534 pressure events: PPDA, counter-presses, regains, pressing height |
| 🧱 **Line-Breaking Passes** | passes beating 3+ opponents, with a freeze-frame viewer |
| 😤 **Passing Under Pressure** | completion free vs pressed, by team, player, distance and zone |
| 🧭 **Team Shape** | width, depth and defensive-line height in and out of possession |
| 🎯 **Shot Context** | defenders in the shooting triangle, open chances, keeper position, shot viewer |
| 🏃 **Carries & Receiving** | progressive carries, carry-vs-pass split, receptions between the lines |
| 🧊 **Match 360 Report** | any match through the 360 lens: pressing, line-breaks, shape, shot openness |
| 🧪 **Tactical Lab 360** | seven original analyses combining 360 data with xG, possession and results |
""")
