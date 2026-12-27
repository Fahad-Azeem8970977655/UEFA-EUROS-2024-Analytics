"""UI helpers: global CSS, page header, KPI cards, numbered chart cards (no overlap: fixed row heights)."""
import html
import inspect
from pathlib import Path

import streamlit as st

from . import data as D, layout as lay
from .theme import C

ROOT = Path(__file__).resolve().parent.parent
CSS = f"""
<style>
.stApp {{ background: #FFFFFF; color: {C['ink']}; }}
.block-container, div[data-testid="stMainBlockContainer"] {{ padding-top: 4rem !important; max-width: 1650px; }}
header[data-testid="stHeader"] {{ background: rgba(255,255,255,.85); }}
/* ---------- dark sidebar (the only dark surface besides the KPI cards) ---------- */
section[data-testid="stSidebar"] {{ background: linear-gradient(180deg,#06196A 0%,#030A2B 100%); border-right:1px solid rgba(11,26,82,.25); }}
section[data-testid="stSidebar"] *, section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] span, section[data-testid="stSidebar"] a {{ color:#EAF0FF !important; }}
section[data-testid="stSidebar"] a[aria-current="page"], section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: rgba(255,255,255,.16) !important; border-radius:10px; }}
section[data-testid="stSidebar"] a:hover {{ background: rgba(255,255,255,.09) !important; border-radius:10px; }}
section[data-testid="stSidebar"] .side-k b {{ color:#FFC21A !important; }}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color:#B9C6F5 !important; }}
div[data-testid="stImage"] img {{ border-radius: 18px; }}
.ph {{ margin: 0 0 .6rem 0; }}
.ph h1 {{ font-size: 2.05rem; font-weight: 800; margin: 0; padding: 0; letter-spacing:.2px; color:{C['ink']}; }}
.ph p {{ color:{C['muted']}; margin:.15rem 0 0 0; font-size:.98rem; }}
.ph .bar {{ height:4px; width:120px; border-radius:4px; margin-top:.5rem; background: linear-gradient(90deg,{C['yellow']},{C['red']},{C['green']},{C['sky']}); }}
/* ---------- KPI cards: equal height, value font scales to the card width (never cut off), no mid-word breaks ---------- */
.kpi {{ container-type:inline-size; display:flex; flex-direction:column; height:150px; box-sizing:border-box; overflow:hidden;
        background: linear-gradient(135deg,{C['card2']},{C['card']}); border:1px solid rgba(11,26,82,.35); border-radius:16px;
        padding:12px 14px; box-shadow:0 6px 16px rgba(11,26,82,.22); }}
.kpi .e {{ font-size:1.2rem; line-height:1.2; }}
.kpi .v {{ font-weight:800; color:{C['yellow']}; line-height:1.12; margin-top:2px; white-space:normal; overflow-wrap:normal; word-break:normal; hyphens:none; }}
.kpi .l {{ font-size:.66rem; color:#AEBDF2; text-transform:uppercase; letter-spacing:.5px; line-height:1.2; margin-top:3px; overflow-wrap:normal; word-break:normal; hyphens:none; }}
.kpi .s {{ margin-top:auto; font-size:.74rem; line-height:1.25; color:#FFFFFF; opacity:.92; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }}
.kpi-wide {{ height:auto; min-height:130px; }}
.kpi-wide .s {{ display:block; -webkit-line-clamp:unset; margin-top:6px; }}
/* ---------- chart cards ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:16px; background:#FFFFFF; border:1px solid #D5DDF5; box-shadow:0 4px 14px rgba(11,26,82,.08); }}
.ch {{ font-weight:700; font-size:1rem; display:flex; align-items:center; gap:9px; margin-bottom:.1rem; color:{C['ink']}; }}
.ch .n {{ background:{C['yellow']}; color:{C['ink']}; border-radius:50%; min-width:24px; height:24px; display:inline-flex; align-items:center; justify-content:center; font-size:.8rem; font-weight:800; }}
.ins {{ font-size:.82rem; color:{C['ink']}; background:rgba(255,194,26,.16); border-left:3px solid {C['yellow']};
        padding:.45rem .65rem; border-radius:6px; margin-top:.15rem; }}
.sec {{ font-weight:700; font-size:1.05rem; margin:1rem 0 .3rem 0; color:#003DE9; }}
.side-k {{ font-size:.86rem; line-height:1.9; }}
</style>
"""

CONTENT_W = 880                                       # conservative estimate of the usable page width (px)
_HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def header(emoji, title, subtitle):
    st.markdown(f'<div class="ph"><h1>{emoji} {title}</h1><p>{subtitle}</p><div class="bar"></div></div>', unsafe_allow_html=True)


SHORT_LABEL = {
    "Assists (goal passes)": "Assists", "Set-piece key passes": "Set-piece key", "Fewest conceded / match": "Best defence", "Most aggressive press (proxy)": "Top press",
    "Most defensive actions": "Def. actions", "Hardest to break into": "Tightest box", "Matches played": "Matches", "Points (90 min)": "Points",
    "Direct meeting": "Met in", "Progressive passes": "Progressive", "Penalty shootouts": "Shootouts", "Unluckiest team": "Unluckiest", "Luckiest team": "Luckiest",
    "Most set-piece reliant": "Set-piece use", "Pass accuracy fade": "Accuracy fade", "Best on the break": "Best counter", "Possession without purpose": "Empty ball",
    "Shots (on target)": "Shots (SoT)", "Avg pass length": "Pass length", "Most progressive team": "Most progress", "Most vertical team": "Most vertical",
    "Most patient team": "Most patient", "Final-third entries": "Final third", "Box entries by pass": "Box entries", "Avg shot distance": "Shot distance",
    "Most valuable squad": "Priciest squad", "Most valuable player": "Top value", "Biggest club supplier": "Top club", "Most rotated team": "Most rotated",
    "Extra-time games": "Extra time", "Most possession": "Possession", "Progressive / match": "Prog. / match", "Box entries / match": "Box / match",
    "Counter-press": "Counter-press", "Best counter-press": "Counter-press", "Open conversion": "Open conv.", "Defenders in way": "Defenders", "Nearest defender": "Nearest def.", "Into final third": "Final third",
    "Best open finisher": "Open finisher", "Biggest stretch": "Max stretch", "Players in view": "In view", "Pressed pass %": "Pressed pass %", "Most aggressive press": "Top press", "Fewest conceded": "Best defence", "Best attack": "Best attack", "Best defence": "Best defence", "Oldest squad": "Oldest squad",
}


def _vstyle(value):
    """Font size that always fits the card: scales with the card width (container query units) and the text length."""
    v = str(value)
    n = len(v)
    words = max((len(w) for w in v.split()), default=1)
    if n <= 9:
        eff, cap, base = max(n, 3), 1.7, 1.15
    else:
        eff, cap, base = max(words, (n + 1) // 2 + 1), 1.3, 1.0
    return f"font-size:{base}rem;font-size:clamp(.78rem, calc((100cqw - 6px) / {0.62 * eff:.2f}), {cap}rem);"


def kpis(items):
    """items: list of (emoji, label, value, sub). Labels are shortened, values scale to fit, all cards have the same height."""
    cols = st.columns(len(items))
    for col, (e, label, value, sub) in zip(cols, items):
        label = SHORT_LABEL.get(label, label)
        col.markdown(f'<div class="kpi" title="{html.escape(f'{label}: {value} - {sub}', quote=True)}"><div class="e">{e}</div><div class="v" style="{_vstyle(value)}">{value}</div>'
                     f'<div class="l">{label}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)
    st.write("")


def section(text):
    st.markdown(f'<div class="sec">{text}</div>', unsafe_allow_html=True)


_DF_WIDTH = "width" in inspect.signature(st.dataframe).parameters


def table(df, **kw):
    if _DF_WIDTH:
        st.dataframe(df, width="stretch", **kw)
    else:
        st.dataframe(df, use_container_width=True, **kw)


def plot(fig, key):
    cfg = {"displayModeBar": False}
    if _HAS_WIDTH:
        st.plotly_chart(fig, width="stretch", key=key, config=cfg)
    else:
        st.plotly_chart(fig, use_container_width=True, key=key, config=cfg)


def render(charts, layout, page):
    """charts: list of (title, insight, fig) - exactly 7. layout: list of (weights, height) rows; charts fill rows in order.
    Every chart in a row shares the same height, so cards never overlap."""
    i = 0
    for weights, height in layout:
        cols = st.columns(weights, gap="medium")
        tot = sum(weights)
        for col, wgt in zip(cols, weights):
            if i >= len(charts):
                break
            title, insight, fig = charts[i]
            with col:
                with st.container(border=True):
                    st.markdown(f'<div class="ch"><span class="n">{i + 1}</span>{title}</div>', unsafe_allow_html=True)
                    fig.update_layout(height=height, meta=dict(est_w=CONTENT_W * wgt / tot - 70))      # the audit tools read the width the layout engine assumed
                    lay.fix_figure(fig, CONTENT_W * wgt / tot - 70, height)      # no overlapping labels / legends / bubbles
                    plot(fig, f"{page}_{i}")
                    st.markdown(f'<div class="ins">💡 {insight}</div>', unsafe_allow_html=True)
            i += 1
    assert i == len(charts) == 7, f"{page}: expected 7 charts, got {len(charts)}"


def sidebar():
    f, p, s = D.fixtures(), D.passes(), D.shots()
    with st.sidebar:
        st.image(str(ROOT / "assets" / "logo.png"), width=150)
        st.markdown(
            f'<div class="side-k">⚽ <b>{len(f)}</b> matches &nbsp;•&nbsp; 🥅 <b>{int(f.total_goals.sum())}</b> goals<br>'
            f'🌍 <b>{len(D.teams())}</b> teams &nbsp;•&nbsp; 👤 <b>{len(D.raw()["Players"])}</b> players<br>'
            f'➡️ <b>{len(p):,}</b> passes &nbsp;•&nbsp; 🎯 <b>{len(s):,}</b> shots<br>🧊 <b>{int(D.raw()["360_Frames_Summary"].frames.sum()):,}</b> 360 freeze-frames</div>', unsafe_allow_html=True)
        st.caption("💬 Crowded charts hide some labels automatically so nothing overlaps - hover any point to see its name.")
        st.caption("Data: FotMob (stats, shots) + StatsBomb Open Data (pass coordinates). Personal / educational use.")
