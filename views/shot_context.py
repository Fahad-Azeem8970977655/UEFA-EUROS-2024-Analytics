import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import freeze_frame, pitch
from lib.theme import C, SEQ, style

S0, TSC = D.shots360(), D.team_tab("360_Team_ShotContext").set_index("team")
S0 = S0[S0.tri != "n/a"].copy()
ui.header("🎯", "Shot Context", "Not just where the shot was taken: how many defenders stood in the way, how close the nearest one was, and where the goalkeeper was (StatsBomb 360).")
f1, f2 = st.columns([1.2, 1])
team = f1.selectbox("Team", ["All teams"] + D.teams())
only_open = f2.toggle("Only open chances", value=False)
S = S0 if team == "All teams" else S0[S0.team == team]
if only_open:
    S = S[S.open_chance]
if S.empty:
    st.warning("No shots for this selection.")
    st.stop()
TRI = {"0": C["green"], "1": C["yellow"], "2": C["orange"], "3+": C["red"]}
oc = S0[S0.open_chance]

ui.kpis([
    ("🎯", "Shots", f"{len(S):,}", f"{int(S.goal.sum())} goals • xG {S.xg.sum():.1f}"),
    ("🟢", "Open chances", f"{int(S.open_chance.sum())}", f"{S.open_chance.mean() * 100:.0f}% of shots"),
    ("🥅", "Open conversion", f"{(S[S.open_chance].goal.mean() * 100 if S.open_chance.any() else 0):.0f}%", f"all shots {S.goal.mean() * 100:.0f}%"),
    ("🛡️", "Defenders in way", f"{S.defenders_in_triangle.mean():.2f}", "avg. inside the triangle"),
    ("😤", "Under pressure", f"{S.under_pressure.mean() * 100:.0f}%", "of shots"),
    ("📏", "Nearest defender", f"{S.nearest_defender.mean():.1f}", "units on average"),
])
charts = []

# 1 shot map
fig = pitch(half=True)
for k, colr in TRI.items():
    d = S[S.tri == k]
    if len(d):
        ng, gl = d[~d.goal], d[d.goal]
        fig.add_trace(go.Scatter(x=ng.x, y=ng.y, mode="markers", name=f"{k} defender{'s' if k != '1' else ''} in the way ({len(d)})", marker=dict(size=7 + ng.xg * 40, color=colr, opacity=.8, line=dict(color="white", width=.8)),
                                 customdata=np.stack([ng.shooter, ng.minute, ng.xg], axis=1), hovertemplate="%{customdata[0]} %{customdata[1]:.0f}'<br>xG %{customdata[2]:.2f}<extra></extra>"))
        fig.add_trace(go.Scatter(x=gl.x, y=gl.y, mode="markers", showlegend=False, marker=dict(size=15 + gl.xg * 30, color=colr, symbol="star", line=dict(color="white", width=1.6)),
                                 customdata=np.stack([gl.shooter, gl.minute, gl.xg], axis=1), hovertemplate="GOAL %{customdata[0]} %{customdata[1]:.0f}'<br>xG %{customdata[2]:.2f}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=58, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
charts.append(("Shot map coloured by defenders in the way", "Green = a clear sight of goal, red = three or more defenders inside the shooter-to-posts triangle. Bubble = xG, stars = goals.", fig))

# 2 xG & conversion by defenders
g = S0.groupby("tri").agg(n=("xg", "size"), xg=("xg", "mean"), conv=("goal", "mean")).reindex(["0", "1", "2", "3+"])
fig = go.Figure([go.Bar(x=g.index, y=g.xg, name="Average xG per shot", marker_color=[TRI[i] for i in g.index], text=[f"{v:.2f}" for v in g.xg], textposition="inside", insidetextanchor="end", textfont=dict(color=C["ink"], size=12)),
                 go.Scatter(x=g.index, y=g.conv * 100, name="Goal conversion % (right axis)", yaxis="y2", mode="lines+markers", line=dict(color=C["ink"], width=3))])
style(fig, x="Defenders inside the shooting triangle", y="Average xG per shot").update_layout(yaxis2=dict(overlaying="y", side="right", title="Conversion %", showgrid=False, rangemode="tozero"))
charts.append(("Do defenders in the way lower the odds?", f"Whole tournament: shots with a clear view average {g.xg.iloc[0]:.2f} xG and convert {g.conv.iloc[0] * 100:.0f}%; with 3+ defenders in the way, {g.xg.iloc[-1]:.2f} xG and {g.conv.iloc[-1] * 100:.0f}%.", fig))

# 3 viewer
cand = S[S.frame_id.notna()].sort_values("xg", ascending=False).head(300)
fig = pitch(half=True)
info = {"ok": False}
if len(cand):
    lab = {int(i): f"{r.shooter} • {int(r.minute)}' • xG {r.xg:.2f} • {r.outcome} • {r.team} v {r.opponent}" for i, r in zip(cand.index, cand.itertuples())}
    pick = st.selectbox("Freeze-frame viewer (chart 3): choose a shot (biggest chances first)", list(lab), format_func=lambda i: lab[i])
    r = cand.loc[pick]
    info = freeze_frame(fig, r.frame_id, "shot", (r.x, r.y))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=60, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
cap3 = (f"{r.shooter}, {int(r.minute)}': {info.get('in_triangle', 0)} defender(s) inside the shooting triangle (orange rings), nearest defender {r.nearest_defender:.1f} units away. {'Open chance.' if r.open_chance else 'Not an open chance.'}" if info.get("ok") else "No freeze-frame available for this shot.")
charts.append(("Freeze-frame viewer", cap3, fig))

# 4 open chance by team
t = TSC.sort_values("open_chance_pct", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t.open_chance_pct, name="Open chances (% of shots)", marker_color=[C["yellow"] if x == team else C["sky"] for x in t.index]),
                 go.Scatter(x=t.index, y=t.open_conversion_pct, name="Open-chance conversion % (right axis)", yaxis="y2", mode="markers", marker=dict(color=C["red"], size=9, symbol="diamond", line=dict(color="white", width=1)))])
style(fig, y="Open chances (% of the team's shots)", xangle=-50).update_layout(yaxis2=dict(overlaying="y", side="right", title="Open-chance conversion %", showgrid=False, rangemode="tozero"))
charts.append(("Who creates open chances?", "An open chance = no defender in the shooting triangle and the nearest one 3+ units away (penalties excluded). Bars = share of shots; red diamonds = how often those were scored.", fig))

# 5 keeper
kk = S0[S0.keeper_off_line.notna()]
fig = go.Figure()
for lab_, m, colr in (("Goals", kk.goal, C["yellow"]), ("No goal", ~kk.goal, C["sky"])):
    fig.add_trace(go.Histogram(x=kk.keeper_off_line[m], xbins=dict(start=0, end=30, size=2), name=lab_, marker_color=colr, opacity=.8, histnorm="percent"))
fig.update_layout(barmode="overlay")
style(fig, x="Goalkeeper distance off his goal line when the shot was taken", y="% of shots")
charts.append(("Where was the goalkeeper?", f"Goalkeepers stood on average {kk[kk.goal].keeper_off_line.mean():.1f} units off their line when a goal was scored and {kk[~kk.goal].keeper_off_line.mean():.1f} when it was not.", fig))

# 6 pressure effect
g2 = S0.groupby("under_pressure").agg(xg=("xg", "mean"), conv=("goal", "mean"), n=("xg", "size"))
labs = ["Not pressured", "Under pressure"]
fig = go.Figure([go.Bar(x=labs, y=[g2.xg.get(False, 0), g2.xg.get(True, 0)], name="Average xG per shot", marker_color=C["sky"], text=[f"{g2.xg.get(False, 0):.3f}", f"{g2.xg.get(True, 0):.3f}"], textposition="outside"),
                 go.Bar(x=labs, y=[g2.conv.get(False, 0), g2.conv.get(True, 0)], name="Goal conversion (fraction of shots)", marker_color=C["yellow"], text=[f"{g2.conv.get(False, 0) * 100:.1f}%", f"{g2.conv.get(True, 0) * 100:.1f}%"], textposition="outside")])
fig.update_layout(barmode="group")
style(fig, y="xG per shot / conversion").update_yaxes(range=[0, max(g2.xg.max(), g2.conv.max()) * 1.3])
charts.append(("Shooting under pressure", f"{g2.n.get(True, 0):,} of {int(g2.n.sum()):,} shots were taken under pressure. Average xG: {g2.xg.get(True, 0):.3f} under pressure vs {g2.xg.get(False, 0):.3f} without; conversion {g2.conv.get(True, 0) * 100:.1f}% vs {g2.conv.get(False, 0) * 100:.1f}%.", fig))

# 7 nearest defender vs xG
tt = TSC.assign(xgps=TSC.xg / TSC.shots)
fig = go.Figure(go.Scatter(x=tt.avg_nearest_defender, y=tt.xgps, mode="markers+text", text=tt.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=[C["yellow"] if x == team else C["violet"] for x in tt.index], line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>nearest defender %{x:.1f} units<br>%{y:.3f} xG per shot<extra></extra>"))
r_ = np.corrcoef(tt.avg_nearest_defender, tt.xgps)[0, 1]
style(fig, x="Average distance of the nearest defender at the shot (units)", y="xG per shot", legend=False)
charts.append(("Space vs shot quality (teams)", f"Each point is a team. Space around the shooter and xG per shot correlate at r = {r_:.2f}; teams far to the right shoot with the most room.", fig))

charts = [charts[i] for i in [0, 2, 1, 5, 3, 6, 4]]
ui.render(charts, [([1, 1], 470), ([1, 1], 420), ([1, 1], 450), ([1], 380)], "sc")
