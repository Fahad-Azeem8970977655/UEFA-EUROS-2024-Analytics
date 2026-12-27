import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, DIV, SEQ, style

SS, PM, P, TM, TSC, TLB = D.shape_summary(), D.press_team_match(), D.p360(), D.team_match(), D.team_tab("360_Team_ShotContext").set_index("team"), D.team_tab("360_Team_LineBreak").set_index("team")
PT = D.press_team()
IN, OUT = "in_possession", "out_of_possession"
a, b = SS[SS.phase == IN].set_index("team"), SS[SS.phase == OUT].set_index("team")
ui.header("🧊", "Tactical Lab 360", "Seven original analyses that combine the 360 freeze-frame data with results, xG and possession - each caption reports the measured correlation.")

# ------------------------------------------------------------------ shared tables
nm = TM.groupby("team")["match_id"].nunique()
tt = pd.DataFrame({"xga": TM.groupby("team").xga.mean(), "xg": TM.groupby("team").xg.mean(), "poss": TM.groupby("team")["Ball possession"].mean()})
tx = TM[["match_id", "team", "opponent", "xg", "xga"]].merge(PM[["match_id", "team", "high_regains", "ppda_classic"]], on=["match_id", "team"], how="left")
lbm = P.groupby(["match_id", "team"]).line_break.sum().rename("lb").reset_index()
cmp_ = P[P.open_play].groupby(["match_id", "team"]).completed.mean().mul(100).rename("comp").reset_index()
tx = tx.merge(lbm, on=["match_id", "team"], how="left").merge(cmp_, on=["match_id", "team"], how="left")
ppda = PM.set_index(["match_id", "team"]).ppda_classic.to_dict()
tx["opp_ppda"] = [ppda.get((m, o), np.nan) for m, o in zip(tx.match_id, tx.opponent)]
r = lambda x, y: float(np.corrcoef(x[np.isfinite(x) & np.isfinite(y)], y[np.isfinite(x) & np.isfinite(y)])[0, 1])


def trend(fig, x, y, name="Trend"):
    ok = np.isfinite(x) & np.isfinite(y)
    k, c0 = np.polyfit(x[ok], y[ok], 1)
    xs = np.array([np.nanmin(x), np.nanmax(x)])
    fig.add_trace(go.Scatter(x=xs, y=k * xs + c0, mode="lines", name=name, line=dict(color=C["ink"], width=2, dash="dash"), hoverinfo="skip"))


def team_scatter(x, y, xt, yt, color=None, ctitle=None, revy=False):
    fig = go.Figure(go.Scatter(x=x, y=y, mode="markers+text", text=x.index, textposition="top center", textfont=dict(size=9),
                               marker=dict(size=13, color=color if color is not None else C["violet"], colorscale=SEQ if color is not None else None, line=dict(color="white", width=1),
                                           colorbar=dict(title=dict(text=ctitle, side="right"), thickness=10, len=.8) if color is not None else None),
                               hovertemplate="%{text}<br>" + xt + " %{x:.1f}<br>" + yt + " %{y:.2f}<extra></extra>"))
    trend(fig, x.values.astype(float), y.values.astype(float))
    style(fig, x=xt, y=yt, legend=False)
    if revy:
        fig.update_yaxes(autorange="reversed")
    return fig


r1 = r(b.hull_area.reindex(tt.index).values, tt.xga.values)
r2 = r(b.line_height.reindex(tt.index).values, tt.xga.values)
r3 = r(tx.high_regains.values.astype(float), tx.xg.values.astype(float))
r5 = r(tx.lb.values.astype(float), tx.xg.values.astype(float))
r6 = r(tx.opp_ppda.values.astype(float), tx.comp.values.astype(float))
od = (TSC.open_goals - TSC.open_xg)

ui.kpis([
    ("🧱", "Tightest block", b.hull_area.idxmin(), f"{b.hull_area.min():.0f} sq. units without ball"),
    ("📏", "Highest line", b.line_height.idxmax(), f"line at x = {b.line_height.max():.0f}"),
    ("🔗", "Lines vs xG", f"r = {r5:.2f}", "line-breaks vs xG per match"),
    ("🔥", "Press payoff", f"r = {r3:.2f}", "high regains vs xG per match"),
    ("🧊", "Press effect", f"r = {r6:.2f}", "opp. PPDA vs completion"),
    ("🎯", "Best open finisher", od.idxmax(), f"{od.max():+.1f} goals vs open xG"),
])
charts = []

# 1 compactness vs xGA
fig = team_scatter(b.hull_area.reindex(tt.index), tt.xga, "Area covered without the ball (sq. units)", "xG conceded per match")
charts.append(("Does a compact block concede fewer chances?", f"Each point is a team. Smaller area without the ball = more compact. Across the 24 teams, compactness and xG conceded correlate at r = {r1:.2f} (visible players only).", fig))

# 2 line height vs xGA
fig = team_scatter(b.line_height.reindex(tt.index), tt.xga, "Defensive line height without the ball (units)", "xG conceded per match", color=PT.ppda.reindex(tt.index).values, ctitle="PPDA")
charts.append(("High line, high risk?", f"Right = higher defensive line; colour = PPDA (light blue = intense pressing, yellow/orange = passive). Line height and xG conceded correlate at r = {r2:.2f}.", fig))

# 3 high regains -> xG
fig = go.Figure(go.Scatter(x=tx.high_regains, y=tx.xg, mode="markers", name="Team-matches", marker=dict(size=9, color=C["sky"], opacity=.7, line=dict(color="white", width=.6)),
                           customdata=np.stack([tx.team, tx.opponent], axis=1), hovertemplate="%{customdata[0]} v %{customdata[1]}<br>%{x:.0f} high regains • xG %{y:.2f}<extra></extra>"))
trend(fig, tx.high_regains.values.astype(float), tx.xg.values.astype(float), f"Trend (r = {r3:.2f})")
style(fig, x="High regains in the match (ball won in the attacking zone)", y="xG created in the match")
charts.append(("Do high regains create chances?", f"All 102 team-matches. A high regain is a ball won back high up the pitch after a pressure. The relationship with the xG created in the same match is r = {r3:.2f}.", fig))

# 4 elasticity
stretch = (a.hull_area / b.hull_area).reindex(tt.index)
fig = team_scatter(tt.poss, stretch, "Ball possession (%)", "Stretch factor (area with ball ÷ area without)")
r4 = r(tt.poss.values, stretch.values)
charts.append(("Shape elasticity vs possession", f"How much bigger a team's shape becomes with the ball. Possession and stretch correlate at r = {r4:.2f} across the 24 teams.", fig))

# 5 line breaks vs xG
fig = go.Figure(go.Scatter(x=tx.lb, y=tx.xg, mode="markers", name="Team-matches", marker=dict(size=9, color=C["green"], opacity=.7, line=dict(color="white", width=.6)),
                           customdata=np.stack([tx.team, tx.opponent], axis=1), hovertemplate="%{customdata[0]} v %{customdata[1]}<br>%{x:.0f} line-breaks • xG %{y:.2f}<extra></extra>"))
trend(fig, tx.lb.values.astype(float), tx.xg.values.astype(float), f"Trend (r = {r5:.2f})")
style(fig, x="Line-breaking passes in the match", y="xG created in the match")
charts.append(("Do line-breaking passes turn into xG?", f"All 102 team-matches: line-breaking passes in a match against the xG created in the same match (r = {r5:.2f}). Points far above the line created chances without many line-breaks.", fig))

# 6 does pressing suppress passing
fig = go.Figure(go.Scatter(x=tx.opp_ppda, y=tx.comp, mode="markers", name="Team-matches", marker=dict(size=9, color=C["orange"], opacity=.7, line=dict(color="white", width=.6)),
                           customdata=np.stack([tx.team, tx.opponent], axis=1), hovertemplate="%{customdata[0]} v %{customdata[1]}<br>opponent PPDA %{x:.1f} • completion %{y:.0f}%<extra></extra>"))
trend(fig, tx.opp_ppda.values.astype(float), tx.comp.values.astype(float), f"Trend (r = {r6:.2f})")
style(fig, x="Opponent's PPDA in the match (lower = pressed harder)", y="Our open-play pass completion (%)")
charts.append(("Does hard pressing suppress passing?", f"Each point is one team's match: how hard the opponent pressed (x, lower = harder) against that team's passing accuracy. r = {r6:.2f}.", fig))

# 7 open-chance finishing
mx = max(TSC.open_xg.max(), TSC.open_goals.max()) + 1
fig = go.Figure([go.Scatter(x=[0, mx], y=[0, mx], mode="lines", name="Goals = xG", line=dict(color=C["muted"], dash="dash"), hoverinfo="skip"),
                 go.Scatter(x=TSC.open_xg, y=TSC.open_goals, mode="markers+text", text=TSC.index, textposition="top center", textfont=dict(size=9), name="Teams",
                            marker=dict(size=13, color=od, colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Goals − xG", side="right"), thickness=10, len=.8)),
                            hovertemplate="%{text}<br>open xG %{x:.1f} • open goals %{y}<extra></extra>")])
style(fig, x="xG from open chances", y="Goals from open chances")
charts.append(("Who finishes the easy ones?", f"Open chances only (no defender in the shooting triangle). Above the dashed line = scored more than the chances were worth: {od.idxmax()} ({od.max():+.1f}); below: {od.idxmin()} ({od.min():+.1f}).", fig))

charts = [charts[i] for i in [0, 1, 3, 6, 2, 4, 5]]
ui.render(charts, [([1, 1], 440), ([1, 1], 440), ([1, 1, 1], 420)], "tlab")
