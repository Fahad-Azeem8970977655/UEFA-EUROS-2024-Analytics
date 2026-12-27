import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, DIV, SEQ, style

T, P, PL = D.team_match(), D.passes(), D.players()
ui.header("🛡️", "Defence & Pressing", "Defensive workload, a pressing-intensity proxy, chances conceded, duels, goalkeepers and discipline.")
hi = st.selectbox("Highlight a team (yellow)", ["None"] + D.teams())
col = lambda idx: [C["yellow"] if t == hi else C["sky"] for t in idx]

opp_pass = T.set_index(["match_id", "team"])["Passes"].to_dict()
T = T.assign(opp_passes=[opp_pass.get((m, o), np.nan) for m, o in zip(T.match_id, T.opponent)])
T["def_actions"] = T["Tackles"] + T["Interceptions"] + T["Fouls committed"]
g = T.groupby("team")
tab = pd.DataFrame({
    "n": g["match_id"].nunique(), "tackles": g["Tackles"].mean(), "inter": g["Interceptions"].mean(), "clear": g["Clearances"].mean(), "blocks": g["Blocks"].mean(),
    "ga": g["ga"].sum(), "xga": g["xga"].sum(), "fouls": g["Fouls committed"].mean(), "yc": g["Yellow cards"].sum(), "rc": g["Red cards"].sum(),
    "ground": g["Ground duels won"].mean(), "aerial": g["Aerial duels won"].mean(),
})
tab["ppda"] = g["opp_passes"].sum() / g["def_actions"].sum()
tab["cards_pm"] = (tab.yc + tab.rc) / tab.n
conc = P.groupby("opponent").agg(box=("box_entry", "sum"), prog=("progressive", "sum"))
tab["box_allowed"] = conc.box / tab.n
tab["prog_allowed"] = conc.prog / tab.n
tab["gapm"] = tab.ga / tab.n
gk = PL[(PL.pos == "GK") & PL["Save percentage (%)"].notna()].copy()
da = tab[["tackles", "inter", "clear", "blocks"]].sum(axis=1)

ui.kpis([
    ("🧱", "Fewest conceded / match", tab.gapm.idxmin(), f"{tab.gapm.min():.2f} conceded/match"),
    ("🔥", "Most aggressive press (proxy)", tab.ppda.idxmin(), f"{tab.ppda.min():.1f} opp. passes/action"),
    ("🛡️", "Most defensive actions", da.idxmax(), f"{da.max():.0f} actions per match"),
    ("🧤", "Best save %", gk.sort_values("Save percentage (%)", ascending=False).iloc[0]["name"], f"{gk['Save percentage (%)'].max():.1f}% saved"),
    ("📦", "Hardest to break into", tab.box_allowed.idxmin(), f"{tab.box_allowed.min():.1f} box entries/match"),
    ("🟨", "Cards", int(tab.yc.sum() + tab.rc.sum()), f"{int(tab.rc.sum())} red • {tab.fouls.mean():.1f} fouls/match"),
])
charts = []

# 1 defensive actions
t = tab.assign(tot=da).sort_values("tot", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t[c_], name=n_, marker_color=cc) for c_, n_, cc in
                 (("tackles", "Tackles", C["sky"]), ("inter", "Interceptions", C["green"]), ("clear", "Clearances", C["orange"]), ("blocks", "Blocks", C["violet"]))])
fig.update_layout(barmode="stack")
style(fig, y="Defensive actions per match", xangle=-50)
charts.append(("Defensive workload", "Stack height = how many defensive actions a team made per match; the colours show the mix of tackles, interceptions, clearances and blocks.", fig))

# 2 pressing proxy
t = tab.sort_values("ppda")
fig = go.Figure(go.Bar(x=t.index, y=t.ppda, marker=dict(color=t.ppda, colorscale=[[0, "#FF4B3A"], [.5, "#FFC21A"], [1, "#2F6BFF"]], colorbar=dict(title=dict(text="Passes per action", side="right"), thickness=10, len=.8)),
                       hovertemplate="%{x}<br>%{y:.1f} opponent passes per tackle/interception/foul<extra></extra>"))
style(fig, y="Opponent passes allowed per defensive action", legend=False, xangle=-50)
charts.append(("Pressing-intensity proxy (PPDA-style)", "Lower = the team disrupts passing sooner (red bars press high). Built from opponent passes ÷ (tackles + interceptions + fouls), since pressure events are not in the data.", fig))

# 3 xGA vs GA
mx = max(tab.ga.max(), tab.xga.max()) + 1
fig = go.Figure([go.Scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(color=C["muted"], dash="dash"), name="Conceded = xGA", hoverinfo="skip"),
                 go.Scatter(x=tab.xga, y=tab.ga, mode="markers+text", text=tab.index, textposition="top center", textfont=dict(size=9), name="Teams",
                            marker=dict(size=11, color=tab.xga - tab.ga, colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="xGA − goals<br>conceded", side="right"), thickness=10, len=.8)),
                            hovertemplate="%{text}<br>xGA %{x:.1f} • conceded %{y}<extra></extra>")])
style(fig, x="Expected goals against (xGA)", y="Goals conceded")
charts.append(("Goals conceded vs expected", "Green (below the line) = conceded fewer than the chances faced: elite goalkeeping or luck. Red = leaked more than expected.", fig))

# 4 box protection
t = tab.sort_values("box_allowed")
fig = go.Figure([go.Bar(x=t.index, y=t.box_allowed, name="Box entries allowed", marker_color=col(t.index)),
                 go.Scatter(x=t.index, y=t.prog_allowed, name="Progressive passes allowed (right axis)", yaxis="y2", mode="markers", marker=dict(color=C["red"], size=8, symbol="diamond", line=dict(color="white", width=1)))])
style(fig, y="Opponent completed passes into the box (per match)", xangle=-50).update_layout(yaxis2=dict(overlaying="y", side="right", title="Progressive passes allowed", showgrid=False))
charts.append(("How well each team protected its box", "Bars = opposition passes into our box per match (lower is better); red diamonds show how often the opponent progressed the ball at all.", fig))

# 5 duels
t = tab.assign(d=tab.ground + tab.aerial).sort_values("d", ascending=False)
fig = go.Figure([go.Bar(x=t.index, y=t.ground, name="Ground duels won", marker_color=C["green"]), go.Bar(x=t.index, y=t.aerial, name="Aerial duels won", marker_color=C["cyan"])])
fig.update_layout(barmode="group")
style(fig, y="Duels won per match", xangle=-50)
charts.append(("Duels won: ground vs air", "Cyan = aerial duels won, green = ground duels won, per match. Compare the two to see where each team wins its physical battles.", fig))

# 6 goalkeepers
gk = gk[gk["Saves per 90"].notna() & gk["Goals prevented"].notna()]
fig = go.Figure(go.Scatter(x=gk["Save percentage (%)"], y=gk["Goals prevented"], mode="markers+text", text=gk["name"].str.split().str[-1], textposition="top center", textfont=dict(size=9),
                           marker=dict(size=8 + gk["Saves per 90"] * 3, color=gk["Goals prevented"], colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Goals prevented", side="right"), thickness=10, len=.8)),
                           customdata=gk[["name", "team", "Saves per 90"]], hovertemplate="%{customdata[0]} (%{customdata[1]})<br>save %{x:.1f}% • prevented %{y:.1f}<br>%{customdata[2]:.1f} saves/90<extra></extra>"))
fig.add_hline(y=0, line_color=C["muted"], line_dash="dash")
style(fig, x="Save percentage (%)", y="Goals prevented (xGOT − goals conceded)", legend=False)
charts.append(("Goalkeeper impact", "Above zero = saved more than an average keeper would have. Bubble size = saves per 90 minutes.", fig))

# 7 discipline
fig = go.Figure(go.Scatter(x=tab.fouls, y=tab.cards_pm, mode="markers+text", text=tab.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=9 + tab.rc * 7, color=[C["yellow"] if t_ == hi else C["red"] for t_ in tab.index], opacity=.85, line=dict(color="white", width=1)),
                           hovertemplate="%{text}<br>%{x:.1f} fouls • %{y:.2f} cards per match<extra></extra>"))
style(fig, x="Fouls committed per match", y="Cards per match (yellow + red)", legend=False)
charts.append(("Discipline map", "Bubble size = red cards. Teams above the general trend collected more cards for the number of fouls they committed.", fig))

charts = [charts[i] for i in [0, 1, 2, 5, 6, 3, 4]]            # dense scatter charts get half-width cards
ui.render(charts, [([1, 1], 440), ([1, 1], 440), ([1, 1], 440), ([1], 400)], "def")
