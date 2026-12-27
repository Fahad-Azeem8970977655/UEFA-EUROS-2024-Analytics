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

P, F = D.passes(), D.fixtures().set_index("match_id")
ui.header("🕸️", "Team Pass Networks", "Who connects with whom: average positions, passing partnerships, hubs, lanes and tempo.")

f1, f2, f3 = st.columns([1, 2, 1.4])
team = f1.selectbox("Team", D.teams(), index=D.teams().index("Germany") if "Germany" in D.teams() else 0)
pt_all = P[P.team == team]
mf = F[F.index.isin(pt_all["match_id"].unique())].sort_values("date")
ml = {m: f"{r.label} • {r.stage.replace('Group Stage', 'Group')}" for m, r in mf.iterrows()}
match = f2.selectbox("Match", ["All matches"] + list(ml), format_func=lambda m: m if m == "All matches" else ml[m])
edge_min = f3.slider("Show links with at least N passes", 1, 30, 8 if match == "All matches" else 3)
pt = pt_all if match == "All matches" else pt_all[pt_all.match_id == match]
nm = pt.match_id.nunique()

comp = pt[pt.done & pt.receiver.notna()]
made = pt.groupby("passer").size()
recv = comp.groupby("receiver").size()
nodes = made[made >= (30 if match == "All matches" else 12)].sort_values(ascending=False).head(15).index
pos = pt[pt.passer.isin(nodes)].groupby("passer").agg(x=("x", "mean"), y=("y", "mean"), n=("x", "size"))
pairs = comp[comp.passer.isin(nodes) & comp.receiver.isin(nodes)].copy()
pairs["a"], pairs["b"] = np.where(pairs.passer < pairs.receiver, pairs.passer, pairs.receiver), np.where(pairs.passer < pairs.receiver, pairs.receiver, pairs.passer)
edges = pairs.groupby(["a", "b"]).size().reset_index(name="n").sort_values("n", ascending=False)
top_pair = edges.iloc[0] if len(edges) else None
hub = (made.add(recv, fill_value=0)).sort_values(ascending=False)

ui.kpis([
    ("➡️", "Passes / match", f"{len(pt) / nm:.0f}", f"{pt.done.mean() * 100:.1f}% completed"),
    ("📏", "Avg pass length", f"{pt.length.mean():.1f}", "pitch units"),
    ("🚀", "Progressive / match", f"{pt.progressive.sum() / nm:.0f}", "≥25% closer to goal"),
    ("📦", "Box entries / match", f"{pt.box_entry.sum() / nm:.1f}", "completed passes"),
    ("🤝", "Strongest link", f"{top_pair.a.split()[-1]} ↔ {top_pair.b.split()[-1]}" if top_pair is not None else "—", f"{int(top_pair.n)} completed passes" if top_pair is not None else ""),
    ("🧲", "Main hub", hub.index[0] if len(hub) else "—", f"{int(hub.iloc[0])} passes made + received" if len(hub) else ""),
])

charts = []
sur = lambda n: n.split()[-1]

# 1 network
fig = pitch()
if len(pos):
    ev = edges[edges.n >= edge_min].head(45)
    mx = ev.n.max() if len(ev) else 1
    for r in ev.itertuples():
        a, b = pos.loc[r.a], pos.loc[r.b]
        fig.add_trace(go.Scatter(x=[a.x, b.x], y=[a.y, b.y], mode="lines", line=dict(width=1 + 7 * r.n / mx, color=f"rgba(255,194,26,{0.25 + 0.6 * r.n / mx:.2f})"),
                                 hovertemplate=f"{r.a} ↔ {r.b}<br>{r.n} completed passes<extra></extra>", showlegend=False))
    fig.add_trace(go.Scatter(x=pos.x, y=pos.y, mode="markers+text", text=[sur(i) for i in pos.index], textposition="top center", textfont=dict(size=11, color="white"),
                             marker=dict(size=14 + 28 * pos.n / pos.n.max(), color=pos.x, colorscale=[[0, "#4DA3FF"], [.5, "#16C47F"], [1, "#FF4B3A"]], cmin=20, cmax=95,
                                         line=dict(color="white", width=1.5), colorbar=dict(title=dict(text="Avg. pass origin<br>(own goal → attack)", side="right"), thickness=10, len=.6)),
                             customdata=pos.n, hovertemplate="%{text}<br>%{customdata} passes<extra></extra>", showlegend=False))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append((f"{team}: pass network", "Node = average place a player passes from (size = passes made, colour = depth); line width = completed passes between the pair.", fig))

# 2 matrix
top12 = list(made.sort_values(ascending=False).head(12).index)
mat = comp[comp.passer.isin(top12) & comp.receiver.isin(top12)].pivot_table(index="passer", columns="receiver", values="done", aggfunc="size", fill_value=0).reindex(index=top12, columns=top12).fillna(0)
fig = go.Figure(go.Heatmap(z=mat.values, x=[sur(c) for c in mat.columns], y=[sur(r) for r in mat.index], colorscale=SEQ, xgap=2, ygap=2,
                           text=np.where(mat.values > 0, mat.values.astype(int).astype(str), ""), texttemplate="%{text}", textfont=dict(size=10),
                           colorbar=dict(title=dict(text="Passes", side="right"), thickness=10), hovertemplate="%{y} → %{x}: %{z}<extra></extra>"))
style(fig, x="Receiver", y="Passer", legend=False, xangle=-45).update_yaxes(autorange="reversed")
charts.append(("Passer → receiver matrix", "Read across a row to see where each player sends the ball; hot cells are the team's favourite connections.", fig))

# 3 zone share
Z = pitch()
xb, yb = [40, 80], [26.67, 53.33]
xi, yi = np.digitize(pt.x, xb), np.digitize(pt.y, yb)
share = np.zeros((3, 3))
for i in range(3):
    for j in range(3):
        share[j, i] = ((xi == i) & (yi == j)).sum() / len(pt) * 100
Z.add_trace(go.Heatmap(x=[20, 60, 100], y=[13.3, 40, 66.7], z=share, text=[[f"{v:.0f}%" for v in row] for row in share], texttemplate="%{text}", textfont=dict(size=15, color="white"),
                       colorscale=SEQ, opacity=.82, xgap=4, ygap=4, colorbar=dict(title=dict(text="% of passes", side="right"), thickness=10, len=.7), hovertemplate="%{z:.1f}% of passes<extra></extra>"))
style(Z, legend=False).update_layout(margin=dict(l=4, r=4, t=10, b=26))
charts.append(("Where the team builds", "Share of all passes started in each of nine zones - shows whether the team builds through the middle, the wings, or launches from deep.", Z))

# 4 hubs
hb = pd.DataFrame({"made": made, "recv": recv}).fillna(0)
hb = hb[hb.made >= (30 if match == "All matches" else 12)]
hb["prog"] = pt.groupby("passer")["progressive"].sum().reindex(hb.index).fillna(0)
mxv = max(hb.made.max(), hb.recv.max()) * 1.08 if len(hb) else 10
fig = go.Figure()
fig.add_trace(go.Scatter(x=[0, mxv], y=[0, mxv], mode="lines", line=dict(color=C["muted"], dash="dash"), name="Made = received", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=hb.recv, y=hb.made, mode="markers+text", text=[sur(i) for i in hb.index], textposition="top center", textfont=dict(size=10), name="Players",
                         marker=dict(size=10 + 3 * np.sqrt(hb.prog), color=hb.prog, colorscale=SEQ, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Progressive<br>passes", side="right"), thickness=10, len=.7)),
                         hovertemplate="%{text}<br>received %{x:.0f} • made %{y:.0f}<extra></extra>"))
style(fig, x="Completed passes received", y="Passes made")
charts.append(("Distributors vs targets", "Above the dashed line = distributes more than he receives (playmaker/centre-back); below = target or finisher. Bubble = progressive passes.", fig))

# 5 height
h = pt.groupby("height").agg(n=("done", "size"), acc=("done", "mean")).reset_index().sort_values("n", ascending=False)
fig = go.Figure()
fig.add_trace(go.Bar(x=h["height"], y=h["n"], name="Passes", marker_color=[C["sky"], C["violet"], C["orange"]][: len(h)], text=h["n"], textposition="inside", insidetextanchor="end", textfont=dict(color=C["ink"], size=12)))
fig.add_trace(go.Scatter(x=h["height"], y=h["acc"] * 100, name="Completion % (right axis)", yaxis="y2", mode="lines+markers+text", text=[f"{a * 100:.0f}%" for a in h["acc"]], textposition="top center",
                         line=dict(color=C["yellow"], width=3)))
style(fig, x="Pass height", y="Number of passes").update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 115], title="Completion %", showgrid=False))
fig.update_layout(yaxis=dict(range=[0, h["n"].max() * 1.25]))
charts.append(("Pass height and completion", "Ground passes are safest; the yellow line shows how much completion drops when the ball is played in the air.", fig))

# 6 lane preference
def lane(df):
    return df[df.progressive].lane_end.value_counts(normalize=True).reindex(["Left", "Centre", "Right"]).fillna(0) * 100
fig = go.Figure([go.Bar(x=["Left", "Centre", "Right"], y=lane(pt).values, name=team, marker_color=C["yellow"], text=[f"{v:.0f}%" for v in lane(pt).values], textposition="outside"),
                 go.Bar(x=["Left", "Centre", "Right"], y=lane(P).values, name="All teams", marker_color=C["sky"], text=[f"{v:.0f}%" for v in lane(P).values], textposition="outside")])
fig.update_layout(barmode="group")
style(fig, x="Lane where progressive passes end", y="Share of progressive passes (%)").update_yaxes(range=[0, 70])
charts.append(("Preferred lane to progress", "Compares where this team's progressive passes land with the tournament average - a strong left or right bias shows a favoured attacking side.", fig))

# 7 tempo
def tempo(df, divisor):
    b = pd.cut(df.minute.clip(0, 89), list(range(-1, 90, 5)) + [90], labels=False)
    return (df.groupby(b).size() / divisor).reindex(range(18)).fillna(0)
tt = P.groupby("team")["match_id"].nunique().sum()
x5 = [f"{i * 5}-{i * 5 + 5}" for i in range(18)]
fig = go.Figure([go.Scatter(x=x5, y=tempo(pt, nm).values, mode="lines+markers", name=team, line=dict(color=C["yellow"], width=3)),
                 go.Scatter(x=x5, y=tempo(P, tt).values, mode="lines", name="Average team", line=dict(color=C["sky"], width=2, dash="dash"))])
style(fig, x="Minute window", y="Passes per 5 minutes (per match)", xangle=-60)
charts.append(("Passing tempo through the game", "Passes per five minutes vs the average team: peaks mean spells of control, dips show stoppages or slower phases.", fig))

ui.render(charts, [([3, 2], 460), ([1, 1], 400), ([1, 1, 1], 400)], "net")
