import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, DIV, SEQ, style

T, P, S, X = D.team_match(), D.passes(), D.shots(), D.xpts()
ui.header("💡", "Insights Lab", "Seven original analyses built from the data: luck tables, fatigue curves, set-piece reliance, finishing decomposition and more.")

# ------------- shared tables
xp = X.groupby("team").agg(xpts=("xpts", "sum"), pts=("pts", "sum"), n=("match_id", "count")).reset_index()
xp["luck"] = xp.pts - xp.xpts
tt = T.groupby("team").agg(xg=("xg", "sum"), xga=("xga", "sum"), gf=("gf", "sum"), xgot=("xG on target (xGOT)", "sum"), op=("xG open play", "sum"), sp=("xG set play", "sum"),
                           poss=("Ball possession", "mean"), n=("match_id", "nunique")).reset_index()
tt["sp_share"] = tt.sp / (tt.op + tt.sp) * 100
tt["place"] = tt.xgot - tt.xg
tt["finish"] = tt.gf - tt.xgot
fb = S[S.situation == "FastBreak"].groupby("team").agg(n=("xg", "size"), xg=("xg", "sum"), goals=("goal", "sum")).reset_index()
fb["xgps"] = fb.xg / fb.n
fb = fb.merge(tt[["team", "n"]].rename(columns={"n": "matches"}), on="team")
fb["pm"] = fb.n / fb.matches
acc = P.groupby("minute_bin")["done"].mean() * 100
tt["share"] = tt.xg / (tt.xg + tt.xga) * 100
tt["purpose"] = tt.share - tt.poss
first, last = acc.get("0-15", np.nan), acc.get("75-90", np.nan)

ui.kpis([
    ("🍀", "Luckiest team", xp.sort_values("luck").iloc[-1]["team"], f"{xp.luck.max():+.1f} pts vs expected"),
    ("😖", "Unluckiest team", xp.sort_values("luck").iloc[0]["team"], f"{xp.luck.min():+.1f} pts vs expected"),
    ("🎯", "Most set-piece reliant", tt.sort_values("sp_share").iloc[-1]["team"], f"{tt.sp_share.max():.0f}% of xG from set plays"),
    ("😮‍💨", "Pass accuracy fade", f"{last - first:+.1f} pts", f"75-90' vs 0-15': {last:.1f} v {first:.1f}%"),
    ("⚡", "Best on the break", fb.sort_values("xg").iloc[-1]["team"], f"{fb.xg.max():.1f} xG from fast breaks"),
    ("🎭", "Possession without purpose", tt.sort_values("purpose").iloc[0]["team"], f"xG share {tt.sort_values('purpose').iloc[0]['purpose']:+.0f} pts vs ball share"),
])
charts = []

# 1 luck table
x = xp.sort_values("luck")
fig = go.Figure(go.Bar(y=x.team, x=x.luck, orientation="h", marker_color=[C["green"] if v > 0 else C["red"] for v in x.luck], text=[f"{v:+.1f}" for v in x.luck], textposition="outside",
                       customdata=np.stack([x.pts, x.xpts.round(1)], axis=1), hovertemplate="%{y}<br>actual %{customdata[0]} pts • expected %{customdata[1]} pts<extra></extra>"))
fig.add_vline(x=0, line_color=C["ink"])
style(fig, x="Actual points − expected points (xPts)", legend=False).update_layout(margin=dict(l=100)).update_yaxes(tickfont=dict(size=9)).update_xaxes(range=[x.luck.min() - 1.5, x.luck.max() + 1.5])
charts.append(("The luck table: points vs expected points", "xPts = points each team 'earned' from the chances in every match (Poisson on both teams' xG). Green outperformed their performances; red were unlucky.", fig))

# 2 fatigue curve
order = ["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]
pg = P.groupby("minute_bin").agg(acc=("done", "mean"), prog=("progressive", "mean"), n=("done", "size")).reindex(order)
fig = go.Figure([go.Scatter(x=order, y=pg.acc * 100, name="Pass accuracy % (left axis)", mode="lines+markers", line=dict(color=C["yellow"], width=3)),
                 go.Scatter(x=order, y=pg.prog * 100, name="Progressive pass % (right axis)", yaxis="y2", mode="lines+markers", line=dict(color=C["cyan"], width=3, dash="dash"))])
style(fig, x="Match minute", y="Pass accuracy (%)").update_layout(yaxis2=dict(overlaying="y", side="right", title="Progressive passes (% of passes)", showgrid=False))
charts.append(("Does fatigue show in the passing?", f"Accuracy goes from {first:.1f}% in the first 15 minutes to {last:.1f}% at 75-90; the share of progressive passes goes from {pg.prog.iloc[0] * 100:.1f}% to {pg.prog.iloc[5] * 100:.1f}%.", fig))

# 3 set-piece reliance
t = tt.sort_values("sp_share", ascending=False)
fig = go.Figure([go.Bar(x=t.team, y=t.op / t.n, name="xG per match from open play", marker_color=C["sky"]), go.Bar(x=t.team, y=t.sp / t.n, name="xG per match from set plays", marker_color=C["orange"])])
fig.add_trace(go.Scatter(x=t.team, y=t.sp_share, name="Set-play share % (right axis)", yaxis="y2", mode="markers", marker=dict(color=C["yellow"], size=9, symbol="diamond", line=dict(color="white", width=1))))
fig.update_layout(barmode="stack")
style(fig, y="xG per match", xangle=-50).update_layout(yaxis2=dict(overlaying="y", side="right", title="Set-play share of xG (%)", showgrid=False, range=[0, 100]))
charts.append(("How much of each team's xG comes from set plays", "Sorted by reliance on set plays (yellow diamonds, right axis): teams on the left get the biggest share of their xG from dead balls, teams on the right create mostly from open play.", fig))

# 4 finishing decomposition
fig = go.Figure(go.Scatter(x=tt.place, y=tt.finish, mode="markers+text", text=tt.team, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=12, color=tt.place + tt.finish, colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Goals − xG", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>placement gain %{x:+.1f}<br>finishing beyond placement %{y:+.1f}<extra></extra>"))
fig.add_vline(x=0, line_color=C["muted"], line_dash="dash"); fig.add_hline(y=0, line_color=C["muted"], line_dash="dash")
style(fig, x="Shot placement gain (xGOT − xG): did they pick good spots?", y="Finishing beyond placement (goals − xGOT)", legend=False)
fig.add_annotation(xref="paper", yref="paper", x=.99, y=.99, text="Great placement & finishing", showarrow=False, font=dict(color=C["green"], size=11), xanchor="right", yanchor="top")
fig.add_annotation(xref="paper", yref="paper", x=.01, y=.01, text="Poor on both", showarrow=False, font=dict(color=C["red"], size=11), xanchor="left", yanchor="bottom")
charts.append(("Why teams over/under-perform xG", "Splits goals − xG into two skills: where shots are placed (x) and what happens after (y). Top-right teams do both well; top-left are lucky beyond placement.", fig))

# 5 fast breaks
fig = go.Figure(go.Scatter(x=fb.pm, y=fb.xgps, mode="markers+text", text=fb.team, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=10 + fb.goals * 9, color=fb.xg, colorscale=SEQ, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Fast-break xG", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>%{x:.2f} fast-break shots/match • %{y:.2f} xG per shot<extra></extra>"))
style(fig, x="Fast-break shots per match", y="Average xG of a fast-break shot", legend=False)
charts.append(("Counter-attack threat", "Bubble size = goals scored from fast breaks, colour = total fast-break xG. Top-right teams counter often AND create high-quality chances.", fig))

# 6 risk heatmap
ang = np.degrees(P["angle"].values)
dbins = [-22.5, 22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5]
a2 = np.where(ang < -22.5, ang + 360, ang)
dnames = ["Forward", "Forward-right", "Right", "Back-right", "Back", "Back-left", "Left", "Forward-left"]
df = pd.DataFrame({"dir": pd.cut(a2, dbins, labels=dnames), "len": pd.cut(P["length"].values, [0, 10, 20, 30, 40, 200], labels=["0-10", "10-20", "20-30", "30-40", "40+"]), "done": P["done"].values})
hm = df.groupby(["dir", "len"], observed=False)["done"].agg(["mean", "size"]).reset_index()
z = hm.pivot(index="dir", columns="len", values="mean").reindex(dnames) * 100
nn = hm.pivot(index="dir", columns="len", values="size").reindex(dnames)
z = z.where(nn >= 100)                                   # hide cells with fewer than 100 passes (too noisy)
fig = go.Figure(go.Heatmap(z=z.values, x=z.columns.astype(str), y=z.index, colorscale=[[0, "#FF4B3A"], [.5, "#FFC21A"], [1, "#16C47F"]], zmin=30, zmax=100, xgap=3, ygap=3,
                           text=np.round(z.values, 0).astype("float64"), texttemplate="%{text:.0f}%", customdata=nn.values, colorbar=dict(title=dict(text="Completion %", side="right"), thickness=10),
                           hovertemplate="%{y}, %{x} units<br>completion %{z:.0f}% of %{customdata:,} passes<extra></extra>"))
style(fig, x="Pass length (pitch units ≈ yards)", y="Direction of the pass", legend=False).update_yaxes(autorange="reversed")
zz = z.stack().dropna()
charts.append(("The risk map of passing", f"Completion rate by direction and length across {len(P):,} passes (cells with 100+ passes only): from {zz.min():.0f}% ({zz.idxmin()[0].lower()}, {zz.idxmin()[1]} units) up to {zz.max():.0f}% ({zz.idxmax()[0].lower()}, {zz.idxmax()[1]} units).", fig))

# 7 possession without purpose
t = tt.sort_values("purpose")
fig = go.Figure(go.Bar(y=t.team, x=t.purpose, orientation="h", marker_color=[C["green"] if v > 0 else C["red"] for v in t.purpose], text=[f"{v:+.0f}" for v in t.purpose], textposition="outside",
                       customdata=np.stack([t.share, t.poss], axis=1), hovertemplate="%{y}<br>xG share %{customdata[0]:.0f}% • possession %{customdata[1]:.0f}%<extra></extra>"))
fig.add_vline(x=0, line_color=C["ink"])
style(fig, x="xG share − possession share (percentage points)", legend=False).update_layout(margin=dict(l=100)).update_yaxes(tickfont=dict(size=9)).update_xaxes(range=[t.purpose.min() - 4, t.purpose.max() + 4])
charts.append(("Possession without purpose index", "Green = created a bigger share of the chances than of the ball (efficient). Red = held the ball but got outplayed on chance quality.", fig))

charts = [charts[0], charts[6], charts[1], charts[2], charts[3], charts[4], charts[5]]      # the two tall bar charts share row 1
charts = [charts[i] for i in [0, 1, 4, 5, 3, 2, 6]]
ui.render(charts, [([1, 1], 580), ([1, 1], 470), ([2, 1, 1], 430)], "lab")
