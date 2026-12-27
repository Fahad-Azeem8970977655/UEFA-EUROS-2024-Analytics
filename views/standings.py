import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lib import data as D, ui
from lib.theme import C, DIV, STAGE_ORDER, style

f, tm = D.fixtures(), D.team_match()
st_ = D.raw()["Standings"].copy()
st_["pts_pm"] = st_["points"] / st_["played"]
r16 = set(f[f.stage == "Round of 16"]["home"]) | set(f[f.stage == "Round of 16"]["away"])
st_["status"] = np.where(st_["team"].isin(r16), "Qualified for knockouts", "Eliminated in groups")
fin = f[f.stage == "Final"].iloc[0]
runner = fin["away"] if fin["winner"] == fin["home"] else fin["home"]
allm = tm.groupby("team").agg(gf=("gf", "sum"), ga=("ga", "sum"), n=("match_id", "nunique")).reset_index()
big = f.assign(m=(f.home_goals - f.away_goals).abs()).sort_values("m", ascending=False).iloc[0]

ui.header("📋", "Standings & Journey", "Group tables, the road through the knockouts, and how competitive the tournament really was.")
ui.kpis([
    ("🏆", "Champion", fin["winner"], fin["label"]),
    ("🥈", "Runner-up", runner, f"lost the final"),
    ("🔥", "Best attack", allm.sort_values("gf", ascending=False).iloc[0]["team"], f"{int(allm.gf.max())} goals in {int(allm.sort_values('gf', ascending=False).iloc[0]['n'])} games"),
    ("🧱", "Best defence", allm.assign(r=allm.ga / allm.n).sort_values("r").iloc[0]["team"], f"{allm.assign(r=allm.ga / allm.n)['r'].min():.2f} conceded per match"),
    ("💥", "Biggest win", big["label"], big["stage_grp"]),
    ("⏱️", "Extra-time games", int((f.decided_by == "AET").sum() + (f.decided_by == "Pen").sum()), "AET or penalties"),
    ("🥅", "Shootouts", int((f.decided_by == "Pen").sum()), "decided on penalties"),
])

charts = []
STATUS_COL = {"Qualified for knockouts": C["green"], "Eliminated in groups": C["red"]}
order = st_.sort_values(["group", "position"])

# 1 group points
fig = go.Figure()
for s, col in STATUS_COL.items():
    d = order[order.status == s]
    fig.add_trace(go.Bar(x=[f"{a}·{b}" for a, b in zip(d["group"], d["team"])], y=d["points"], name=s, marker_color=col, text=d["points"], textposition="outside"))
style(fig, x="Group · Team", y="Group-stage points", xangle=-60).update_layout(barmode="overlay").update_yaxes(range=[0, 10.5])
q_min = int(st_[st_.status.str.startswith("Qualified")]["points"].min()); e_max = int(st_[st_.status.str.startswith("Elim")]["points"].max())
charts.append(("Group-stage points (every team)", f"Green teams advanced. The fewest points that still went through was {q_min}; the most points to miss out was {e_max} - the borderline cases were settled by the tie-break rules (goal difference and others).", fig))

# 2 GD vs points
fig = go.Figure()
for s, col in STATUS_COL.items():
    d = st_[st_.status == s]
    fig.add_trace(go.Scatter(x=d["goal_diff"], y=d["points"], mode="markers+text", text=d["team"], textposition="top center", textfont=dict(size=9), name=s,
                             marker=dict(size=8 + d["goals_for"] * 2.2, color=col, opacity=.85, line=dict(color="white", width=1)),
                             hovertemplate="%{text}<br>GD %{x} • %{y} pts<extra></extra>"))
style(fig, x="Goal difference (group stage)", y="Points")
charts.append(("Goal difference vs points", "Bubble size = goals scored. Teams further right have a better goal difference; compare them with teams on equal points to see who was closer to qualifying.", fig))

# 3 group strength
g = st_.groupby("group").agg(gf=("goals_for", "sum"), ga=("goals_against", "sum")).reset_index()
g["group"] = "Group " + g["group"]
fig = go.Figure([go.Bar(x=g["group"], y=g["gf"], name="Goals scored", marker_color=C["yellow"], text=g["gf"], textposition="inside", insidetextanchor="end", textfont=dict(color=C["ink"], size=12)),
                 ])
fig.add_trace(go.Scatter(x=g["group"], y=g["gf"] / 6, mode="lines+markers", name="Goals per match (right axis)", yaxis="y2", line=dict(color=C["cyan"], width=3)))
style(fig, x="Group", y="Goals scored in group games").update_layout(yaxis2=dict(overlaying="y", side="right", title="Goals per match", showgrid=False, range=[0, 4]))
top_g = g.sort_values("gf", ascending=False).iloc[0]; low_g = g.sort_values("gf").iloc[0]
charts.append(("How open was each group?", f"{top_g['group']} was the most open ({int(top_g['gf'])} goals); {low_g['group']} the tightest ({int(low_g['gf'])}). The line (right axis) is goals per match.", fig))

# 4 points race heat
md = tm[tm["stage_grp"] == "Group Stage"].merge(f[["match_id", "matchday"]], on="match_id").sort_values(["team", "matchday"])
md["cum"] = md.groupby("team")["pts"].cumsum()
pv = md.pivot_table(index="team", columns="matchday", values="cum").sort_values(3.0, ascending=True)
pv.columns = [f"After MD{int(c)}" for c in pv.columns]
fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, colorscale=[[0, "#16256E"], [.5, "#2F6BFF"], [1, "#FFC21A"]], text=pv.values.astype(int), texttemplate="%{text}",
                           colorbar=dict(title=dict(text="Points", side="right"), thickness=10), hovertemplate="%{y} %{x}: %{z} pts<extra></extra>", xgap=3, ygap=2))
style(fig, x="Matchday", y=None, legend=False).update_yaxes(tickfont=dict(size=9))
charts.append(("Points race through the group stage", "Rows are sorted by final points; a bright cell on matchday 1 shows who started fast, and big jumps show late rescues.", fig))

# 5 stage reached treemap
def reach(team):
    g = f[(f.home == team) | (f.away == team)]
    if (g.stage == "Final").any():
        return "Champion" if fin["winner"] == team else "Runner-up"
    for s, lab in (("Semi-finals", "Semi-final exit"), ("Quarter-finals", "Quarter-final exit"), ("Round of 16", "Round of 16 exit")):
        if (g.stage == s).any():
            return lab
    return "Group-stage exit"
rr = pd.DataFrame({"team": D.teams()})
rr["reach"] = rr.team.map(reach)
rr["n"] = 1
fig = px.treemap(rr, path=[px.Constant("EURO 2024"), "reach", "team"], values="n", color="reach",
                 color_discrete_map={"Champion": C["yellow"], "Runner-up": "#9AA7D6", "Semi-final exit": C["orange"], "Quarter-final exit": C["sky"],
                                    "Round of 16 exit": C["green"], "Group-stage exit": C["red"], "(?)": C["card2"]})
fig.update_traces(textinfo="label", root_color="#EEF1FB", marker_line_color=C["bg"], marker_line_width=2, textfont=dict(size=13))
style(fig, legend=False).update_layout(margin=dict(l=4, r=4, t=4, b=4))
vc = rr["reach"].value_counts()
charts.append(("Furthest stage reached", f"Each tile is a team, grouped by how far it got: {vc.get('Group-stage exit', 0)} teams fell in the groups, {vc.get('Round of 16 exit', 0)} in the last 16, {vc.get('Quarter-final exit', 0)} in the quarter-finals.", fig))

# 6 margin histogram
mm = f.assign(margin=(f.home_goals - f.away_goals).abs())
t = mm.groupby(["margin", "stage_grp"]).size().reset_index(name="n")
fig = px.bar(t, x="margin", y="n", color="stage_grp", category_orders={"stage_grp": STAGE_ORDER},
             color_discrete_sequence=[C["sky"], C["green"], C["yellow"], C["orange"], C["red"]], labels={"stage_grp": "Stage"})
style(fig, x="Winning margin (goals, 90 min + extra time)", y="Number of matches").update_layout(legend_title_text="")
close = (mm.margin <= 1).mean() * 100; ko = mm[mm.stage_grp != "Group Stage"]
charts.append(("Margin of victory", f"{close:.0f}% of matches ended level or by one goal; in the knockouts it was {(ko.margin <= 1).mean() * 100:.0f}% - the tournament was decided by fine margins.", fig))

# 7 attack vs defence quadrant
allm["gfpm"], allm["gapm"] = allm.gf / allm.n, allm.ga / allm.n
fig = go.Figure(go.Scatter(x=allm.gfpm, y=allm.gapm, mode="markers+text", text=allm.team, textposition="top center", textfont=dict(size=9),
                           marker=dict(size=12, color=allm.gfpm - allm.gapm, colorscale=DIV, cmid=0, line=dict(color="white", width=1),
                                       colorbar=dict(title=dict(text="Goal diff / match", side="right"), thickness=10, len=.8)),
                           hovertemplate="%{text}<br>scored %{x:.2f} • conceded %{y:.2f} per match<extra></extra>"))
fig.add_vline(x=allm.gfpm.mean(), line_dash="dash", line_color=C["muted"]); fig.add_hline(y=allm.gapm.mean(), line_dash="dash", line_color=C["muted"])
style(fig, x="Goals scored per match", y="Goals conceded per match (lower is better)", legend=False).update_yaxes(autorange="reversed")
fig.add_annotation(xref="paper", yref="paper", x=.99, y=.99, text="Strong attack & solid defence", showarrow=False, font=dict(color=C["green"], size=11), xanchor="right", yanchor="top")
fig.add_annotation(xref="paper", yref="paper", x=.01, y=.01, text="Leaky & blunt", showarrow=False, font=dict(color=C["red"], size=11), xanchor="left", yanchor="bottom")
charts.append(("Attack vs defence quadrant", "Top-right = scores a lot and concedes little (y-axis flipped). Dashed lines are the tournament averages.", fig))

charts = [charts[i] for i in [0, 1, 2, 6, 3, 4, 5]]            # dense scatter charts get half-width cards
ui.render(charts, [([1, 1], 430), ([1, 1], 430), ([1, 1, 1], 400)], "standings")
