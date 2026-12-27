import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from lib import data as D, ui
from lib.pitch import arrows, heat, pitch
from lib.theme import C, style

P, F = D.passes(), D.fixtures().set_index("match_id")
ui.header("🎯", "Player Pass Map", "Every pass of a player drawn as an arrow from where it started to where it ended - filter by match and pass type.")

# ---------------------------------------------------------------- filters
f1, f2, f3, f4 = st.columns([1, 1.3, 1.5, 1.7])
team = f1.selectbox("Team", D.teams(), index=D.teams().index("Spain") if "Spain" in D.teams() else 0)
pt = P[P.team == team]
cnt = pt["passer"].value_counts()
player = f2.selectbox("Player", list(cnt.index), format_func=lambda n: f"{n}  ({cnt[n]} passes)")
mf = F[F.index.isin(pt["match_id"].unique())].sort_values("date")
mlabels = {m: f"{r.label} • {r.stage.replace('Group Stage', 'Group')}" for m, r in mf.iterrows()}
match = f3.selectbox("Match", ["All matches"] + list(mlabels), format_func=lambda m: m if m == "All matches" else mlabels[m])
kinds = f4.multiselect("Pass type (empty = all)", ["Progressive", "Key passes", "Crosses", "Through balls", "Into the box", "Final-third entries", "Incomplete only"])
cap = st.slider("Max arrows drawn on the pitch (keeps it readable)", 50, 300, 180, 10)

d = pt[pt.passer == player]
if match != "All matches":
    d = d[d.match_id == match]
mask = pd.Series(False, index=d.index)
if kinds:
    for k, col in (("Progressive", "progressive"), ("Key passes", "key_pass"), ("Crosses", "cross"), ("Through balls", "through_ball"),
                   ("Into the box", "box_entry"), ("Final-third entries", "final_third_entry")):
        if k in kinds:
            mask |= d[col]
    if "Incomplete only" in kinds:
        mask |= ~d["done"]
    d = d[mask]

n = len(d)
if n == 0:
    st.warning("No passes match this selection - relax the filters.")
    st.stop()

ui.kpis([
    ("➡️", "Passes shown", n, f"{d.match_id.nunique()} match(es)"),
    ("✅", "Completion", f"{d.done.mean() * 100:.0f}%", f"{int(d.done.sum())} completed"),
    ("📏", "Avg pass length", f"{d.length.mean():.1f}", "pitch units (≈ yards)"),
    ("🚀", "Progressive", int(d.progressive.sum()), "≥25% closer to goal"),
    ("🔑", "Key passes", int(d.key_pass.sum()), f"{int(d.goal_assist.sum())} assist(s)"),
    ("📦", "Into the box", int(d.box_entry.sum()), "completed entries"),
])

charts = []
BLUE, TEAL = C["sky"], C["cyan"]

# 1 pass map
fig = pitch()
cat = np.select([d.key_pass, d.progressive, d.done], ["Key pass (leads to a shot)", "Progressive pass", "Completed pass"], "Incomplete pass")
cols = {"Incomplete pass": (C["red"], 1.2), "Completed pass": (C["green"], 1.3), "Progressive pass": (TEAL, 1.9), "Key pass (leads to a shot)": (C["yellow"], 2.6)}
for k in ["Incomplete pass", "Completed pass", "Progressive pass", "Key pass (leads to a shot)"]:
    sub = d[cat == k]
    if len(sub):
        arrows(fig, sub, cols[k][0], width=cols[k][1], name=f"{k} ({len(sub)})", cap=max(20, int(cap * len(sub) / max(len(d), 1)) + 10))
fig.add_trace(go.Scatter(x=d.x, y=d.y, mode="markers", marker=dict(size=4, color="white", opacity=.9), name="Pass start", hovertext=d["receiver"].fillna("—"),
                         hovertemplate="from (%{x:.0f}, %{y:.0f})<br>to: %{hovertext}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26))
fig.update_layout(legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
charts.append((f"{player}: pass map", "Arrows run from where a pass began (white dot) to where it ended. Yellow = pass that led to a shot, cyan = progressive, green = completed, red = failed.", fig))

# 2 heat
fig = pitch()
heat(fig, d.x.values, d.y.values, bins=(12, 8))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where he plays the ball from", "Brighter zones = more passes started there; shows the player's real operating area rather than his listed position.", fig))

# 3 direction rose
ang = np.degrees(d["angle"].values)
bins = np.arange(-180, 181, 30)
fig = go.Figure()
for lab, m, colr in (("Completed", d.done.values, C["green"]), ("Incomplete", ~d.done.values, C["red"])):
    h, _ = np.histogram(ang[m], bins=bins)
    fig.add_trace(go.Barpolar(theta=bins[:-1] + 15, r=h, width=30, name=lab, marker_color=colr, marker_line_color=C["bg"], marker_line_width=1))
fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", angularaxis=dict(rotation=90, direction="clockwise", tickvals=[0, 90, 180, 270], ticktext=["Forward", "Right", "Back", "Left"], gridcolor="rgba(11,26,82,.15)"),
                             radialaxis=dict(gridcolor="rgba(11,26,82,.15)", tickfont=dict(size=9)), barmode="stack"))
style(fig).update_layout(margin=dict(l=40, r=40, t=46, b=30))
fwd = ((ang > -45) & (ang < 45)).mean() * 100
charts.append(("Direction rose", f"{fwd:.0f}% of these passes go forward (within 45° of the goal direction). Long bars sideways/backwards = recycler; forward = progressor.", fig))

# 4 length distribution
fig = go.Figure()
for lab, m, colr in (("Completed", d.done, C["green"]), ("Incomplete", ~d.done, C["red"])):
    fig.add_trace(go.Histogram(x=d.length[m], xbins=dict(start=0, end=80, size=5), name=lab, marker_color=colr, opacity=.9))
fig.update_layout(barmode="stack")
style(fig, x="Pass length (pitch units ≈ yards)", y="Number of passes")
charts.append(("Pass length distribution", "Short passes are nearly always completed; look at where the red (failed) share grows - that is the player's risk threshold.", fig))

# 5 recipients
rc = d[d.receiver.notna()].groupby("receiver").size().sort_values(ascending=False).head(8).iloc[::-1]
fig = go.Figure(go.Bar(y=rc.index, x=rc.values, orientation="h", marker_color=C["violet"], text=rc.values, textposition="outside"))
style(fig, x="Completed passes received", legend=False).update_xaxes(range=[0, max(rc.max() * 1.2, 2)] if len(rc) else None)
charts.append(("Who he passes to", "The top receivers reveal the player's preferred partners and the key links inside the team structure.", fig))

# 6 per 15 min
order = ["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]
mb = d.groupby("minute_bin").agg(n=("done", "size"), acc=("done", "mean")).reindex(order).fillna({"n": 0})
fig = make_subplots(specs=[[{"secondary_y": True}]])
fig.add_trace(go.Bar(x=order, y=mb["n"], name="Passes", marker_color=C["sky"]), secondary_y=False)
fig.add_trace(go.Scatter(x=order, y=mb["acc"] * 100, name="Completion %", mode="lines+markers", line=dict(color=C["yellow"], width=3)), secondary_y=True)
fig.update_yaxes(title_text="Passes", secondary_y=False, title_standoff=8); fig.update_yaxes(title_text="Completion %", secondary_y=True, range=[0, 105], showgrid=False, title_standoff=8)
style(fig, x="Match minute")
charts.append(("Passing through the match", "Volume (bars) and accuracy (line) by 15-minute window: a falling line late on signals fatigue or desperate long balls.", fig))

# 7 zone completion
Z = pitch()
xb, yb = [0, 40, 80, 120], [0, 26.67, 53.33, 80]
xi, yi = np.digitize(d.x, xb[1:-1]), np.digitize(d.y, yb[1:-1])
cnt_z, acc_z = np.zeros((3, 3)), np.full((3, 3), np.nan)
for i in range(3):
    for j in range(3):
        m = (xi == i) & (yi == j)
        cnt_z[j, i] = m.sum()
        if m.sum():
            acc_z[j, i] = d.done[m].mean() * 100
txt = [[f"{acc_z[j, i]:.0f}%<br>n={int(cnt_z[j, i])}" if cnt_z[j, i] else "" for i in range(3)] for j in range(3)]
Z.add_trace(go.Heatmap(x=[20, 60, 100], y=[13.3, 40, 66.7], z=acc_z, text=txt, texttemplate="%{text}", colorscale=[[0, "#FF4B3A"], [.6, "#FFC21A"], [1, "#16C47F"]], zmin=40, zmax=100,
                       opacity=.85, xgap=4, ygap=4, colorbar=dict(title=dict(text="Completion %", side="right"), thickness=10, len=.7), hovertemplate="completion %{z:.0f}%<extra></extra>"))
style(Z, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Accuracy by pitch zone", "Nine zones (thirds × lanes) coloured by completion %, with the number of passes started there - red zones are where he loses the ball.", Z))

ui.render(charts, [([3, 2], 450), ([1, 1, 1], 390), ([1, 1], 400)], "ppm")
