import json
from pathlib import Path
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ui.charts_3d import (
    render_3d_hour_week_cityscape,
    render_3d_profit_surface,
    render_3d_store_towers,
)

st.set_page_config(
    page_title="Zippto Night Owl — Executive Analytics & 3D Command Center",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean SaaS Executive Theme (Stripe / Linear / Vercel inspired)
st.markdown(
    """
    <style>
    .block-container { padding-top: 0.9rem; padding-bottom: 2.5rem; max-width: 1460px; }
    header[data-testid="stHeader"] { background: rgba(248, 250, 252, 0.90); backdrop-filter: blur(8px); }
    section[data-testid="stSidebar"] { border-right: 1px solid #E2E8F0; background: #FFFFFF; }
    /* Clean Top Feature Header Bar */
    div[data-testid="stVerticalBlockBorderWrapper"]:has(.top-brand-anchor) {
        background: rgba(255, 255, 255, 0.96);
        backdrop-filter: blur(12px);
        border: 1px solid #E2E8F0 !important;
        border-radius: 14px !important;
        padding: 10px 14px 8px 14px !important;
        margin-bottom: 12px;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
        position: sticky;
        top: 2.8rem;
        z-index: 50;
    }
    .brand-row { display: flex; align-items: center; gap: 10px; padding-top: 3px; }
    .brand-logo { font-size: 1.45rem; line-height: 1; }
    .brand-name { font-size: 1.05rem; font-weight: 800; color: #0F172A; letter-spacing: -0.02em; line-height: 1.15; }
    .brand-meta { font-size: 0.72rem; color: #64748B; font-weight: 600; }
    .nav-divider { height: 1px; background: #F1F5F9; margin: 6px 0 8px 0; }
    /* Nav & Action button styling */
    div.stButton > button {
        border-radius: 9px;
        font-weight: 600;
        font-size: 0.80rem;
        padding: 0.36rem 0.55rem;
        border: 1px solid #E2E8F0;
        transition: all 0.14s ease;
    }
    div.stButton > button[kind="primary"] {
        background: #4F46E5;
        border-color: #4F46E5;
        color: #FFFFFF;
        box-shadow: 0 2px 8px rgba(79, 70, 229, 0.28);
    }
    div.stButton > button[kind="secondary"]:hover {
        border-color: #C7D2FE;
        background: #EEF2FF;
        color: #3730A3;
    }
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 13px 15px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }
    div[data-testid="stMetric"]:hover {
        border-color: #C7D2FE;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.08);
    }
    div[data-testid="stMetricLabel"] { font-size: 0.74rem; color: #64748B; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }
    div[data-testid="stMetricValue"] { font-size: 1.4rem; color: #0F172A; font-weight: 800; }
    .hero-card {
        background: linear-gradient(125deg, #0F172A 0%, #1E293B 60%, #312E81 100%);
        color: #F8FAFC;
        border-radius: 16px;
        padding: 20px 26px;
        margin-bottom: 14px;
        border: 1px solid rgba(255,255,255,0.08);
        box-shadow: 0 10px 30px rgba(15, 23, 42, 0.12);
    }
    .hero-kicker { font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase; color: #A5B4FC; font-weight: 700; margin-bottom: 4px; }
    .hero-title { font-size: 1.65rem; font-weight: 800; color: #FFFFFF; margin: 0 0 6px 0; letter-spacing: -0.02em; }
    .hero-sub { font-size: 0.90rem; color: #CBD5E1; margin: 0; line-height: 1.5; max-width: 1050px; }
    .chip-row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 11px; }
    .chip { font-size: 0.74rem; font-weight: 600; padding: 3px 10px; border-radius: 999px; background: rgba(255,255,255,0.10); color: #E2E8F0; border: 1px solid rgba(255,255,255,0.14); }
    .chip-green { background: rgba(16, 185, 129, 0.18); color: #6EE7B7; border-color: rgba(16, 185, 129, 0.35); }
    .chip-red { background: rgba(239, 68, 68, 0.18); color: #FCA5A5; border-color: rgba(239, 68, 68, 0.35); }
    .section-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 12px;
    }
    .badge-pass { color: #059669; font-weight: 700; background: #ECFDF5; padding: 2px 8px; border-radius: 6px; font-size: 0.78rem; }
    .badge-flag { color: #B45309; font-weight: 700; background: #FEF3C7; padding: 2px 8px; border-radius: 6px; font-size: 0.78rem; }
    div[data-baseweb="tab-list"] { gap: 4px; background: #FFFFFF; padding: 5px; border-radius: 12px; border: 1px solid #E2E8F0; }
    button[data-baseweb="tab"] { border-radius: 8px !important; padding: 8px 14px !important; font-weight: 600 !important; font-size: 0.85rem !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "cleaned"
OUT = ROOT / "outputs"
REP = ROOT / "report"

PALETTE = {
    "Night": "#4F46E5",
    "Day": "#0EA5E9",
    "pos": "#10B981",
    "neg": "#EF4444",
    "warn": "#F59E0B",
    "fd": "#6366F1",
    "ctrl": "#0F172A",
    "slate": "#64748B",
}


def fmt_inr(val: float, compact: bool = False) -> str:
    sign = "−" if val < 0 else ""
    av = abs(val)
    if compact:
        if av >= 1e7:
            return f"{sign}₹{av / 1e7:.2f} Cr"
        if av >= 1e5:
            return f"{sign}₹{av / 1e5:.2f} L"
        if av >= 1e3:
            return f"{sign}₹{av / 1e3:.1f} K"
    return f"{sign}₹{av:,.2f}"


@st.cache_data(show_spinner=False)
def load_data():
    orders = pd.read_parquet(DATA / "orders_clean.parquet")
    sn = pd.read_parquet(DATA / "store_nights.parquet")
    stores = pd.read_csv(ROOT / "data" / "raw" / "stores.csv")
    dq = json.loads((OUT / "dq_summary.json").read_text(encoding="utf-8"))
    q12 = json.loads((OUT / "q12_answers.json").read_text(encoding="utf-8"))
    analysis = json.loads((OUT / "analysis_summary.json").read_text(encoding="utf-8"))
    nv = json.loads((OUT / "naive_vs_clean_and_cuped.json").read_text(encoding="utf-8"))
    city_spell = pd.read_csv(OUT / "city_spelling_audit.csv")
    weekly_exp = pd.read_csv(OUT / "experiment_weekly_novelty.csv")
    city_exp = pd.read_csv(OUT / "experiment_by_city.csv")
    scen = pd.read_csv(OUT / "counterfactual_scenarios.csv")
    halo_bkt = pd.read_csv(OUT / "bonus_halo_by_bucket.csv")
    fc_ss = pd.read_csv(OUT / "bonus_forecast_daily_ss_w17_w20.csv")
    fc_all = pd.read_csv(OUT / "bonus_forecast_daily_w17_w20.csv")
    hist_daily = pd.read_csv(OUT / "daily_night_history.csv")
    dow_prof = pd.read_csv(OUT / "bonus_dow_profile.csv")
    sql_text = (ROOT / "sql" / "business_questions.sql").read_text(encoding="utf-8")
    cfo_md = (REP / "CFO_MEMO.md").read_text(encoding="utf-8") if (REP / "CFO_MEMO.md").exists() else ""
    pdf_bytes = (REP / "zippto_night_owl_report.pdf").read_bytes() if (REP / "zippto_night_owl_report.pdf").exists() else None
    return {
        "orders": orders, "store_nights": sn, "stores": stores,
        "dq": dq, "q12": q12, "analysis": analysis, "nv": nv,
        "city_spell": city_spell, "weekly_exp": weekly_exp, "city_exp": city_exp,
        "scen": scen, "halo_bkt": halo_bkt, "fc_ss": fc_ss, "fc_all": fc_all,
        "hist_daily": hist_daily, "dow_prof": dow_prof, "sql_text": sql_text,
        "cfo_md": cfo_md, "pdf_bytes": pdf_bytes,
    }


D = load_data()
orders_all = D["orders"]
sn_all = D["store_nights"]
stores_all = D["stores"]

# ---------------------------------------------------------------------------
# Sidebar Filters (Clean, Structured, With Presets + CSV Export)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🦉 Zippto Night Owl")
    st.caption("Midnight–4 AM Analytics · W1–W16 IST")
    st.divider()

    period_preset = st.radio(
        "Time Window Preset",
        ["Since Launch (W9–W16)", "Steady-State (W13–W16)", "Pre-Launch (W1–W8)", "All 16 Weeks", "Custom"],
        index=0,
    )
    preset_map = {
        "Since Launch (W9–W16)": (9, 16),
        "Steady-State (W13–W16)": (13, 16),
        "Pre-Launch (W1–W8)": (1, 8),
        "All 16 Weeks": (1, 16),
    }
    if period_preset == "Custom":
        week_range = st.slider("Week Range", 1, 16, (9, 16))
    else:
        week_range = preset_map[period_preset]
        st.caption(f"Active: **W{week_range[0]} – W{week_range[1]}**")

    all_cities = sorted(orders_all["city"].unique().tolist())
    sel_cities = st.multiselect("City", all_cities, default=all_cities)

    band_order = ["Night (00-04)", "Morning (06-12)", "Afternoon (12-17)", "Evening Peak (17-22)", "Late Evening (22-24)"]
    sel_bands = st.multiselect("Hour Band (IST)", band_order, default=band_order)

    all_exp = ["free_delivery", "control"]
    sel_exp = st.multiselect("Experiment Group", all_exp, default=all_exp)

    avail_stores = sorted(orders_all[orders_all["city"].isin(sel_cities)]["store_id"].unique().tolist())
    sel_stores = st.multiselect("Store Drill-Down (optional)", avail_stores, default=[])

    st.divider()
    st.markdown("**Quick Stats (Full Clean Dataset)**")
    st.caption("• 316,981 delivered orders\n• 42,000 randomised users\n• 28 stores (16 night-enabled)")

# Apply filters
mask = (
    orders_all["city"].isin(sel_cities)
    & orders_all["hour_band"].isin(sel_bands)
    & orders_all["week_num"].between(week_range[0], week_range[1])
    & orders_all["experiment_group"].isin(sel_exp)
)
if sel_stores:
    mask &= orders_all["store_id"].isin(sel_stores)
df = orders_all[mask].copy()

if df.empty:
    st.warning("No orders match the current filters. Broaden your selection in the sidebar.")
    st.stop()

# Sidebar CSV download for current filter slice
with st.sidebar:
    sample_csv = df.head(5000).to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇ Export Filtered Orders (CSV)",
        data=sample_csv,
        file_name=f"zippto_filtered_W{week_range[0]}_W{week_range[1]}.csv",
        mime="text/csv",
        width="stretch",
        help="Downloads up to first 5,000 matching cleaned orders.",
    )

# ---------------------------------------------------------------------------
# Unified Sticky Header Bar with Brand, Stakeholder Lens, Quick Exports & Features
# ---------------------------------------------------------------------------
NAV_ITEMS = [
    ("3d", "🌐 3D Twin"),
    ("ue", "💰 Economics & Sim"),
    ("exp", "🧪 Experiment"),
    ("dq", "🧹 Data & AI"),
    ("bonus", "🔮 Forecast & Chat"),
    ("docs", "📋 12 Answers"),
]
if "active_view" not in st.session_state:
    st.session_state.active_view = "3d"

with st.container(border=True):
    st.markdown("<span class='top-brand-anchor'></span>", unsafe_allow_html=True)
    h_brand, h_lens, h_dl1, h_dl2, h_dl3 = st.columns([2.1, 1.55, 0.55, 0.55, 0.62])
    with h_brand:
        st.markdown(
            f"""
            <div class="brand-row">
              <div class="brand-logo">🦉</div>
              <div>
                <div class="brand-name">Zippto Night Owl</div>
                <div class="brand-meta">W{week_range[0]}–W{week_range[1]} IST · {len(df):,} orders · {len(sel_cities)} cities</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_lens:
        lens = st.segmented_control(
            "Stakeholder Lens",
            ["Data Verdict", "CFO View", "Growth View"],
            default="Data Verdict",
            label_visibility="collapsed",
        ) or "Data Verdict"
    with h_dl1:
        st.download_button(
            "⬇ SQL",
            data=D["sql_text"],
            file_name="business_questions.sql",
            mime="text/sql",
            width="stretch",
            help="Download all 12 reproducible SQLite queries",
        )
    with h_dl2:
        if D["cfo_md"]:
            st.download_button(
                "⬇ Memo",
                data=D["cfo_md"],
                file_name="CFO_MEMO.md",
                mime="text/markdown",
                width="stretch",
                help="Download 1-page CFO Decision Memo",
            )
    with h_dl3:
        if D["pdf_bytes"]:
            st.download_button(
                "⬇ PDF",
                data=D["pdf_bytes"],
                file_name="zippto_night_owl_report.pdf",
                mime="application/pdf",
                width="stretch",
                help="Download full 9-page Executive PDF Report",
            )

    st.markdown("<div class='nav-divider'></div>", unsafe_allow_html=True)
    nav_cols = st.columns(len(NAV_ITEMS))
    for i, (key, label) in enumerate(NAV_ITEMS):
        btn_type = "primary" if st.session_state.active_view == key else "secondary"
        if nav_cols[i].button(label, key=f"hdr_nav_{key}", type=btn_type, width="stretch"):
            st.session_state.active_view = key
            st.rerun()

hero_copy = {
    "Data Verdict": (
        "End Free Delivery & Right-Size Low-Density Cities",
        "Night Owl is <b>variable-margin positive (+₹48.71 blended; +₹61.99 at ₹25 fee)</b>, but fixed dark-store costs create a "
        "<b>−₹21.52/order loss (−₹6.32L / 8 wks)</b>. The ₹25 waiver’s pooled +14.85% lift <b>decayed to −0.03% by W16</b>. "
        "Repricing to ₹25 + right-sizing HYD/GUR swings P&L from <b>−₹41.0L/yr → +₹9.6L to +₹22.0L/yr</b>.",
    ),
    "CFO View": (
        "Stop Burning ₹41L/Yr on Unprofitable Night Capacity",
        "Hyderabad (<b>−₹52.14/ord</b>) & Gurugram (<b>−₹50.65/ord</b>) drive <b>84% of night losses</b>, while free delivery "
        "destroys <b>₹24.73/order</b> in direct margin. Reinstating ₹25 fee flips Bengaluru & Mumbai positive <i>immediately</i> "
        "and cuts cash burn by >100% once HYD/GUR consolidate.",
    ),
    "Growth View": (
        "Night Demand Is Sticky (85.7% Repeat) — Keep Dense Metros",
        "<b>8,968 customers</b> adopted Night Owl in 8 weeks with an exceptional <b>85.72% repeat rate</b> (3.27 orders/buyer). "
        "However, free delivery did <b>not</b> build daytime habit (p = 0.125) and lost its lift by W16. Protect the core habit in "
        "Bengaluru & Mumbai with ₹25 flat fee + cart-threshold promos.",
    ),
}[lens]

st.markdown(
    f"""
    <div class="hero-card">
      <div class="hero-kicker">Executive Verdict · {lens}</div>
      <div class="hero-title">{hero_copy[0]}</div>
      <p class="hero-sub">{hero_copy[1]}</p>
      <div class="chip-row">
        <span class="chip">W{week_range[0]}–W{week_range[1]} Active ({len(df):,} orders)</span>
        <span class="chip chip-green">BLR +₹10.58 · MUM +₹4.31 (@ ₹25 fee)</span>
        <span class="chip chip-red">HYD −₹52.14 · GUR −₹50.65 (Blended)</span>
        <span class="chip">W16 Lift: −0.03% (p = 0.994)</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Live Dynamic KPI Strip
# ---------------------------------------------------------------------------
n_orders = len(df)
gross_gmv = df["gmv"].sum()
refund_gmv = df["refund_gmv"].sum()
net_gmv = gross_gmv - refund_gmv
aov = df["gmv"].mean()
var_cm_po = df["variable_cm"].mean()
cm_po = df["contribution_margin"].mean()
on_time_pct = 100.0 * df["on_time"].mean()
avg_deliv_min = df["delivered_minutes"].mean()
avg_prom_min = df["promised_minutes"].mean()
refund_rate_pct = 100.0 * refund_gmv / gross_gmv if gross_gmv > 0 else 0.0
cust_counts = df.groupby("customer_id").size()
repeat_pct = 100.0 * (cust_counts >= 2).mean() if len(cust_counts) > 0 else 0.0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered Orders", f"{n_orders:,}", f"{100*df['is_night'].mean():.1f}% night share")
k2.metric("Net GMV", fmt_inr(net_gmv, compact=True), f"Refund {refund_rate_pct:.2f}%")
k3.metric("AOV (GMV)", fmt_inr(aov), f"Discount {fmt_inr(df['discount'].mean())}")
k4.metric("CM / Order", fmt_inr(cm_po), f"Var CM {fmt_inr(var_cm_po)}")
k5.metric("Repeat Rate (≥2)", f"{repeat_pct:.1f}%", f"{len(cust_counts):,} buyers")
k6.metric("On-Time %", f"{on_time_pct:.1f}%", f"{avg_deliv_min:.1f}m vs {avg_prom_min:.1f}m SLA")

active_view = st.session_state.active_view

# ==================== VIEW 1: 3D COMMAND CENTER ====================
if active_view == "3d":
    c_top1, c_top2 = st.columns([3, 1])
    with c_top1:
        st.subheader("3D Dark-Store Breakeven Twin (All 28 Stores)")
    with c_top2:
        be_mode = st.selectbox(
            "Breakeven Plane Pricing",
            ["₹25 Fee (37.1 / night)", "Blended Current (47.2 / night)", "₹0 Free Delivery (61.7 / night)"],
            index=0,
        )
    be_val = {"₹25 Fee (37.1 / night)": 37.1, "Blended Current (47.2 / night)": 47.2, "₹0 Free Delivery (61.7 / night)": 61.7}[be_mode]

    # Build 28-store dataset reflecting current week filter
    n_days_active = max(1, df[df["since_launch"] == 1]["date_ist"].nunique())
    night_sub = df[df["is_night"] == 1]
    st_night = night_sub.groupby("store_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        aov=("gmv", "mean"),
        variable_cm=("variable_cm", "mean"),
        cm_per_order=("contribution_margin", "mean"),
        total_cm=("contribution_margin", "sum"),
        on_time_pct=("on_time", lambda s: 100 * s.mean()),
    )
    store_3d = stores_all.merge(st_night, on="store_id", how="left")
    store_3d["night_orders"] = store_3d["night_orders"].fillna(0).astype(int)
    store_3d["orders_per_night"] = store_3d["night_orders"] / n_days_active
    components.html(render_3d_store_towers(store_3d, breakeven_orders=be_val, height=460), height=470, scrolling=False)
    st.caption(
        f"Hover any store tower for exact metrics. "
        f"Switch the Breakeven Plane dropdown above to see why **0 stores** clear the ₹0 free-delivery bar (61.7), "
        f"while **all 8 Bengaluru & Mumbai stores** clear the ₹25 fee bar (37.1)!"
    )

    st.subheader("3D Demand & Margin Cityscape (Hour × Week)")
    components.html(render_3d_hour_week_cityscape(df, metric="orders", height=420), height=430, scrolling=False)
    st.caption("Static top view — toggle **Orders / CM / Order / On-Time %** inside the chart or hover any cell for details.")

    # Complementary clean 2D charts below
    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.markdown("**Weekly Orders: Night vs Day**")
        wk = df.groupby(["week_num", "day_or_night"], as_index=False).agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"))
        ch_wk = (
            alt.Chart(wk).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                x=alt.X("week_num:O", title="Week (W9 = Launch)"),
                y=alt.Y("orders:Q", title="Delivered Orders"),
                color=alt.Color("day_or_night:N", scale=alt.Scale(domain=["Night", "Day"], range=[PALETTE["Night"], PALETTE["Day"]]), legend=alt.Legend(orient="top", title="")),
                tooltip=["week_num:O", "day_or_night:N", alt.Tooltip("orders:Q", format=","), alt.Tooltip("cm_po:Q", format=",.2f", title="CM/Order (₹)")],
            ).properties(height=270)
        )
        st.altair_chart(ch_wk, width="stretch")
    with c2:
        st.markdown("**CM / Order by City & Window**")
        cc = df.groupby(["city", "day_or_night"], as_index=False).agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), total_cm=("contribution_margin", "sum"))
        ch_cc = (
            alt.Chart(cc).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                x=alt.X("city:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], title=""),
                xOffset="day_or_night:N",
                y=alt.Y("cm_po:Q", title="CM / Order (₹)"),
                color=alt.Color("day_or_night:N", scale=alt.Scale(domain=["Night", "Day"], range=[PALETTE["Night"], PALETTE["Day"]]), legend=alt.Legend(orient="top", title="")),
                tooltip=["city:N", "day_or_night:N", alt.Tooltip("orders:Q", format=","), alt.Tooltip("cm_po:Q", format=",.2f", title="CM/Order (₹)"), alt.Tooltip("total_cm:Q", format=",.0f", title="Total CM (₹)")],
            ).properties(height=270)
        )
        st.altair_chart(ch_cc + alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#0F172A", strokeDash=[4, 3]).encode(y="y:Q"), width="stretch")

# ==================== VIEW 2: UNIT ECONOMICS & WHAT-IF SIMULATOR ====================
elif active_view == "ue":
    st.subheader("🎛 Interactive Pricing & Network What-If Simulator (Unique Feature)")
    st.caption("Model real-time annualised Night Owl profit across all 4 cities by adjusting fees, unit costs, AOV, and store consolidation.")

    sim_l, sim_r = st.columns([1.05, 1.85])
    with sim_l:
        sim_fee = st.slider("Night Delivery Fee (₹)", 0, 50, 25, step=5)
        sim_rider = st.slider("Night Rider Cost / Order (₹)", 34, 70, 58, step=2)
        sim_store = st.slider("Dark-Store Cost / Store-Night (₹)", 1500, 3500, 2300, step=100)
        sim_aov_boost = st.slider("AOV Change / Min-Cart Boost (%)", -10, 40, 0, step=5)
        st.markdown("**Active Night Stores per City (4 = Current)**")
        sc1, sc2 = st.columns(2)
        n_blr = sc1.selectbox("Bengaluru", [0, 1, 2, 3, 4], index=4)
        n_mum = sc2.selectbox("Mumbai", [0, 1, 2, 3, 4], index=4)
        n_gur = sc1.selectbox("Gurugram", [0, 1, 2, 3, 4], index=1)
        n_hyd = sc2.selectbox("Hyderabad", [0, 1, 2, 3, 4], index=1)
        hub_ret = st.slider("Demand Retained When Consolidating (%)", 40, 100, 70, step=5)

    # Calculate simulated P&L on W9-W16 baseline night data
    night_base = orders_all[(orders_all["since_launch"] == 1) & (orders_all["is_night"] == 1)]
    store_counts_cfg = {"Bengaluru": n_blr, "Mumbai": n_mum, "Gurugram": n_gur, "Hyderabad": n_hyd}
    sim_rows, city_pins = [], []
    total_sim_cm_8w, total_sim_ord_8w = 0.0, 0.0
    for city, n_st in store_counts_cfg.items():
        sub = night_base[night_base["city"] == city]
        base_ord = len(sub)
        base_aov = sub["gmv"].mean() * (1 + sim_aov_boost / 100.0)
        base_disc = sub["discount"].mean()
        ret = 0.0 if n_st == 0 else (1.0 if n_st == 4 else (hub_ret / 100.0))
        sim_ord = base_ord * ret
        vcm = 0.22 * (base_aov - base_disc) + sim_fee - sim_rider - 7.0
        fixed = n_st * 56 * sim_store
        cm_8w = sim_ord * vcm - fixed
        dens = sim_ord / (n_st * 56) if n_st > 0 else 0.0
        if n_st > 0:
            city_pins.append({"city": city, "aov": float(base_aov), "dens": float(dens)})
        total_sim_cm_8w += cm_8w
        total_sim_ord_8w += sim_ord
        sim_rows.append({
            "City": city, "Stores": n_st, "8-Wk Orders": round(sim_ord),
            "Orders/Store-Night": round(dens, 1), "Var CM/Ord": round(vcm, 2),
            "8-Wk CM (₹)": round(cm_8w), "Annual CM (₹)": round(cm_8w * 52 / 8),
        })

    baseline_cm_ann = night_base["contribution_margin"].sum() * 52 / 8
    sim_cm_ann = total_sim_cm_8w * 52 / 8
    delta_ann = sim_cm_ann - baseline_cm_ann
    with sim_r:
        sk1, sk2, sk3 = st.columns(3)
        sk1.metric("Simulated Annual CM", fmt_inr(sim_cm_ann, compact=True), f"{fmt_inr(delta_ann, compact=True)} vs status quo")
        sk2.metric("Active Stores / Orders", f"{sum(store_counts_cfg.values())} / {total_sim_ord_8w:,.0f}", f"{total_sim_ord_8w / max(1, sum(store_counts_cfg.values())*56):.1f} / store-night")
        vcm_avg = 0.22 * (night_base["gmv"].mean()*(1+sim_aov_boost/100.0) - night_base["discount"].mean()) + sim_fee - sim_rider - 7.0
        be_sim = sim_store / vcm_avg if vcm_avg > 0 else np.inf
        sk3.metric("Simulated Breakeven", f"{be_sim:.1f} / night", f"Var CM {fmt_inr(vcm_avg)}")
        components.html(
            render_3d_profit_surface(sim_fee, sim_rider, sim_store, float(night_base["discount"].mean()), city_pins, height=380),
            height=390, scrolling=False,
        )

    st.dataframe(pd.DataFrame(sim_rows), width="stretch", hide_index=True)

    st.divider()
    c_wf, c_sla = st.columns([1.45, 1])
    with c_wf:
        st.subheader("Contribution Margin Waterfall (Filtered Selection)")
        wf_rows = [
            ("Goods GM (22%)", df["goods_margin"].mean(), "add"),
            ("Delivery Fee", df["delivery_fee"].mean(), "add"),
            ("Net Revenue", df["net_revenue"].mean(), "total"),
            ("Rider Cost", -df["rider_cost_per_order"].mean(), "sub"),
            ("Packaging", -df["packaging_cost"].mean(), "sub"),
            ("Variable CM", df["variable_cm"].mean(), "total"),
            ("Store Fixed", -df["night_store_cost"].mean(), "sub"),
            ("Total CM", df["contribution_margin"].mean(), "total"),
        ]
        running, wf_data = 0.0, []
        for label, val, kind in wf_rows:
            if kind == "total":
                wf_data.append({"step": label, "start": 0.0, "end": val, "val": val, "kind": "Subtotal / Total"})
                running = val
            else:
                wf_data.append({"step": label, "start": running, "end": running + val, "val": val, "kind": "Positive" if val >= 0 else "Cost"})
                running += val
        wf_df = pd.DataFrame(wf_data)
        ch_wf = alt.Chart(wf_df).mark_bar(cornerRadius=3).encode(
            x=alt.X("step:N", sort=[r[0] for r in wf_rows], title="", axis=alt.Axis(labelAngle=-20)),
            y=alt.Y("start:Q", title="₹ / Order"), y2="end:Q",
            color=alt.Color("kind:N", scale=alt.Scale(domain=["Subtotal / Total", "Positive", "Cost"], range=[PALETTE["ctrl"], PALETTE["pos"], PALETTE["neg"]]), legend=alt.Legend(orient="top", title="")),
            tooltip=["step:N", alt.Tooltip("val:Q", format=",.2f", title="₹/Order")],
        ).properties(height=280)
        wf_txt = alt.Chart(wf_df).mark_text(dy=-9, fontSize=10.5, fontWeight="bold").encode(x=alt.X("step:N", sort=[r[0] for r in wf_rows]), y="end:Q", text=alt.Text("val:Q", format=",.1f"))
        st.altair_chart(ch_wf + wf_txt, width="stretch")

    with c_sla:
        st.subheader("⏱ SLA Asymmetry Check (Hidden Trap)")
        sla_mode = st.radio("Compare On-Time % Using:", ["Promised SLA (Night 15m / Day 10m)", "Apples-to-Apples: 10 Minutes", "Apples-to-Apples: 15 Minutes"], horizontal=False)
        sl_df = orders_all[orders_all["since_launch"] == 1]
        if sla_mode.startswith("Promised"):
            vals = sl_df.groupby("day_or_night")["on_time"].mean() * 100
        elif "10 Minutes" in sla_mode:
            vals = sl_df.groupby("day_or_night")["delivered_minutes"].apply(lambda s: 100 * (s <= 10).mean())
        else:
            vals = sl_df.groupby("day_or_night")["delivered_minutes"].apply(lambda s: 100 * (s <= 15).mean())
        sla_plot = pd.DataFrame({"Window": vals.index, "On-Time %": vals.values})
        ch_sla = alt.Chart(sla_plot).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, width=70).encode(
            x=alt.X("Window:N", title=""), y=alt.Y("On-Time %:Q", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("Window:N", scale=alt.Scale(domain=["Night", "Day"], range=[PALETTE["Night"], PALETTE["Day"]]), legend=None),
            tooltip=["Window:N", alt.Tooltip("On-Time %:Q", format=".2f")],
        ).properties(height=180)
        st.altair_chart(ch_sla, width="stretch")
        st.caption("Night *looks* better (80.3% vs 66.6%) only because its promised SLA is 15m vs 10m. Actual avg delivery is **12.51m (Night)** vs **9.12m (Day)** — 3.39m slower!")

    st.subheader("City × Hour Band Contribution Margin Breakdown")
    ue_tbl = (
        df.groupby(["city", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"), aov=("gmv", "mean"), discount=("discount", "mean"),
            delivery_fee=("delivery_fee", "mean"), net_revenue=("net_revenue", "mean"),
            rider_cost=("rider_cost_per_order", "mean"), night_store_cost=("night_store_cost", "mean"),
            variable_cm=("variable_cm", "mean"), cm_per_order=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"), on_time_pct=("on_time", lambda s: 100 * s.mean()),
            refund_rate_pct=("refund_gmv", lambda s: 100 * s.sum() / df.loc[s.index, "gmv"].sum()),
        ).sort_values(["city", "cm_per_order"])
    )
    st.dataframe(ue_tbl.style.format({
        "orders": "{:,}", "aov": "₹{:,.2f}", "discount": "₹{:,.2f}", "delivery_fee": "₹{:,.2f}",
        "net_revenue": "₹{:,.2f}", "rider_cost": "₹{:,.2f}", "night_store_cost": "₹{:,.2f}",
        "variable_cm": "₹{:,.2f}", "cm_per_order": "₹{:,.2f}", "total_cm": "₹{:,.0f}",
        "on_time_pct": "{:.1f}%", "refund_rate_pct": "{:.2f}%",
    }), width="stretch", hide_index=True)

    st.subheader("Store-Level Drill-Down")
    st_tbl = (
        df.groupby(["store_id", "city", "night_enabled"], as_index=False)
        .agg(
            orders=("order_id", "count"), night_orders=("is_night", "sum"), aov=("gmv", "mean"),
            variable_cm=("variable_cm", "mean"), night_store_cost=("night_store_cost", "mean"),
            cm_per_order=("contribution_margin", "mean"), total_cm=("contribution_margin", "sum"),
            avg_deliv_min=("delivered_minutes", "mean"), on_time_pct=("on_time", lambda s: 100 * s.mean()),
        ).sort_values("cm_per_order", ascending=False)
    )
    st.dataframe(st_tbl.style.format({
        "orders": "{:,}", "night_orders": "{:,}", "aov": "₹{:,.2f}", "variable_cm": "₹{:,.2f}",
        "night_store_cost": "₹{:,.2f}", "cm_per_order": "₹{:,.2f}", "total_cm": "₹{:,.0f}",
        "avg_deliv_min": "{:.2f}m", "on_time_pct": "{:.1f}%",
    }), width="stretch", hide_index=True)

    with st.expander("🔍 Searchable Order Explorer (Top 250 Matching Orders)"):
        search_oid = st.text_input("Filter by Order ID or Customer ID (optional)", "")
        exp_df = df[df["order_id"].str.contains(search_oid, case=False) | df["customer_id"].str.contains(search_oid, case=False)] if search_oid else df
        cols_show = ["order_id", "customer_id", "created_at_ist_str", "city", "store_id", "day_or_night", "experiment_group", "gmv", "discount", "delivery_fee", "refund_gmv", "delivered_minutes", "promised_minutes", "contribution_margin"]
        st.dataframe(exp_df[cols_show].head(250), width="stretch", hide_index=True)

# ==================== VIEW 3: EXPERIMENT & NOVELTY ====================
elif active_view == "exp":
    st.subheader("Free Delivery vs Control (₹25 Fee) — Randomised Experiment Readout")
    an = D["analysis"]
    r = an["randomisation"]
    e1, e2, e3, e4 = st.columns(4)
    e1.metric("SRM Check (50/50)", "PASS", f"50.23% FD · p = {r['srm_p']:.3f}")
    e2.metric("City & A/A Balance", "PASS", f"City p = {r['city_p']:.3f} · 7/7 A/A pass")
    e3.metric("Signup Date Check", "FLAG", f"+2.95d · p = {r['signup_p']:.4f} (CUPED OK)")
    e4.metric("W16 Novelty Lift", "−0.03%", "From +36.6% in W9 (p = 0.994)")

    st.info(
        f"**Robustness & CUPED Check:** `signup_date` has a minor +2.95-day imbalance (p = 0.0088). Controlling for `signup_days`, `pre_orders`, "
        f"and `city` via OLS/CUPED gives **+{D['nv']['cuped_ols_is_fd_coef']:.5f}** night orders/user (SE = {D['nv']['cuped_ols_is_fd_se']:.5f}, p = 1.52×10⁻¹⁰) "
        f"— identical to the unadjusted +0.09658. **SUTVA Caveat:** Shared dark stores mean free-delivery orders slightly dilute fixed costs for control users too."
    )

    c1, c2 = st.columns([1.3, 1])
    with c1:
        st.markdown("**Week-by-Week Novelty Decay (W9–W16 Lift % with Trendline)**")
        wexp = D["weekly_exp"].copy()
        wexp["sig"] = np.where(wexp["p_value"] < 0.05, "p < 0.05 (Sig.)", "p ≥ 0.05 (Not Sig.)")
        base_n = alt.Chart(wexp).encode(x=alt.X("week_label:N", sort=wexp["week_label"].tolist(), title="Week Since Launch"))
        ln = base_n.mark_line(color=PALETTE["fd"], strokeWidth=2.8).encode(y=alt.Y("rel_lift_pct:Q", title="Lift in Night Orders / User (%)"))
        pts = base_n.mark_circle(size=120, opacity=1).encode(
            y="rel_lift_pct:Q",
            color=alt.Color("sig:N", scale=alt.Scale(domain=["p < 0.05 (Sig.)", "p ≥ 0.05 (Not Sig.)"], range=[PALETTE["fd"], PALETTE["neg"]]), legend=alt.Legend(orient="top", title="")),
            tooltip=["week_label:N", alt.Tooltip("fd_orders_per_user:Q", format=".4f"), alt.Tooltip("ctrl_orders_per_user:Q", format=".4f"), alt.Tooltip("rel_lift_pct:Q", format="+.2f", title="Lift %"), alt.Tooltip("p_value:Q", format=".4f")],
        )
        tr = ln.transform_regression("week_num", "rel_lift_pct").mark_line(strokeDash=[5, 4], color=PALETTE["neg"], strokeWidth=1.8)
        z0 = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#0F172A", strokeDash=[3, 3]).encode(y="y:Q")
        st.altair_chart((ln + tr + pts + z0).properties(height=300), width="stretch")

    with c2:
        st.markdown("**Forest Plot: Relative Lift % by City (Pooled W9–W16)**")
        cexp = D["city_exp"].copy()
        ch_ce = alt.Chart(cexp).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, color=PALETTE["fd"]).encode(
            x=alt.X("city:N", sort="-y", title=""), y=alt.Y("rel_lift_pct:Q", title="Lift % (Night Orders / User)"),
            tooltip=["city:N", alt.Tooltip("rel_lift_pct:Q", format="+.2f"), alt.Tooltip("p_value:Q", format=".4f"), alt.Tooltip("var_cm_user_diff:Q", format=",.2f", title="Var CM/User Δ")],
        ).properties(height=300)
        st.altair_chart(ch_ce, width="stretch")

    st.subheader("Full ITT, Buyer & Order-Level Results (With 95% CIs)")
    comb_df = pd.concat([
        pd.DataFrame(an["itt_tests"]).assign(level="User ITT (n=42,000)"),
        pd.DataFrame(an["cond_tests"]).assign(level="Order / Buyer"),
    ], ignore_index=True)
    st.dataframe(comb_df[["level", "metric", "free_delivery_mean", "control_mean", "abs_diff", "ci_95_low", "ci_95_high", "rel_lift_pct", "p_value"]].style.format({
        "free_delivery_mean": "{:.4f}", "control_mean": "{:.4f}", "abs_diff": "{:+.4f}",
        "ci_95_low": "{:.4f}", "ci_95_high": "{:.4f}", "rel_lift_pct": "{:+.2f}%", "p_value": "{:.4g}",
    }), width="stretch", hide_index=True)

    st.subheader("Annualised Counterfactual P&L Scenarios")
    scen = D["scen"].copy()
    scen["label"] = scen["scenario"] + " | " + scen["pricing"]
    ch_sc = alt.Chart(scen).mark_bar(cornerRadius=4).encode(
        y=alt.Y("label:N", sort="-x", title=""), x=alt.X("cm_annual:Q", title="Annualised CM (₹)"),
        color=alt.condition(alt.datum.cm_annual >= 0, alt.value(PALETTE["pos"]), alt.value(PALETTE["neg"])),
        tooltip=["scenario:N", "pricing:N", alt.Tooltip("orders_8w:Q", format=","), alt.Tooltip("cm_annual:Q", format=",.0f", title="Annual CM (₹)")],
    ).properties(height=340)
    st.altair_chart(ch_sc + alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#0F172A").encode(x="x:Q"), width="stretch")

# ==================== VIEW 4: DATA QUALITY & AI AUDIT ====================
elif active_view == "dq":
    dq = D["dq"]
    nv = D["nv"]
    st.subheader("M1. Data Cleaning Funnel (340,249 Raw → 316,981 Clean Delivered)")
    funnel = pd.DataFrame([
        {"Stage": "1. Raw orders.csv", "Rows": dq["raw_rows"]},
        {"Stage": "2. After order_id dedup (−3,702)", "Rows": dq["rows_after_dedup"]},
        {"Stage": "3. Excl. −R refunds (−10,005)", "Rows": dq["rows_after_dedup"] - dq["refund_rows_unique"]},
        {"Stage": "4. Excl. QA test orders (−900)", "Rows": dq["rows_after_dedup"] - dq["refund_rows_unique"] - dq["test_rows_unique"]},
        {"Stage": "5. Clean delivered (excl. 8,661 cancelled)", "Rows": dq["delivered_rows_clean"]},
    ])
    ch_fun = alt.Chart(funnel).mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color=PALETTE["Night"]).encode(
        y=alt.Y("Stage:N", sort=funnel["Stage"].tolist(), title=""),
        x=alt.X("Rows:Q", title="Row Count"),
        tooltip=["Stage:N", alt.Tooltip("Rows:Q", format=",")],
    ).properties(height=210)
    st.altair_chart(ch_fun, width="stretch")

    st.subheader("Naive vs Cleaned Metric Distortion (Why Cleaning Matters)")
    c_nv1, c_nv2, c_nv3, c_nv4 = st.columns(4)
    c_nv1.metric("Duplicates Missed by Naive", f"{nv['true_order_id_dups'] - nv['naive_exact_dups']:,}", f"Caught {nv['true_order_id_dups']:,} vs {nv['naive_exact_dups']:,}")
    c_nv2.metric("Night Orders Distorted", f"{nv['naive_night_orders']:,}", f"True: {nv['clean_night_orders']:,} (−17.7% error)")
    c_nv3.metric("Impossible 04–06h Rows", f"{nv['raw_rows_in_closed_04_06_window']:,}", "100% UTC leaks before fix")
    c_nv4.metric("Naive Night Refund Rate", f"{nv['naive_night_refund_rate_pct']:.2f}%", f"True: {nv['clean_night_refund_rate_pct']:.2f}% (+6h trap)")

    c_sp, c_ai = st.columns([1, 1.35])
    with c_sp:
        st.markdown("**All 13 Raw City Spellings (Incl. Trailing Spaces)**")
        sp_df = D["city_spell"].copy()
        sp_df["raw_repr"] = sp_df["city"].apply(repr)
        sp_df["status"] = np.where(sp_df["city"] == sp_df["city_clean"], "Canonical", "Cleaned")
        st.dataframe(sp_df[["city_clean", "raw_repr", "raw_rows", "status"]], width="stretch", hide_index=True)

    with c_ai:
        st.markdown("**M7. AI Judgment — Honest Verification Log**")
        st.markdown(
            """
            <div class="section-card">
              <b>✅ Where AI Helped</b><br>
              Accelerated raw schema profiling, SQLite ETL + 12 SQL queries, statistical battery (Welch/SRM/CUPED/DiD), vector SVG report charts, and this 3D Streamlit Command Center.
              <br><br>
              <b>🔍 How I Verified Everything</b><br>
              • Hard assertions: 0 unmapped cities, 0 store/customer city mismatches, 0 conflicting duplicate fields.<br>
              • Cost conservation check: sum of per-order store costs == <b>₹20,60,800.00</b> exactly.<br>
              • Holdout backtest on W15–W16 forecast (<b>4.61% daily MAPE</b>).<br>
              • Byte-for-byte SHA-256 check on uploaded <code>orders.csv.gz</code>.
              <br><br>
              <b>⚠️ Concrete Mistakes Caught &amp; Fixed</b><br>
              1. <b>Trailing whitespace bug:</b> First city map missed <code>'bengaluru '</code> &amp; <code>'hyderabad '</code> (<b>20,665</b> unmapped rows).<br>
              2. <b>Refund suffix bug:</b> First script stripped <code>_R</code> instead of <code>-R</code> (0 matched refunds).<br>
              3. <b>Slow SQLite query plan:</b> Unindexed Q12 <code>LEFT JOIN</code> hung &gt;2 min; fixed with CTE + index.<br>
              4. <b>Analytical blind spots:</b> Avoided trusting pooled <code>+14.85%</code> lift (W16 = <b>−0.03%</b>) or <code>80.3%</code> night on-time % (15m vs 10m SLA!).
            </div>
            """,
            unsafe_allow_html=True,
        )

# ==================== VIEW 5: BONUS — HABIT, FORECAST & CHAT ====================
elif active_view == "bonus":
    st.subheader("Bonus 1: Do Night Users Order More During the Day Too?")
    halo = D["analysis"]["bonus_halo"]
    h1, h2, h3 = st.columns(3)
    h1.metric("Observational DiD", f"{halo['obs_did_diff']:+.3f} orders/user", f"p = {halo['obs_did_p']:.3f} (no halo)")
    h2.metric("OLS (ctrl pre-orders + city)", f"{halo['ols_night_buyer_coef']:+.3f} orders/user", f"p = {halo['ols_night_buyer_p']:.3f} (n.s.)")
    h3.metric("Causal ITT DiD (FD vs Ctrl)", f"{halo['causal_itt_day_did']['abs_diff']:+.3f} orders/user", f"p = {halo['causal_itt_day_did']['p_value']:.3f} (n.s.)")

    hb = D["halo_bkt"].copy()
    hb_long = hb.melt(id_vars=["night_freq_bucket", "users"], value_vars=["pre_day_orders", "post_day_orders"], var_name="period", value_name="avg_day_orders")
    hb_long["period"] = hb_long["period"].map({"pre_day_orders": "Pre-Launch (W1–W8)", "post_day_orders": "Since Launch (W9–W16)"})
    ch_hb = alt.Chart(hb_long).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("night_freq_bucket:N", sort=hb["night_freq_bucket"].tolist(), title="Night Orders Placed Since Launch"),
        xOffset="period:N", y=alt.Y("avg_day_orders:Q", title="Avg Daytime Orders / User", scale=alt.Scale(domain=[3.0, 3.6])),
        color=alt.Color("period:N", scale=alt.Scale(range=["#94A3B8", PALETTE["Day"]]), legend=alt.Legend(orient="top", title="")),
        tooltip=["night_freq_bucket:N", "period:N", alt.Tooltip("avg_day_orders:Q", format=".3f"), alt.Tooltip("users:Q", format=",")],
    ).properties(height=250)
    st.altair_chart(ch_hb, width="stretch")

    st.divider()
    st.subheader("Bonus 2: 4-Week Night Demand Forecast (W17–W20: 23 Nov – 20 Dec 2026)")
    fc_meta = D["analysis"]["bonus_forecast"]
    f1, f2, f3 = st.columns(3)
    f1.metric("Steady-State 4-Wk Forecast", f"{fc_meta['model_ss_4w_total']:,.0f} orders", f"Trend {fc_meta['model_ss_daily_trend']:+.2f}/day")
    f2.metric("Full W9–W16 Trend Forecast", f"{fc_meta['model_all_4w_total']:,.0f} orders", f"Trend {fc_meta['model_all_daily_trend']:+.2f}/day")
    f3.metric("Backtest Accuracy (W15–W16)", f"{fc_meta['backtest_daily_mape_pct']:.2f}% MAPE", f"RMSE {fc_meta['backtest_rmse']:.1f}/day")

    c_fc, c_dow = st.columns([1.6, 1])
    with c_fc:
        hist_d = D["hist_daily"][["date_ist", "orders"]].rename(columns={"orders": "value"}).assign(series="Actual (W9–W16)")
        fc_d = D["fc_ss"][["date_ist", "forecast_orders", "pi_95_low", "pi_95_high"]].rename(columns={"forecast_orders": "value"}).assign(series="Forecast (W17–W20)")
        band = alt.Chart(fc_d).mark_area(opacity=0.22, color=PALETTE["Night"]).encode(x="date_ist:T", y="pi_95_low:Q", y2="pi_95_high:Q")
        lines = alt.Chart(pd.concat([hist_d, fc_d[["date_ist", "value", "series"]]], ignore_index=True)).mark_line(strokeWidth=2.4).encode(
            x=alt.X("date_ist:T", title="Date (IST)"), y=alt.Y("value:Q", title="Night Orders / Day", scale=alt.Scale(domain=[350, 680])),
            color=alt.Color("series:N", scale=alt.Scale(domain=["Actual (W9–W16)", "Forecast (W17–W20)"], range=[PALETTE["ctrl"], PALETTE["Night"]]), legend=alt.Legend(orient="top", title="")),
            tooltip=["date_ist:T", "series:N", alt.Tooltip("value:Q", format=",.1f")],
        )
        st.altair_chart((band + lines).properties(height=270), width="stretch")
    with c_dow:
        dp = D["dow_prof"].copy()
        ch_dow = alt.Chart(dp).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color=PALETTE["Night"]).encode(
            x=alt.X("day_of_week:N", sort=dp["day_of_week"].tolist(), title=""),
            y=alt.Y("orders:Q", title="Avg Night Orders / Day", scale=alt.Scale(domain=[480, 560])),
            tooltip=["day_of_week:N", alt.Tooltip("orders:Q", format=".1f"), alt.Tooltip("dow_factor:Q", format=".3f", title="Index")],
        ).properties(height=270)
        st.altair_chart(ch_dow, width="stretch")

    st.divider()
    st.subheader("Bonus 3: Ask the Data (Instant Local Assistant — Zero API Key)")

    def answer_question(q: str) -> str:
        ql = q.lower()
        sl_full = orders_all[orders_all["since_launch"] == 1]
        n_full = sl_full[sl_full["is_night"] == 1]
        d_full = sl_full[sl_full["is_night"] == 0]
        if any(k in ql for k in ["worst", "negative", "city", "hyderabad", "gurugram", "bengaluru", "mumbai"]):
            g = n_full.groupby("city").agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), total_cm=("contribution_margin", "sum")).sort_values("cm_po")
            lines = [f"- **{c}**: {int(r.orders):,} orders | CM/ord **{fmt_inr(r.cm_po)}** | Total **{fmt_inr(r.total_cm, compact=True)}**" for c, r in g.iterrows()]
            return "Night contribution margin by city (since launch, blended 50/50):\n" + "\n".join(lines) + "\n\n**Hyderabad (−₹52.14/order)** is the most negative due to low density (22.6 orders/store-night vs 45.0 in Bengaluru)."
        if "repeat" in ql:
            cnts = n_full.groupby("customer_id").size()
            return f"Of **{len(cnts):,}** customers with ≥1 night order since launch, **{(cnts>=2).sum():,} ({100*(cnts>=2).mean():.2f}%)** placed 2+ orders (avg **{cnts.mean():.2f}** orders/buyer)."
        if any(k in ql for k in ["aov", "on-time", "ontime", "sla", "refund", "compare"]):
            return (
                f"**Night vs Day (Since Launch):**\n"
                f"- **AOV (GMV):** Night **{fmt_inr(n_full['gmv'].mean())}** vs Day **{fmt_inr(d_full['gmv'].mean())}**\n"
                f"- **On-Time %:** Night **{100*n_full['on_time'].mean():.2f}%** (15m SLA, {n_full['delivered_minutes'].mean():.2f}m avg) vs Day **{100*d_full['on_time'].mean():.2f}%** (10m SLA, {d_full['delivered_minutes'].mean():.2f}m avg)\n"
                f"- **Refund Rate (GMV):** Night **{100*n_full['refund_gmv'].sum()/n_full['gmv'].sum():.2f}%** vs Day **{100*d_full['refund_gmv'].sum()/d_full['gmv'].sum():.2f}%**\n"
                f"- **CM / Order:** Night **{fmt_inr(n_full['contribution_margin'].mean())}** (var {fmt_inr(n_full['variable_cm'].mean())}) vs Day **{fmt_inr(d_full['contribution_margin'].mean())}**"
            )
        if any(k in ql for k in ["experiment", "free", "lift", "novelty", "work"]):
            return "Pooled W9–W16 lift is **+14.85%** (**0.7467 vs 0.6501**, p < 10⁻¹⁰), **but** sharp novelty decay (−4.26 pp/wk, p = 0.0022) took it from **+36.6% (W9)** to **−0.03% (W16, p = 0.994)**."
        if any(k in ql for k in ["dup", "utc", "clean", "quality", "test", "raw"]):
            return f"Raw **{dq['raw_rows']:,}** → removed **{dq['total_duplicate_order_id_rows_removed']:,}** duplicate `order_id`s, **{dq['test_rows_unique']:,}** QA test orders, **{dq['cancelled_rows_unique_real']:,}** cancelled orders; linked **{dq['refund_rows_unique']:,}** `-R` refunds. **{dq['utc_rows_raw']:,}** raw rows were UTC (`legacy_pos`). Clean delivered = **{dq['delivered_rows_clean']:,}**."
        if any(k in ql for k in ["breakeven", "break-even", "store", "density"]):
            return "Breakeven orders/store-night to cover ₹2,300 fixed store cost:\n- **₹25 fee:** **37.1** (BLR 45.0 ✅, MUM 40.1 ✅, GUR 23.4 ❌, HYD 22.6 ❌)\n- **₹0 free delivery:** **61.7** (no city hits this!)"
        if any(k in ql for k in ["forecast", "predict", "next"]):
            return f"4-week forecast (**W17–W20**): **{fc_meta['model_ss_4w_total']:,.0f} orders** steady-state (backtest MAPE = **{fc_meta['backtest_daily_mape_pct']:.2f}%**)."
        return f"On your current filter ({len(df):,} orders, W{week_range[0]}–W{week_range[1]}): Net GMV = **{fmt_inr(net_gmv, compact=True)}**, AOV = **{fmt_inr(aov)}**, CM/order = **{fmt_inr(cm_po)}**, On-time = **{on_time_pct:.2f}%**, Refund = **{refund_rate_pct:.2f}%**."

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    quick_prompts = ["Worst city margin?", "Night repeat rate?", "Night vs day compare", "Did free delivery work?", "UTC & duplicates?", "Breakeven density?"]
    qp_cols = st.columns(len(quick_prompts))
    for i, qp in enumerate(quick_prompts):
        if qp_cols[i].button(qp, width="stretch", key=f"qp_{i}"):
            st.session_state.chat_history.append(("user", qp))
            st.session_state.chat_history.append(("assistant", answer_question(qp)))

    q_in = st.chat_input("Ask anything about Zippto Night Owl...")
    if q_in:
        st.session_state.chat_history.append(("user", q_in))
        st.session_state.chat_history.append(("assistant", answer_question(q_in)))

    for role, msg in st.session_state.chat_history:
        with st.chat_message(role):
            st.markdown(msg)

# ==================== VIEW 6: 12 ANSWERS, SQL & CFO MEMO ====================
elif active_view == "docs":
    st.subheader("M3. The 12 Mandatory Business Questions (Verified Answer Table)")
    ans_table = pd.DataFrame([
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", "316,981"),
        ("Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru ₹32,123,771.74 · 2. Mumbai ₹29,164,027.49 · 3. Gurugram ₹17,017,372.66 · 4. Hyderabad ₹16,815,852.52"),
        ("Q3", "Share of orders since launch that are night (%)", "16.89% (29,343 / 173,726)"),
        ("Q4", "Average order value (GMV): Night vs Day", "Night ₹475.08 · Day ₹575.30"),
        ("Q5", "On-time % (within promised min): Night vs Day", "Night 80.31% (15m SLA) · Day 66.58% (10m SLA)"),
        ("Q6", "Contribution margin / order: Night vs Day", "Night −₹21.52 (var +₹48.71) · Day +₹97.17"),
        ("Q7", "City with most negative CM / night order", "Hyderabad (−₹52.14 / night order)"),
        ("Q8", "Night repeat rate (≥2 night orders since launch)", "85.72% (7,687 / 8,968 night buyers)"),
        ("Q9", "Refund rate (refunded GMV % of GMV): Night vs Day", "Night 2.72% · Day 1.81%"),
        ("Q10", "Duplicate order rows removed", "3,702 (1,133 exact + 2,569 cross-system/spelling)"),
        ("Q11", "Raw rows with timestamps in UTC", "102,224 (legacy_pos)"),
        ("Q12", "Experiment: night orders/assigned user & % lift", "Free Delivery 0.7467 vs Control 0.6501 (+14.85%)"),
    ], columns=["#", "Question", "Verified Answer"])
    st.dataframe(ans_table, width="stretch", hide_index=True)

    dl1, dl2, dl3 = st.columns(3)
    dl1.download_button("⬇ Download SQL Queries (.sql)", D["sql_text"], "business_questions.sql", "text/sql", width="stretch")
    if D["cfo_md"]:
        dl2.download_button("⬇ Download CFO Memo (.md)", D["cfo_md"], "CFO_MEMO.md", "text/markdown", width="stretch")
    if D["pdf_bytes"]:
        dl3.download_button("⬇ Download Full PDF Report (9 pp.)", D["pdf_bytes"], "zippto_night_owl_report.pdf", "application/pdf", width="stretch")

    with st.expander("🧾 View Complete Reproducible SQL (sql/business_questions.sql)"):
        st.code(D["sql_text"], language="sql")

    if D["cfo_md"]:
        st.divider()
        st.subheader("M6. Embedded 1-Page CFO Decision Memo")
        st.markdown(f"<div class='section-card'>", unsafe_allow_html=True)
        st.markdown(D["cfo_md"])
        st.markdown("</div>", unsafe_allow_html=True)
