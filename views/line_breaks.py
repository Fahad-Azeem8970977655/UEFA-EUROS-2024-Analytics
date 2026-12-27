import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import arrows, freeze_frame, heat, pitch
from lib.theme import C, SEQ, style

P, TLB, PLB, TM = D.p360(), D.team_tab("360_Team_LineBreak").set_index("team"), D.player_lb(), D.team_match()
LB = P[P.line_break].copy()
ui.header("🧱", "Line-Breaking Passes", "Completed forward passes that bypass three or more visible opponents, measured from the positions of every player in view at the moment of the pass (StatsBomb 360 freeze-frames).")

f1, f2, f3, f4 = st.columns([1.1, 1.4, 1.2, 1.2])
team = f1.selectbox("Team", ["All teams"] + D.teams())
sub = LB if team == "All teams" else LB[LB.team == team]
cnt = sub.groupby("passer").size().sort_values(ascending=False)
player = f2.selectbox("Player", ["All players"] + list(cnt.index), format_func=lambda n: n if n == "All players" else f"{n} ({cnt[n]})")
minb = f3.slider("Min. opponents bypassed", 3, 8, 3)
cap = f4.slider("Max arrows on the map", 50, 300, 150, 10)
S = sub if player == "All players" else sub[sub.passer == player]
S = S[S.opp_bypassed_corridor >= minb]
if S.empty:
    st.warning("No line-breaking passes for this selection - relax the filters.")
    st.stop()
base = P if team == "All teams" else P[P.team == team]

ui.kpis([
    ("🧱", "Line-breaks", f"{len(S):,}", f"{len(S) / max(len(base), 1) * 100:.1f} per 100 passes"),
    ("👥", "Avg bypassed", f"{S.opp_bypassed_corridor.mean():.1f}", f"max {int(S.opp_bypassed_corridor.max())} opponents"),
    ("🥇", "Top team", TLB.line_breaks_per_100_passes.idxmax(), f"{TLB.line_breaks_per_100_passes.max():.1f} per 100 passes"),
    ("🎩", "Top passer", PLB.sort_values("line_breaks", ascending=False).iloc[0]["name"], f"{int(PLB.line_breaks.max())} line-breaks"),
    ("📥", "Between lines", f"{int(base.between_lines.sum()):,}", "receptions behind a line"),
    ("🎯", "Linked frames", f"{S.frame_id.notna().mean() * 100:.0f}%", "can be shown in chart 3"),
])
charts = []

# 1 per 100
t = TLB.sort_values("line_breaks_per_100_passes", ascending=False)
fig = go.Figure(go.Bar(x=t.index, y=t.line_breaks_per_100_passes, marker_color=[C["yellow"] if x == team else C["sky"] for x in t.index], text=t.line_breaks_per_100_passes.round(1), textposition="outside"))
fig.add_hline(y=t.line_breaks_per_100_passes.mean(), line_dash="dash", line_color=C["muted"], annotation_text="average", annotation_font_color=C["muted"])
style(fig, y="Line-breaking passes per 100 passes", legend=False, xangle=-50).update_yaxes(range=[0, t.line_breaks_per_100_passes.max() * 1.18])
charts.append(("Which teams break lines most often", f"A line-breaking pass bypasses 3+ opponents. {t.index[0]} makes {t.line_breaks_per_100_passes.iloc[0]:.1f} per 100 passes, {t.index[-1]} only {t.line_breaks_per_100_passes.iloc[-1]:.1f}.", fig))

# 2 map
fig = pitch()
S = S.assign(band=np.where(S.opp_bypassed_corridor >= 5, "5+ opponents", np.where(S.opp_bypassed_corridor == 4, "4 opponents", "3 opponents")))
for b, colr, w in (("3 opponents", C["sky"], 1.4), ("4 opponents", C["green"], 1.8), ("5+ opponents", C["yellow"], 2.4)):
    d = S[S.band == b]
    if len(d):
        arrows(fig, d, colr, width=w, name=f"{b} ({len(d)})", cap=max(15, int(cap * len(d) / len(S)) + 5))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
charts.append(("Map of line-breaking passes", "Each arrow is a completed pass that bypassed three or more opponents. Colour = how many opponents it beat (a sample is drawn when there are many).", fig))

# 3 viewer
cand = S[S.frame_id.notna()].sort_values(["opp_bypassed_corridor", "minute"], ascending=[False, True]).head(300)
fig = pitch()
vinfo = {"ok": False}
if len(cand):
    lab = {int(i): f"{r.passer} → {r.receiver or '?'}  •  {int(r.minute)}'  •  {int(r.opp_bypassed_corridor)} opp.  •  {r.team} v {r.opponent}" for i, r in zip(cand.index, cand.itertuples())}
    pick = st.selectbox("Freeze-frame viewer (chart 3): choose a line-breaking pass", list(lab), format_func=lambda i: lab[i])
    r = cand.loc[pick]
    vinfo = freeze_frame(fig, r.frame_id, "pass", (r.x, r.y), (r.end_x, r.end_y))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=60, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
cap3 = (f"Every visible player when the pass was played: {vinfo.get('visible', 0)} in view, {vinfo.get('bypassed', 0)} opponents inside the pass corridor (orange rings). The yellow band is the corridor, the dotted area is what the camera saw."
        if vinfo.get("ok") else "No freeze-frame available for this selection.")
charts.append(("Freeze-frame viewer", cap3, fig))

# 4 distribution
dist = LB.opp_bypassed_corridor.clip(upper=9).value_counts().sort_index()
fig = go.Figure(go.Bar(x=[f"{int(i)}" if i < 9 else "9+" for i in dist.index], y=dist.values, marker_color=C["violet"], text=dist.values, textposition="outside"))
style(fig, x="Opponents bypassed by the pass", y="Number of line-breaking passes", legend=False).update_yaxes(range=[0, dist.max() * 1.18])
charts.append(("How many opponents do they beat?", f"Across the tournament {(LB.opp_bypassed_corridor == 3).mean() * 100:.0f}% of line-breaks beat exactly three opponents; {(LB.opp_bypassed_corridor >= 6).mean() * 100:.1f}% beat six or more.", fig))

# 5 top passers
tp = LB.groupby(["passer", "team"]).agg(n=("x", "size"), avg=("opp_bypassed_corridor", "mean")).reset_index().sort_values("n", ascending=False).head(12).iloc[::-1]
fig = go.Figure(go.Bar(y=tp.passer + " (" + tp.team + ")", x=tp.n, orientation="h", text=tp.n, textposition="outside",
                       marker=dict(color=tp.avg, colorscale=SEQ, colorbar=dict(title=dict(text="Avg. bypassed", side="right"), thickness=10, len=.8))))
style(fig, x="Line-breaking passes", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, tp.n.max() * 1.15])
charts.append(("The tournament's top line-breakers", "Most line-breaking passes; the colour shows how many opponents the average pass beat. Volume and ambition are not the same thing.", fig))

# 6 receiving zones
fig = pitch()
heat(fig, S.end_x.values, S.end_y.values, bins=(24, 16), label="% of line-breaks")
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where line-breaking passes land", f"Receiving zones of the {len(S):,} selected passes. Brighter = more arrivals. {(S.end_x >= 80).mean() * 100:.0f}% land in the final third.", fig))

# 7 possession vs line breaks
nm = TM.groupby("team")["match_id"].nunique()
pos = TM.groupby("team")["Ball possession"].mean()
lbpm = TLB.line_breaks / nm
fig = go.Figure(go.Scatter(x=pos, y=lbpm.reindex(pos.index), mode="markers+text", text=pos.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=[C["yellow"] if t_ == team else C["violet"] for t_ in pos.index], line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>possession %{x:.0f}%<br>%{y:.1f} line-breaks per match<extra></extra>"))
r_ = np.corrcoef(pos, lbpm.reindex(pos.index))[0, 1]
style(fig, x="Ball possession (%)", y="Line-breaking passes per match", legend=False)
charts.append(("Possession vs line-breaking", f"Possession and line-breaks per match correlate at r = {r_:.2f}. Teams far above the trend break lines more often than their possession suggests.", fig))

charts = [charts[i] for i in [0, 1, 2, 5, 3, 4, 6]]
ui.render(charts, [([1, 1], 440), ([1, 1], 470), ([1, 1], 440), ([1], 400)], "lb")
