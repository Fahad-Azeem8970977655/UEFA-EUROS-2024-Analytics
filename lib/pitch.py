"""Football pitch drawing (StatsBomb coordinates: 120 x 80, attacking left -> right, y=0 at the top)."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .theme import C

LINE = dict(color="rgba(255,255,255,.85)", width=1.4)


def pitch(h=420, stripes=True, half=False):
    """Return a Figure with a green pitch. Keep aspect ratio 3:2, axes hidden."""
    sh = []
    if stripes:
        for i in range(12):
            sh.append(dict(type="rect", x0=i * 10, x1=(i + 1) * 10, y0=0, y1=80, line_width=0, layer="below",
                           fillcolor="#0F7A45" if i % 2 == 0 else "#0B6A3B"))
    R = lambda x0, y0, x1, y1: sh.append(dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=LINE, layer="below"))
    R(0, 0, 120, 80); R(0, 18, 18, 62); R(102, 18, 120, 62); R(0, 30, 6, 50); R(114, 30, 120, 50); R(-2.2, 36, 0, 44); R(120, 36, 122.2, 44)
    sh.append(dict(type="line", x0=60, x1=60, y0=0, y1=80, line=LINE, layer="below"))
    sh.append(dict(type="circle", x0=50, y0=30, x1=70, y1=50, line=LINE, layer="below"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[12, 108, 60], y=[40, 40, 40], mode="markers", marker=dict(size=4, color="rgba(255,255,255,.85)"),
                             hoverinfo="skip", showlegend=False))
    fig.update_layout(
        shapes=sh, height=h, showlegend=False, margin=dict(l=4, r=4, t=30, b=26),
        xaxis=dict(range=[56, 124] if half else [-4, 124], visible=False, constrain="domain", fixedrange=True),
        yaxis=dict(range=[84, -4], visible=False, scaleanchor="x", scaleratio=1, constrain="domain", fixedrange=True))
    fig.add_annotation(x=90 if half else 60, y=87, text="Attacking direction  ➜", showarrow=False, font=dict(size=11, color=C["muted"]))
    return fig


def arrows(fig, df, color, width=1.3, opacity=0.8, name=None, cap=260, xcol="x", ycol="y", x2="end_x", y2="end_y", head=3):
    """Draw one arrow per row (start -> end). Capped for speed. Adds a legend entry when name is given."""
    if len(df) > cap:
        df = df.sample(cap, random_state=1)
    for r in df[[xcol, ycol, x2, y2]].itertuples(index=False):
        fig.add_annotation(x=r[2], y=r[3], ax=r[0], ay=r[1], xref="x", yref="y", axref="x", ayref="y", showarrow=True,
                           arrowhead=head, arrowsize=1.1, arrowwidth=width, arrowcolor=color, opacity=opacity, text="")
    if name:
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color=color, width=3), name=name, showlegend=True))
    return fig


def heat(fig, x, y, bins=(24, 16), cmap=None, opacity=0.72, name="density", norm=True, label="% of passes"):
    """2-D density of points over the pitch."""
    H, xe, ye = np.histogram2d(x, y, bins=bins, range=[[0, 120], [0, 80]])
    z = H.T
    if norm and z.max() > 0:
        z = z / z.sum() * 100
    fig.add_trace(go.Heatmap(z=z, x=(xe[:-1] + xe[1:]) / 2, y=(ye[:-1] + ye[1:]) / 2, opacity=opacity, name=name,
                             colorscale=cmap or [[0, "rgba(0,0,0,0)"], [0.25, "#2F6BFF"], [0.6, "#22D3EE"], [1, "#FFC21A"]],
                             colorbar=dict(title=dict(text=label if norm else "count", side="right"), thickness=10, len=0.7),
                             hovertemplate="x %{x:.0f}, y %{y:.0f}<br>%{z:.2f}<extra></extra>", zsmooth="best"))
    return fig


def freeze_frame(fig, frame_id, kind="pass", start=None, end=None, corridor=8.0):
    """Draw a StatsBomb 360 freeze-frame: every visible player at the moment of a pass or shot.
    kind="pass": adds the pass arrow, its corridor and highlights the opponents bypassed.
    kind="shot": adds the shooting triangle (shooter -> both posts) and highlights defenders inside it.
    Returns a dict with the counts shown in the caption."""
    import json
    from . import data as D
    pos, fr = D.viewer_positions(), D.viewer_frames()
    info = {"ok": False}
    if pos is None or fr is None or frame_id is None:
        return info
    p = pos[pos["frame_id"] == frame_id]
    f = fr[fr["frame_id"] == frame_id]
    if p.empty:
        return info
    va = f.iloc[0]["visible_area"] if len(f) else None
    if isinstance(va, str):
        va = json.loads(va)
    if va is not None and len(va) >= 6:
        v = np.asarray(va, dtype=float).reshape(-1, 2)
        fig.add_trace(go.Scatter(x=np.r_[v[:, 0], v[0, 0]], y=np.r_[v[:, 1], v[0, 1]], mode="lines", fill="toself", fillcolor="rgba(255,255,255,.10)", line=dict(color="rgba(255,255,255,.55)", dash="dot", width=1),
                                 name="Camera view (visible area)", hoverinfo="skip"))
    team = p[p["is_teammate_of_actor"].astype(bool)]
    opp = p[~p["is_teammate_of_actor"].astype(bool)]
    opp_out = opp[~opp["is_keeper"].astype(bool)]
    marked = pd.Series(False, index=opp_out.index, dtype=bool)
    if kind == "pass" and start is not None and end is not None:
        p0, p1 = np.array(start, float), np.array(end, float)
        d = p1 - p0
        L2 = float(d @ d) or 1.0
        n = np.array([-d[1], d[0]]) / (np.sqrt(L2) or 1)
        poly = np.array([p0 + corridor * n, p1 + corridor * n, p1 - corridor * n, p0 - corridor * n, p0 + corridor * n])
        fig.add_trace(go.Scatter(x=poly[:, 0], y=poly[:, 1], mode="lines", fill="toself", fillcolor="rgba(255,194,26,.16)", line=dict(color="rgba(255,194,26,.7)", width=1), name=f"Pass corridor (±{corridor:.0f})", hoverinfo="skip"))
        q = opp_out[["x", "y"]].to_numpy(float)
        t = ((q - p0) @ d) / L2
        dist = np.abs((q - p0) @ n)
        marked = pd.Series((t > 0) & (t < 1) & (dist <= corridor), index=opp_out.index, dtype=bool)
        info["bypassed"] = int(marked.sum())
    if kind == "shot" and start is not None:
        s0 = np.array(start, float)
        tri = np.array([s0, [120, 36], [120, 44], s0])
        fig.add_trace(go.Scatter(x=tri[:, 0], y=tri[:, 1], mode="lines", fill="toself", fillcolor="rgba(255,194,26,.20)", line=dict(color="rgba(255,194,26,.8)", width=1), name="Shooting triangle", hoverinfo="skip"))
        a, b, c = tri[0], tri[1], tri[2]
        def inside(pt):
            d1 = (pt[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (pt[1] - b[1]); d2 = (pt[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (pt[1] - c[1]); d3 = (pt[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (pt[1] - a[1])
            return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))
        marked = pd.Series([bool(inside((x_, y_))) for x_, y_ in zip(opp_out.x, opp_out.y)], index=opp_out.index, dtype=bool)
        info["in_triangle"] = int(marked.sum())
    free = opp_out[~marked]
    fig.add_trace(go.Scatter(x=team[~team["is_actor"].astype(bool) & ~team["is_keeper"].astype(bool)]["x"], y=team[~team["is_actor"].astype(bool) & ~team["is_keeper"].astype(bool)]["y"], mode="markers", name="Teammates",
                             marker=dict(size=13, color=C["sky"], line=dict(color="white", width=1.3)), hovertemplate="Teammate (%{x:.0f}, %{y:.0f})<extra></extra>"))
    fig.add_trace(go.Scatter(x=free["x"], y=free["y"], mode="markers", name="Opponents", marker=dict(size=13, color=C["red"], line=dict(color="white", width=1.3)), hovertemplate="Opponent (%{x:.0f}, %{y:.0f})<extra></extra>"))
    if marked.any():
        m_ = opp_out[marked]
        fig.add_trace(go.Scatter(x=m_["x"], y=m_["y"], mode="markers", name="Bypassed opponents" if kind == "pass" else "Defenders in the triangle",
                                 marker=dict(size=17, color=C["orange"], line=dict(color="white", width=2.5), symbol="circle"), hovertemplate="Opponent (%{x:.0f}, %{y:.0f})<extra></extra>"))
    gk = p[p["is_keeper"].astype(bool)]
    if len(gk):
        fig.add_trace(go.Scatter(x=gk["x"], y=gk["y"], mode="markers", name="Goalkeepers", marker=dict(size=13, color=[C["red"] if not t_ else C["sky"] for t_ in gk["is_teammate_of_actor"].astype(bool)], symbol="square", line=dict(color="white", width=1.5)),
                                 hovertemplate="Goalkeeper (%{x:.0f}, %{y:.0f})<extra></extra>"))
    act = p[p["is_actor"].astype(bool)]
    if len(act):
        fig.add_trace(go.Scatter(x=act["x"], y=act["y"], mode="markers", name="Passer" if kind == "pass" else "Shooter", marker=dict(size=21, color=C["yellow"], symbol="star", line=dict(color=C["ink"], width=1.5)),
                                 hovertemplate="%{x:.0f}, %{y:.0f}<extra></extra>"))
    if kind == "pass" and start is not None and end is not None:
        fig.add_annotation(x=end[0], y=end[1], ax=start[0], ay=start[1], xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowsize=1.3, arrowwidth=3, arrowcolor=C["yellow"], text="")
    info.update(ok=True, visible=len(p))
    return info
