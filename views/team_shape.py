import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, SEQ, style

SS, S5 = D.shape_summary(), D.shape_5()
IN, OUT = "in_possession", "out_of_possession"
ui.header("🧭", "Team Shape", "How wide, deep and high each team's shape is with and without the ball - measured from the positions of the outfield players visible in each 360 freeze-frame.")
team = st.selectbox("Focus team", D.teams(), index=D.teams().index("Spain"))
a = SS[SS.phase == IN].set_index("team"); b = SS[SS.phase == OUT].set_index("team")
wm = lambda d, col, by: (d[col] * d["frames"]).groupby(by).sum() / d["frames"].groupby(by).sum()
stretch = a.hull_area / b.hull_area

ui.kpis([
    ("↔️", "Widest", a.width.idxmax(), f"{a.width.max():.0f} units in possession"),
    ("🧱", "Most compact", b.hull_area.idxmin(), f"{b.hull_area.min():.0f} sq. units without ball"),
    ("📈", "Highest line", b.line_height.idxmax(), f"line at x = {b.line_height.max():.0f}"),
    ("📉", "Deepest block", b.line_height.idxmin(), f"line at x = {b.line_height.min():.0f}"),
    ("🪗", "Biggest stretch", stretch.idxmax(), f"{stretch.max():.1f}x larger with the ball"),
    ("👁️", "Players in view", f"{SS.n_visible.mean():.1f}", "outfield players per frame"),
])
charts = []

# 1 shape on the pitch
fig = pitch()
for ph, colr, nm_ in ((IN, C["sky"], "In possession"), (OUT, C["orange"], "Out of possession")):
    r = SS[(SS.team == team) & (SS.phase == ph)].iloc[0]
    y0, y1 = r.centroid_y - r.width / 2, r.centroid_y + r.width / 2
    fig.add_shape(type="rect", x0=r.deepest, x1=r.front, y0=y0, y1=y1, line=dict(color=colr, width=3), fillcolor="rgba(0,0,0,0)")
    fig.add_shape(type="line", x0=r.line_height, x1=r.line_height, y0=y0, y1=y1, line=dict(color=colr, width=3, dash="dash"))
    fig.add_trace(go.Scatter(x=[r.centroid_x], y=[r.centroid_y], mode="markers", name=f"{nm_} (centre of the shape)", marker=dict(size=12, color=colr, symbol="x-thin-open", line=dict(color=colr, width=3)),
                             hovertemplate=f"{nm_}<br>width {r.width:.0f} • depth {r.depth:.0f}<br>line height {r.line_height:.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[r.deepest, r.front], y=[y1 + 3.5, y1 + 3.5], mode="text", text=[f"{nm_}: {r.width:.0f} wide × {r.depth:.0f} deep"] + [""], textposition="top right", textfont=dict(color="white", size=11), showlegend=False, hoverinfo="skip"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
ra, rb = a.loc[team], b.loc[team]
charts.append((f"{team}: average shape on the pitch", f"Boxes span the deepest to the front-most outfield player and the team's width; the dashed line is the defensive-line height. With the ball: {ra.width:.0f} wide, line at x = {ra.line_height:.0f}; without: {rb.width:.0f} wide, line at x = {rb.line_height:.0f}.", fig))

# 2 width vs depth
fig = go.Figure(go.Scatter(x=a.width, y=a.depth, mode="markers+text", text=a.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=[C["yellow"] if t == team else C["violet"] for t in a.index], line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>width %{x:.0f} • depth %{y:.0f}<extra></extra>"))
fig.add_vline(x=a.width.mean(), line_dash="dash", line_color=C["muted"]); fig.add_hline(y=a.depth.mean(), line_dash="dash", line_color=C["muted"])
style(fig, x="Width with the ball (pitch units)", y="Depth with the ball (pitch units)", legend=False)
charts.append(("Width vs depth in possession", "Right = stretches the pitch sideways; up = stretches it lengthways. Dashed lines are the tournament averages.", fig))

# 3 line height
t = b.sort_values("line_height", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t.line_height, name="Defensive line without the ball", marker_color=[C["yellow"] if x == team else C["orange"] for x in t.index]),
                 go.Scatter(x=t.index, y=a.reindex(t.index).line_height, name="Line with the ball", mode="markers", marker=dict(symbol="diamond", size=10, color=C["sky"], line=dict(color="white", width=1)))])
style(fig, y="Line height (pitch units from own goal)", xangle=-50)
charts.append(("Defensive line height by team", f"Bars = height of the back line when out of possession (own goal = 0); diamonds = the same line when the team has the ball. Highest: {t.index[0]} ({t.line_height.iloc[0]:.0f}), deepest: {t.index[-1]} ({t.line_height.iloc[-1]:.0f}).", fig))

# 4 shape change
chg = pd.DataFrame({"Width": a.width - b.width, "Depth": a.depth - b.depth, "Line height": a.line_height - b.line_height})
fig = go.Figure([go.Bar(x=chg.columns, y=chg.loc[team], name=team, marker_color=C["yellow"], text=chg.loc[team].round(1), textposition="outside"),
                 go.Bar(x=chg.columns, y=chg.mean(), name="Average team", marker_color=C["sky"], text=chg.mean().round(1), textposition="outside")])
fig.update_layout(barmode="group")
style(fig, y="Change when gaining the ball (units)").update_yaxes(range=[0, max(chg.loc[team].max(), chg.mean().max()) * 1.25])
charts.append(("How the shape changes with the ball", "How many units wider, deeper and higher the team's shape becomes when it has possession, compared with the average team.", fig))

# 5 through the match
w = lambda d, ph, col: (d[d.phase == ph].groupby("minute_bin").apply(lambda x: np.average(x[col], weights=x.frames), include_groups=False))
bins = list(range(0, 90, 5))
tm_ = S5[(S5.team == team) & (S5.minute_bin < 90)]
al_ = S5[S5.minute_bin < 90]
fig = go.Figure()
for ph, colr, nm_ in ((IN, C["sky"], "with the ball"), (OUT, C["orange"], "without the ball")):
    fig.add_trace(go.Scatter(x=bins, y=w(tm_, ph, "line_height").reindex(bins).values, name=f"{team} {nm_}", mode="lines+markers", line=dict(color=colr, width=3)))
    fig.add_trace(go.Scatter(x=bins, y=w(al_, ph, "line_height").reindex(bins).values, name=f"Average {nm_}", mode="lines", line=dict(color=colr, width=2, dash="dash")))
style(fig, x="Minute of the match (5-minute bins)", y="Line height (pitch units)")
charts.append((f"{team}: line height through the match", "Solid = the selected team, dashed = average team; blue = with the ball, orange = without. A falling orange line means the team sinks deeper as the game goes on.", fig))

# 6 heatmap
h = S5[(S5.phase == OUT) & (S5.minute_bin < 90)]
hm = h.groupby(["team", "minute_bin"]).apply(lambda x: np.average(x.hull_area, weights=x.frames), include_groups=False).unstack()
hm = hm.loc[hm.mean(axis=1).sort_values().index]
fig = go.Figure(go.Heatmap(z=hm.values, x=[f"{c}-{c + 5}" for c in hm.columns], y=hm.index, colorscale=[[0, "#2F6BFF"], [.5, "#EEF1FB"], [1, "#FF4B3A"]], xgap=2, ygap=2,
                           colorbar=dict(title=dict(text="Hull area", side="right"), thickness=10), hovertemplate="%{y}<br>minutes %{x}<br>area %{z:.0f}<extra></extra>"))
style(fig, x="Minute of the match", legend=False, xangle=-45).update_yaxes(autorange="reversed", tickfont=dict(size=9))
charts.append(("Compactness heat map: area covered without the ball", "Each cell is the area covered by the visible outfield players when the team does not have the ball. Blue = compact, red = stretched; rows are sorted from most to least compact.", fig))

# 7 tournament by time
fig = go.Figure()
for ph, colr, dash, nm_ in ((IN, C["sky"], "solid", "with ball"), (OUT, C["orange"], "solid", "without ball")):
    for col_, d_, lab in (("width", "solid", "width"), ("depth", "dash", "depth")):
        fig.add_trace(go.Scatter(x=bins, y=w(al_, ph, col_).reindex(bins).values, name=f"{lab.title()} {nm_}", mode="lines", line=dict(color=colr, width=3, dash=d_)))
style(fig, x="Minute of the match (5-minute bins)", y="Pitch units (all teams)")
charts.append(("Does the shape change as the game goes on?", "Width (solid) and depth (dashed) of the average team through the match. Flat lines mean shapes hold; drifting lines show teams stretching or shrinking.", fig))

charts = [charts[i] for i in [0, 3, 1, 2, 4, 6, 5]]
ui.render(charts, [([1, 1], 450), ([1, 1], 450), ([1, 1], 420), ([1], 520)], "shape")
