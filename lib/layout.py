"""Automatic overlap prevention for every chart (applied by ui.render before drawing).

* scatter / bubble labels: each label is tried at 8 positions around its marker and placed where it collides least with
  other labels, other markers and corner notes; if there is genuinely no room the label is hidden (name stays on hover)
* bubble sizes are capped so bubbles do not swallow each other
* a legend that wraps onto several lines gets extra top margin (never covers the plot)
* secondary axes get margin room for their title / ticks
"""
import math

import numpy as np
import plotly.graph_objects as go

from .theme import C

CANDS = [("top center", 0, -1), ("bottom center", 0, 1), ("middle right", 1, 0), ("middle left", -1, 0),
         ("top right", 1, -1), ("top left", -1, -1), ("bottom right", 1, 1), ("bottom left", -1, 1)]
MAX_BUBBLE, MIN_BUBBLE = 20.0, 6.0
STATS = []                                   # (n_labels, placed, hidden) per processed figure - used by the tests


def _is_label_trace(t):
    return (isinstance(t, go.Scatter) and t.mode and "text" in t.mode and "lines" not in t.mode and t.text is not None
            and (t.xaxis in (None, "x")) and (t.yaxis in (None, "y")) and t.x is not None and len(t.x) > 0 and not isinstance(t.x[0], str) and t.y is not None and len(t.y) > 0 and not isinstance(t.y[0], str))


def _is_marker_trace(t):
    return isinstance(t, go.Scatter) and t.mode and "markers" in t.mode and (t.xaxis in (None, "x")) and (t.yaxis in (None, "y")) and t.x is not None


def _size(t, n):
    s = t.marker.size if t.marker is not None and t.marker.size is not None else 6
    a = np.asarray(s, dtype=float) if np.ndim(s) else np.full(n, float(s))
    return a


def clamp_bubbles(fig):
    for t in fig.data:
        if isinstance(t, go.Scatter) and t.marker is not None and t.marker.size is not None and np.ndim(t.marker.size):
            a = np.asarray(t.marker.size, dtype=float)
            mx = np.nanmax(a) if a.size else 0
            if mx > MAX_BUBBLE:
                a = a * MAX_BUBBLE / mx
            t.marker.size = np.clip(np.nan_to_num(a, nan=MIN_BUBBLE), MIN_BUBBLE, MAX_BUBBLE).tolist()
            if t.marker.opacity is None:
                t.marker.opacity = 0.85


def fix_legend_margin(fig, W):
    ents = [t for t in fig.data if getattr(t, "showlegend", None) is not False and getattr(t, "name", None) and not isinstance(t, (go.Pie, go.Treemap, go.Heatmap))]
    if not ents or fig.layout.showlegend is False:
        return
    px = sum(7.2 * len(str(t.name)) + 42 for t in ents)
    lines = max(1, math.ceil(px / max(W - 30, 200)))
    need = 16 + 21 * lines
    m = fig.layout.margin
    if (m.t or 0) < need:
        fig.update_layout(margin=dict(t=need))


def fix_secondary_axes(fig):
    for k in list(fig.layout):
        if k.startswith("yaxis") and k != "yaxis":
            fig.layout[k].automargin = True
            fig.layout[k].title.standoff = 8
            m = fig.layout.margin
            if (m.r or 0) < 62:
                fig.update_layout(margin=dict(r=62))


def _axis_range(fig, axis, vals, pad_frac):
    ax = fig.layout.xaxis if axis == "x" else fig.layout.yaxis
    if ax.type == "log":
        return None
    if ax.range is not None:
        return float(ax.range[0]), float(ax.range[1])
    v = vals[np.isfinite(vals)]
    if v.size == 0:
        return None
    lo, hi = float(v.min()), float(v.max())
    span = hi - lo or 1.0
    lo, hi = lo - span * pad_frac, hi + span * pad_frac
    if ax.autorange == "reversed":
        lo, hi = hi, lo
    ax.range = [lo, hi]
    return lo, hi


def place_labels(fig, W, H, fs_default=10):
    """Label every point with a name: start from the best of 8 slots, push overlapping labels apart (repulsion),
    draw a thin leader line when a label ends up away from its bubble, hide a label only if it still cannot fit."""
    labs = [t for t in fig.data if _is_label_trace(t)]
    if not labs:
        return
    mk = [t for t in fig.data if _is_marker_trace(t)]
    num = lambda t, k: isinstance(getattr(t, k), (list, tuple, np.ndarray)) and len(getattr(t, k)) and not isinstance(getattr(t, k)[0], str)
    main = [t for t in fig.data if isinstance(t, go.Scatter) and (t.xaxis in (None, "x")) and (t.yaxis in (None, "y")) and num(t, "x") and num(t, "y")]
    xs_all = np.concatenate([np.asarray(t.x, dtype=float) for t in main])
    ys_all = np.concatenate([np.asarray(t.y, dtype=float) for t in main])
    has_annot = any(a.xref == "paper" and a.yref == "paper" for a in fig.layout.annotations)
    pad = 0.16 if has_annot else 0.12
    xr = _axis_range(fig, "x", xs_all, pad)
    yr = _axis_range(fig, "y", ys_all, pad + 0.02)
    if xr is None or yr is None:
        return
    m = fig.layout.margin
    cb = 95 if any(t.marker is not None and t.marker.colorbar is not None and t.marker.showscale is not False and t.marker.color is not None and np.ndim(t.marker.color) for t in mk) else 0
    ml, mr, mt, mb = (m.l or 55), (m.r or 20), (m.t or 40), (m.b or 50)
    Wp, Hp = max(W - ml - mr - cb, 150), max(H - mt - mb, 120)
    ax_x = lambda v: (np.asarray(v, dtype=float) - xr[0]) / (xr[1] - xr[0]) * Wp
    ax_y = lambda v: (1 - (np.asarray(v, dtype=float) - yr[0]) / (yr[1] - yr[0])) * Hp

    MX, MY, MR = [], [], []                                               # every marker = circular obstacle
    for t in mk:
        MX.append(ax_x(t.x)); MY.append(ax_y(t.y)); MR.append(_size(t, len(t.x)) / 2)
    MX, MY, MR = np.concatenate(MX), np.concatenate(MY), np.concatenate(MR)
    fixed = []                                                            # corner notes = fixed boxes
    for a_ in fig.layout.annotations:
        if a_.xref == "paper" and a_.yref == "paper" and a_.text:
            w_, h_ = 6.2 * len(re_strip(a_.text)) + 10, 18.0
            x0 = a_.x * Wp - (w_ if a_.xanchor == "right" else (w_ / 2 if a_.xanchor in ("center", "auto", None) else 0))
            y0 = (1 - a_.y) * Hp - (h_ if a_.yanchor == "bottom" else (h_ / 2 if a_.yanchor in ("middle", "auto", None) else 0))
            fixed.append((x0, y0, x0 + w_, y0 + h_))

    items = []
    for t in labs:
        n = len(t.x)
        sx, sy, sr = ax_x(t.x), ax_y(t.y), _size(t, n) / 2
        fs = float(t.textfont.size) if t.textfont is not None and t.textfont.size else float(fs_default)
        col = t.textfont.color if t.textfont is not None and t.textfont.color else C["ink"]
        txt = list(t.text) if not isinstance(t.text, str) else [t.text] * n
        for i in range(n):
            if txt[i] is None or str(txt[i]).strip() == "" or not (np.isfinite(sx[i]) and np.isfinite(sy[i])):
                continue
            s_ = str(txt[i])
            items.append(dict(t=t, i=i, s=s_, x=float(t.x[i]), y=float(t.y[i]), px=float(sx[i]), py=float(sy[i]), r=float(sr[i]), fs=fs, col=col,
                              w=0.62 * fs * len(s_) + 6, h=1.35 * fs + 2))
    if not items:
        return
    n = len(items)
    P = np.array([[it["px"], it["py"]] for it in items]); Wd = np.array([it["w"] for it in items]); Hd = np.array([it["h"] for it in items]); Rr = np.array([it["r"] for it in items])
    # 1) start: best of 8 slots around the marker
    C0 = np.zeros((n, 2))
    for k, it in enumerate(items):
        best = None
        for _, dx, dy in CANDS:
            cx = it["px"] + (dx * (it["r"] + 3 + it["w"] / 2) if dx else 0)
            cy = it["py"] + (dy * (it["r"] + 3 + it["h"] / 2) if dy else 0)
            pen = 0.0
            for q in range(n):
                if q != k:
                    ox = (it["w"] + Wd[q]) / 2 - abs(cx - P[q, 0]); oy = (it["h"] + Hd[q]) / 2 - abs(cy - P[q, 1])
                    pen += max(ox, 0) * max(oy, 0) * 0.3
            pen += sum(max(0, min(cx + it["w"] / 2, MX[j] + MR[j]) - max(cx - it["w"] / 2, MX[j] - MR[j])) * max(0, min(cy + it["h"] / 2, MY[j] + MR[j]) - max(cy - it["h"] / 2, MY[j] - MR[j]))
                       for j in np.where((np.abs(MX - cx) < it["w"] / 2 + 40) & (np.abs(MY - cy) < it["h"] / 2 + 40))[0])
            if best is None or pen < best[0]:
                best = (pen, cx, cy)
        C0[k] = best[1:]
    Cc = C0.copy()
    eye = np.eye(n, dtype=bool)
    rng = np.arange(n)
    # 2) relax: labels push each other and the markers away, a light spring keeps them near their start
    for _ in range(160):
        dx = Cc[:, 0][:, None] - Cc[:, 0][None, :]; dy = Cc[:, 1][:, None] - Cc[:, 1][None, :]
        ox = (Wd[:, None] + Wd[None, :]) / 2 - np.abs(dx); oy = (Hd[:, None] + Hd[None, :]) / 2 - np.abs(dy)
        ov = (ox > 0) & (oy > 0) & ~eye
        sgx = np.where(dx == 0, np.where(rng[:, None] < rng[None, :], -1.0, 1.0), np.sign(dx)); sgy = np.where(dy == 0, np.where(rng[:, None] < rng[None, :], -1.0, 1.0), np.sign(dy))
        horiz = ov & (ox < oy)
        F = np.zeros((n, 2))
        F[:, 0] += np.where(horiz, sgx * (ox + 1) * 0.5, 0).sum(1)
        F[:, 1] += np.where(ov & ~horiz, sgy * (oy + 1) * 0.5, 0).sum(1)
        # labels vs markers (circle vs box)
        nx = np.clip(MX[None, :], Cc[:, 0][:, None] - Wd[:, None] / 2, Cc[:, 0][:, None] + Wd[:, None] / 2)
        ny = np.clip(MY[None, :], Cc[:, 1][:, None] - Hd[:, None] / 2, Cc[:, 1][:, None] + Hd[:, None] / 2)
        dist = np.hypot(MX[None, :] - nx, MY[None, :] - ny)
        pen = (MR[None, :] + 2) - dist
        hit = pen > 0
        vx = Cc[:, 0][:, None] - MX[None, :]; vy = Cc[:, 1][:, None] - MY[None, :]
        vn = np.hypot(vx, vy) + 1e-6
        F[:, 0] += np.where(hit, vx / vn * pen, 0).sum(1)
        F[:, 1] += np.where(hit, vy / vn * pen, 0).sum(1)
        for fx0, fy0, fx1, fy1 in fixed:                                   # corner notes
            ox_ = (Wd + (fx1 - fx0)) / 2 - np.abs(Cc[:, 0] - (fx0 + fx1) / 2); oy_ = (Hd + (fy1 - fy0)) / 2 - np.abs(Cc[:, 1] - (fy0 + fy1) / 2)
            h_ = (ox_ > 0) & (oy_ > 0)
            F[:, 1] += np.where(h_ & (oy_ <= ox_), np.sign(Cc[:, 1] - (fy0 + fy1) / 2 + 1e-3) * (oy_ + 1), 0)
            F[:, 0] += np.where(h_ & (oy_ > ox_), np.sign(Cc[:, 0] - (fx0 + fx1) / 2 + 1e-3) * (ox_ + 1), 0)
        F += 0.04 * (C0 - Cc)
        step = np.clip(F * 0.55, -7, 7)
        Cc += step
        Cc[:, 0] = np.clip(Cc[:, 0], Wd / 2, Wp - Wd / 2); Cc[:, 1] = np.clip(Cc[:, 1], Hd / 2, Hp - Hd / 2)
    # 3) audit: hide the worst offenders that still overlap another label or sit on a marker
    alive = np.ones(n, dtype=bool)
    def bad(k):
        if not alive[k]:
            return 0.0
        sc = 0.0
        for q in range(n):
            if q != k and alive[q]:
                ox = (Wd[k] + Wd[q]) / 2 - abs(Cc[k, 0] - Cc[q, 0]); oy = (Hd[k] + Hd[q]) / 2 - abs(Cc[k, 1] - Cc[q, 1])
                if ox > 0 and oy > 0:
                    sc += ox * oy / min(Wd[k] * Hd[k], Wd[q] * Hd[q])
        for j in range(len(MX)):
            ox = min(Cc[k, 0] + Wd[k] / 2, MX[j] + MR[j]) - max(Cc[k, 0] - Wd[k] / 2, MX[j] - MR[j]); oy = min(Cc[k, 1] + Hd[k] / 2, MY[j] + MR[j]) - max(Cc[k, 1] - Hd[k] / 2, MY[j] - MR[j])
            if ox > 0 and oy > 0:
                sc += 0.6 * ox * oy / (Wd[k] * Hd[k])
        return sc
    for _ in range(n):
        sc = np.array([bad(k) for k in range(n)])
        if sc.max() <= 0.05:
            break
        alive[int(sc.argmax())] = False
    # 4) draw as annotations (leader line when the label is away from its bubble)
    placed = 0
    for k, it in enumerate(items):
        if not alive[k]:
            continue
        placed += 1
        dx, dy = float(Cc[k, 0] - P[k, 0]), float(Cc[k, 1] - P[k, 1])
        far = math.hypot(dx, dy) > it["r"] + max(it["w"], it["h"]) / 2 + 5
        fig.add_annotation(x=it["x"], y=it["y"], xref="x", yref="y", ax=dx, ay=dy, axref="pixel", ayref="pixel", text=it["s"], showarrow=True, arrowhead=0,
                           arrowwidth=0.9, arrowcolor=C["muted"] if far else "rgba(0,0,0,0)", standoff=int(it["r"]) + 1, xanchor="center", yanchor="middle",
                           font=dict(size=it["fs"], color=it["col"]), bgcolor="rgba(255,255,255,.86)", borderpad=1, opacity=1)
    STATS.append((n, placed, n - placed))
    for t in labs:                                                        # keep markers + hover text, drop the in-trace text
        t.mode = t.mode.replace("+text", "").replace("text+", "")


def re_strip(s):
    import re
    return re.sub(r"<[^>]+>", "", str(s))


def fix_figure(fig, W, H):
    try:
        clamp_bubbles(fig)
        fix_secondary_axes(fig)
        fix_legend_margin(fig, W)
        place_labels(fig, W, H)
    except Exception as e:                                                # never break a page because of layout polish
        STATS.append(("error", str(e)[:120], 0))
    return fig
