import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, POS_COL, SEQ, style

SQ = D.squads()
SQ = SQ[SQ.pos.notna()].copy()
SQ["value_m"] = SQ["market_value_eur"] / 1e6
ui.header("👥", "Squads & Demographics", "Age, value, height, preferred foot, club supply and how much each coach rotated the squad.")
pos_sel = st.multiselect("Positions included", ["GK", "DEF", "MID", "FWD"], default=["GK", "DEF", "MID", "FWD"])
S = SQ[SQ.pos.isin(pos_sel)]
if S.empty:
    st.warning("Select at least one position.")
    st.stop()
g = S.groupby("team")
tab = pd.DataFrame({"age": g["age"].mean(), "value": g["value_m"].sum(), "n": g.size(), "height": g["height_cm"].mean()})
SQ["min"] = SQ["minutes_played"].fillna(0)
top11 = SQ.groupby("team")["min"].apply(lambda s: s.sort_values(ascending=False).head(11).sum() / max(s.sum(), 1) * 100)
mvp = S.sort_values("value_m", ascending=False).iloc[0]
club = S["club"].value_counts()

ui.kpis([
    ("🧓", "Oldest squad", tab.age.idxmax(), f"{tab.age.max():.1f} years on average"),
    ("🧒", "Youngest squad", tab.age.idxmin(), f"{tab.age.min():.1f} years on average"),
    ("💶", "Most valuable squad", tab.value.idxmax(), f"€{tab.value.max():,.0f}m"),
    ("💎", "Most valuable player", mvp["name"], f"€{mvp['value_m']:.0f}m • {mvp['team']}"),
    ("🏢", "Biggest club supplier", club.index[0], f"{club.iloc[0]} players at the tournament"),
    ("📏", "Tallest squad", tab.height.idxmax(), f"{tab.height.max():.1f} cm on average"),
    ("🔁", "Most rotated team", top11.idxmin(), f"top 11 played {top11.min():.0f}% of minutes"),
])
charts = []

# 1 age vs value
fig = go.Figure(go.Scatter(x=tab.age, y=tab.value, mode="markers+text", text=tab.index, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=10 + tab.n * 0.5, color=tab.value, colorscale=SEQ, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Value €m", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>avg age %{x:.1f}<br>squad value €%{y:,.0f}m<extra></extra>"))
fig.add_vline(x=tab.age.mean(), line_dash="dash", line_color=C["muted"])
style(fig, x="Average age (years)", y="Total squad market value (€ million)", legend=False)
charts.append(("Age vs squad value", "Young & valuable (top-left) vs experienced & cheaper (bottom-right). Dashed line = tournament average age.", fig))

# 2 age by position
fig = go.Figure()
for ps in ("GK", "DEF", "MID", "FWD"):
    d = S[S.pos == ps]
    if len(d):
        fig.add_trace(go.Violin(y=d.age, name=ps, box_visible=True, meanline_visible=True, line_color=POS_COL[ps], fillcolor=POS_COL[ps], opacity=.55, points=False))
style(fig, x="Position group", y="Age (years)").update_layout(violinmode="group")
med_ = S.groupby("pos")["age"].median()
charts.append(("Age distribution by position", f"{med_.idxmax()} are the oldest group (median {med_.max():.1f} years), {med_.idxmin()} the youngest ({med_.min():.1f}). The box covers the middle half of players.", fig))

# 3 value treemap
tv = S.dropna(subset=["value_m"]).groupby(["team", "pos"])["value_m"].sum().reset_index()
fig = px.treemap(tv, path=[px.Constant("All squads"), "team", "pos"], values="value_m", color="pos", color_discrete_map={**POS_COL, "(?)": C["card2"]})
fig.update_traces(root_color="#EEF1FB", marker_line_width=1.5, marker_line_color=C["bg"], textinfo="label+value", texttemplate="%{label}<br>€%{value:,.0f}m", textfont=dict(size=11))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=4, b=4))
charts.append(("Where the money sits", "Tile size = market value (€m). Click a team to zoom in; colours show whether value is concentrated in defence, midfield or attack.", fig))

# 4 clubs
cb = club.head(14).iloc[::-1]
fig = go.Figure(go.Bar(y=cb.index, x=cb.values, orientation="h", marker=dict(color=cb.values, colorscale=SEQ), text=cb.values, textposition="outside"))
style(fig, x="Players at EURO 2024", legend=False).update_layout(margin=dict(l=150)).update_xaxes(range=[0, cb.max() * 1.15])
charts.append(("Club supply", "Clubs that provided the most players to the tournament - a proxy for where elite talent is concentrated.", fig))

# 5 rotation
t = top11.reindex(tab.index).dropna().sort_values()
fig = go.Figure(go.Bar(x=t.index, y=t.values, marker=dict(color=t.values, colorscale=[[0, "#FF4B3A"], [.5, "#FFC21A"], [1, "#2F6BFF"]], colorbar=dict(title=dict(text="Top-11 share %", side="right"), thickness=10, len=.8)),
                       hovertemplate="%{x}<br>top 11 players played %{y:.0f}% of minutes<extra></extra>"))
style(fig, y="Share of team minutes by the 11 most-used players (%)", legend=False, xangle=-50).update_yaxes(range=[50, 100])
charts.append(("Squad rotation index", "Low = many players shared the minutes (rotation, or injuries); high = a settled core of 11.", fig))

# 6 preferred foot
ft = S.assign(foot=S["preferred_foot"].fillna("Unknown").astype(str).str.title())
ft = ft.groupby(["team", "foot"]).size().unstack(fill_value=0)
ft = ft.div(ft.sum(axis=1), axis=0).mul(100)
ft = ft.sort_values("Left" if "Left" in ft else ft.columns[0], ascending=False)
fcol = {"Right": C["sky"], "Left": C["orange"], "Both": C["green"], "Unknown": C["grey"]}
fig = go.Figure([go.Bar(x=ft.index, y=ft[c_], name=c_, marker_color=fcol.get(c_, C["violet"])) for c_ in ft.columns])
fig.update_layout(barmode="stack")
style(fig, y="Share of squad (%)", xangle=-50)
lf_ = (ft.get("Left", pd.Series(dtype=float))).mean()
charts.append(("Left vs right-footed squads", f"Sorted by left-footed share; on average {lf_:.0f}% of a squad is left-footed." , fig))

# 7 minutes by age
mb = SQ[SQ.pos.isin(pos_sel)].assign(bracket=lambda d: pd.cut(d.age, [0, 22.99, 29.99, 60], labels=["Under 23", "23-29", "30 and over"]))
m = mb.groupby(["team", "bracket"], observed=False)["min"].sum().unstack(fill_value=0)
m = m.div(m.sum(axis=1), axis=0).mul(100).sort_values("30 and over", ascending=False)
fig = go.Figure([go.Bar(x=m.index, y=m[c_], name=c_, marker_color=cc) for c_, cc in zip(m.columns, [C["green"], C["sky"], C["orange"]])])
fig.update_layout(barmode="stack")
style(fig, y="Share of minutes played (%)", xangle=-50)
charts.append(("Who plays the minutes: young or old?", "Minutes (not squad lists) by age bracket. Orange-heavy teams relied on veterans, green-heavy on young legs.", fig))

ui.render(charts, [([1, 1], 420), ([1, 1], 420), ([1, 1, 1], 420)], "squads")
