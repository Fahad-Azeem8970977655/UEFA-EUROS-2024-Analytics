import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import arrows, pitch
from lib.theme import C, style

F, PE, PM, P, SM, SH, CA = D.fixtures(), D.press_events(), D.press_team_match(), D.p360(), D.shape_min(), D.shots360(), D.carries360()
ui.header("🧊", "Match 360 Report", "Any of the 51 matches seen through the 360 data: pressing, line-breaking passes, shape, passing under pressure, shot openness and progression.")
lab = {r.match_id: f"{r.date:%d %b}  •  {r.stage.replace('Group Stage', 'Group')}  •  {r.label}" for r in F.itertuples()}
final_id = F[F.stage == "Final"].iloc[0].match_id
mid = st.selectbox("Match", list(lab), index=list(lab).index(final_id), format_func=lambda m: lab[m])
m = F[F.match_id == mid].iloc[0]
H, A = m["home"], m["away"]
CH, CAw = C["sky"], C["orange"]
pm = PM[PM.match_id == mid].set_index("team")
pe, lb, sh, ca = PE[PE.match_id == mid], P[(P.match_id == mid) & P.line_break], SH[SH.match_id == mid], CA[(CA.match_id == mid) & CA.progressive]
op = P[(P.match_id == mid) & P.open_play]
g = lambda t, col, d=0: (pm.loc[t, col] if t in pm.index and col in pm else d)
cnt = lambda d, t: int((d.team == t).sum())

def comp(t, pressed):
    d = op[(op.team == t) & (op.pressured == pressed)]
    return (d.completed.mean() * 100) if len(d) else np.nan

ui.kpis([
    ("🔥", "PPDA", f"{g(H, 'ppda_classic'):.1f} – {g(A, 'ppda_classic'):.1f}", "lower = more intense"),
    ("🧲", "Pressures", f"{cnt(pe, H)} – {cnt(pe, A)}", f"{int(pe.counterpress[pe.team == H].sum())} – {int(pe.counterpress[pe.team == A].sum())} counter"),
    ("🧱", "Line-breaks", f"{cnt(lb, H)} – {cnt(lb, A)}", "passes beating 3+ opp."),
    ("🟢", "Open chances", f"{int(sh.open_chance[sh.team == H].sum())} – {int(sh.open_chance[sh.team == A].sum())}", f"of {cnt(sh, H)} – {cnt(sh, A)} shots"),
    ("🏃", "Prog. carries", f"{cnt(ca, H)} – {cnt(ca, A)}", "carries 5+ units forward"),
    ("😤", "Pressed pass %", f"{comp(H, True):.0f} – {comp(A, True):.0f}", "completion under pressure"),
])
charts = []

# 1 pressure map (home normal, away mirrored)
fig = pitch()
for t, colr, mir in ((H, CH, False), (A, CAw, True)):
    d = pe[pe.team == t]
    x_, y_ = (120 - d.x, 80 - d.y) if mir else (d.x, d.y)
    reg = d.regain_within_5s.values
    fig.add_trace(go.Scatter(x=x_[~reg], y=y_[~reg], mode="markers", name=f"{t}: pressures ({int((~reg).sum())})", marker=dict(size=7, color=colr, opacity=.55, line=dict(color="white", width=.6)), hovertemplate="%{x:.0f}, %{y:.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x_[reg], y=y_[reg], mode="markers", name=f"{t}: won the ball in 5s ({int(reg.sum())})", marker=dict(size=11, color=colr, symbol="star", line=dict(color="white", width=1.2)), hovertemplate="regain %{x:.0f}, %{y:.0f}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=70, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
fig.add_annotation(x=60, y=87, text=f"{H} attacks →   ← {A} attacks", showarrow=False, font=dict(size=11, color=C["muted"]))
charts.append(("Where each team pressed", f"Dots = pressures, stars = pressures that won the ball back within 5 seconds. {H} attacks to the right, {A} to the left, so pressing high means dots near the opponent's goal.", fig))

# 2 line-break arrows
fig = pitch()
for t, colr, mir in ((H, CH, False), (A, CAw, True)):
    d = lb[lb.team == t][["x", "y", "end_x", "end_y"]].copy()
    if mir:
        d = pd.DataFrame({"x": 120 - d.x, "y": 80 - d.y, "end_x": 120 - d.end_x, "end_y": 80 - d.end_y})
    if len(d):
        arrows(fig, d, colr, width=2.2, name=f"{t} ({len(d)})", cap=80)
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
fig.add_annotation(x=60, y=87, text=f"{H} attacks →   ← {A} attacks", showarrow=False, font=dict(size=11, color=C["muted"]))
charts.append(("Line-breaking passes in this match", f"Every completed pass that beat three or more visible opponents. {H}: {cnt(lb, H)}, {A}: {cnt(lb, A)}.", fig))

# 3 shape timeline
ph_lab = st.radio("Phase for the shape timeline (chart 3)", ["Without the ball", "With the ball"], horizontal=True)
ph = "out_of_possession" if ph_lab == "Without the ball" else "in_possession"
metric = st.radio("Shape measure", ["Defensive line height", "Width", "Depth"], horizontal=True)
col_ = {"Defensive line height": "line_height", "Width": "width", "Depth": "depth"}[metric]
fig = go.Figure()
for t, colr in ((H, CH), (A, CAw)):
    d = SM[(SM.match_id == mid) & (SM.team == t) & (SM.phase == ph)].sort_values("minute")
    if len(d):
        fig.add_trace(go.Scatter(x=d.minute, y=d[col_].rolling(3, min_periods=1, center=True).mean(), mode="lines", name=t, line=dict(color=colr, width=3)))
fig.add_vline(x=45, line_dash="dot", line_color=C["muted"])
style(fig, x="Match minute", y=f"{metric} (pitch units, 3-minute average)")
charts.append((f"Shape through the match: {metric.lower()} ({ph_lab.lower()})", "Three-minute rolling average from the freeze-frames. The dotted line marks half-time; gaps appear when too few players were in view.", fig))

# 4 pressures by third
th = ["Attacking third", "Middle third", "Defensive third"]
fig = go.Figure([go.Bar(x=th, y=[g(t, "pressures_attacking_third"), g(t, "pressures_middle_third"), g(t, "pressures_defensive_third")], name=t, marker_color=colr,
                        text=[int(g(t, "pressures_attacking_third")), int(g(t, "pressures_middle_third")), int(g(t, "pressures_defensive_third"))], textposition="outside") for t, colr in ((H, CH), (A, CAw))])
fig.update_layout(barmode="group")
style(fig, y="Pressures")
charts.append(("Pressures by third", "Where each team applied pressure in this match. More in the attacking third means a higher press.", fig))

# 5 completion
cats = ["No pressure", "Under pressure"]
fig = go.Figure([go.Bar(x=cats, y=[comp(t, False), comp(t, True)], name=t, marker_color=colr, text=[f"{comp(t, False):.0f}%", f"{comp(t, True):.0f}%"], textposition="outside") for t, colr in ((H, CH), (A, CAw))])
fig.update_layout(barmode="group")
style(fig, y="Pass completion (%)").update_yaxes(range=[0, 110])
charts.append(("Passing free vs under pressure", f"Open-play completion in this match. {int(op[op.team == H].pressured.sum())} of {H}'s and {int(op[op.team == A].pressured.sum())} of {A}'s passes were made under pressure.", fig))

# 6 shot context
mets = ["Shots", "Open chances", "Under pressure"]
fig = go.Figure([go.Bar(x=mets, y=[cnt(sh, t), int(sh.open_chance[sh.team == t].sum()), int(sh.under_pressure[sh.team == t].sum())], name=t, marker_color=colr,
                        text=[cnt(sh, t), int(sh.open_chance[sh.team == t].sum()), int(sh.under_pressure[sh.team == t].sum())], textposition="outside") for t, colr in ((H, CH), (A, CAw))])
fig.update_layout(barmode="group")
style(fig, y="Number of shots")
charts.append(("How open were the shots?", "Shots, open chances (no defender in the shooting triangle, nearest defender 3+ units away) and shots taken under pressure.", fig))

# 7 progressors
pp = P[(P.match_id == mid) & P.progressive].groupby(["passer", "team"]).size().rename("passes")
cc = ca.groupby(["carrier", "team"]).size().rename("carries")
pr = pd.concat([pp.rename_axis(["name", "team"]), cc.rename_axis(["name", "team"])], axis=1).fillna(0)
pr["tot"] = pr.sum(axis=1); pr = pr.sort_values("tot", ascending=False).head(8).iloc[::-1].reset_index()
fig = go.Figure([go.Bar(y=pr["name"] + " (" + pr.team + ")", x=pr.carries, orientation="h", name="Progressive carries", marker_color=C["green"]),
                 go.Bar(y=pr["name"] + " (" + pr.team + ")", x=pr.passes, orientation="h", name="Progressive passes", marker_color=C["sky"])])
fig.update_layout(barmode="stack")
style(fig, x="Progressive actions in the match").update_layout(margin=dict(l=170))
charts.append(("Who moved the ball forward", "Top eight players by progressive passes (blue) and progressive carries (green) in this match.", fig))

charts = [charts[i] for i in [0, 1, 2, 6, 3, 4, 5]]
ui.render(charts, [([1, 1], 470), ([1, 1], 430), ([1, 1, 1], 420)], "m360")
