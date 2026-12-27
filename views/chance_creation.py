import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.pitch import arrows, pitch
from lib.theme import C, DIV, SEQ, style

P, S, TM, TS, PL = D.passes(), D.shots(), D.team_match(), D.team_stats(), D.players()
ui.header("🧠", "Chance Creation", "Who creates the chances, from where, and how: key passes, assists vs expected assists, and the sources of shots.")
focus = st.selectbox("Team focus for the key-pass map (chart 2)", ["All teams"] + D.teams())

K = P[P.key_pass].copy()
K["source"] = np.select([K.pass_type.isin(["Corner"]), K.pass_type.isin(["Free Kick"]), K.cross, K.through_ball], ["Corner", "Free kick", "Cross", "Through ball"], "Open-play pass")
npass, nteam = P.groupby("team").size(), P.groupby("team")["match_id"].nunique()
top = K.groupby("passer").size().sort_values(ascending=False)
bc = TS["Big chances"].sum()

ui.kpis([
    ("🔑", "Key passes", f"{len(K):,}", f"{len(K) / len(P) * 100:.1f}% of passes → a shot"),
    ("🅰️", "Assists (goal passes)", int(P.goal_assist.sum()), "StatsBomb definition"),
    ("🧠", "Top creator", top.index[0], f"{top.iloc[0]} key passes"),
    ("🎁", "Big chances", int(bc), f"{int(TS['Big chances missed'].sum())} missed ({TS['Big chances missed'].sum() / bc * 100:.0f}%)"),
    ("🌟", "Highest xA", PL.sort_values("Expected assists (xA)", ascending=False).iloc[0]["name"], f"{PL['Expected assists (xA)'].max():.1f} expected assists"),
    ("🚩", "Set-piece key passes", int(K.source.isin(["Corner", "Free kick"]).sum()), f"{K.source.isin(['Corner', 'Free kick']).mean() * 100:.0f}% of key passes"),
])

charts = []

# 1 top creators stacked
c = K.groupby("passer").agg(key=("key_pass", "size"), ast=("goal_assist", "sum"), team=("team", "first")).sort_values("key", ascending=False).head(12).iloc[::-1]
lab = c.index + " (" + c.team + ")"
fig = go.Figure([go.Bar(y=lab, x=c.ast, orientation="h", name="Key pass that became an assist", marker_color=C["yellow"]),
                 go.Bar(y=lab, x=c.key - c.ast, orientation="h", name="Key pass, shot but no goal", marker_color=C["violet"])])
fig.update_layout(barmode="stack")
style(fig, x="Key passes (pass directly before a shot)").update_layout(margin=dict(l=170))
charts.append(("Top chance creators", "Yellow part = key passes that ended in a goal. Volume leaders are not always the most decisive.", fig))

# 2 key pass map
kk = K if focus == "All teams" else K[K.team == focus]
fig = pitch()
colors = {"Cross": C["orange"], "Through ball": C["violet"], "Corner": C["cyan"], "Free kick": C["pink"], "Open-play pass": C["yellow"]}
for s_, colr in colors.items():
    sub = kk[kk.source == s_]
    if len(sub):
        arrows(fig, sub, colr, width=1.6, opacity=.85, name=f"{s_} ({len(sub)})", cap=70)
style(fig, legend=True).update_layout(showlegend=True, margin=dict(l=4, r=4, t=48, b=26), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=11)))
charts.append((f"Key-pass map - {focus}", "Each arrow is a pass that led to a shot (sample of up to 70 per type). Orange crosses arrive from the flanks, violet through balls split the defence.", fig))

# 3 assists vs xA
pa = PL[(PL["Expected assists (xA)"] > 0.35) | (PL["Assists"] > 0)].copy()
pa["Assists"] = pa["Assists"].fillna(0)
pa["diff"] = pa["Assists"] - pa["Expected assists (xA)"]
mx = max(pa["Assists"].max(), pa["Expected assists (xA)"].max()) + .4
fig = go.Figure([go.Scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(color=C["muted"], dash="dash"), name="Assists = xA", hoverinfo="skip"),
                 go.Scatter(x=pa["Expected assists (xA)"], y=pa["Assists"], mode="markers+text", text=np.where(pa["diff"].abs() > 1.1, pa["name"].str.split().str[-1], ""), textposition="top center", textfont=dict(size=9),
                            name="Players", marker=dict(size=10, color=pa["diff"], colorscale=DIV, cmid=0, line=dict(color="white", width=1), colorbar=dict(title=dict(text="Assists − xA", side="right"), thickness=10, len=.8)),
                            customdata=pa[["name", "team"]], hovertemplate="%{customdata[0]} (%{customdata[1]})<br>xA %{x:.2f} • assists %{y}<extra></extra>")])
style(fig, x="Expected assists (xA)", y="Assists")
charts.append(("Assists vs expected assists", "Green = more assists than the quality of passes deserved (finishers helped out); red = unlucky creators. Labels mark the biggest gaps.", fig))

# 4 big chances conversion
b = TS[["team", "Big chances", "Big chances missed"]].copy()
b["scored"] = b["Big chances"] - b["Big chances missed"]
b = b.sort_values("Big chances", ascending=False)
fig = go.Figure([go.Bar(x=b.team, y=b.scored, name="Big chances scored", marker_color=C["green"]), go.Bar(x=b.team, y=b["Big chances missed"], name="Big chances missed", marker_color=C["red"])])
fig.update_layout(barmode="stack")
style(fig, y="Big chances (tournament)", xangle=-50)
mm_ = b.sort_values("Big chances missed", ascending=False).iloc[0]
same_ = b.iloc[0]["team"] == mm_["team"]
charts.append(("Big chances: taken vs missed", f"Stack height = big chances created; red = wasted. " + (f"{mm_['team']} both created the most ({int(b.iloc[0]['Big chances'])}) and missed the most ({int(mm_['Big chances missed'])})." if same_ else f"{b.iloc[0]['team']} created the most ({int(b.iloc[0]['Big chances'])}); {mm_['team']} missed the most ({int(mm_['Big chances missed'])})."), fig))

# 5 sources of key passes by team (100%)
top_t = K.groupby("team").size().sort_values(ascending=False).head(12).index
src = K[K.team.isin(top_t)].groupby(["team", "source"]).size().unstack(fill_value=0)
src = src.div(src.sum(axis=1), axis=0).mul(100).reindex(top_t)
fig = go.Figure([go.Bar(x=src.index, y=src[s_], name=s_, marker_color=colors[s_]) for s_ in colors if s_ in src])
fig.update_layout(barmode="stack")
style(fig, y="Share of the team's key passes (%)", xangle=-45)
charts.append(("How teams create shots (top 12 teams)", "100% bars: orange-heavy teams live on crosses, cyan/pink on dead balls, yellow on open-play combinations.", fig))

# 6 shots by situation per team
sit = S.assign(sit=S.situation.map({"RegularPlay": "Open play", "FromCorner": "Corner", "FastBreak": "Fast break", "SetPiece": "Set piece", "FreeKick": "Free kick", "ThrowInSetPiece": "Throw-in",
                                    "Penalty": "Penalty", "IndividualPlay": "Individual play"}).fillna("Other"))
sp = sit.groupby(["team", "sit"]).size().unstack(fill_value=0)
sp = sp.div(nteam, axis=0).dropna()
sp = sp.loc[sp.sum(axis=1).sort_values(ascending=False).index]
palette = {"Open play": C["sky"], "Corner": C["cyan"], "Fast break": C["red"], "Set piece": C["violet"], "Free kick": C["pink"], "Throw-in": C["orange"], "Penalty": C["yellow"], "Individual play": C["green"], "Other": C["grey"]}
fig = go.Figure([go.Bar(x=sp.index, y=sp[c_], name=c_, marker_color=palette[c_]) for c_ in sp.columns])
fig.update_layout(barmode="stack")
style(fig, y="Shots per match", xangle=-50)
charts.append(("Shot situations per match", "Where each team's shots come from: red (fast breaks) marks counter-attacking sides, cyan/violet marks set-piece reliance.", fig))

# 7 key-pass efficiency
kp = K.groupby("team").size()
e = pd.DataFrame({"kp100": kp / npass * 100, "kp_pm": kp / nteam, "passes": npass / nteam}).dropna().sort_values("kp100", ascending=False)
fig = go.Figure(go.Bar(x=e.index, y=e.kp100, marker=dict(color=e.kp_pm, colorscale=SEQ, colorbar=dict(title=dict(text="Key passes<br>per match", side="right"), thickness=10, len=.8)),
                       hovertemplate="%{x}<br>%{y:.2f} key passes per 100 passes<br>%{marker.color:.1f} per match<extra></extra>"))
style(fig, y="Key passes per 100 passes", legend=False, xangle=-50)
charts.append(("Chance-creation efficiency", "How many passes it takes a team to make one key pass. Tall bars = incisive passing; colour adds the sheer volume per match.", fig))

ui.render(charts, [([1, 1], 430), ([1, 1], 410), ([1, 1, 1], 410)], "chance")
