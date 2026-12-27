import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, DIV, SEQ, style

TUP, PUP, P = D.team_tab("360_Team_UnderPressure").set_index("team"), D.player_up(), D.p360()
OP = P[P.open_play].copy()
ui.header("😤", "Passing Under Pressure", "How much does completion fall when a defender is on the passer? Measured from the freeze-frame distance to the nearest opponent.")
hi = st.selectbox("Highlight a team (yellow)", ["None"] + D.teams())

tot = TUP[["passes", "completed", "passes_under_pressure", "completed_under_pressure"]].sum()
c_norm = (tot.completed - tot.completed_under_pressure) / (tot.passes - tot.passes_under_pressure) * 100
c_up = tot.completed_under_pressure / tot.passes_under_pressure * 100
ranked = PUP[PUP.rank_completion_under_pressure.notna()].sort_values("rank_completion_under_pressure")

ui.kpis([
    ("😌", "Free passes", f"{c_norm:.1f}%", "completion, no pressure"),
    ("😤", "Pressured", f"{c_up:.1f}%", f"{c_norm - c_up:.1f} pts lower"),
    ("📊", "Pressure rate", f"{tot.passes_under_pressure / tot.passes * 100:.1f}%", f"{int(tot.passes_under_pressure):,} passes"),
    ("🛡️", "Most composed", TUP.completion_under_pressure_pct.idxmax(), f"{TUP.completion_under_pressure_pct.max():.1f}% under pressure"),
    ("📉", "Biggest drop", TUP.drop_under_pressure_pts.idxmax(), f"-{TUP.drop_under_pressure_pts.max():.1f} pts"),
    ("🥇", "Best player", ranked.iloc[0]["name"] if len(ranked) else "-", f"{ranked.iloc[0].completion_under_pressure_pct:.0f}% under pressure" if len(ranked) else ""),
])
charts = []

# 1 dumbbell
t = TUP.sort_values("completion_under_pressure_pct")
fig = go.Figure()
for tm_, r in t.iterrows():
    fig.add_trace(go.Scatter(x=[r.completion_under_pressure_pct, r.completion_pct], y=[tm_, tm_], mode="lines", line=dict(color="rgba(11,26,82,.25)", width=3), showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=t.completion_pct, y=t.index, mode="markers", name="No pressure", marker=dict(size=10, color=C["sky"], line=dict(color="white", width=1))))
fig.add_trace(go.Scatter(x=t.completion_under_pressure_pct, y=t.index, mode="markers", name="Under pressure", marker=dict(size=11, color=[C["yellow"] if x == hi else C["red"] for x in t.index], line=dict(color="white", width=1))))
style(fig, x="Pass completion (%)").update_yaxes(tickfont=dict(size=10))
charts.append(("Completion: free vs under pressure (every team)", f"Blue = completion with no defender close, red = under pressure; the line is the drop. {t.index[-1]} stays most accurate under pressure ({t.completion_under_pressure_pct.iloc[-1]:.0f}%).", fig))

# 2 pressure rate
t = TUP.sort_values("pressure_rate_pct", ascending=False)
fig = go.Figure(go.Bar(x=t.index, y=t.pressure_rate_pct, marker=dict(color=t.pressure_rate_pct, colorscale=SEQ, colorbar=dict(title=dict(text="% pressured", side="right"), thickness=10, len=.8)),
                       text=t.pressure_rate_pct.round(0), textposition="outside"))
style(fig, y="Passes under pressure (% of open-play passes)", legend=False, xangle=-50).update_yaxes(range=[0, t.pressure_rate_pct.max() * 1.18])
charts.append(("How often is each team pressured?", "Share of open-play passes made under pressure (a pressing defender or one within 3 units). Compare teams to see who is pressed most often.", fig))

# 3 ranked players
tp = ranked.head(12).iloc[::-1]
fig = go.Figure([go.Bar(y=tp["name"] + " (" + tp.team + ")", x=tp.completion_under_pressure_pct, orientation="h", name="Under pressure", marker_color=C["red"], text=tp.completion_under_pressure_pct.round(0), textposition="inside", insidetextanchor="end", textfont=dict(color="white")),
                 go.Scatter(y=tp["name"] + " (" + tp.team + ")", x=tp.completion_pct, mode="markers", name="Overall completion", marker=dict(symbol="diamond", size=11, color=C["sky"], line=dict(color="white", width=1)))])
style(fig, x="Pass completion (%)").update_layout(margin=dict(l=170)).update_xaxes(range=[40, 105])
charts.append(("Players who stay calm under pressure", "Ranked among players with 150+ open-play passes and 25+ under pressure. Bars = completion under pressure; diamonds = overall completion.", fig))

# 4 distance bins
bins = [0, 1, 2, 3, 4, 5, 7, 10, 15, 200]
labs = ["<1", "1-2", "2-3", "3-4", "4-5", "5-7", "7-10", "10-15", "15+"]
d = OP[OP.nearest_opp.notna()].assign(b=lambda x: pd.cut(x.nearest_opp, bins, labels=labs, right=False))
g = d.groupby("b", observed=False).agg(n=("completed", "size"), acc=("completed", "mean"))
fig = go.Figure([go.Bar(x=labs, y=g.n, name="Passes (left axis)", marker_color=C["sky"], opacity=.55),
                 go.Scatter(x=labs, y=g.acc * 100, name="Completion % (right axis)", yaxis="y2", mode="lines+markers", line=dict(color=C["red"], width=3))])
style(fig, x="Distance of the nearest opponent to the passer (pitch units)", y="Number of passes").update_layout(yaxis2=dict(overlaying="y", side="right", title="Completion %", showgrid=False, range=[50, 100]))
charts.append(("Completion vs the nearest defender", f"Completion is {g.acc.iloc[0] * 100:.0f}% when the nearest opponent is within 1 unit of the passer and {g.acc.iloc[-1] * 100:.0f}% when none is within 15 (bars show how many passes fall in each band).", fig))

# 5 zones
fig = pitch()
xb, yb = [40, 80], [26.67, 53.33]
xi, yi = np.digitize(OP.x, xb), np.digitize(OP.y, yb)
rate, n_ = np.zeros((3, 3)), np.zeros((3, 3))
for i in range(3):
    for j in range(3):
        m = (xi == i) & (yi == j)
        n_[j, i] = m.sum(); rate[j, i] = OP.pressured[m].mean() * 100 if m.sum() else np.nan
fig.add_trace(go.Heatmap(x=[20, 60, 100], y=[13.3, 40, 66.7], z=rate, text=[[f"{rate[j, i]:.0f}%" for i in range(3)] for j in range(3)], texttemplate="%{text}", textfont=dict(size=16, color="white"), colorscale=SEQ, opacity=.85, xgap=4, ygap=4,
                         colorbar=dict(title=dict(text="% pressured", side="right"), thickness=10, len=.7), hovertemplate="%{z:.0f}% of passes pressured<extra></extra>"))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where passers are pressured", f"Share of open-play passes under pressure in nine zones. Highest: {np.nanmax(rate):.0f}%, lowest: {np.nanmin(rate):.0f}%.", fig))

# 6 by minute
order = ["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]
m = OP.groupby("minute_bin").apply(lambda x: pd.Series({"rate": x.pressured.mean() * 100, "acc_up": x[x.pressured].completed.mean() * 100}), include_groups=False).reindex(order)
fig = go.Figure([go.Scatter(x=order, y=m.rate, name="Passes pressured (%)", mode="lines+markers", line=dict(color=C["orange"], width=3)),
                 go.Scatter(x=order, y=m.acc_up, name="Completion when pressured (%)", mode="lines+markers", line=dict(color=C["red"], width=3, dash="dash"))])
style(fig, x="Match minute", y="Percent")
charts.append(("Pressure through the match", "Orange = how often passers are pressured; red dashed = how well they pass when they are, in each 15-minute window.", fig))

# 7 resilience scatter
fig = go.Figure(go.Scatter(x=TUP.completion_pct, y=TUP.drop_under_pressure_pts, mode="markers+text", text=TUP.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=[C["yellow"] if x == hi else C["violet"] for x in TUP.index], line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>completion %{x:.1f}%<br>drop under pressure %{y:.1f} pts<extra></extra>"))
r_ = np.corrcoef(TUP.completion_pct, TUP.drop_under_pressure_pts)[0, 1]
style(fig, x="Overall completion (%)", y="Drop in completion under pressure (points)", legend=False)
charts.append(("Are accurate teams more resilient?", f"Accuracy and the drop under pressure are correlated at r = {r_:.2f}. Teams low on the chart keep their passing intact when pressed.", fig))

charts = [charts[i] for i in [0, 2, 1, 6, 3, 4, 5]]
ui.render(charts, [([1, 1], 560), ([1, 1], 430), ([1, 1, 1], 420)], "up")
