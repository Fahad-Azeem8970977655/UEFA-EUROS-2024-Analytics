"""Data layer: reads the Excel workbook once (then a fast pickle cache) and derives the analysis tables."""
import json
import re
import unicodedata
from math import exp, factorial
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "fotmob_euro2024_full_UPDATED.xlsx"
VIEWER = ROOT / "data" / "viewer"
GOAL = (120.0, 40.0)                                    # centre of the goal in pitch units


def _clean(df):
    for c in df.columns:                                 # plain object strings: safest for plotly / pandas versions
        s = df[c]
        if not (pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s) or pd.api.types.is_datetime64_any_dtype(s)):
            df[c] = s.astype(object)
    return df


CACHE_DIR = ROOT / "data" / "cache"


def _to_parquet(d, path):
    d = d.copy()
    for c in d.columns:
        if d[c].dtype == object:
            try:
                pa.array(d[c], from_pandas=True)
            except Exception:
                d[c] = d[c].astype(str)
    d.to_parquet(path, index=False)


class _Lazy(dict):
    """Sheets read from the parquet cache the first time they are used (keeps memory low and start-up fast)."""

    def __init__(self, names):
        super().__init__()
        self._names = list(names)

    def __getitem__(self, k):
        if not dict.__contains__(self, k):
            if k not in self._names:
                raise KeyError(k)
            dict.__setitem__(self, k, _clean(pd.read_parquet(CACHE_DIR / f"{k}.parquet")))
        return dict.__getitem__(self, k)

    def __contains__(self, k):
        return k in self._names

    def __iter__(self):
        return iter(self._names)

    def __len__(self):
        return len(self._names)

    def keys(self):
        return list(self._names)

    def items(self):
        return [(k, self[k]) for k in self._names]

    def values(self):
        return [self[k] for k in self._names]

    def get(self, k, default=None):
        return self[k] if k in self._names else default


@st.cache_resource(show_spinner="Loading the Euro 2024 workbook (first start builds a fast cache, about 2-3 minutes)...")
def raw():
    """All sheets of the master workbook. A per-sheet Parquet cache (rebuilt when the Excel file changes) makes later starts take seconds."""
    size = XLSX.stat().st_size if XLSX.exists() else -1
    man = CACHE_DIR / "manifest.json"
    if man.exists():
        try:
            m = json.load(open(man))
            if (size == -1 or m.get("xlsx_size") == size) and all((CACHE_DIR / f"{s}.parquet").exists() for s in m["sheets"]):
                return _Lazy(m["sheets"])
        except Exception:
            pass
    x = {k: _clean(v) for k, v in pd.read_excel(XLSX, sheet_name=None).items()}
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for k, v in x.items():
            _to_parquet(v, CACHE_DIR / f"{k}.parquet")
        json.dump({"xlsx_size": size, "sheets": list(x)}, open(man, "w"))
    except Exception:
        pass
    return x


def norm(s):
    s = str(s).replace("\u0131", "i").replace("\u00df", "ss")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


def short(n):
    t = str(n).split()
    return str(n) if len(t) <= 2 else f"{t[0][0]}. {t[-1]}"


# ------------------------------------------------------------------ fixtures / teams
@st.cache_data(show_spinner=False)
def fixtures():
    f = raw()["Fixtures"].copy()
    f["date"] = pd.to_datetime(f["date_utc"], errors="coerce", utc=True).dt.tz_localize(None)
    f["stage"] = f["stage"].astype(str)
    f["stage_grp"] = np.where(f["stage"].str.startswith("Group"), "Group Stage", f["stage"])
    f["matchday"] = pd.to_numeric(f["stage"].str.extract(r"matchday (\d)")[0], errors="coerce")
    f["total_goals"] = f["home_goals"] + f["away_goals"]
    f["label"] = f["home"] + " " + f["home_goals"].astype(int).astype(str) + "-" + f["away_goals"].astype(int).astype(str) + " " + f["away"]
    return f.sort_values("date").reset_index(drop=True)


@st.cache_data(show_spinner=False)
def teams():
    return sorted(raw()["Standings"]["team"].unique())


@st.cache_data(show_spinner=False)
def team_match():
    t = raw()["Match_Team_Wide"].copy()
    f = fixtures().set_index("match_id")
    home = t["side"] == "home"
    t["gf"] = np.where(home, t["match_id"].map(f["home_goals"]), t["match_id"].map(f["away_goals"]))
    t["ga"] = np.where(home, t["match_id"].map(f["away_goals"]), t["match_id"].map(f["home_goals"]))
    t["pts"] = np.where(t["gf"] > t["ga"], 3, np.where(t["gf"] == t["ga"], 1, 0))
    t["stage_grp"] = t["match_id"].map(f["stage_grp"])
    t["date"] = t["match_id"].map(f["date"])
    # a few matches lack the total "Passes" - rebuild it from accurate passes and the completion % (fallback: StatsBomb count)
    lt = raw()["Match_Team_Stats"]
    ap = lt[(lt["stat"] == "Accurate passes") & lt["percent"].notna()].drop_duplicates(["match_id", "team"]).set_index(["match_id", "team"])
    est = (ap["value"] / ap["percent"] * 100).round().to_dict()
    miss = t["Passes"].isna()
    t.loc[miss, "Passes"] = [est.get((m, tm_), np.nan) for m, tm_ in zip(t.loc[miss, "match_id"], t.loc[miss, "team"])]
    miss = t["Passes"].isna()
    if miss.any():
        sbc = raw()["StatsBomb_Passes"].groupby(["fotmob_match_id", "team_fotmob_name"]).size().to_dict()
        t.loc[miss, "Passes"] = [sbc.get((m, tm_), np.nan) for m, tm_ in zip(t.loc[miss, "match_id"], t.loc[miss, "team"])]
    t["xg"] = t["Expected goals (xG)"]
    key = t.set_index(["match_id", "team"])["xg"].to_dict()
    t["xga"] = [key.get((m, o), np.nan) for m, o in zip(t["match_id"], t["opponent"])]
    return t


@st.cache_data(show_spinner=False)
def team_stats():
    return raw()["Team_Stats_Wide"].copy()


def _pois(k, lam):
    return exp(-lam) * lam ** k / factorial(k)


@st.cache_data(show_spinner=False)
def xpts():
    """Expected points per team from match xG (independent Poisson scorelines) vs actual points (90-minute result)."""
    t = team_match()
    rows = []
    for m, g in t.groupby("match_id"):
        if len(g) != 2 or g["xg"].isna().any():
            continue
        a, b = g.iloc[0], g.iloc[1]
        pa = np.array([_pois(i, max(a["xg"], 0.01)) for i in range(11)])
        pb = np.array([_pois(i, max(b["xg"], 0.01)) for i in range(11)])
        M = np.outer(pa, pb)
        win_a, draw, win_b = np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()
        for r, w, l in ((a, win_a, win_b), (b, win_b, win_a)):
            rows.append(dict(match_id=m, team=r["team"], xpts=3 * w + draw, pts=r["pts"], stage_grp=r["stage_grp"], xg=r["xg"], xga=r["xga"], gf=r["gf"], ga=r["ga"]))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ players
POS_MAP = {"Keeper": "GK", "keeper": "GK", "Center Back": "DEF", "Right Back": "DEF", "Left Back": "DEF", "Left Wing-Back": "DEF",
           "Right Wing-Back": "DEF", "defender": "DEF", "Defensive Midfielder": "MID", "Central Midfielder": "MID",
           "Attacking Midfielder": "MID", "Right Midfielder": "MID", "Left Midfielder": "MID", "midfielder": "MID",
           "Striker": "FWD", "Right Winger": "FWD", "Left Winger": "FWD", "forward": "FWD"}


@st.cache_data(show_spinner=False)
def players():
    p = raw()["Players"].copy()
    p = p[p["position_group"].isin(POS_MAP)].copy()
    p["pos"] = p["position_group"].map(POS_MAP)
    w = raw()["Player_Stats_Wide"].drop(columns=["name", "team", "position_group", "club", "age"], errors="ignore")
    return p.merge(w, on="player_id", how="left")


@st.cache_data(show_spinner=False)
def squads():
    s = raw()["Team_Squads_Euro2024"].copy()
    s["pos"] = s["position_group"].map(POS_MAP)
    return s


# ------------------------------------------------------------------ StatsBomb passes (start/end coordinates)
@st.cache_data(show_spinner=False)
def name_map():
    """StatsBomb full legal names -> FotMob display names (same team, best token overlap). Uses every sheet that names players."""
    R = raw()
    P = R["Players"]
    fm = {t: [(r.name, set(norm(r.name).split())) for r in g.itertuples()] for t, g in P.groupby("team")}
    S = R["StatsBomb_Passes"]
    parts = [S[["team_fotmob_name", "player"]].rename(columns={"team_fotmob_name": "team", "player": "n"}),
             S[["team_fotmob_name", "recipient"]].rename(columns={"team_fotmob_name": "team", "recipient": "n"})]
    for sh in ("360_Pressures", "360_Carries", "360_Shots", "360_Player_Pressing", "360_Player_LineBreak", "360_Player_UnderPressure", "360_Player_Carries_Recv"):
        if sh in R:
            parts.append(R[sh][["team", "player"]].rename(columns={"player": "n"}))
    r360 = R["360_Passes"] if "360_Passes" in R else None
    if r360 is not None:
        parts.append(r360[["team", "recipient"]].rename(columns={"recipient": "n"}))
    pairs = pd.concat(parts).dropna().drop_duplicates()
    out = {}
    for team, n in pairs.itertuples(index=False):
        toks, best, bs = set(norm(n).split()), None, (0, 0)
        for name, ft in fm.get(team, []):
            ov = len(toks & ft)
            sc = (ov, ov / max(len(ft), 1))
            if ov >= 1 and sc[1] >= 0.5 and sc > bs:
                best, bs = name, sc
        out[(team, n)] = best or short(n)
    return out


@st.cache_resource(show_spinner="Preparing 53,888 passes…")   # large read-only table: shared, never copied
def passes():
    p = raw()["StatsBomb_Passes"].copy()
    f = fixtures().set_index("match_id")
    p["match_id"] = p["fotmob_match_id"]
    p["team"] = p["team_fotmob_name"]
    p = p[p["match_id"].isin(f.index)].copy()
    p["opponent"] = np.where(p["team"] == p["match_id"].map(f["home"]), p["match_id"].map(f["away"]), p["match_id"].map(f["home"]))
    nm = name_map()
    p["passer"] = [nm.get((t, n), short(n)) for t, n in zip(p["team"], p["player"])]
    p["receiver"] = [nm.get((t, n), short(n)) if isinstance(n, str) else None for t, n in zip(p["team"], p["recipient"])]
    p["done"] = p["outcome"].eq("Complete")
    p["dx"] = p["end_x"] - p["x"]
    p["d0"] = np.hypot(GOAL[0] - p["x"], GOAL[1] - p["y"])
    p["d1"] = np.hypot(GOAL[0] - p["end_x"], GOAL[1] - p["end_y"])
    p["progressive"] = p["done"] & (p["d1"] <= 0.75 * p["d0"]) & (p["dx"] > 0)
    in_box = lambda x, y: (x >= 102) & (y >= 18) & (y <= 62)
    p["box_entry"] = p["done"] & in_box(p["end_x"], p["end_y"]) & ~in_box(p["x"], p["y"])
    p["final_third_entry"] = p["done"] & (p["x"] < 80) & (p["end_x"] >= 80)
    p["key_pass"] = p["shot_assist"].astype(bool) | p["goal_assist"].astype(bool)
    p["lane_start"] = pd.cut(p["y"], [-1, 26.67, 53.33, 81], labels=["Left", "Centre", "Right"]).astype(object)
    p["lane_end"] = pd.cut(p["end_y"], [-1, 26.67, 53.33, 81], labels=["Left", "Centre", "Right"]).astype(object)
    p["third"] = pd.cut(p["x"], [-1, 40, 80, 121], labels=["Defensive third", "Middle third", "Final third"]).astype(object)
    p["len_cat"] = pd.cut(p["length"], [-1, 15, 30, 200], labels=["Short (<15)", "Medium (15-30)", "Long (30+)"]).astype(object)
    p["minute_bin"] = pd.cut(p["minute"], [-1, 15, 30, 45, 60, 75, 90, 200], labels=["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]).astype(object)
    p["stage_grp"] = p["match_id"].map(f["stage_grp"])
    for c in ("shot_assist", "goal_assist", "cross", "through_ball"):
        p[c] = p[c].astype(bool)
    return p


# ------------------------------------------------------------------ shots (FotMob, rescaled to the 120 x 80 pitch)
@st.cache_data(show_spinner=False)
def shots():
    s = raw()["Shots"].copy()
    s = s[~s["is_shootout"].astype(bool) & ~s["own_goal"].astype(bool)].copy()
    s["px"] = s["x"] * 120 / 105
    s["py"] = s["y"] * 80 / 68
    s["goal"] = s["event_type"].eq("Goal")
    s["res"] = s["event_type"].map({"Goal": "Goal", "AttemptSaved": "Saved", "Miss": "Off target", "Post": "Post"}).fillna("Other")
    s.loc[s["blocked"].astype(bool), "res"] = "Blocked"
    s.loc[s["goal"], "res"] = "Goal"
    s["dist"] = np.hypot(GOAL[0] - s["px"], GOAL[1] - s["py"])
    s["xg"] = s["xg"].fillna(0)
    s["stage_grp"] = s["stage"].astype(str).str.replace(r"^Group.*", "Group Stage", regex=True)
    return s


# ------------------------------------------------------------------ team style features (for the DNA / clustering page)
STYLE_COLS = {
    "possession": "Possession %", "passes_pm": "Passes / match", "pass_len": "Avg pass length", "verticality": "Verticality",
    "long_share": "Long-pass share %", "prog_pm": "Progressive passes / match", "box_pm": "Box entries / match",
    "cross_pm": "Crosses / match", "wide_share": "Wide-lane share %", "shots_pm": "Shots / match", "xg_pm": "xG / match",
    "def_pm": "Tackles+interceptions / match", "box_touch": "Touches in opp. box / match", "fouls_pm": "Fouls / match",
}


@st.cache_data(show_spinner=False)
def style_features():
    p, t = passes(), team_match()
    g = p.groupby("team")
    n_m = t.groupby("team")["match_id"].nunique()
    fwd = p.assign(f=p["dx"].clip(lower=0)).groupby("team")["f"].sum() / g["length"].sum()
    out = pd.DataFrame({
        "possession": t.groupby("team")["Ball possession"].mean(),
        "passes_pm": g.size() / n_m,
        "pass_len": g["length"].mean(),
        "verticality": fwd,
        "long_share": g["len_cat"].apply(lambda s: (s == "Long (30+)").mean() * 100),
        "prog_pm": g["progressive"].sum() / n_m,
        "box_pm": g["box_entry"].sum() / n_m,
        "cross_pm": g["cross"].sum() / n_m,
        "wide_share": g["lane_start"].apply(lambda s: s.isin(["Left", "Right"]).mean() * 100),
        "shots_pm": t.groupby("team")["Total shots"].mean(),
        "xg_pm": t.groupby("team")["xg"].mean(),
        "def_pm": t.assign(d=t["Tackles"] + t["Interceptions"]).groupby("team")["d"].mean(),
        "box_touch": t.groupby("team")["Touches in opposition box"].mean(),
        "fouls_pm": t.groupby("team")["Fouls committed"].mean(),
    })
    return out.dropna()


def pca_kmeans(feat, k=4, seed=7):
    """Tiny numpy PCA + k-means (no scikit-learn needed). Returns (scores[n,2], labels, z-scored features, explained%)."""
    Z = (feat - feat.mean()) / feat.std(ddof=0).replace(0, 1)
    U, S, Vt = np.linalg.svd(Z.values, full_matrices=False)
    sc = U[:, :2] * S[:2]
    expl = (S ** 2 / (S ** 2).sum())[:2] * 100
    rng, best = np.random.default_rng(seed), None
    X = Z.values
    for _ in range(12):
        cen = X[rng.choice(len(X), k, replace=False)]
        for _ in range(50):
            lab = np.argmin(((X[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
            new = np.array([X[lab == j].mean(0) if (lab == j).any() else cen[j] for j in range(k)])
            if np.allclose(new, cen):
                break
            cen = new
        inertia = ((X - cen[lab]) ** 2).sum()
        if best is None or inertia < best[0]:
            best = (inertia, lab)
    return sc, best[1], Z, expl


STYLE_SHORT = {"possession": "Possession", "passes_pm": "Passes", "pass_len": "Pass length", "verticality": "Verticality", "long_share": "Long balls",
               "prog_pm": "Progressive", "box_pm": "Box entries", "cross_pm": "Crosses", "wide_share": "Wide play", "shots_pm": "Shots", "xg_pm": "xG",
               "def_pm": "Def. actions", "box_touch": "Box touches", "fouls_pm": "Fouls"}


def short_stat(s):
    for a, b in (("per 90", "/90"), ("Successful", "Succ."), ("Accurate", "Acc."), ("Defensive contributions", "Def. contrib."), ("Shots on target", "On target"),
                 ("Interceptions", "Intercept."), ("Expected", "x"), ("percentage (%)", "%"), ("Goals prevented", "Goals prev.")):
        s = s.replace(a, b)
    return s


def fmt(n, d=0):
    return f"{n:,.{d}f}"


# =====================================================================================================================
# StatsBomb 360 analysis (pressing, line-breaking passes, passing under pressure, team shape, shot context, carries)
# =====================================================================================================================
def _fm(df):
    """Use the FotMob match id as match_id (the id used everywhere else in the dashboard); keep the StatsBomb id as sb_match_id."""
    df = df.copy()
    if "fotmob_match_id" in df:
        df["sb_match_id"] = df["match_id"]
        df["match_id"] = pd.to_numeric(df["fotmob_match_id"], errors="coerce")
        df = df[df["match_id"].notna()].copy()
        df["match_id"] = df["match_id"].astype(int)
    return df


def _num(df, cols):
    for c in cols:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _bool(df, cols):
    for c in cols:
        if c in df:
            df[c] = df[c].map(lambda v: v is True or str(v).lower() in ("true", "1", "1.0")).astype(bool)
    return df


def _names(df, team_col, cols):
    nm = name_map()
    for src, dst in cols:
        df[dst] = [nm.get((t, n), short(n)) if isinstance(n, str) else None for t, n in zip(df[team_col], df[src])]
    return df


@st.cache_resource(show_spinner="Preparing 360 passes...")   # large read-only table: shared, never copied
def p360():
    p = _fm(raw()["360_Passes"])
    _num(p, ["x", "y", "end_x", "end_y", "length", "minute", "nearest_opp", "opp_within_3", "opp_within_5", "opp_bypassed_corridor", "opp_bypassed_depth", "recv_opp_ahead", "recv_opp_behind", "gain_to_goal"])
    _bool(p, ["completed", "open_play", "under_pressure", "forward", "progressive", "key_pass", "assist", "cross", "through_ball", "line_break", "between_lines"])
    _names(p, "team", [("player", "passer"), ("recipient", "receiver")])
    p["opponent"] = np.where(p["team"] == p["home"], p["away"], p["home"])
    p["pressured"] = p["under_pressure"] | (p["opp_within_3"].fillna(0) >= 1)
    p["minute_bin"] = pd.cut(p["minute"], [-1, 15, 30, 45, 60, 75, 90, 200], labels=["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]).astype(object)
    return p


@st.cache_resource(show_spinner=False)   # large read-only table: shared, never copied
def press_events():
    p = _fm(raw()["360_Pressures"])
    _num(p, ["x", "y", "minute", "duration"])
    _bool(p, ["counterpress", "regain_within_5s"])
    _names(p, "team", [("player", "presser")])
    if "home" in p:
        p["opponent"] = np.where(p["team"] == p["home"], p["away"], p["home"])
    p["minute_bin"] = pd.cut(p["minute"], [-1, 15, 30, 45, 60, 75, 90, 200], labels=["0-15", "15-30", "30-45", "45-60", "60-75", "75-90", "90+"]).astype(object)
    return p


@st.cache_data(show_spinner=False)
def press_team_match():
    return _fm(raw()["360_Team_Pressing"])


@st.cache_data(show_spinner=False)
def press_team():
    t = press_team_match()
    g = t.groupby("team")
    n = g["match_id"].nunique()
    out = pd.DataFrame({
        "matches": n,
        "pressures_pm": g["pressures"].sum() / n,
        "counterpress_share": g["counterpressures"].sum() / g["pressures"].sum() * 100,
        "regain_pct": g["regains_5s"].sum() / g["pressures"].sum() * 100,
        "counterpress_regain_pct": g["counterpress_regains"].sum() / g["counterpressures"].sum() * 100,
        "ppda": g["opponent_passes_in_zone"].sum() / g["defensive_actions_in_zone"].sum(),
        "att_third_pm": g["pressures_attacking_third"].sum() / n,
        "mid_third_pm": g["pressures_middle_third"].sum() / n,
        "def_third_pm": g["pressures_defensive_third"].sum() / n,
        "high_regains_pm": g["high_regains"].sum() / n,
    })
    out["press_x"] = (t["avg_pressure_x"] * t["pressures"]).groupby(t["team"]).sum() / g["pressures"].sum()
    return out


@st.cache_data(show_spinner=False)
def press_players():
    p = raw()["360_Player_Pressing"].copy()
    _names(p, "team", [("player", "name")])
    return p


@st.cache_resource(show_spinner=False)   # large read-only table: shared, never copied
def carries360():
    c = _fm(raw()["360_Carries"])
    _num(c, ["x", "y", "end_x", "end_y", "distance", "gain_to_goal", "duration", "ball_speed", "minute"])
    _bool(c, ["progressive", "into_final_third", "into_box", "under_pressure"])
    _names(c, "team", [("player", "carrier")])
    c["opponent"] = np.where(c["team"] == c["home"], c["away"], c["home"])
    return c


@st.cache_data(show_spinner=False)
def shots360():
    s = _fm(raw()["360_Shots"])
    _num(s, ["x", "y", "end_y", "end_z", "xg", "minute", "distance_to_goal", "defenders_in_triangle", "nearest_defender", "defenders_within_3", "keeper_x", "keeper_y", "keeper_off_line", "keeper_dist_to_shooter"])
    _bool(s, ["goal", "under_pressure", "open_chance", "keeper_in_triangle", "first_time"])
    _names(s, "team", [("player", "shooter")])
    s["tri"] = s["defenders_in_triangle"].clip(upper=3).map(lambda v: "3+" if v == 3 else (str(int(v)) if pd.notna(v) else "n/a"))
    s["opponent"] = s["opponent"].astype(object)
    return s


@st.cache_data(show_spinner=False)
def player_lb():
    p = raw()["360_Player_LineBreak"].copy()
    return _names(p, "team", [("player", "name")])


@st.cache_data(show_spinner=False)
def player_up():
    p = raw()["360_Player_UnderPressure"].copy()
    return _names(p, "team", [("player", "name")])


@st.cache_data(show_spinner=False)
def player_cr():
    p = raw()["360_Player_Carries_Recv"].copy()
    return _names(p, "team", [("player", "name")])


@st.cache_data(show_spinner=False)
def team_tab(sheet):
    return raw()[sheet].copy()


@st.cache_data(show_spinner=False)
def shape_summary():
    s = raw()["360_Team_Shape_Summary"].copy()
    return s


@st.cache_data(show_spinner=False)
def shape_5():
    return _fm(raw()["360_Team_Shape_5min"])


@st.cache_data(show_spinner=False)
def shape_min():
    return _fm(raw()["360_Team_Shape_Minute"])


# ---------- freeze-frame viewer data (positions of the frames behind line-breaking passes and shots)
@st.cache_data(show_spinner=False)
def viewer_frames():
    f = VIEWER / "viewer_frames.parquet"
    return pd.read_parquet(f) if f.exists() else None


@st.cache_data(show_spinner=False)
def viewer_positions():
    f = VIEWER / "viewer_positions.parquet"
    return pd.read_parquet(f) if f.exists() else None
