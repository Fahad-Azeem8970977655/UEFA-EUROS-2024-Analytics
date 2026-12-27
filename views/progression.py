import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, SEQ, STAGE_ORDER, style

ui.header("🚀", "Progression & Verticality", "How teams move the ball forward: progressive passes, directness, and entries into the final third and the box.")
c1, c2 = st.columns([2, 1.3])
stages = c1.multiselect("Stages included", STAGE_ORDER, default=STAGE_ORDER)
hi = c2.selectbox("Highlight a team (yellow)", ["None"] + D.teams())

P, T = D.passes(), D.team_match()
P, T = P[P.stage_grp.isin(stages)], T[T.stage_grp.isin(stages)]
if P.empty:
    st.warning("Select at least one stage.")
    st.stop()
nm = P.groupby("team")["match_id"].nunique()
g = P.groupby("team")
tab = pd.DataFrame({
    "n": nm, "passes": g.size() / nm, "acc": g["done"].mean() * 100, "len": g["length"].mean(),
    "prog": g["progressive"].sum() / nm, "box": g["box_entry"].sum() / nm, "ft": g["final_third_entry"].sum() / nm,
    "through": g["through_ball"].sum() / nm, "cross": g["cross"].sum() / nm,
    "vert": P.assign(f=P.dx.clip(lower=0)).groupby("team")["f"].sum() / g["length"].sum(),
    "poss": T.groupby("team")["Ball possession"].mean(),
}).dropna()
col = lambda idx: [C["yellow"] if t == hi else C["sky"] for t in idx]
sur = lambda s: s.split()[-1]

ui.kpis([
    ("🚀", "Progressive passes", f"{int(P.progressive.sum()):,}", f"{P.progressive.mean() * 100:.1f}% of all passes"),
    ("🥇", "Most progressive team", tab.prog.idxmax(), f"{tab.prog.max():.0f} per match"),
    ("⚡", "Most vertical team", tab.vert.idxmax(), f"{tab.vert.max():.2f} forward per pass yard"),
    ("🐢", "Most patient team", tab.vert.idxmin(), f"{tab.vert.min():.2f} verticality"),
    ("🎯", "Final-third entries", f"{int(P.final_third_entry.sum()):,}", "passes into final third"),
    ("📦", "Box entries by pass", f"{int(P.box_entry.sum()):,}", f"{P.box_entry.sum() / max(P.final_third_entry.sum(), 1) * 100:.0f}% of final-third entries"),
])

charts = []

# 1 progressive per match
t = tab.sort_values("prog", ascending=False)
fig = go.Figure(go.Bar(x=t.index, y=t.prog, marker_color=col(t.index), text=t.prog.round(0).astype(int), textposition="outside"))
fig.add_hline(y=t.prog.mean(), line_dash="dash", line_color=C["muted"], annotation_text="average", annotation_font_color=C["muted"])
style(fig, y="Progressive passes per match", legend=False, xangle=-50).update_yaxes(range=[0, t.prog.max() * 1.18])
charts.append(("Progressive passes per match", "A progressive pass moves the ball at least 25% closer to goal. Compare with the next chart to see who gets there by possession and who by directness.", fig))

# 2 possession vs verticality
fig = go.Figure(go.Scatter(x=tab.poss, y=tab.vert, mode="markers+text", text=tab.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=col(tab.index), line=dict(color="white", width=1)), hovertemplate="%{text}<br>possession %{x:.1f}%<br>verticality %{y:.2f}<extra></extra>"))
fig.add_vline(x=tab.poss.mean(), line_dash="dash", line_color=C["muted"]); fig.add_hline(y=tab.vert.mean(), line_dash="dash", line_color=C["muted"])
for (xa, ya, tx, xr, yr) in ((.99, .99, "Direct & dominant", "right", "top"), (.01, .99, "Counter-attackers", "left", "top"), (.99, .01, "Patient controllers", "right", "bottom"), (.01, .01, "Passive", "left", "bottom")):
    fig.add_annotation(xref="paper", yref="paper", x=xa, y=ya, text=tx, showarrow=False, font=dict(color=C["gold"], size=11), xanchor=xr, yanchor=yr)
style(fig, x="Ball possession (%)", y="Verticality (forward distance ÷ pass distance)", legend=False)
charts.append(("Possession vs directness", "Verticality = how much of every passed yard goes forward. Same possession, very different styles - top-right teams are dominant AND direct.", fig))

# 3 final third entries by lane
ft = P[P.final_third_entry].groupby(["team", "lane_end"]).size().unstack(fill_value=0).reindex(columns=["Left", "Centre", "Right"], fill_value=0)
ft = ft.div(nm, axis=0).dropna()
ft = ft.loc[ft.sum(axis=1).sort_values(ascending=False).index]
fig = go.Figure([go.Bar(x=ft.index, y=ft[l], name=l, marker_color=c) for l, c in zip(["Left", "Centre", "Right"], [C["sky"], C["yellow"], C["red"]])])
fig.update_layout(barmode="stack")
style(fig, y="Final-third entries per match (passes)", xangle=-50)
charts.append(("Final-third entries by lane", "Colour shows the lane each entry lands in (left / centre / right of the attack): central-heavy teams break lines, wide-heavy teams use the flanks.", fig))

# 4 box entries
t = tab.sort_values("box", ascending=False)
fig = go.Figure()
fig.add_trace(go.Bar(x=t.index, y=t.box, name="Box entries per match", marker_color=col(t.index)))
fig.add_trace(go.Scatter(x=t.index, y=t.box / t.passes * 100, name="Per 100 passes (right axis)", yaxis="y2", mode="markers", marker=dict(color=C["green"], size=9, symbol="diamond", line=dict(color="white", width=1))))
style(fig, y="Completed passes into the box (per match)", xangle=-50).update_layout(yaxis2=dict(overlaying="y", side="right", title="Box entries per 100 passes", showgrid=False))
charts.append(("Getting the ball into the box", "Bars = volume per match, green diamonds = efficiency. A diamond high above its bar means a team creates box entries without needing many passes.", fig))

# 5 length vs accuracy
fig = go.Figure(go.Scatter(x=tab.len, y=tab.acc, mode="markers+text", text=tab.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=8 + tab.passes / 25, color=tab.vert, colorscale=SEQ, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Verticality", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>avg length %{x:.1f}<br>accuracy %{y:.1f}%<extra></extra>"))
style(fig, x="Average pass length (pitch units ≈ yards)", y="Pass completion (%)", legend=False)
r_ = np.corrcoef(tab["len"], tab["acc"])[0, 1]
charts.append(("Risk profile: length vs accuracy", f"Bigger bubble = more passes. Across teams, average pass length and accuracy are correlated at r = {r_:.2f}.", fig))

# 6 through balls + crosses
t = tab.sort_values("cross", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t.cross, name="Crosses", marker_color=C["orange"]), go.Bar(x=t.index, y=t.through, name="Through balls", marker_color=C["violet"])])
fig.update_layout(barmode="group")
style(fig, y="Per match", xangle=-50)
charts.append(("Crosses vs through balls", "Two ways to break a defence: wide deliveries (orange) vs splitting passes through the middle (violet). Through balls are rare gold.", fig))

# 7 top progressive passers
pp = P[P.progressive].groupby(["passer", "team"]).size().reset_index(name="n").sort_values("n", ascending=False).head(12).iloc[::-1]
fig = go.Figure(go.Bar(y=pp.passer + " (" + pp.team + ")", x=pp.n, orientation="h", marker_color=[C["yellow"] if t == hi else C["violet"] for t in pp.team], text=pp.n, textposition="outside"))
style(fig, x="Progressive passes", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, pp.n.max() * 1.15])
charts.append(("Top progressive passers", "The players who move their team forward the most. Totals depend on minutes played, so a deep run in the tournament helps.", fig))

charts = [charts[i] for i in [0, 1, 2, 4, 3, 5, 6]]            # dense scatter charts get half-width cards
ui.render(charts, [([1, 1], 430), ([1, 1], 430), ([1, 1], 430), ([1], 400)], "prog")
