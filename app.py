"""UEFA EURO 2024 Analytics - multipage Streamlit dashboard.   Run:  streamlit run app.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import streamlit as st
from PIL import Image

st.set_page_config(page_title="UEFA EURO 2024 Analytics", page_icon=Image.open(ROOT / "assets" / "logo.png"), layout="wide",
                   initial_sidebar_state="expanded")

from lib import ui  # noqa: E402

ui.setup()
pages = {
    "🏆 Tournament": [
        st.Page("views/home.py", title="Tournament Overview", icon="🏠", default=True),
        st.Page("views/standings.py", title="Standings & Journey", icon="📋"),
    ],
    "➡️ Passing": [
        st.Page("views/player_pass_map.py", title="Player Pass Map", icon="🎯"),
        st.Page("views/team_networks.py", title="Team Pass Networks", icon="🕸️"),
        st.Page("views/progression.py", title="Progression & Verticality", icon="🚀"),
    ],
    "🥅 Attack": [
        st.Page("views/chance_creation.py", title="Chance Creation", icon="🧠"),
        st.Page("views/shots.py", title="Shots & Finishing", icon="🔥"),
    ],
    "🛡️ Defence & Style": [
        st.Page("views/defence.py", title="Defence & Pressing", icon="🛡️"),
        st.Page("views/style.py", title="Team Style DNA", icon="🧬"),
    ],
    "🧊 360 Insights": [
        st.Page("views/pressing.py", title="Real Pressing", icon="🔥"),
        st.Page("views/line_breaks.py", title="Line-Breaking Passes", icon="🧱"),
        st.Page("views/under_pressure.py", title="Passing Under Pressure", icon="😤"),
        st.Page("views/team_shape.py", title="Team Shape", icon="🧭"),
        st.Page("views/shot_context.py", title="Shot Context", icon="🎯"),
        st.Page("views/carries.py", title="Carries & Receiving", icon="🏃"),
        st.Page("views/match_360.py", title="Match 360 Report", icon="🧊"),
        st.Page("views/tactical_lab.py", title="Tactical Lab 360", icon="🧪"),
    ],
    "👥 People": [
        st.Page("views/player_explorer.py", title="Player Explorer", icon="⭐"),
        st.Page("views/squads.py", title="Squads & Demographics", icon="👥"),
    ],
    "🔍 Compare & Analyse": [
        st.Page("views/head_to_head.py", title="Team Head-to-Head", icon="🆚"),
        st.Page("views/match_deep_dive.py", title="Match Deep-Dive", icon="🔬"),
        st.Page("views/insights_lab.py", title="Insights Lab", icon="💡"),
    ],
}
try:
    nav = st.navigation(pages, expanded=True)          # every section open, all 14 pages visible
except TypeError:                                      # older Streamlit without the argument
    nav = st.navigation(pages)
ui.sidebar()
nav.run()
