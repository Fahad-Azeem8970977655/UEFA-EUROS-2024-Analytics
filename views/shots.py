import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, DIV, OUTCOME, SEQ, STAGE_ORDER, style

S0 = D.shots()
ui.header("🔥", "Shots & Finishing", "Where shots come from, how good they were (xG), where they hit the goal, and who finishes above or below expectation.")
f1, f2, f3, f4 = st.columns([1.1, 1.3, 1.6, 1.6])
team = f1.selectbox("Team", ["All teams"] + D.teams())
sub = S0 if team == "All teams" else S0[S0.team == team]
cnt = sub.groupby("player").size().sort_values(ascending=False)
player = f2.selectbox("Player", ["All players"] + list(cnt.index), format_func=lambda n: n if n == "All players" else f"{n} ({cnt[n]} shots)")
res = f3.multiselect("Shot result", list(OUTCOME), default=list(OUTCOME))
stg = f4.multiselect("Stages", STAGE_ORDER, default=STAGE_ORDER)
S = sub if player == "All players" else sub[sub.player == player]
S = S[S.res.isin(res) & S.stage_grp.isin(stg)]
if S.empty:
    st.warning("No shots match this selection.")
    st.stop()
SA = S0[S0.stage_grp.isin(stg)]                                   # tournament baseline for comparison charts
nm = D.team_match().groupby("team")["match_id"].nunique()

n, g = len(S), int(S.goal.sum())
ui.kpis([
    ("🎯", "Shots", n, f"{S.on_target.astype(bool).mean() * 100:.0f}% on target"),
    ("🥅", "Goals", g, f"{g / n * 100:.1f}% conversion"),
    ("📈", "Total xG", f"{S.xg.sum():.1f}", f"{S.xg.mean():.3f} per shot"),
    ("⚖️", "Goals − xG", f"{g - S.xg.sum():+.1f}", "finishing vs chance quality"),
    ("📏", "Avg shot distance", f"{S.dist.mean():.1f}", "pitch units ≈ yards from goal"),
    ("🦶", "Headers", f"{(S.shot_type == 'Header').mean() * 100:.0f}%", f"{int(S.goal[S.shot_type == 'Header'].sum())} goals"),
])

charts = []

# 1 shot map
fig = pitch(half=True)
for r_, colr in OUTCOME.items():
    d = S[S.res == r_]
    if len(d):
        fig.add_trace(go.Scatter(x=d.px, y=d.py, mode="markers", name=f"{r_} ({len(d)})",
                                 marker=dict(size=7 + d.xg * 42, color=colr, opacity=.85 if r_ != "Goal" else 1, symbol="star" if r_ == "Goal" else "circle", line=dict(color="white" if r_ == "Goal" else C["bg"], width=1.2)),
                                 customdata=np.stack([d.player, d.minute, d.xg, d.team], axis=1), hovertemplate="%{customdata[0]} (%{customdata[3]})<br>minute %{customdata[1]} • xG %{customdata[2]:.2f}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
near, far = S[S.dist < 12].xg.mean(), S[S.dist >= 24].xg.mean()
charts.append(("Shot map (bubble size = xG)", f"Bigger markers are better chances; stars are goals. Average xG per shot is {near:.2f} inside 12 units but only {far:.2f} from 24+ units." if len(S[S.dist < 12]) and len(S[S.dist >= 24]) else "Bigger markers are better chances; stars are goals.", fig))

# 2 xG by distance
bins = [0, 6, 12, 18, 24, 30, 40, 100]
labs = ["0-6", "6-12", "12-18", "18-24", "24-30", "30-40", "40+"]
S = S.assign(db=pd.cut(S.dist, bins, labels=labs))
db = S.groupby("db", observed=False).agg(n=("xg", "size"), xg=("xg", "sum"), goals=("goal", "sum"))
db["conv"] = np.where(db.n > 0, db.goals / db.n.replace(0, np.nan) * 100, np.nan)
fig = go.Figure([go.Bar(x=labs, y=db.n, name="Shots", marker_color=C["sky"]),
                 go.Scatter(x=labs, y=db.conv, name="Goal conversion % (right axis)", yaxis="y2", mode="lines+markers", line=dict(color=C["yellow"], width=3))])
style(fig, x="Distance to goal centre (pitch units ≈ yards)", y="Number of shots").update_layout(yaxis2=dict(overlaying="y", side="right", title="Conversion %", showgrid=False, rangemode="tozero"))
top_b = db.n.idxmax()
charts.append(("Shot volume and conversion by distance", f"Most shots ({db.n.max() / db.n.sum() * 100:.0f}%) come from {top_b} units out. The yellow line shows how conversion changes with distance.", fig))

# 3 goal mouth
on = S[S.goal_mouth_y.notna() & S.res.isin(["Goal", "Saved", "Post"])]
fig = go.Figure()
fig.add_shape(type="rect", x0=-3.66, x1=3.66, y0=0, y1=2.44, line=dict(color="white", width=3), fillcolor="rgba(255,255,255,.06)")
fig.add_shape(type="line", x0=-6, x1=6, y0=0, y1=0, line=dict(color=C["green"], width=3))
for r_ in ("Saved", "Post", "Goal"):
    d = on[on.res == r_]
    fig.add_trace(go.Scatter(x=d.goal_mouth_y - 34, y=d.goal_mouth_z, mode="markers", name=f"{r_} ({len(d)})",
                             marker=dict(size=8 + d.xgot.fillna(.1) * 20, color=OUTCOME[r_], opacity=.8, symbol="star" if r_ == "Goal" else "circle", line=dict(color="white", width=1)),
                             hovertemplate="%{text}<extra></extra>", text=d.player))
style(fig, x="Position across the goal mouth (m from centre)", y="Height (m)").update_xaxes(range=[-5, 5]).update_yaxes(range=[-.2, 3.1])
gl_ = on[on.res == "Goal"]
charts.append(("Goal-mouth placement", f"Where on-target shots arrived inside the frame (white box = posts and bar); {(gl_.goal_mouth_z < 1.22).mean() * 100:.0f}% of these goals were in the lower half of the goal." if len(gl_) else "Where on-target shots arrived inside the frame (white box = posts and bar).", fig))

# 4 finishing over/under
pf = SA.groupby(["player", "team"]).agg(shots=("xg", "size"), goals=("goal", "sum"), xg=("xg", "sum")).reset_index()
pf = pf[pf.shots >= 8]
pf["d"] = pf.goals - pf.xg
pf = pd.concat([pf.sort_values("d").head(7), pf.sort_values("d").tail(7)]).drop_duplicates().sort_values("d")
fig = go.Figure(go.Bar(y=pf.player + " (" + pf.team + ")", x=pf.d, orientation="h", marker_color=[C["green"] if v > 0 else C["red"] for v in pf.d], text=[f"{v:+.1f}" for v in pf.d], textposition="outside",
                       customdata=np.stack([pf.goals, pf.xg.round(1), pf.shots], axis=1), hovertemplate="%{y}<br>%{customdata[0]} goals from %{customdata[1]} xG (%{customdata[2]} shots)<extra></extra>"))
style(fig, x="Goals minus xG (players with 8+ shots)", legend=False).update_layout(margin=dict(l=170)).update_xaxes(zeroline=True)
charts.append(("Finishing over / under-performance", "Green = scored more than the chances were worth (clinical or lucky); red = squandered. Only players with at least 8 shots are ranked.", fig))

# 5 quality vs quantity per team
tq = SA.groupby("team").agg(shots=("xg", "size"), xg=("xg", "sum"), goals=("goal", "sum")).reset_index()
tq["spm"], tq["xgps"] = tq.shots / tq.team.map(nm), tq.xg / tq.shots
fig = go.Figure(go.Scatter(x=tq.spm, y=tq.xgps, mode="markers+text", text=tq.team, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=8 + tq.goals * 1.6, color=tq.goals - tq.xg, colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Goals − xG", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>%{x:.1f} shots/match • %{y:.3f} xG per shot<extra></extra>"))
fig.add_vline(x=tq.spm.mean(), line_dash="dash", line_color=C["muted"]); fig.add_hline(y=tq.xgps.mean(), line_dash="dash", line_color=C["muted"])
style(fig, x="Shots per match (quantity)", y="xG per shot (quality)", legend=False)
charts.append(("Shot quantity vs quality (teams)", "Top-right teams shoot often AND from good positions; bottom-right fire from distance. Bubble = goals, colour = over/under-performance.", fig))

# 6 shot type
tp = S.groupby("shot_type").agg(n=("xg", "size"), goals=("goal", "sum"), xg=("xg", "sum")).reset_index()
tp = tp[tp.n > 0]
tp["conv"], tp["xgps"] = tp.goals / tp.n * 100, tp.xg / tp.n
fig = go.Figure([go.Bar(x=tp.shot_type, y=tp.n, name="Shots", marker_color=[C["sky"], C["violet"], C["orange"], C["green"]][: len(tp)], text=tp.n, textposition="inside", insidetextanchor="end", textfont=dict(color=C["ink"], size=12)),
                 go.Scatter(x=tp.shot_type, y=tp.conv, name="Conversion % (right axis)", yaxis="y2", mode="lines+markers+text", text=[f"{v:.0f}%" for v in tp.conv], textposition="top center", line=dict(color=C["yellow"], width=3))])
style(fig, x="Body part", y="Number of shots").update_layout(yaxis2=dict(overlaying="y", side="right", title="Conversion %", showgrid=False, rangemode="tozero"))
fig.update_layout(yaxis=dict(range=[0, tp.n.max() * 1.25]))
charts.append(("Feet vs head", f"{tp.sort_values('n', ascending=False).iloc[0]['shot_type']} shots are the most common ({tp.n.max() / tp.n.sum() * 100:.0f}%). The yellow line compares conversion across body parts.", fig))

# 7 timeline
S = S.assign(mb=pd.cut(S.minute, [0, 15, 30, 45, 60, 75, 90, 130], labels=["1-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"]))
mb = S.groupby("mb", observed=False).agg(n=("xg", "size"), goals=("goal", "sum"), xg=("xg", "sum"))
fig = go.Figure([go.Bar(x=mb.index.astype(str), y=mb.n - mb.goals, name="Shots (no goal)", marker_color=C["sky"]), go.Bar(x=mb.index.astype(str), y=mb.goals, name="Goals", marker_color=C["yellow"]),
                 go.Scatter(x=mb.index.astype(str), y=mb.xg, name="xG (same axis)", mode="lines+markers", line=dict(color=C["green"], width=3))])
fig.update_layout(barmode="stack")
style(fig, x="Match minute", y="Shots / xG")
charts.append(("Shots through the match", "Bars = shots per window split into goals; the green line is the chance quality (xG). Late windows show whether the intensity rises or fades.", fig))

charts = [charts[i] for i in [0, 1, 3, 4, 2, 5, 6]]            # dense scatter charts get half-width cards
ui.render(charts, [([3, 2], 460), ([1, 1], 440), ([1, 1, 1], 410)], "shots")
