import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="DATA Football 2023/24", page_icon="⚽", layout="wide")

DEFAULT_FILE = "top5-players_CLEANED.csv"
STATS_COLS = [
    "xG","npxG","xAG","npxG+xAG","PrgC","PrgP","PrgR",
    "Gls_90","Ast_90","G+A_90","G-PK_90","G+A-PK_90",
    "xG_90","xAG_90","xG+xAG_90","npxG_90","npxG+xAG_90"
]

@st.cache_data(show_spinner=False)
def load_csv(file) -> pd.DataFrame:
    df = pd.read_csv(file)
    existing_stats = [c for c in STATS_COLS if c in df.columns]
    for c in existing_stats + ["Min","Age","90s","Gls","Ast","G+A"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "Pos" in df.columns:
        df["Pos"] = df["Pos"].astype(str).str.strip().replace({"": "Unknown"}).fillna("Unknown")
    else:
        df["Pos"] = "Unknown"
    return df

df = None
if Path(DEFAULT_FILE).exists():
    df = load_csv(DEFAULT_FILE)
else:
    up = st.file_uploader("Uploader 'top5-players_CLEANED.csv'", type=["csv"])
    if up:
        df = load_csv(up)

if df is None:
    st.stop()

name_col  = "Player" if "Player" in df.columns else df.columns[0]
team_col  = "Squad"  if "Squad"  in df.columns else None
lg_col    = "Comp"   if "Comp"   in df.columns else None
min_col   = "Min"    if "Min"    in df.columns else None
age_col   = "Age"    if "Age"    in df.columns else None
pos_col   = "Pos"

existing_stats = [c for c in STATS_COLS if c in df.columns]

st.sidebar.header("Filtres")

if lg_col:
    leagues = sorted([x for x in df[lg_col].dropna().unique().tolist()])
    sel_leagues = st.sidebar.multiselect("Ligue (Comp)", leagues, default=leagues)
else:
    sel_leagues = None

if team_col:
    teams = sorted([x for x in df[team_col].dropna().unique().tolist()])
    sel_teams = st.sidebar.multiselect("Équipe (Squad)", teams, default=[])
else:
    sel_teams = None

positions = sorted([x for x in df[pos_col].dropna().unique().tolist()])
sel_positions = st.sidebar.multiselect("Poste (Pos)", positions, default=positions)

if min_col and df[min_col].notna().any():
    min_min = int(np.nanmin(df[min_col])); max_min = int(np.nanmax(df[min_col]))
    v_min, v_max = st.sidebar.slider("Minutes (intervalle)", min_min, max_min, (min_min, max_min), step=90)
else:
    v_min, v_max = None, None

if age_col and df[age_col].notna().any():
    min_age = int(np.nanmin(df[age_col])); max_age = int(np.nanmax(df[age_col]))
    a_min, a_max = st.sidebar.slider("Âge (intervalle)", min_age, max_age, (min_age, max_age), step=1)
else:
    a_min, a_max = None, None

mask = pd.Series([True] * len(df))
if sel_leagues is not None and len(sel_leagues) > 0 and lg_col:
    mask &= df[lg_col].isin(sel_leagues)
if sel_teams:
    mask &= df[team_col].isin(sel_teams)
if sel_positions:
    mask &= df[pos_col].isin(sel_positions)
if v_min is not None:
    mask &= df[min_col].between(v_min, v_max)
if a_min is not None:
    mask &= df[age_col].between(a_min, a_max)

fdf = df.loc[mask].copy()

st.title("DATA Football 2023/24")
st.divider()

tab_overview, tab_compare, tab_team, tab_dualcat, tab_guide = st.tabs(
    [" Overview", " Compare Players", " Team & League", " Dual Category", "Metrics Guide"]
)

with tab_overview:
    st.subheader("Tableau d’ensemble")
    show_cols = [name_col, pos_col]
    for c in [team_col, lg_col, age_col, min_col, "Gls","Ast","G+A","xG","xAG","PrgP","PrgC","PrgR","xG_90","xAG_90","G+A_90"]:
        if c and c in fdf.columns and c not in show_cols:
            show_cols.append(c)
    st.dataframe(fdf[show_cols].reset_index(drop=True), use_container_width=True, hide_index=True)

ATT_METRICS = [c for c in ["Gls_90","G+A_90","xG_90","npxG_90","xAG_90","PrgC","PrgP"] if c in existing_stats]
MID_METRICS = [c for c in ["xAG_90","PrgP","PrgC","PrgR","G+A_90","xG_90"] if c in existing_stats]
DEF_METRICS = [c for c in ["PrgP","PrgR","PrgC","xAG_90"] if c in existing_stats]

def guess_role(pos: str) -> str:
    p = (pos or "").upper()
    if p.startswith("F") or p.startswith("W") or "FW" in p or "ST" in p: return "ATT"
    if p.startswith("M") or "AM" in p or "CM" in p or "DM" in p or "RM" in p or "LM" in p: return "MID"
    if p.startswith("D") or "CB" in p or "LB" in p or "RB" in p or "WB" in p: return "DEF"
    if "GK" in p: return "GK"
    return "MID"

def default_metric_set(role: str):
    if role == "ATT": return ATT_METRICS
    if role == "MID": return MID_METRICS
    if role == "DEF": return DEF_METRICS
    return [c for c in ["xG_90","xAG_90","G+A_90","PrgP","PrgC"] if c in existing_stats]

def make_percentile_frame(frame: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    out = {}
    for m in metrics:
        s = frame[m].astype(float)
        out[m] = s.rank(pct=True)*100.0
    return pd.DataFrame(out, index=frame.index)

def draw_radar(players_df: pd.DataFrame, metrics: list[str], title: str):
    perc = make_percentile_frame(fdf, metrics)
    fig = go.Figure()
    for _, row in players_df.iterrows():
        vals = perc.loc[row.name, metrics].tolist()
        fig.add_trace(go.Scatterpolar(r=vals + [vals[0]], theta=metrics + [metrics[0]], fill='toself', name=row[name_col]))
    fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0,100])), showlegend=True, title=title)
    st.plotly_chart(fig, use_container_width=True)

with tab_compare:
    st.subheader("Comparer des joueurs")
    candidates = fdf[name_col].unique().tolist()
    sel_players = st.multiselect("Joueurs", candidates, default=candidates[:2])
    if len(sel_players) > 0:
        first = fdf.loc[fdf[name_col]==sel_players[0]].head(1)
        role = guess_role(first[pos_col].iat[0] if len(first) else "MID")
        default_metrics = default_metric_set(role)
    else:
        default_metrics = default_metric_set("MID")
    metrics = st.multiselect("Métriques", existing_stats, default=default_metrics)
    if len(sel_players) >= 1 and len(metrics) >= 3:
        comp = fdf[fdf[name_col].isin(sel_players)][[name_col, pos_col, team_col, lg_col] + metrics]
        st.dataframe(comp.reset_index(drop=True), use_container_width=True, hide_index=True)
        draw_radar(comp.set_index(comp.index), metrics, "Radar (percentiles)")
        lines = []
        for m in metrics:
            if m in comp.columns:
                idx = comp[m].astype(float).idxmax()
                lines.append(f"- **{m}** → {comp.loc[idx, name_col]}")
        st.write("\n".join(lines))
    else:
        st.info("Sélectionne ≥1 joueur et ≥3 métriques pour tracer le radar.")

with tab_team:
    st.subheader("Vue Équipe & Ligue")
    if team_col and min_col:
        work = fdf.copy()
        work["90s_calc"] = work[min_col] / 90.0
        agg_cols = [c for c in ["xG","xAG","Gls","Ast","G+A"] if c in work.columns]
        g = work.groupby([lg_col, team_col], dropna=False)[agg_cols + ["90s_calc"]].sum()
        for c in agg_cols:
            g[c + "/90 (team)"] = g[c] / g["90s_calc"].replace(0,np.nan)
        keep = [c for c in g.columns if c.endswith("(team)")]
        g = g[keep].reset_index()
        st.dataframe(g, use_container_width=True, hide_index=True)
        if len(keep) > 0:
            ycol = st.selectbox("Indicateur", keep, index=0)
            fig = px.bar(g, x=team_col, y=ycol, color=lg_col)
            fig.update_layout(xaxis={'categoryorder':'total descending'})
            st.plotly_chart(fig, use_container_width=True)

with tab_dualcat:
    st.subheader("Dual Category")
    cat_options = []
    if lg_col: cat_options.append(lg_col)
    if team_col: cat_options.append(team_col)
    if pos_col: cat_options.append(pos_col)
    if len(cat_options) >= 2:
        left, right = st.columns(2)
        with left:
            cat_a = st.selectbox("Catégorie A (axe X)", cat_options, index=0)
        with right:
            default_b = 1 if len(cat_options) > 1 else 0
            cat_b = st.selectbox("Catégorie B (couleur)", cat_options, index=default_b)
        SIMPLE_METRICS = [m for m in ["xG_90","xAG_90","Gls_90","G+A_90","PrgP","PrgC"] if m in fdf.columns]
        if SIMPLE_METRICS:
            metric = st.selectbox("Métrique", SIMPLE_METRICS, index=0)
            use_cols = [cat_a, cat_b, metric]
            plot_df = fdf[use_cols].dropna()
            grouped = plot_df.groupby([cat_a, cat_b], dropna=False)[metric].mean().reset_index()
            fig = px.bar(grouped, x=cat_a, y=metric, color=cat_b, barmode="group")
            fig.update_layout(xaxis_title=cat_a, yaxis_title=f"Moyenne de {metric}", xaxis={'categoryorder': 'category ascending'}, legend_title=cat_b)
            st.plotly_chart(fig, use_container_width=True)

with tab_guide:
    st.subheader("Guide des métriques")
    METRIC_INFO = {
        "xG": ("Expected Goals cumulés", "xG total 12 ≈ volume d’occasions 'méritant' ~12 buts"),
        "xAG": ("Expected Assists", "≈ 0.25 xAG/90 → crée souvent des occasions dangereuses"),
        "PrgC": ("Conduites progressives", "Latéral/milieu qui remonte balle au pied → élevé"),
        "PrgP": ("Passes progressives", "Milieu relayeur/créateur qui casse des lignes"),
        "Gls_90": ("Buts par 90", "0.60 ≈ ~1 but / 1.5 match"),
        "G+A_90": ("Buts+PD par 90", "Impact direct par match"),
        "xG_90": ("xG par 90", "Occasions obtenues par match"),
        "xAG_90": ("xA par 90", "Création de tir par match")
    }
    rows = [{"Metric": k, "Description": v[0], "Exemple": v[1]} for k,v in METRIC_INFO.items()]
    guide_df = pd.DataFrame(rows).sort_values("Metric")
    st.dataframe(guide_df, use_container_width=True, hide_index=True)
 