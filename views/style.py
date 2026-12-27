import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, DIV, SEQ, style

FEAT = D.style_features()
P = D.passes()
LAB = D.STYLE_COLS
ui.header("🧬", "Team Style DNA", "24 teams described by 14 style metrics, clustered into playing styles - who plays like whom?")
c1, c2 = st.columns([1.2, 1])
team = c1.selectbox("Focus team", list(FEAT.index), index=list(FEAT.index).index("Spain") if "Spain" in FEAT.index else 0)
k = c2.slider("Number of style clusters", 3, 6, 4)

sc, lab, Z, expl = D.pca_kmeans(FEAT, k=k)
cl = pd.Series(lab, index=FEAT.index)
zc = Z.groupby(cl.values).mean()
ABC = "ABCDEF"
def cname(j):
    top = zc.loc[j].sort_values(ascending=False).head(2).index
    return f"{ABC[j]}: " + " + ".join(LAB[t].split(" /")[0].replace(" %", "") for t in top)
names = {j: cname(j) for j in range(k)}
CL_COL = [C["yellow"], C["sky"], C["green"], C["red"], C["violet"], C["orange"]]
pct = FEAT.rank(pct=True) * 100
Zv = Z.values
cos = (Zv @ Zv.T) / (np.linalg.norm(Zv, axis=1)[:, None] * np.linalg.norm(Zv, axis=1)[None, :])
cos = np.array(cos, dtype=float)
np.fill_diagonal(cos, -9)
cosd = pd.DataFrame(cos, index=FEAT.index, columns=FEAT.index)
pair = cosd.stack().idxmax()

ui.kpis([
    ("🧬", "Style clusters", k, f"PCA explains {expl.sum():.0f}% variance"),
    ("🎭", f"{team}'s style", names[cl[team]].split(":")[0], names[cl[team]].split(": ")[1]),
    ("🏐", "Most possession", FEAT.possession.idxmax(), f"{FEAT.possession.max():.1f}% average"),
    ("⚡", "Most vertical", FEAT.verticality.idxmax(), f"{FEAT.verticality.max():.2f} forward share"),
    ("↔️", "Widest team", FEAT.wide_share.idxmax(), f"{FEAT.wide_share.max():.0f}% of passes from the wings"),
    ("👯", "Style twins", f"{pair[0]} & {pair[1]}", f"similarity {cosd.loc[pair]:.2f}"),
])
charts = []

# 1 style map
fig = go.Figure()
for j in range(k):
    m = cl.values == j
    fig.add_trace(go.Scatter(x=sc[m, 0], y=sc[m, 1], mode="markers+text", text=FEAT.index[m], textposition="top center", textfont=dict(size=10), name=f"Cluster {names[j]}",
                             marker=dict(size=[18 if t == team else 12 for t in FEAT.index[m]], color=CL_COL[j], line=dict(color="white", width=[3 if t == team else 1 for t in FEAT.index[m]])),
                             hovertemplate="%{text}<extra></extra>"))
style(fig, x=f"Style axis 1 ({expl[0]:.0f}% of variance)", y=f"Style axis 2 ({expl[1]:.0f}% of variance)")
fig.update_layout(legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=10)), margin=dict(t=64))
charts.append(("Style map of all 24 teams", "Teams close together play alike. Colours are automatically found clusters, named after their two most distinctive traits; the focus team has a thick outline.", fig))

# 2 radar
cats = [D.STYLE_SHORT[c_] for c_ in FEAT.columns]
fig = go.Figure([go.Scatterpolar(r=list(pct.loc[team]) + [pct.loc[team].iloc[0]], theta=cats + [cats[0]], fill="toself", name=team, line=dict(color=C["yellow"], width=3), fillcolor="rgba(255,194,26,.25)"),
                 go.Scatterpolar(r=[50] * (len(cats) + 1), theta=cats + [cats[0]], name="Tournament median", line=dict(color=C["sky"], dash="dash"))])
fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], gridcolor="rgba(11,26,82,.15)", tickfont=dict(size=9)), angularaxis=dict(tickfont=dict(size=9), gridcolor="rgba(11,26,82,.15)")))
style(fig).update_layout(margin=dict(l=60, r=60, t=50, b=30), polar=dict(domain=dict(x=[.16, .84], y=[.1, .9])))
charts.append((f"{team}: style radar (percentile rank)", "Each spoke is the team's percentile among the 24 teams (100 = highest). Fill beyond the dashed ring means above-median on that trait.", fig))

# 3 cluster heatmap
zz = zc.copy(); zz.index = [names[j] for j in zz.index]; zz.columns = [D.STYLE_SHORT[c_] for c_ in zz.columns]
fig = go.Figure(go.Heatmap(z=zz.values, x=zz.columns, y=zz.index, colorscale=DIV, zmid=0, zmin=-2, zmax=2, xgap=2, ygap=2, text=np.round(zz.values, 1), texttemplate="%{text}", textfont=dict(size=10),
                           colorbar=dict(title=dict(text="Z-score", side="right"), thickness=10), hovertemplate="%{y}<br>%{x}: %{z:.2f}σ<extra></extra>"))
style(fig, legend=False, xangle=-40).update_yaxes(autorange="reversed").update_layout(margin=dict(l=190, b=110))
charts.append(("What defines each cluster", "Green = the cluster is above the tournament average on that metric (in standard deviations), red = below. This is the 'recipe' of each style.", fig))

# 4 similar teams
sim = cosd.loc[team].sort_values(ascending=False).head(8).iloc[::-1]
fig = go.Figure(go.Bar(y=sim.index, x=sim.values, orientation="h", marker=dict(color=sim.values, colorscale=SEQ), text=[f"{v:.2f}" for v in sim.values], textposition="outside"))
style(fig, x="Style similarity (cosine, 1 = identical)", legend=False).update_xaxes(range=[min(sim.min() - .1, 0), 1.05])
charts.append((f"Who plays most like {team}?", "Cosine similarity of the 14 standardised style metrics - a quick scouting tool for finding comparable opponents.", fig))

# 5 possession vs xG
fig = go.Figure()
for j in range(k):
    m = cl.values == j
    fig.add_trace(go.Scatter(x=FEAT.possession[m], y=FEAT.xg_pm[m], mode="markers+text", text=FEAT.index[m], textposition="top center", textfont=dict(size=9), name=names[j], marker=dict(size=11, color=CL_COL[j], line=dict(color="white", width=1))))
style(fig, x="Ball possession (%)", y="xG created per match")
fig.update_layout(showlegend=False)
fig.add_annotation(xref="paper", yref="paper", x=.01, y=.99, text="Efficient without the ball", showarrow=False, font=dict(color=C["gold"], size=11), xanchor="left", yanchor="top")
fig.add_annotation(xref="paper", yref="paper", x=.99, y=.01, text="Possession without punch", showarrow=False, font=dict(color=C["gold"], size=11), xanchor="right", yanchor="bottom")
charts.append(("Dominant or dangerous?", "Colour = style cluster. Teams above the trend create more xG than their possession suggests; teams below keep the ball without hurting anyone.", fig))

# 6 length mix
lm = P.groupby(["team", "len_cat"]).size().unstack(fill_value=0)[["Short (<15)", "Medium (15-30)", "Long (30+)"]]
lm = lm.div(lm.sum(axis=1), axis=0).mul(100).sort_values("Long (30+)", ascending=False)
fig = go.Figure([go.Bar(x=lm.index, y=lm[c_], name=c_, marker_color=cc) for c_, cc in zip(lm.columns, [C["sky"], C["green"], C["red"]])])
fig.update_layout(barmode="stack")
style(fig, y="Share of passes (%)", xangle=-50)
charts.append(("Short, medium or long?", "Sorted by long-pass share. Red-heavy teams bypass midfield; blue-heavy teams build with short, patient passing.", fig))

# 7 width
w = FEAT.sort_values("wide_share", ascending=False)
fig = go.Figure([go.Bar(x=w.index, y=w.wide_share, name="Passes started in wide lanes (%)", marker_color=[C["yellow"] if t == team else C["violet"] for t in w.index]),
                 go.Scatter(x=w.index, y=w.cross_pm, name="Crosses per match (right axis)", yaxis="y2", mode="markers", marker=dict(color=C["orange"], size=9, symbol="diamond", line=dict(color="white", width=1)))])
style(fig, y="Wide-lane share of passes (%)", xangle=-50).update_layout(yaxis2=dict(overlaying="y", side="right", title="Crosses per match", showgrid=False))
charts.append(("Width of play", "Bars = how much of the passing starts on the left/right thirds; orange diamonds = crosses per match. Wide teams do not always cross - some combine on the flanks.", fig))

charts = [charts[i] for i in [0, 1, 4, 2, 5, 6, 3]]            # dense scatter charts get half-width cards
ui.render(charts, [([3, 2], 450), ([1, 1], 440), ([1, 1], 420), ([1], 380)], "style")
