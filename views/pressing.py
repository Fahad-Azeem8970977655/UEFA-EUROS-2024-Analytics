import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import heat, pitch
from lib.theme import C, SEQ, style

PT, PE, PP, PM = D.press_team(), D.press_events(), D.press_players(), D.press_team_match()
ui.header("🔥", "Real Pressing", "Pressing measured from 14,534 actual pressure events - where teams press, how often they win the ball back, and who counter-presses best.")
team = st.selectbox("Team (pressure map, timeline and highlight)", D.teams(), index=D.teams().index("Spain"))
col = lambda idx: [C["yellow"] if t == team else C["sky"] for t in idx]

ui.kpis([
    ("🔥", "Pressures", f"{len(PE):,}", f"{PE.counterpress.mean() * 100:.0f}% are counter-presses"),
    ("✅", "Regained in 5s", f"{PE.regain_within_5s.mean() * 100:.1f}%", f"{int(PE.regain_within_5s.sum()):,} regains"),
    ("⚡", "Best PPDA", PT.ppda.idxmin(), f"{PT.ppda.min():.1f} opp. passes/action"),
    ("📈", "Highest press", PT.press_x.idxmax(), f"avg pressure at x = {PT.press_x.max():.0f}"),
    ("🧲", "Most pressures", PT.pressures_pm.idxmax(), f"{PT.pressures_pm.max():.0f} per match"),
    ("🔁", "Best counter-press", PT.counterpress_regain_pct.idxmax(), f"{PT.counterpress_regain_pct.max():.0f}% won back in 5s"),
])
charts = []

# 1 PPDA
t = PT.sort_values("ppda")
fig = go.Figure(go.Bar(x=t.index, y=t.ppda, marker_color=col(t.index), text=t.ppda.round(1), textposition="outside",
                       hovertemplate="%{x}<br>PPDA %{y:.1f}<extra></extra>"))
fig.add_hline(y=t.ppda.mean(), line_dash="dash", line_color=C["muted"], annotation_text="average", annotation_font_color=C["muted"])
style(fig, y="PPDA (opponent passes per defensive action)", legend=False, xangle=-50).update_yaxes(range=[0, t.ppda.max() * 1.18])
charts.append(("PPDA: who disrupts passing soonest", f"Classic PPDA: opponent passes in their own 60% of the pitch per defensive action in the pressing zone. Lower = more intense; {t.index[0]} ({t.ppda.iloc[0]:.1f}) is the most intense, {t.index[-1]} ({t.ppda.iloc[-1]:.1f}) the most passive.", fig))

# 2 pressure map
d = PE[PE.team == team]
fig = pitch()
heat(fig, d.x.values, d.y.values, bins=(24, 16), label="% of pressures")
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
thirds = d.third.value_counts(normalize=True) * 100
charts.append((f"{team}: where the pressure happens", f"{len(d):,} pressures in {d.match_id.nunique()} matches. Brighter = more pressures. Attacking direction is left to right, so heat on the right is a high press.", fig))

# 3 pressures by third
t = PT.assign(tot=PT[["att_third_pm", "mid_third_pm", "def_third_pm"]].sum(axis=1)).sort_values("att_third_pm", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t.att_third_pm, name="Attacking third (high press)", marker_color=C["red"]),
                 go.Bar(x=t.index, y=t.mid_third_pm, name="Middle third", marker_color=C["yellow"]),
                 go.Bar(x=t.index, y=t.def_third_pm, name="Defensive third (low block)", marker_color=C["sky"])])
fig.update_layout(barmode="stack")
style(fig, y="Pressures per match", xangle=-50)
charts.append(("Pressures by pitch third", "Sorted by pressures in the attacking third. Red-heavy teams press high; blue-heavy teams defend deep and press close to their own goal.", fig))

# 4 counter-press
fig = go.Figure(go.Scatter(x=PT.counterpress_share, y=PT.counterpress_regain_pct, mode="markers+text", text=PT.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=8 + PT.pressures_pm / 8, color=[C["yellow"] if t_ == team else C["violet"] for t_ in PT.index], line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>%{x:.0f}% of pressures are counter-presses<br>%{y:.0f}% of them win the ball in 5s<extra></extra>"))
fig.add_vline(x=PT.counterpress_share.mean(), line_dash="dash", line_color=C["muted"]); fig.add_hline(y=PT.counterpress_regain_pct.mean(), line_dash="dash", line_color=C["muted"])
style(fig, x="Counter-presses as % of all pressures", y="Counter-presses that regain the ball in 5s (%)", legend=False)
charts.append(("Counter-pressing: how often and how well", "Right = counter-presses a lot after losing the ball; up = wins it back more often. Bubble = pressures per match.", fig))

# 5 press height vs PPDA
fig = go.Figure(go.Scatter(x=PT.press_x, y=PT.ppda, mode="markers+text", text=PT.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=13, color=PT.regain_pct, colorscale=SEQ, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Regain % (5s)", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>average pressure height x = %{x:.0f}<br>PPDA %{y:.1f}<extra></extra>"))
style(fig, x="Average height of a pressure (pitch units from own goal)", y="PPDA (lower = more intense)", legend=False).update_yaxes(autorange="reversed")
r_ = np.corrcoef(PT.press_x, PT.ppda)[0, 1]
charts.append(("Press height vs intensity", f"Right = presses higher up the pitch; up = more intense (axis flipped). The two are linked (r = {r_:.2f}); colour shows how often pressures win the ball.", fig))

# 6 top pressing players
pp = PP[PP.minutes >= 270].sort_values("pressures_per90", ascending=False).head(12).iloc[::-1]
fig = go.Figure(go.Bar(y=pp["name"] + " (" + pp.team + ")", x=pp.pressures_per90, orientation="h", text=pp.pressures_per90.round(1), textposition="outside",
                       marker=dict(color=pp.regains_5s / pp.pressures * 100, colorscale=SEQ, colorbar=dict(title=dict(text="Regain %", side="right"), thickness=10, len=.8))))
style(fig, x="Pressures per 90 minutes (players with 270+ minutes)", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, pp.pressures_per90.max() * 1.15])
charts.append(("The tournament's busiest pressers", "Pressures per 90 minutes; the colour shows how often each player's pressures actually won the ball back within five seconds.", fig))

# 7 timeline
nm = PE[PE.team == team].match_id.nunique()
order = ["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]
a = PE[PE.team == team].groupby("minute_bin").size().reindex(order).fillna(0) / nm
b = PE.groupby("minute_bin").size().reindex(order).fillna(0) / PE.groupby("team").match_id.nunique().sum()
fig = go.Figure([go.Scatter(x=order, y=a.values, name=team, mode="lines+markers", line=dict(color=C["yellow"], width=3)),
                 go.Scatter(x=order, y=b.values, name="Average team", mode="lines+markers", line=dict(color=C["sky"], width=2, dash="dash"))])
style(fig, x="Match minute", y="Pressures per match")
charts.append((f"{team}: pressing through the match", "Pressures per match in each 15-minute window versus the average team. A line above the dashed one means more pressing than usual in that phase.", fig))

charts = [charts[i] for i in [0, 1, 3, 4, 2, 5, 6]]
ui.render(charts, [([1, 1], 430), ([1, 1], 450), ([1, 1], 430), ([1], 380)], "press")
