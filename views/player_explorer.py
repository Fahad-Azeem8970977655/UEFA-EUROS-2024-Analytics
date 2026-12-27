import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import pitch
from lib.theme import C, DIV, OUTCOME, SEQ, style

R = D.raw()
iv = lambda x: int(x) if pd.notna(x) else 0
PL, S0 = D.players(), D.shots()
L, CAR, TR = R["FotMob_Player_Stats_Long"], R["Profile_Career"], R["Profile_Traits"]
ui.header("⭐", "Player Explorer", "One player in seven lenses: percentile radar, rating form, shot map, role index, traits, match-by-match stats and career.")

STATS = {
    "FWD": ["Goals per 90", "xG per 90", "Shots per 90", "Shots on target per 90", "xA per 90", "Successful dribbles per 90", "Accurate passes per 90", "Defensive contributions per 90"],
    "MID": ["Accurate passes per 90", "xA per 90", "Defensive contributions per 90", "Tackles per 90", "Interceptions per 90", "Successful dribbles per 90", "Recoveries per 90", "Shots per 90"],
    "DEF": ["Tackles per 90", "Interceptions per 90", "Clearances per 90", "Blocks per 90", "Recoveries per 90", "Accurate passes per 90", "Accurate long balls per 90", "Defensive contributions per 90"],
    "GK": ["Saves per 90", "Save percentage (%)", "Goals prevented", "Goals conceded per 90", "Clean sheets", "Accurate passes per 90", "Accurate long balls per 90"],
}
LOWER_BETTER = {"Goals conceded per 90"}

f1, f2 = st.columns([1, 2])
team = f1.selectbox("Team", D.teams(), index=D.teams().index("Spain"))
pt = PL[(PL.team == team)].copy()
pt = pt.sort_values("euro_minutes", ascending=False)
lab_ = {r.player_id: f"{r.name}  •  {r.main_position}  •  {iv(r.euro_minutes)} min" for r in pt.itertuples()}
player = f2.selectbox("Player", list(lab_), format_func=lambda i: lab_[i])
p = PL[PL.player_id == player].iloc[0]
pos = p["pos"]
peers = PL[(PL.pos == pos) & (PL["Minutes played"].fillna(0) >= 180)]
mv = p["market_value_eur"]

ui.kpis([
    ("⭐", "FotMob rating", f"{p['euro_rating']:.2f}" if pd.notna(p["euro_rating"]) else "—", f"{p['main_position_short'] if isinstance(p['main_position_short'], str) else p['main_position']} • {p['team']}"),
    ("⚽", "Goals", int(p["euro_goals"]) if pd.notna(p["euro_goals"]) else 0, f"xG {p['Expected goals (xG)']:.1f}" if pd.notna(p["Expected goals (xG)"]) else "xG n/a"),
    ("🅰️", "Assists", int(p["euro_assists"]) if pd.notna(p["euro_assists"]) else 0, f"xA {p['Expected assists (xA)']:.1f}" if pd.notna(p["Expected assists (xA)"]) else "xA n/a"),
    ("⏱️", "Minutes", int(p["euro_minutes"]) if pd.notna(p["euro_minutes"]) else 0, f"{iv(p['euro_matches'])} matches • {iv(p['euro_started'])} starts"),
    ("💶", "Market value", f"€{mv / 1e6:.0f}m" if pd.notna(mv) else "—", f"{p['club']}"),
    ("🎂", "Age / height", f"{int(p['age']) if pd.notna(p['age']) else '—'} • {int(p['height_cm']) if pd.notna(p['height_cm']) else '—'} cm", f"{p['preferred_foot']} footed" if isinstance(p["preferred_foot"], str) else ""),
])
charts = []
stats = [s for s in STATS[pos] if s in PL.columns]

# 1 radar
pc, vals = [], []
for s_ in stats:
    v = p[s_]
    pr = peers[s_].dropna()
    if pd.isna(v) or len(pr) == 0:
        pc.append(0); vals.append("n/a"); continue
    q = (pr <= v).mean() * 100
    pc.append(100 - q + 100 / len(pr) if s_ in LOWER_BETTER else q); vals.append(f"{v:.2f}")
lab = [D.short_stat(s_) for s_ in stats]
fig = go.Figure([go.Scatterpolar(r=pc + pc[:1], theta=lab + lab[:1], fill="toself", name=p["name"], line=dict(color=C["yellow"], width=3), fillcolor="rgba(255,194,26,.28)", text=vals + vals[:1], hovertemplate="%{theta}: %{text}<br>percentile %{r:.0f}<extra></extra>"),
                 go.Scatterpolar(r=[50] * (len(lab) + 1), theta=lab + lab[:1], name="Position median", line=dict(color=C["sky"], dash="dash"))])
fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], gridcolor="rgba(11,26,82,.15)", tickfont=dict(size=9)), angularaxis=dict(tickfont=dict(size=10), gridcolor="rgba(11,26,82,.15)")))
style(fig).update_layout(margin=dict(l=60, r=60, t=50, b=30), polar=dict(domain=dict(x=[.16, .84], y=[.1, .9])))
charts.append((f"Percentile radar vs {len(peers)} {pos} peers", f"Compared with all {pos}s who played 180+ minutes (100 = best). 'n/a' stats were not ranked for this player.", fig))

# 2 rating by match
rt = L[(L.player_id == player) & (L.stat == "FotMob rating")].copy()
rt["opp"] = np.where(rt.team == rt.home, rt.away, rt.home)
rt = rt.sort_values("date")
lbl = [f"vs {o}" for o in rt.opp]
fig = go.Figure(go.Bar(x=lbl, y=rt.value, marker_color=[C["green"] if v >= 7 else (C["yellow"] if v >= 6 else C["red"]) for v in rt.value], text=rt.value.round(1), textposition="outside"))
if len(rt):
    fig.add_hline(y=rt.value.mean(), line_dash="dash", line_color=C["muted"], annotation_text=f"avg {rt.value.mean():.2f}", annotation_font_color=C["muted"])
style(fig, y="FotMob rating", legend=False, xangle=-30).update_yaxes(range=[4, 10])
charts.append(("Rating by match", "Green ≥ 7.0, yellow 6.0-7.0, red < 6.0 (matches in date order, opponent shown). Consistency matters as much as the peak.", fig))

# 3 shot map
sp = S0[S0.player == p["name"]]
fig = pitch(half=True)
for r_, colr in OUTCOME.items():
    d = sp[sp.res == r_]
    if len(d):
        fig.add_trace(go.Scatter(x=d.px, y=d.py, mode="markers", name=f"{r_} ({len(d)})", marker=dict(size=9 + d.xg * 40, color=colr, symbol="star" if r_ == "Goal" else "circle", opacity=.9, line=dict(color="white", width=1)),
                                 customdata=np.stack([d.minute, d.xg, d.opponent], axis=1), hovertemplate="vs %{customdata[2]} • min %{customdata[0]}<br>xG %{customdata[1]:.2f}<extra></extra>"))
if sp.empty:
    fig.add_annotation(x=95, y=40, text="No shots recorded", showarrow=False, font=dict(color="white", size=14))
style(fig, legend=not sp.empty).update_layout(margin=dict(l=4, r=4, t=48 if len(sp) else 10, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
charts.append(("Shot map", f"{len(sp)} shots, {int(sp.goal.sum()) if len(sp) else 0} goals, {sp.xg.sum():.1f} xG. Marker size = xG; stars are goals.", fig))

# 4 role index
idx = []
for s_ in stats:
    m = peers[s_].mean()
    idx.append(p[s_] / m if pd.notna(p[s_]) and m and m != 0 else np.nan)
ix = pd.Series(idx, index=lab).dropna()
fig = go.Figure(go.Bar(y=ix.index, x=ix.values, orientation="h", marker_color=[C["green"] if v >= 1 else C["red"] for v in ix.values], text=[f"{v:.1f}×" for v in ix.values], textposition="outside"))
fig.add_vline(x=1, line_dash="dash", line_color=C["ink"])
style(fig, x="Player ÷ position average (1.0 = average)", legend=False).update_layout(margin=dict(l=170)).update_xaxes(range=[0, max(2, (ix.max() if len(ix) else 1) * 1.2)])
charts.append(("Role index vs position average", "Bars longer than the white line = above the average for this position. Shows what the player does MORE of than his peers.", fig))

# 5 traits
tr = TR[TR.player_id == player]
fig = go.Figure(go.Bar(y=tr.trait, x=tr.value_0_to_1 * 100, orientation="h", marker=dict(color=tr.value_0_to_1, colorscale=SEQ, cmin=0, cmax=1), text=[f"{v * 100:.0f}" for v in tr.value_0_to_1], textposition="outside"))
style(fig, x="Score vs similar players (0-100)", legend=False).update_xaxes(range=[0, 110]).update_layout(margin=dict(l=150)).update_yaxes(autorange="reversed")
cmp_ = tr.compared_with.iloc[0] if len(tr) else "no trait data"
charts.append(("Player traits", f"FotMob's trait scores ({cmp_.lower() if isinstance(cmp_, str) else ''}) - 50 is typical, 80+ is elite in that skill.", fig))

# 6 match-by-match heatmap
rows = ["Touches", "Accurate passes", "Passes into final third", "Chances created", "Touches in opposition box", "Tackles", "Interceptions", "Recoveries", "Duels won", "Defensive actions"]
hm = L[(L.player_id == player) & L.stat.isin(rows)].copy()
hm["opp"] = np.where(hm.team == hm.home, "vs " + hm.away, "vs " + hm.home)
pv = hm.pivot_table(index="stat", columns=["date", "opp"], values="value", aggfunc="first").reindex([r_ for r_ in rows if r_ in hm.stat.unique()])
if pv.shape[1]:
    z = pv.sub(pv.mean(axis=1), axis=0).div(pv.std(axis=1).replace(0, 1), axis=0).fillna(0)
    fig = go.Figure(go.Heatmap(z=z.values, x=[c[1] for c in pv.columns], y=pv.index, text=pv.round(0).fillna("").astype(object).values, texttemplate="%{text}", colorscale=DIV, zmid=0, xgap=2, ygap=2,
                               colorbar=dict(title=dict(text="vs own avg", side="right"), thickness=10), hovertemplate="%{y} %{x}: %{text}<extra></extra>"))
else:
    fig = go.Figure()
style(fig, legend=False, xangle=-30).update_yaxes(autorange="reversed")
charts.append(("Match-by-match output", "Numbers are raw counts; colour compares each match with the player's own average (green = above, red = below) - spot his best and quietest games.", fig))

# 7 career
cr = CAR[(CAR.player_id == player) & (CAR.level == "senior")].groupby("team").agg(app=("appearances", "sum"), goals=("goals", "sum")).sort_values("app", ascending=False).head(8).iloc[::-1]
fig = go.Figure([go.Bar(y=cr.index, x=cr.app, orientation="h", name="Appearances", marker_color=C["sky"], text=cr.app.astype(int), textposition="outside"),
                 go.Scatter(y=cr.index, x=cr.goals, mode="markers", name="Goals", marker=dict(color=C["yellow"], size=11, symbol="star", line=dict(color="white", width=1)))])
style(fig, x="Senior appearances / goals").update_layout(margin=dict(l=170)).update_xaxes(range=[0, max(cr.app.max() * 1.2, 5) if len(cr) else 5])
charts.append(("Club career (senior)", "Clubs with the most appearances; yellow stars = goals scored for each. Shows where the player built his career.", fig))

ui.render(charts, [([1, 1], 430), ([1, 1], 430), ([1, 1, 1], 430)], "pe")
