import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, OUTCOME, SEQ, style

F, T, S, P, R = D.fixtures(), D.team_match(), D.shots(), D.passes(), D.raw()
MP = R["Match_Player_Stats"]
ui.header("🔬", "Match Deep-Dive", "Pick any of the 51 matches and see how it was really won: xG race, shot maps, territory, tempo and top performers.")
lab = {r.match_id: f"{r.date:%d %b}  •  {r.stage.replace('Group Stage', 'Group')}  •  {r.label}" for r in F.itertuples()}
final_id = F[F.stage == "Final"].iloc[0].match_id
mid = st.selectbox("Match", list(lab), index=list(lab).index(final_id), format_func=lambda m: lab[m])
m = F[F.match_id == mid].iloc[0]
H, A = m["home"], m["away"]
tm = T[T.match_id == mid].set_index("team")
h, a = tm.loc[H], tm.loc[A]
sh, pa = S[S.match_id == mid], P[P.match_id == mid]
CH, CA = C["sky"], C["orange"]
pen = R["Penalty_Shootouts"]
pen = pen[pen.match_id == mid]
dec = {"FT": "FT", "AET": "AET", "Pen": "Pens"}.get(str(m["decided_by"]), str(m["decided_by"]))
pen_txt = f" ({int(m.penalties_home)}–{int(m.penalties_away)} pens)" if str(m["decided_by"]) == "Pen" and pd.notna(m.get("penalties_home")) else ""

ui.kpis([
    ("🏟️", f"Result · {dec}", f"{int(m.home_goals)}–{int(m.away_goals)}{pen_txt}", f"{H} v {A}"),
    ("📈", "xG", f"{h.xg:.2f} – {a.xg:.2f}", "expected goals"),
    ("🎯", "Shots (on target)", f"{int(h['Total shots'])} ({int(h['Shots on target'])}) – {int(a['Total shots'])} ({int(a['Shots on target'])})", "total (on target)"),
    ("🏐", "Possession", f"{h['Ball possession']:.0f}% – {a['Ball possession']:.0f}%", "ball share"),
    ("➡️", "Passes", f"{int(h['Passes'])} – {int(a['Passes'])}", f"{h['Accurate passes'] / h['Passes'] * 100:.0f}% – {a['Accurate passes'] / a['Passes'] * 100:.0f}% accurate"),
    ("🟨", "Cards", f"{int(h['Yellow cards'] + h['Red cards'])} – {int(a['Yellow cards'] + a['Red cards'])}", f"fouls {int(h['Fouls committed'])} – {int(a['Fouls committed'])}"),
    ("🏆", "Winner", m["winner"] if pd.notna(m["winner"]) else "Draw", f"{m['stage']}"),
])
charts = []

# 1 xG race
fig = go.Figure()
for t, colr in ((H, CH), (A, CA)):
    d = sh[sh.team == t].sort_values("minute")
    xs = [0] + list(d.minute) + [max(95, sh.minute.max() if len(sh) else 95)]
    ys = [0] + list(d.xg.cumsum()) + [d.xg.sum()]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=colr, width=3, shape="hv"), name=f"{t} cumulative xG"))
    g = d[d.goal]
    fig.add_trace(go.Scatter(x=g.minute, y=[d.xg.cumsum()[d.index <= i].iloc[-1] for i in g.index], mode="markers", name=f"{t} goals", marker=dict(symbol="star", size=16, color=colr, line=dict(color="white", width=1.5)),
                             text=g.player, hovertemplate="%{text} %{x}'<extra></extra>"))
fig.add_vline(x=45, line_dash="dot", line_color=C["muted"])
style(fig, x="Match minute", y="Cumulative expected goals")
charts.append(("xG race", "Steps up = a shot (height = its xG). Stars are goals. Who led the chance-quality race, and did the scoreline follow it?", fig))

# 2 mirrored shot map
fig = pitch()
for t, colr, mirror in ((H, CH, False), (A, CA, True)):
    d = sh[sh.team == t]
    x_ = 120 - d.px if mirror else d.px
    y_ = 80 - d.py if mirror else d.py
    ng = ~d.goal.values
    fig.add_trace(go.Scatter(x=x_[ng], y=y_[ng], mode="markers", name=f"{t} shots ({int(ng.sum())})", marker=dict(size=7 + d.xg[ng] * 40, color=colr, opacity=.65, line=dict(color="white", width=.8)),
                             customdata=np.stack([d.player[ng], d.minute[ng], d.xg[ng]], axis=1), hovertemplate="%{customdata[0]} %{customdata[1]}'<br>xG %{customdata[2]:.2f}<extra></extra>"))
    gl = ~ng
    fig.add_trace(go.Scatter(x=x_[gl], y=y_[gl], mode="markers", name=f"{t} goals ({int(gl.sum())})", marker=dict(size=16 + d.xg[gl] * 30, color=colr, symbol="star", line=dict(color="white", width=1.6)),
                             customdata=np.stack([d.player[gl], d.minute[gl], d.xg[gl]], axis=1), hovertemplate="%{customdata[0]} %{customdata[1]}'<br>xG %{customdata[2]:.2f}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
fig.layout.annotations = ()
fig.add_annotation(x=60, y=87, text=f"{H} attack →   ← {A} attack", showarrow=False, font=dict(size=11, color=C["muted"]))
charts.append(("Shot map (both goals)", f"{H} shoots toward the right goal, {A} toward the left. Marker size = xG; stars = goals.", fig))

# 3 tug of war
rows = [("Ball possession", "Possession %"), ("Total shots", "Shots"), ("Shots on target", "On target"), ("xg", "xG"), ("Big chances", "Big chances"), ("Passes", "Passes"),
        ("Corners", "Corners"), ("Tackles", "Tackles"), ("Interceptions", "Interceptions"), ("Fouls committed", "Fouls"), ("Touches in opposition box", "Box touches")]
hv = np.array([float(h[k]) if pd.notna(h[k]) else 0 for k, _ in rows]); av = np.array([float(a[k]) if pd.notna(a[k]) else 0 for k, _ in rows])
sa = np.where(hv + av > 0, hv / (hv + av).clip(min=1e-9) * 100, 50)
nm_ = [n for _, n in rows]
hl = [f"{v:.1f}" if v % 1 else f"{v:.0f}" for v in hv]; al = [f"{v:.1f}" if v % 1 else f"{v:.0f}" for v in av]
fig = go.Figure([go.Bar(y=nm_, x=-sa, orientation="h", name=H, marker_color=CH, text=hl, textposition="none", hovertemplate="%{text}<extra>" + H + "</extra>"),
                 go.Bar(y=nm_, x=100 - sa, orientation="h", name=A, marker_color=CA, text=al, textposition="none", hovertemplate="%{text}<extra>" + A + "</extra>"),
                 go.Scatter(x=[-98] * len(nm_), y=nm_, mode="text", text=hl, textposition="middle right", textfont=dict(color=C["ink"], size=11), showlegend=False, hoverinfo="skip", cliponaxis=False),
                 go.Scatter(x=[98] * len(nm_), y=nm_, mode="text", text=al, textposition="middle left", textfont=dict(color=C["ink"], size=11), showlegend=False, hoverinfo="skip", cliponaxis=False)])
fig.update_layout(barmode="relative"); fig.add_vline(x=0, line_color=C["ink"])
style(fig, x="Share of the combined value (%)").update_xaxes(range=[-100, 100], tickvals=[-100, -50, 0, 50, 100], ticktext=["100", "50", "0", "50", "100"]).update_yaxes(autorange="reversed")
charts.append(("Team stats tug of war", "Each bar splits the match total between the teams; numbers inside are the real values. Longer bar = bigger share of that statistic.", fig))

# 4 territory
fig = make_subplots(rows=1, cols=2, subplot_titles=(f"{H}", f"{A}"), horizontal_spacing=0.18)
zones = ["Defensive third", "Middle third", "Final third"]
for ci, (t, colr) in enumerate(((H, CH), (A, CA)), 1):
    d = pa[pa.team == t]
    z = d.groupby(["lane_start", "third"]).size().unstack(fill_value=0).reindex(index=["Left", "Centre", "Right"], columns=zones, fill_value=0)
    z = z / max(z.values.sum(), 1) * 100
    fig.add_trace(go.Heatmap(z=z.values, x=["Defensive", "Middle", "Final"], y=z.index, colorscale=SEQ, zmin=0, zmax=25, showscale=(ci == 2), xgap=3, ygap=3, text=np.round(z.values, 0).astype(int).astype(str),
                             texttemplate="%{text}%", textfont=dict(size=13), colorbar=dict(title=dict(text="% of passes", side="right"), thickness=10, len=.8), hovertemplate="%{y} / %{x}: %{z:.1f}%<extra></extra>"), row=1, col=ci)
    fig.update_xaxes(title_text="Third of the pitch", row=1, col=ci, title_standoff=8); fig.update_yaxes(autorange="reversed", row=1, col=ci)
fig.update_yaxes(title_text="Lane", col=1)
for an in fig.layout.annotations:
    an.font = dict(size=13, color=C["ink"])
style(fig, legend=False).update_layout(margin=dict(l=60, r=20, t=40, b=60))
charts.append(("Passing territory", "Share of each team's passes by pitch third (columns) and lane (rows). A final-third-heavy team lived in the opponent's half.", fig))

# 5 tempo
fig = go.Figure()
for t, colr in ((H, CH), (A, CA)):
    d = pa[pa.team == t]
    b = pd.cut(d.minute.clip(0, 119), list(range(-1, 120, 10)), labels=False)
    v = d.groupby(b).size().reindex(range(12)).fillna(0)
    fig.add_trace(go.Scatter(x=[f"{i * 10}-{i * 10 + 10}" for i in range(12)], y=v.values, mode="lines+markers", name=t, line=dict(color=colr, width=3)))
style(fig, x="Match minute", y="Passes per 10 minutes", xangle=-45)
charts.append(("Match tempo (passing momentum)", "Passes per ten-minute window. A team whose line climbs is gaining control; crossing lines mark a shift in who has the ball.", fig))

# 6 ratings
mp = MP[(MP.match_id == mid) & MP["FotMob rating"].notna()].sort_values("FotMob rating", ascending=False).head(10).iloc[::-1]
fig = go.Figure(go.Bar(y=mp.player + " (" + mp.team.astype(str) + ")", x=mp["FotMob rating"], orientation="h", marker_color=[CH if t == H else CA for t in mp.team], text=mp["FotMob rating"].round(1), textposition="outside"))
style(fig, x="FotMob rating", legend=False).update_layout(margin=dict(l=190)).update_xaxes(range=[5, 10])
charts.append(("Top performers", f"The ten highest FotMob ratings in the match - {H} in blue, {A} in orange.", fig))

# 7 timeline
fig = go.Figure()
for t, colr, yy in ((H, CH, 1), (A, CA, 0)):
    d = sh[sh.team == t]
    ng, gl = d[~d.goal], d[d.goal]
    fig.add_trace(go.Scatter(x=ng.minute, y=[yy] * len(ng), mode="markers", name=f"{t} shots", marker=dict(size=9 + ng.xg * 45, color=colr, opacity=.6, line=dict(color="white", width=1)), text=ng.player + " (xG " + ng.xg.round(2).astype(str) + ")", hovertemplate="%{text}<br>minute %{x}<extra></extra>"))
    fig.add_trace(go.Scatter(x=gl.minute, y=[yy] * len(gl), mode="markers+text", name=f"{t} goals", marker=dict(size=20 + gl.xg * 30, color=colr, symbol="star", line=dict(color="white", width=1.5)), text=gl.player.str.split().str[-1], textposition="top center", hovertemplate="%{text} %{x}'<extra></extra>"))
fig.add_vline(x=45, line_dash="dot", line_color=C["muted"]); fig.add_vline(x=90, line_dash="dot", line_color=C["muted"])
style(fig, x="Match minute").update_yaxes(tickvals=[0, 1], ticktext=[A, H], range=[-.7, 1.7], title_text=None)
charts.append(("Shot & goal timeline", "Every shot on a minute line (top = home, bottom = away). Bigger bubble = bigger chance; dotted lines mark half-time and full time.", fig))

ui.render(charts, [([3, 2], 440), ([1, 1], 420), ([1, 1, 1], 420)], "match")

if len(pen):
    ui.section("🥅 Penalty shootout")
    ui.table(pen[["kick_no", "team", "player", "outcome"]], hide_index=True)
with st.expander("📋 Full team statistics for this match"):
    ui.table(tm.T.apply(lambda c: c.astype(str)))
