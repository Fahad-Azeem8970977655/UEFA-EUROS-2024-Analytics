import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import arrows, pitch
from lib.theme import C, SEQ, style

CA, PCR, P, TM = D.carries360(), D.player_cr(), D.p360(), D.team_match()
ui.header("🏃", "Carries & Receiving", "Moving the ball with the feet instead of the pass: progressive carries, who receives between the lines, and how each team splits its progression.")
f1, f2, f3 = st.columns([1.1, 1.6, 1.2])
team = f1.selectbox("Team", ["All teams"] + D.teams())
sub = CA if team == "All teams" else CA[CA.team == team]
cnt = sub[sub.progressive].groupby("carrier").size().sort_values(ascending=False)
player = f2.selectbox("Player", ["All players"] + list(cnt.index), format_func=lambda n: n if n == "All players" else f"{n} ({cnt[n]} progressive carries)")
cap = f3.slider("Max arrows on the map", 50, 300, 160, 10)
S = sub if player == "All players" else sub[sub.carrier == player]
PC = S[S.progressive]
if PC.empty:
    st.warning("No progressive carries for this selection.")
    st.stop()

pc_all, pp_all = int(CA.progressive.sum()), int(P.progressive.sum())
top = PCR[PCR.minutes >= 270].sort_values("prog_carries_per90", ascending=False)
ui.kpis([
    ("🏃", "Carries", f"{len(S):,}", f"{S.distance.sum() / 1000:.1f}k units carried"),
    ("🚀", "Progressive", f"{len(PC):,}", f"{len(PC) / len(S) * 100:.0f}% of carries"),
    ("🔝", "Into final third", f"{int(S.into_final_third.sum()):,}", f"{int(S.into_box.sum())} into the box"),
    ("⚖️", "Carry share", f"{pc_all / (pc_all + pp_all) * 100:.0f}%", "of progression is by carry"),
    ("🥇", "Top carrier", top.iloc[0]["name"], f"{top.iloc[0].prog_carries_per90:.1f} progressive / 90"),
    ("📥", "Between lines", f"{int(P.between_lines.sum()):,}", "receptions behind a line"),
])
charts = []

# 1 map
fig = pitch()
PC = PC.assign(kind=np.where(PC.into_box, "Into the box", np.where(PC.into_final_third, "Into the final third", "Other progressive")))
for k, colr, w in (("Other progressive", C["green"], 1.3), ("Into the final third", C["cyan"], 1.8), ("Into the box", C["yellow"], 2.6)):
    d = PC[PC.kind == k]
    if len(d):
        arrows(fig, d, colr, width=w, name=f"{k} ({len(d)})", cap=max(15, int(cap * len(d) / len(PC)) + 5))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
charts.append(("Progressive carry map", "Each arrow is a progressive carry (at least 5 units closer to the goal and ending beyond x = 40). Colour = how far it got; a sample is drawn when there are many.", fig))

# 2 carry vs pass progression
cc = CA[CA.progressive].groupby("team").size(); pp = P[P.progressive].groupby("team").size()
sh = pd.DataFrame({"carry": cc, "pass": pp}).fillna(0)
sh["c%"] = sh.carry / (sh.carry + sh["pass"]) * 100
sh = sh.sort_values("c%", ascending=False)
fig = go.Figure([go.Bar(x=sh.index, y=sh["c%"], name="Progressive carries", marker_color=C["green"]),
                 go.Bar(x=sh.index, y=100 - sh["c%"], name="Progressive passes", marker_color=C["sky"])])
fig.update_layout(barmode="stack")
style(fig, y="Share of progressive actions (%)", xangle=-50)
charts.append(("Carry or pass: how teams progress", f"Share of each team's progressive actions made by carrying vs passing (360 definitions: carries 5+ units, passes 10+ units closer to goal). {sh.index[0]} carries most ({sh['c%'].iloc[0]:.0f}%), {sh.index[-1]} passes most ({100 - sh['c%'].iloc[-1]:.0f}%).", fig))

# 3 top carriers
t = top.head(12).iloc[::-1]
fig = go.Figure(go.Bar(y=t["name"] + " (" + t.team + ")", x=t.prog_carries_per90, orientation="h", text=t.prog_carries_per90.round(1), textposition="outside",
                       marker=dict(color=t.progressive_carry_distance / t.progressive_carries, colorscale=SEQ, colorbar=dict(title=dict(text="Avg. distance", side="right"), thickness=10, len=.8))))
style(fig, x="Progressive carries per 90 minutes (270+ minutes)", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, t.prog_carries_per90.max() * 1.15])
charts.append(("The tournament's best carriers", "Progressive carries per 90. The colour is the average length of those carries: long, fast runs versus short pushes forward.", fig))

# 4 between the lines
bl = PCR[PCR.minutes >= 270].sort_values("between_lines_receptions_per90", ascending=False).head(12).iloc[::-1]
fig = go.Figure(go.Bar(y=bl["name"] + " (" + bl.team + ")", x=bl.between_lines_receptions_per90, orientation="h", marker_color=C["violet"], text=bl.between_lines_receptions_per90.round(2), textposition="outside"))
style(fig, x="Receptions between the lines per 90 minutes", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, bl.between_lines_receptions_per90.max() * 1.18])
charts.append(("Best at receiving between the lines", "Receptions in the pocket behind an opposing line, per 90. These players find space where defenders cannot step out to meet them.", fig))

# 5 zones per team
nm = CA.groupby("team")["match_id"].nunique()
z = CA.groupby("team").agg(ft=("into_final_third", "sum"), bx=("into_box", "sum"))
z = (z.div(nm, axis=0)).sort_values("ft", ascending=False)
fig = go.Figure([go.Bar(x=z.index, y=z.ft, name="Carries into the final third", marker_color=C["cyan"]), go.Bar(x=z.index, y=z.bx, name="Carries into the box", marker_color=C["yellow"])])
fig.update_layout(barmode="group")
style(fig, y="Per match", xangle=-50)
charts.append(("Carrying into dangerous areas", "How often each team carries the ball into the final third (cyan) and the penalty area (yellow), per match.", fig))

# 6 distance by pressure
fig = go.Figure()
for lab_, m, colr in (("Not under pressure", ~CA.under_pressure, C["sky"]), ("Under pressure", CA.under_pressure, C["red"])):
    d = CA[m & CA.progressive]
    fig.add_trace(go.Histogram(x=d.distance, xbins=dict(start=0, end=40, size=2), name=f"{lab_} (avg {d.distance.mean():.1f})", marker_color=colr, opacity=.75, histnorm="percent"))
fig.update_layout(barmode="overlay")
style(fig, x="Length of the progressive carry (pitch units)", y="% of progressive carries")
charts.append(("Carry length: free vs pressed", "Progressive carries made under pressure (red) compared with free ones (blue), as a share of each group.", fig))

# 7 profile scatter
pr = PCR[PCR.minutes >= 270].copy()
z_ = (pr.prog_carries_per90 - pr.prog_carries_per90.mean()) / pr.prog_carries_per90.std() + (pr.prog_passes_per90 - pr.prog_passes_per90.mean()) / pr.prog_passes_per90.std()
lab = pr["name"].where(z_.rank(ascending=False) <= 12, "")
fig = go.Figure(go.Scatter(x=pr.prog_carries_per90, y=pr.prog_passes_per90, mode="markers+text", text=lab, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=6 + pr.minutes / 40, color=pr.carry_share_of_progression_pct, colorscale=SEQ, line=dict(color="white", width=.8), opacity=.85,
                                       colorbar=dict(title=dict(text="Carry share %", side="right"), thickness=10, len=.8)),
                           customdata=np.stack([pr["name"], pr.team], axis=1), hovertemplate="%{customdata[0]} (%{customdata[1]})<br>%{x:.1f} prog. carries/90<br>%{y:.1f} prog. passes/90<extra></extra>"))
style(fig, x="Progressive carries per 90", y="Progressive passes per 90", legend=False)
charts.append(("Progressor profiles: carriers vs passers", "Every player with 270+ minutes. Right = carries the ball forward, up = passes it forward; colour = the share of his progression done by carrying. Labels mark the 12 biggest all-round progressors.", fig))

charts = [charts[i] for i in [0, 2, 1, 4, 6, 3, 5]]
ui.render(charts, [([3, 2], 470), ([1, 1], 430), ([1, 1], 450), ([1], 380)], "carries")
