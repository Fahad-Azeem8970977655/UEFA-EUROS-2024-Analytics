import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, style

P, T, S, F = D.passes(), D.team_match(), D.shots(), D.fixtures()
FEAT = D.style_features()
ui.header("🆚", "Team Head-to-Head", "Pick any two teams and compare them through seven different lenses.")
c1, c2 = st.columns(2)
tl = D.teams()
A = c1.selectbox("Team A (yellow)", tl, index=tl.index("Spain"))
B = c2.selectbox("Team B (blue)", tl, index=tl.index("England"))
if A == B:
    st.warning("Choose two different teams.")
    st.stop()
CA, CB = C["yellow"], C["sky"]


def prof(t):
    tm, p = T[T.team == t], P[P.team == t]
    n = tm.match_id.nunique()
    return {
        "Goals / match": tm.gf.sum() / n, "xG / match": tm.xg.sum() / n, "Shots / match": tm["Total shots"].mean(), "Shots on target / match": tm["Shots on target"].mean(),
        "Possession %": tm["Ball possession"].mean(), "Passes / match": tm["Passes"].mean(), "Pass accuracy %": tm["Accurate passes"].sum() / tm["Passes"].sum() * 100,
        "Progressive passes / match": p.progressive.sum() / n, "Box entries / match": p.box_entry.sum() / n, "Tackles + interceptions / match": (tm["Tackles"] + tm["Interceptions"]).mean(),
        "Fouls / match": tm["Fouls committed"].mean(), "Goals conceded / match": tm.ga.sum() / n,
    }, n


pa, na = prof(A)
pb, nb = prof(B)
meet = F[((F.home == A) & (F.away == B)) | ((F.home == B) & (F.away == A))]
ta, tb = T[T.team == A], T[T.team == B]
ui.kpis([
    ("🎮", "Matches played", f"{na} – {nb}", f"{A} vs {B}"),
    ("🏅", "Points (90 min)", f"{int(ta.pts.sum())} – {int(tb.pts.sum())}", "3 per win, 1 per draw"),
    ("🥅", "Goals", f"{int(ta.gf.sum())} – {int(tb.gf.sum())}", f"conceded {int(ta.ga.sum())} – {int(tb.ga.sum())}"),
    ("📈", "xG created", f"{ta.xg.sum():.1f} – {tb.xg.sum():.1f}", "expected goals"),
    ("🏐", "Possession", f"{pa['Possession %']:.0f}% – {pb['Possession %']:.0f}%", "average"),
    ("🤝", "Direct meeting", f"{int(meet.iloc[0]['home_goals'])}–{int(meet.iloc[0]['away_goals'])}" if len(meet) else "None", f"{meet.iloc[0]['home']} v {meet.iloc[0]['away']}" if len(meet) else "did not meet"),
])
charts = []

# 1 tug of war
keys = list(pa)
a_ = np.array([pa[k] for k in keys]); b_ = np.array([pb[k] for k in keys])
sa = a_ / (a_ + b_) * 100
fig = go.Figure([go.Bar(y=keys, x=-sa, orientation="h", name=A, marker_color=CA, text=[f"{v:.1f}" for v in a_], textposition="none", hovertemplate="%{text}<extra>" + A + "</extra>"),
                 go.Bar(y=keys, x=100 - sa, orientation="h", name=B, marker_color=CB, text=[f"{v:.1f}" for v in b_], textposition="none", hovertemplate="%{text}<extra>" + B + "</extra>"),
                 go.Scatter(x=[-98] * len(keys), y=keys, mode="text", text=[f"{v:.1f}" for v in a_], textposition="middle right", textfont=dict(color=C["ink"], size=11), showlegend=False, hoverinfo="skip", cliponaxis=False),
                 go.Scatter(x=[98] * len(keys), y=keys, mode="text", text=[f"{v:.1f}" for v in b_], textposition="middle left", textfont=dict(color=C["ink"], size=11), showlegend=False, hoverinfo="skip", cliponaxis=False)])
fig.update_layout(barmode="relative")
style(fig, x="Share of the combined value (%)").update_xaxes(range=[-100, 100], tickvals=[-100, -50, 0, 50, 100], ticktext=["100", "50", "0", "50", "100"]).update_yaxes(autorange="reversed")
fig.add_vline(x=0, line_color=C["ink"])
charts.append(("Tug of war: 12 key numbers", "Each bar splits the two teams' combined value; longer = bigger share. Actual values are printed inside the bars (for goals conceded and fouls, shorter is better).", fig))

# 2 radar
cats = [D.STYLE_SHORT[c_] for c_ in FEAT.columns]
pct = FEAT.rank(pct=True) * 100
fig = go.Figure([go.Scatterpolar(r=list(pct.loc[A]) + [pct.loc[A].iloc[0]], theta=cats + [cats[0]], fill="toself", name=A, line=dict(color=CA, width=3), fillcolor="rgba(255,194,26,.25)"),
                 go.Scatterpolar(r=list(pct.loc[B]) + [pct.loc[B].iloc[0]], theta=cats + [cats[0]], fill="toself", name=B, line=dict(color=CB, width=3), fillcolor="rgba(77,163,255,.25)")])
fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], gridcolor="rgba(11,26,82,.15)", tickfont=dict(size=9)), angularaxis=dict(tickfont=dict(size=9), gridcolor="rgba(11,26,82,.15)")))
style(fig).update_layout(margin=dict(l=60, r=60, t=50, b=30), polar=dict(domain=dict(x=[.16, .84], y=[.1, .9])))
charts.append(("Style radar (percentile among 24 teams)", "Spokes are 14 style metrics; the further out, the higher the team ranks. Mismatches in shape show contrasting philosophies.", fig))

# 3 territory difference
def dens(t):
    p = P[P.team == t]
    H, xe, ye = np.histogram2d(p.x, p.y, bins=(24, 16), range=[[0, 120], [0, 80]])
    return H.T / H.sum() * 100, (xe[:-1] + xe[1:]) / 2, (ye[:-1] + ye[1:]) / 2
da_, xs, ys = dens(A); db_, _, _ = dens(B)
diff = da_ - db_
lim = float(np.abs(diff).max())
fig = pitch()
fig.add_trace(go.Heatmap(z=diff, x=xs, y=ys, zmin=-lim, zmax=lim, opacity=.78, colorscale=[[0, CB], [.5, "rgba(0,0,0,0)"], [1, CA]], zsmooth="best",
                         colorbar=dict(title=dict(text=f"← {B} | {A} →<br>(% of passes)", side="right"), thickness=10, len=.75), hovertemplate="%{z:+.2f} pp<extra></extra>"))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where each team passes more", f"Yellow zones = {A} starts more passes there, blue zones = {B}. Difference in share of each team's passes, so volume does not distort it.", fig))

# 4 shot maps
fig = pitch(half=True)
for t, colr in ((A, CA), (B, CB)):
    d = S[S.team == t]
    ng, ngl = d[~d.goal], d[d.goal]
    fig.add_trace(go.Scatter(x=ng.px, y=ng.py, mode="markers", name=f"{t} shots ({len(ng)})", marker=dict(size=6 + ng.xg * 36, color=colr, opacity=.55, line=dict(color="white", width=.6)),
                             customdata=np.stack([ng.player, ng.xg], axis=1), hovertemplate="%{customdata[0]}<br>xG %{customdata[1]:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=ngl.px, y=ngl.py, mode="markers", name=f"{t} goals ({len(ngl)})", marker=dict(size=14 + ngl.xg * 30, color=colr, symbol="star", line=dict(color="white", width=1.5)),
                             customdata=np.stack([ngl.player, ngl.xg], axis=1), hovertemplate="%{customdata[0]}<br>xG %{customdata[1]:.2f}<extra></extra>"))
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=56, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)))
charts.append(("Shot maps overlaid", "Both teams attack to the right here. Marker size = xG, stars = goals - compare how close to goal each team shoots from.", fig))

# 5 xG by minute window
bins = [0, 15, 30, 45, 60, 75, 90, 130]
labs = ["1-15", "16-30", "31-45", "46-60", "61-75", "76-90", "90+"]
fig = go.Figure()
for t, colr, n_ in ((A, CA, na), (B, CB, nb)):
    d = S[S.team == t].assign(b=lambda x: pd.cut(x.minute, bins, labels=labs))
    v = d.groupby("b", observed=False)["xg"].sum() / n_
    fig.add_trace(go.Scatter(x=labs, y=v.values, mode="lines+markers", name=t, line=dict(color=colr, width=3)))
style(fig, x="Match minute", y="xG per match in the window")
charts.append(("When each team creates danger", "Chance quality (xG) per match in every 15-minute window: reveals fast starters, second-half surgers and late fades.", fig))

# 6 passing profile
def pp(t):
    p = P[P.team == t]
    return {"Short passes (<15)": (p.len_cat == "Short (<15)").mean() * 100, "Medium (15-30)": (p.len_cat == "Medium (15-30)").mean() * 100, "Long (30+)": (p.len_cat == "Long (30+)").mean() * 100,
            "Forward passes": (p.dx > 5).mean() * 100, "Wide-lane starts": p.lane_start.isin(["Left", "Right"]).mean() * 100, "Progressive": p.progressive.mean() * 100, "Crosses": p.cross.mean() * 100}
qa, qb = pp(A), pp(B)
fig = go.Figure([go.Bar(x=list(qa), y=list(qa.values()), name=A, marker_color=CA, text=[f"{v:.0f}" for v in qa.values()], textposition="outside"),
                 go.Bar(x=list(qb), y=list(qb.values()), name=B, marker_color=CB, text=[f"{v:.0f}" for v in qb.values()], textposition="outside")])
fig.update_layout(barmode="group")
style(fig, y="% of the team's passes", xangle=-25).update_yaxes(range=[0, max(max(qa.values()), max(qb.values())) * 1.2])
charts.append(("Passing profile", "How each team's passes are distributed by length, direction and zone - two sides can have the same possession and a completely different passing identity.", fig))

# 7 match by match
fig = go.Figure()
for t, colr, d in ((A, CA, ta), (B, CB, tb)):
    d = d.sort_values("date")
    fig.add_trace(go.Bar(x=[f"M{i + 1}" for i in range(len(d))], y=d.gf - d.ga, name=t, marker_color=colr, customdata=np.stack([d.opponent, d.gf, d.ga, d.stage_grp], axis=1),
                         hovertemplate="vs %{customdata[0]}<br>%{customdata[1]}-%{customdata[2]} (%{customdata[3]})<extra></extra>"))
fig.update_layout(barmode="group")
fig.add_hline(y=0, line_color=C["ink"])
style(fig, x="Match number in the tournament", y="Goal difference (scored − conceded)")
charts.append(("Match-by-match goal difference", "Positive = won by that margin, negative = lost. Hover for the opponent and score. Shows who dominated and who survived by a goal.", fig))

ui.render(charts, [([1, 1], 440), ([1, 1], 440), ([1, 1, 1], 420)], "h2h")
