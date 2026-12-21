import json
from pathlib import Path
import re
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl â€” Analytics Dashboard",
    page_icon="ðŸ¦‰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle executive styling
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1400px; }
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetricLabel"] { font-size: 0.78rem; color: #475569; font-weight: 600; }
    div[data-testid="stMetricValue"] { font-size: 1.45rem; color: #0F172A; font-weight: 700; }
    .verdict-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        color: #F8FAFC;
        border-radius: 14px;
        padding: 18px 24px;
        margin-bottom: 16px;
        border-left: 6px solid #6366F1;
    }
    .verdict-banner h3 { color: #FFFFFF; margin: 0 0 6px 0; font-size: 1.1rem; }
    .verdict-banner p { color: #CBD5E1; margin: 0; font-size: 0.92rem; line-height: 1.45; }
    .small-note { color: #64748B; font-size: 0.8rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "cleaned"
OUT = ROOT / "outputs"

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
    sign = "-" if val < 0 else ""
    av = abs(val)
    if compact:
        if av >= 1e7:
            return f"{sign}â‚¹{av / 1e7:.2f} Cr"
        if av >= 1e5:
            return f"{sign}â‚¹{av / 1e5:.2f} L"
        if av >= 1e3:
            return f"{sign}â‚¹{av / 1e3:.1f} K"
    return f"{sign}â‚¹{av:,.2f}"


@st.cache_data(show_spinner=False)
def load_data():
    orders = pd.read_parquet(DATA / "orders_clean.parquet")
    sn = pd.read_parquet(DATA / "store_nights.parquet")
    with open(OUT / "dq_summary.json", encoding="utf-8") as f:
        dq = json.load(f)
    with open(OUT / "q12_answers.json", encoding="utf-8") as f:
        q12 = json.load(f)
    with open(OUT / "analysis_summary.json", encoding="utf-8") as f:
        analysis = json.load(f)
    weekly_exp = pd.read_csv(OUT / "experiment_weekly_novelty.csv")
    city_exp = pd.read_csv(OUT / "experiment_by_city.csv")
    scen = pd.read_csv(OUT / "counterfactual_scenarios.csv")
    halo_bkt = pd.read_csv(OUT / "bonus_halo_by_bucket.csv")
    fc_ss = pd.read_csv(OUT / "bonus_forecast_daily_ss_w17_w20.csv")
    fc_all = pd.read_csv(OUT / "bonus_forecast_daily_w17_w20.csv")
    hist_daily = pd.read_csv(OUT / "daily_night_history.csv")
    dow_prof = pd.read_csv(OUT / "bonus_dow_profile.csv")
    sql_text = (ROOT / "sql" / "business_questions.sql").read_text(encoding="utf-8")
    return {
        "orders": orders,
        "store_nights": sn,
        "dq": dq,
        "q12": q12,
        "analysis": analysis,
        "weekly_exp": weekly_exp,
        "city_exp": city_exp,
        "scen": scen,
        "halo_bkt": halo_bkt,
        "fc_ss": fc_ss,
        "fc_all": fc_all,
        "hist_daily": hist_daily,
        "dow_prof": dow_prof,
        "sql_text": sql_text,
    }


D = load_data()
orders_all = D["orders"]
sn_all = D["store_nights"]

# ---------------------------------------------------------------------------
# Sidebar Filters
# ---------------------------------------------------------------------------
st.sidebar.markdown("## ðŸ¦‰ Zippto Night Owl")
st.sidebar.caption("Interactive Decision Dashboard Â· 16 weeks (W1â€“W16)")

all_cities = sorted(orders_all["city"].unique().tolist())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

band_order = [
    "Night (00-04)",
    "Morning (06-12)",
    "Afternoon (12-17)",
    "Evening Peak (17-22)",
    "Late Evening (22-24)",
]
sel_bands = st.sidebar.multiselect("Hour Band (IST)", band_order, default=band_order)

week_range = st.sidebar.slider("Week Range", min_value=1, max_value=16, value=(9, 16))
st.sidebar.caption("W9â€“W16 = Since Launch (28 Sep â€“ 22 Nov 2026)")

all_exp = ["free_delivery", "control"]
sel_exp = st.sidebar.multiselect("Experiment Group", all_exp, default=all_exp)

avail_stores = sorted(orders_all[orders_all["city"].isin(sel_cities)]["store_id"].unique().tolist())
sel_stores = st.sidebar.multiselect("Store Drill-Down (optional)", avail_stores, default=[])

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
    st.warning("No orders match the current filters. Please broaden your selection.")
    st.stop()

# Headline & Verdict Banner
st.title("Zippto Night Owl â€” Midnight Delivery Unit Economics & Experiment")
st.markdown(
    """
    <div class="verdict-banner">
      <h3>Decision: End Free Delivery Immediately & Right-Size Low-Density Cities</h3>
      <p>
        Night Owl is <b>variable-margin positive (+â‚¹48.71/order blended; +â‚¹61.99 at â‚¹25 fee)</b>, but loses
        <b>-â‚¹21.52/order (-â‚¹6.32L over 8 wks)</b> after fixed night store costs (â‚¹2,300/store-night).
        The â‚¹25 fee waiverâ€™s pooled +14.85% lift <b>decayed completely to -0.03% by Week 16</b> (p = 0.994),
        and there is <b>no daytime habit halo</b>. At â‚¹25 fee, <b>Bengaluru (+â‚¹10.58/order)</b> and
        <b>Mumbai (+â‚¹4.31/order)</b> are already profitable; consolidating Hyderabad & Gurugram (4â†’1 hub)
        or closing them swings Night Owl from <b>-â‚¹41.0L/yr</b> loss to <b>+â‚¹9.6L to +â‚¹22.0L/yr</b> profit.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# KPI Row (reflects live filters!)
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
k1.metric("Delivered Orders", f"{n_orders:,}", f"{100*df['is_night'].mean():.1f}% night")
k2.metric("Net GMV", fmt_inr(net_gmv, compact=True), f"Refund {refund_rate_pct:.2f}%")
k3.metric("AOV (GMV)", fmt_inr(aov), f"Disc {fmt_inr(df['discount'].mean())}")
k4.metric("CM / Order", fmt_inr(cm_po), f"Var CM {fmt_inr(var_cm_po)}")
k5.metric("Repeat Rate (â‰¥2)", f"{repeat_pct:.1f}%", f"{len(cust_counts):,} buyers")
k6.metric("On-Time %", f"{on_time_pct:.1f}%", f"{avg_deliv_min:.1f} vs {avg_prom_min:.1f}m SLA")

st.caption(
    f"Showing **{n_orders:,}** cleaned delivered orders Â· Weeks **{week_range[0]}â€“{week_range[1]}** Â· "
    f"Cities: **{', '.join(sel_cities)}** Â· Groups: **{', '.join(sel_exp)}**. "
    "Fixed night store costs (â‚¹2,300/store-night) are allocated pro-rata across each night-enabled store-nightâ€™s delivered orders."
)

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_ov, tab_ue, tab_exp, tab_bonus, tab_chat = st.tabs([
    "ðŸ“Š Overview",
    "ðŸ’° Unit Economics & Drill-Down",
    "ðŸ§ª Experiment & Novelty",
    "ðŸ”® Bonus: Habit & Forecast",
    "ðŸ’¬ Ask the Data & 12 Answers",
])

# === TAB 1: OVERVIEW ===
with tab_ov:
    c1, c2 = st.columns([1.3, 1])

    with c1:
        st.subheader("Weekly Orders: Night vs Day")
        wk = (
            df.groupby(["week_num", "day_or_night"], as_index=False)
            .agg(orders=("order_id", "count"), cm=("contribution_margin", "sum"), cm_po=("contribution_margin", "mean"))
        )
        ch_wk = (
            alt.Chart(wk)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("week_num:O", title="Week Number (W9 = Launch)"),
                y=alt.Y("orders:Q", title="Delivered Orders"),
                color=alt.Color(
                    "day_or_night:N",
                    scale=alt.Scale(domain=["Night", "Day"], range=[PALETTE["Night"], PALETTE["Day"]]),
                    legend=alt.Legend(title="Window", orient="top"),
                ),
                tooltip=["week_num:O", "day_or_night:N", alt.Tooltip("orders:Q", format=","), alt.Tooltip("cm_po:Q", format=",.2f", title="CM / Order (â‚¹)")],
            )
            .properties(height=300)
        )
        st.altair_chart(ch_wk, width="stretch")

    with c2:
        st.subheader("CM / Order by City & Window")
        cc = (
            df.groupby(["city", "day_or_night"], as_index=False)
            .agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), total_cm=("contribution_margin", "sum"))
        )
        ch_cc = (
            alt.Chart(cc)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("city:N", title="City", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
                xOffset="day_or_night:N",
                y=alt.Y("cm_po:Q", title="Contribution Margin / Order (â‚¹)"),
                color=alt.Color(
                    "day_or_night:N",
                    scale=alt.Scale(domain=["Night", "Day"], range=[PALETTE["Night"], PALETTE["Day"]]),
                    legend=alt.Legend(title="Window", orient="top"),
                ),
                tooltip=["city:N", "day_or_night:N", alt.Tooltip("orders:Q", format=","), alt.Tooltip("cm_po:Q", format=",.2f", title="CM/Order (â‚¹)"), alt.Tooltip("total_cm:Q", format=",.0f", title="Total CM (â‚¹)")],
            )
            .properties(height=300)
        )
        zero_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#0F172A", strokeDash=[4, 4]).encode(y="y:Q")
        st.altair_chart(ch_cc + zero_rule, width="stretch")

    c3, c4 = st.columns([1.3, 1])
    with c3:
        st.subheader("Orders & Contribution Margin by Hour (IST)")
        hr = (
            df.groupby("hour_ist", as_index=False)
            .agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), rider=("rider_cost_per_order", "mean"))
        )
        base_hr = alt.Chart(hr).encode(x=alt.X("hour_ist:O", title="Hour of Day (IST)"))
        bars = base_hr.mark_bar(opacity=0.82).encode(
            y=alt.Y("orders:Q", title="Orders"),
            color=alt.condition(alt.datum.hour_ist < 4, alt.value(PALETTE["Night"]), alt.value("#CBD5E1")),
            tooltip=["hour_ist:O", alt.Tooltip("orders:Q", format=","), alt.Tooltip("cm_po:Q", format=",.2f", title="CM/Order (â‚¹)"), alt.Tooltip("rider:Q", format=",.0f", title="Rider Cost (â‚¹)")],
        )
        line = base_hr.mark_line(color=PALETTE["neg"], strokeWidth=2.5, point=True).encode(
            y=alt.Y("cm_po:Q", title="CM / Order (â‚¹)"),
        )
        st.altair_chart(alt.layer(bars, line).resolve_scale(y="independent").properties(height=280), width="stretch")
        st.caption("Hours 04:00â€“05:59 IST are closed (0 orders). Rider cost jumps from â‚¹34 (day) â†’ â‚¹42 (22â€“24h) â†’ â‚¹58 (00â€“04h).")

    with c4:
        st.subheader("Store-Night Density vs Breakeven")
        sn_filt = sn_all[sn_all["city"].isin(sel_cities) & sn_all["week_num"].between(week_range[0], week_range[1])]
        if sel_stores:
            sn_filt = sn_filt[sn_filt["store_id"].isin(sel_stores)]
        if not sn_filt.empty:
            sn_c = sn_filt.groupby("city", as_index=False).agg(orders_per_sn=("night_orders", "mean"))
            ch_sn = (
                alt.Chart(sn_c)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("city:N", sort="-y", title="City"),
                    y=alt.Y("orders_per_sn:Q", title="Avg Orders / Store-Night", scale=alt.Scale(domain=[0, 70])),
                    color=alt.condition(alt.datum.orders_per_sn >= 37.1, alt.value(PALETTE["pos"]), alt.value(PALETTE["neg"])),
                    tooltip=["city:N", alt.Tooltip("orders_per_sn:Q", format=".1f", title="Orders / Store-Night")],
                )
                .properties(height=280)
            )
            be25 = alt.Chart(pd.DataFrame({"y": [37.1], "lbl": ["BE @ â‚¹25 fee (37.1)"]})).mark_rule(color=PALETTE["pos"], strokeDash=[5, 4], strokeWidth=2).encode(y="y:Q")
            be0 = alt.Chart(pd.DataFrame({"y": [61.7], "lbl": ["BE @ â‚¹0 fee (61.7)"]})).mark_rule(color=PALETTE["neg"], strokeDash=[5, 4], strokeWidth=2).encode(y="y:Q")
            st.altair_chart(ch_sn + be25 + be0, width="stretch")
            st.caption("Green line = 37.1 orders/store-night breakeven at â‚¹25 fee. Red line = 61.7 breakeven at â‚¹0 fee.")
        else:
            st.info("Select Week 9 or later to view night-enabled store-night density.")

# === TAB 2: UNIT ECONOMICS & DRILL-DOWN ===
with tab_ue:
    st.subheader("Contribution Margin Waterfall (Per Order, Filtered Selection)")
    wf_rows = [
        ("Goods GM (22% net GMV)", df["goods_margin"].mean(), "add"),
        ("Delivery Fee", df["delivery_fee"].mean(), "add"),
        ("Net Revenue", df["net_revenue"].mean(), "total"),
        ("Rider Cost", -df["rider_cost_per_order"].mean(), "sub"),
        ("Packaging", -df["packaging_cost"].mean(), "sub"),
        ("Variable CM", df["variable_cm"].mean(), "total"),
        ("Night Store Fixed", -df["night_store_cost"].mean(), "sub"),
        ("Contribution Margin", df["contribution_margin"].mean(), "total"),
    ]
    running = 0.0
    wf_data = []
    for label, val, kind in wf_rows:
        if kind == "total":
            wf_data.append({"step": label, "start": 0.0, "end": val, "val": val, "kind": "Subtotal/Total"})
            running = val
        else:
            wf_data.append({"step": label, "start": running, "end": running + val, "val": val, "kind": "Positive" if val >= 0 else "Cost"})
            running += val
    wf_df = pd.DataFrame(wf_data)
    ch_wf = (
        alt.Chart(wf_df)
        .mark_bar(cornerRadius=3)
        .encode(
            x=alt.X("step:N", sort=[r[0] for r in wf_rows], title="", axis=alt.Axis(labelAngle=-20)),
            y=alt.Y("start:Q", title="INR per Order (â‚¹)"),
            y2="end:Q",
            color=alt.Color(
                "kind:N",
                scale=alt.Scale(
                    domain=["Subtotal/Total", "Positive", "Cost"],
                    range=[PALETTE["ctrl"], PALETTE["pos"], PALETTE["neg"]],
                ),
                legend=alt.Legend(orient="top", title=""),
            ),
            tooltip=["step:N", alt.Tooltip("val:Q", format=",.2f", title="â‚¹ / Order")],
        )
        .properties(height=310)
    )
    wf_text = (
        alt.Chart(wf_df)
        .mark_text(dy=-10, fontSize=11, fontWeight="bold")
        .encode(
            x=alt.X("step:N", sort=[r[0] for r in wf_rows]),
            y=alt.Y("end:Q"),
            text=alt.Text("val:Q", format=",.1f"),
        )
    )
    st.altair_chart(ch_wf + wf_text, width="stretch")

    st.subheader("Breakdown by City Ã— Hour Band")
    ue_tbl = (
        df.groupby(["city", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            aov=("gmv", "mean"),
            discount=("discount", "mean"),
            delivery_fee=("delivery_fee", "mean"),
            net_revenue=("net_revenue", "mean"),
            rider_cost=("rider_cost_per_order", "mean"),
            night_store_cost=("night_store_cost", "mean"),
            variable_cm=("variable_cm", "mean"),
            cm_per_order=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
            on_time_pct=("on_time", lambda s: 100 * s.mean()),
            refund_rate_pct=("refund_gmv", lambda s: 100 * s.sum() / df.loc[s.index, "gmv"].sum()),
        )
        .sort_values(["city", "cm_per_order"])
    )
    st.dataframe(
        ue_tbl.style.format({
            "orders": "{:,}",
            "aov": "â‚¹{:,.2f}",
            "discount": "â‚¹{:,.2f}",
            "delivery_fee": "â‚¹{:,.2f}",
            "net_revenue": "â‚¹{:,.2f}",
            "rider_cost": "â‚¹{:,.2f}",
            "night_store_cost": "â‚¹{:,.2f}",
            "variable_cm": "â‚¹{:,.2f}",
            "cm_per_order": "â‚¹{:,.2f}",
            "total_cm": "â‚¹{:,.0f}",
            "on_time_pct": "{:.1f}%",
            "refund_rate_pct": "{:.2f}%",
        }),
        width="stretch",
        hide_index=True,
    )

    st.subheader("Store-Level Drill-Down (Filtered Orders)")
    st_tbl = (
        df.groupby(["store_id", "city", "night_enabled"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            night_orders=("is_night", "sum"),
            aov=("gmv", "mean"),
            variable_cm=("variable_cm", "mean"),
            night_store_cost=("night_store_cost", "mean"),
            cm_per_order=("contribution_margin", "mean"),
            total_cm=("contribution_margin", "sum"),
            avg_deliv_min=("delivered_minutes", "mean"),
            on_time_pct=("on_time", lambda s: 100 * s.mean()),
        )
        .sort_values("cm_per_order", ascending=False)
    )
    st.dataframe(
        st_tbl.style.format({
            "orders": "{:,}",
            "night_orders": "{:,}",
            "aov": "â‚¹{:,.2f}",
            "variable_cm": "â‚¹{:,.2f}",
            "night_store_cost": "â‚¹{:,.2f}",
            "cm_per_order": "â‚¹{:,.2f}",
            "total_cm": "â‚¹{:,.0f}",
            "avg_deliv_min": "{:.2f}m",
            "on_time_pct": "{:.1f}%",
        }),
        width="stretch",
        hide_index=True,
    )

    with st.expander("ðŸ” Inspect Sample Orders (First 200 Matching Rows)"):
        cols_show = ["order_id", "created_at_ist_str", "city", "store_id", "day_or_night", "experiment_group", "gmv", "discount", "delivery_fee", "refund_gmv", "delivered_minutes", "promised_minutes", "contribution_margin"]
        st.dataframe(df[cols_show].head(200), width="stretch", hide_index=True)

# === TAB 3: EXPERIMENT & NOVELTY ===
with tab_exp:
    st.subheader("Free Delivery vs Control (â‚¹25 Fee) â€” Randomized Experiment Readout")
    an = D["analysis"]
    r = an["randomisation"]
    e1, e2, e3, e4 = st.columns(4)
    e1.metric("SRM Check (50/50)", "PASS", f"50.23% FD Â· p = {r['srm_p']:.3f}")
    e2.metric("City Balance", "PASS", f"Ï‡Â² = {r['city_chi2']:.2f} Â· p = {r['city_p']:.3f}")
    e3.metric("Signup Date Balance", "FLAG", f"+2.95 days Â· p = {r['signup_p']:.4f}")
    e4.metric("Pooled Night Lift", "+14.85%", "W16 lift: -0.03% (p = 0.994)")

    st.info(
        "**Why the pooled +14.85% lift is misleading:** Week-by-week analysis shows strong **novelty decay** "
        "(slope = **âˆ’4.26 pp/week**, RÂ² = 0.814, p = 0.0022). Free delivery starts at **+36.6%** in Week 9, "
        "fades to **+7.5%** in Week 15 (p = 0.062), and vanishes completely by **Week 16 (âˆ’0.03%, p = 0.994)**."
    )

    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.markdown("**Week-by-Week Night Orders / User Lift (W9â€“W16)**")
        wexp = D["weekly_exp"].copy()
        ch_nov = (
            alt.Chart(wexp)
            .mark_line(color=PALETTE["fd"], strokeWidth=3, point=alt.OverlayMarkDef(size=90, color=PALETTE["fd"]))
            .encode(
                x=alt.X("week_label:N", sort=wexp["week_label"].tolist(), title="Week Since Launch"),
                y=alt.Y("rel_lift_pct:Q", title="Relative Lift in Night Orders / User (%)"),
                tooltip=[
                    "week_label:N",
                    alt.Tooltip("fd_orders_per_user:Q", format=".4f", title="FD orders/user"),
                    alt.Tooltip("ctrl_orders_per_user:Q", format=".4f", title="Ctrl orders/user"),
                    alt.Tooltip("rel_lift_pct:Q", format=".2f", title="Lift %"),
                    alt.Tooltip("p_value:Q", format=".4f", title="p-value"),
                ],
            )
            .properties(height=300)
        )
        trend = ch_nov.transform_regression("week_num", "rel_lift_pct").mark_line(strokeDash=[5, 4], color=PALETTE["neg"], strokeWidth=2)
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#0F172A", strokeDash=[3, 3]).encode(y="y:Q")
        st.altair_chart(ch_nov + trend + zero, width="stretch")

    with c2:
        st.markdown("**Night Lift by City (Pooled W9â€“W16)**")
        cexp = D["city_exp"].copy()
        ch_cexp = (
            alt.Chart(cexp)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color=PALETTE["fd"])
            .encode(
                x=alt.X("city:N", sort="-y", title="City"),
                y=alt.Y("rel_lift_pct:Q", title="Lift in Night Orders / User (%)"),
                tooltip=[
                    "city:N",
                    alt.Tooltip("free_delivery_mean:Q", format=".4f", title="FD"),
                    alt.Tooltip("control_mean:Q", format=".4f", title="Ctrl"),
                    alt.Tooltip("rel_lift_pct:Q", format=".2f", title="Lift %"),
                    alt.Tooltip("p_value:Q", format=".4f", title="p-value"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(ch_cexp, width="stretch")

    st.subheader("Full ITT & Order-Level Experiment Results")
    itt_df = pd.DataFrame(an["itt_tests"])
    cond_df = pd.DataFrame(an["cond_tests"])
    comb_df = pd.concat([itt_df.assign(level="User ITT (n=42,000)"), cond_df.assign(level="Order / Buyer")], ignore_index=True)
    st.dataframe(
        comb_df[["level", "metric", "free_delivery_mean", "control_mean", "abs_diff", "ci_95_low", "ci_95_high", "rel_lift_pct", "p_value"]].style.format({
            "free_delivery_mean": "{:.4f}",
            "control_mean": "{:.4f}",
            "abs_diff": "{:+.4f}",
            "ci_95_low": "{:.4f}",
            "ci_95_high": "{:.4f}",
            "rel_lift_pct": "{:+.2f}%",
            "p_value": "{:.4g}",
        }),
        width="stretch",
        hide_index=True,
    )

    st.subheader("Strategic Counterfactual P&L Scenarios (Annualized)")
    scen = D["scen"].copy()
    scen["label"] = scen["scenario"] + " | " + scen["pricing"]
    ch_sc = (
        alt.Chart(scen)
        .mark_bar(cornerRadius=4)
        .encode(
            y=alt.Y("label:N", sort="-x", title=""),
            x=alt.X("cm_annual:Q", title="Annualized Contribution Margin (â‚¹)"),
            color=alt.condition(alt.datum.cm_annual >= 0, alt.value(PALETTE["pos"]), alt.value(PALETTE["neg"])),
            tooltip=["scenario:N", "pricing:N", alt.Tooltip("orders_8w:Q", format=","), alt.Tooltip("cm_8w:Q", format=",.0f", title="8-Week CM (â‚¹)"), alt.Tooltip("cm_annual:Q", format=",.0f", title="Annualized CM (â‚¹)")],
        )
        .properties(height=360)
    )
    st.altair_chart(ch_sc + alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#0F172A").encode(x="x:Q"), width="stretch")

# === TAB 4: BONUS â€” HABIT & 4-WEEK FORECAST ===
with tab_bonus:
    st.subheader("Bonus 1: Do Night Users Order More During the Day Too?")
    halo = D["analysis"]["bonus_halo"]
    h1, h2, h3 = st.columns(3)
    h1.metric("Observational DiD", f"{halo['obs_did_diff']:+.3f} orders/user", f"p = {halo['obs_did_p']:.3f} (no halo)")
    h2.metric("OLS (ctrl pre-orders + city)", f"{halo['ols_night_buyer_coef']:+.3f} orders/user", f"p = {halo['ols_night_buyer_p']:.3f} (n.s.)")
    h3.metric("Causal ITT DiD (FD vs Ctrl)", f"{halo['causal_itt_day_did']['abs_diff']:+.3f} orders/user", f"p = {halo['causal_itt_day_did']['p_value']:.3f} (n.s.)")

    hb = D["halo_bkt"].copy()
    hb_long = hb.melt(id_vars=["night_freq_bucket", "users"], value_vars=["pre_day_orders", "post_day_orders"], var_name="period", value_name="avg_day_orders")
    hb_long["period"] = hb_long["period"].map({"pre_day_orders": "Pre-Launch (W1â€“W8)", "post_day_orders": "Since Launch (W9â€“W16)"})
    ch_hb = (
        alt.Chart(hb_long)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("night_freq_bucket:N", sort=hb["night_freq_bucket"].tolist(), title="Night Orders Placed Since Launch"),
            xOffset="period:N",
            y=alt.Y("avg_day_orders:Q", title="Avg Daytime Orders / User", scale=alt.Scale(domain=[3.0, 3.6])),
            color=alt.Color("period:N", scale=alt.Scale(range=["#94A3B8", PALETTE["Day"]]), legend=alt.Legend(orient="top")),
            tooltip=["night_freq_bucket:N", "period:N", alt.Tooltip("avg_day_orders:Q", format=".3f"), alt.Tooltip("users:Q", format=",")],
        )
        .properties(height=280)
    )
    st.altair_chart(ch_hb, width="stretch")
    st.caption("Heavy night users (4+ night orders) placed slightly FEWER daytime orders post-launch (3.466 â†’ 3.434, âˆ’0.9%). Growth's habit hypothesis is not supported by either observational or causal evidence.")

    st.divider()
    st.subheader("Bonus 2: 4-Week Night Demand Forecast (W17â€“W20: 23 Nov â€“ 20 Dec 2026)")
    fc_meta = D["analysis"]["bonus_forecast"]
    f1, f2, f3 = st.columns(3)
    f1.metric("Steady-State 4-Wk Forecast", f"{fc_meta['model_ss_4w_total']:,.0f} orders", f"Trend {fc_meta['model_ss_daily_trend']:+.2f}/day")
    f2.metric("Full W9â€“W16 Trend Forecast", f"{fc_meta['model_all_4w_total']:,.0f} orders", f"Trend {fc_meta['model_all_daily_trend']:+.2f}/day")
    f3.metric("Backtest Accuracy (W15â€“W16)", f"{fc_meta['backtest_daily_mape_pct']:.2f}% MAPE", f"RMSE {fc_meta['backtest_rmse']:.1f} orders/day")

    hist_d = D["hist_daily"][["date_ist", "orders"]].rename(columns={"orders": "value"}).assign(series="Actual (W9â€“W16)", pi_lo=np.nan, pi_hi=np.nan)
    fc_d = D["fc_ss"][["date_ist", "forecast_orders", "pi_95_low", "pi_95_high"]].rename(columns={"forecast_orders": "value", "pi_95_low": "pi_lo", "pi_95_high": "pi_hi"}).assign(series="Forecast (W17â€“W20)")
    plot_fc = pd.concat([hist_d, fc_d], ignore_index=True)
    band = alt.Chart(fc_d).mark_area(opacity=0.22, color=PALETTE["Night"]).encode(x="date_ist:T", y="pi_lo:Q", y2="pi_hi:Q")
    lines = alt.Chart(plot_fc).mark_line(strokeWidth=2.5).encode(
        x=alt.X("date_ist:T", title="Date (IST)"),
        y=alt.Y("value:Q", title="Night Orders / Day", scale=alt.Scale(domain=[350, 680])),
        color=alt.Color("series:N", scale=alt.Scale(domain=["Actual (W9â€“W16)", "Forecast (W17â€“W20)"], range=[PALETTE["ctrl"], PALETTE["Night"]]), legend=alt.Legend(orient="top")),
        tooltip=["date_ist:T", "series:N", alt.Tooltip("value:Q", format=",.1f", title="Orders")],
    )
    st.altair_chart(band + lines, width="stretch")

# === TAB 5: ASK THE DATA & 12 ANSWERS ===
with tab_chat:
    st.subheader("Bonus 3: Ask the Data (Deterministic Local Assistant)")
    st.caption("Ask a question about the filtered or full Zippto dataset â€” runs locally with zero external API keys.")

    suggestions = [
        "Which city has the worst night margin?",
        "What is the night repeat rate?",
        "Compare night vs day AOV, on-time %, and refund rate",
        "Did free delivery work?",
        "How many duplicate rows and UTC rows were cleaned?",
        "What is the breakeven orders per store-night?",
    ]
    st.write("Quick prompts: " + " Â· ".join(f"`{s}`" for s in suggestions))

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    def answer_question(q: str) -> str:
        ql = q.lower()
        sl_full = orders_all[orders_all["since_launch"] == 1]
        n_full = sl_full[sl_full["is_night"] == 1]
        d_full = sl_full[sl_full["is_night"] == 0]
        if any(k in ql for k in ["worst", "negative", "city", "hyderabad", "gurugram", "bengaluru", "mumbai"]):
            g = n_full.groupby("city").agg(orders=("order_id", "count"), cm_po=("contribution_margin", "mean"), total_cm=("contribution_margin", "sum")).sort_values("cm_po")
            lines = [f"- **{c}**: {int(r.orders):,} night orders | CM/order **{fmt_inr(r.cm_po)}** | Total **{fmt_inr(r.total_cm, compact=True)}**" for c, r in g.iterrows()]
            return "Night contribution margin by city (since launch, blended 50/50):\n" + "\n".join(lines) + "\n\n**Hyderabad** has the most negative CM/order (**âˆ’â‚¹52.14**), driven by low store-night density (22.6 orders/store-night vs 45.0 in Bengaluru)."
        if "repeat" in ql:
            cnts = n_full.groupby("customer_id").size()
            return f"Of **{len(cnts):,}** customers with â‰¥1 night order since launch, **{(cnts>=2).sum():,} ({100*(cnts>=2).mean():.2f}%)** placed 2 or more night orders (average **{cnts.mean():.2f}** orders/buyer)."
        if any(k in ql for k in ["aov", "on-time", "ontime", "sla", "refund", "compare"]):
            return (
                f"**Night vs Day (Since Launch, Cleaned Delivered Orders):**\n"
                f"- **AOV (GMV):** Night **{fmt_inr(n_full['gmv'].mean())}** vs Day **{fmt_inr(d_full['gmv'].mean())}**\n"
                f"- **On-Time %:** Night **{100*n_full['on_time'].mean():.2f}%** (15m SLA, avg {n_full['delivered_minutes'].mean():.2f}m) vs Day **{100*d_full['on_time'].mean():.2f}%** (10m SLA, avg {d_full['delivered_minutes'].mean():.2f}m)\n"
                f"- **Refund Rate (GMV):** Night **{100*n_full['refund_gmv'].sum()/n_full['gmv'].sum():.2f}%** vs Day **{100*d_full['refund_gmv'].sum()/d_full['gmv'].sum():.2f}%**\n"
                f"- **CM / Order:** Night **{fmt_inr(n_full['contribution_margin'].mean())}** (var CM {fmt_inr(n_full['variable_cm'].mean())}) vs Day **{fmt_inr(d_full['contribution_margin'].mean())}**"
            )
        if any(k in ql for k in ["experiment", "free", "lift", "novelty", "work"]):
            return "Pooled over W9â€“W16, free delivery lifted night orders/user by **+14.85%** (**0.7467 vs 0.6501**, p < 1e-10). **However**, it shows sharp novelty decay (âˆ’4.26 pp/week, p = 0.0022): **+36.6%** in W9 â†’ **+7.5%** in W15 â†’ **âˆ’0.03% in W16 (p = 0.994)**. It also cuts variable CM/order by **âˆ’â‚¹24.73**."
        if any(k in ql for k in ["dup", "utc", "clean", "quality", "test", "raw"]):
            dq = D["dq"]
            return f"Raw rows: **{dq['raw_rows']:,}** â†’ removed **{dq['total_duplicate_order_id_rows_removed']:,}** duplicate `order_id` rows (1,133 exact + 2,569 cross-system/spelling), **{dq['test_rows_unique']:,}** unique QA test orders, **{dq['cancelled_rows_unique_real']:,}** real cancelled orders, and linked **{dq['refund_rows_unique']:,}** `-R` refund rows. **{dq['utc_rows_raw']:,}** raw rows were stamped in UTC (`legacy_pos`). Final clean delivered orders: **{dq['delivered_rows_clean']:,}**."
        if any(k in ql for k in ["breakeven", "break-even", "store", "density"]):
            return "Breakeven orders per store-night (to cover â‚¹2,300 fixed store cost):\n- **At â‚¹25 delivery fee (control):** **37.1 orders/store-night** (BLR 45.0 âœ…, MUM 40.1 âœ…, GUR 23.4 âŒ, HYD 22.6 âŒ)\n- **At â‚¹0 delivery fee:** **61.7 orders/store-night** (no city hits this!)\n- **Blended current:** **47.2 orders/store-night** (actual 32.8)"
        # Fallback: answer on current filtered slice
        return (
            f"On your current filtered view ({len(df):,} orders, weeks {week_range[0]}â€“{week_range[1]}): "
            f"Net GMV = **{fmt_inr(net_gmv, compact=True)}**, AOV = **{fmt_inr(aov)}**, "
            f"CM/order = **{fmt_inr(cm_po)}** (variable CM **{fmt_inr(var_cm_po)}**), "
            f"On-time = **{on_time_pct:.2f}%**, Refund rate = **{refund_rate_pct:.2f}%**. "
            "Try asking about *worst city*, *repeat rate*, *novelty*, *breakeven*, *UTC/duplicates*, or *night vs day*."
        )

    q_in = st.chat_input("Ask a question about Zippto Night Owl...")
    if q_in:
        st.session_state.chat_history.append(("user", q_in))
        st.session_state.chat_history.append(("assistant", answer_question(q_in)))
    for role, msg in st.session_state.chat_history:
        with st.chat_message(role):
            st.markdown(msg)

    st.divider()
    st.subheader("The 12 Mandatory Business Questions (Answer Key)")
    q12 = D["q12"]
    ans_table = pd.DataFrame([
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", "316,981"),
        ("Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru â‚¹3.21 Cr Â· 2. Mumbai â‚¹2.92 Cr Â· 3. Gurugram â‚¹1.70 Cr Â· 4. Hyderabad â‚¹1.68 Cr"),
        ("Q3", "Share of orders since launch that are night (%)", "16.89% (29,343 / 173,726)"),
        ("Q4", "Average order value (GMV): Night vs Day", "Night â‚¹475.08 Â· Day â‚¹575.30"),
        ("Q5", "On-time % (within promised min): Night vs Day", "Night 80.31% (15m SLA) Â· Day 66.58% (10m SLA)"),
        ("Q6", "Contribution margin / order: Night vs Day", "Night âˆ’â‚¹21.52 (var +â‚¹48.71) Â· Day +â‚¹97.17"),
        ("Q7", "City with most negative CM / night order", "Hyderabad (âˆ’â‚¹52.14 / night order)"),
        ("Q8", "Night repeat rate (â‰¥2 night orders since launch)", "85.72% (7,687 / 8,968 night buyers)"),
        ("Q9", "Refund rate (refunded GMV % of GMV): Night vs Day", "Night 2.72% Â· Day 1.81%"),
        ("Q10", "Duplicate order rows removed", "3,702 (1,133 exact + 2,569 cross-system/spelling)"),
        ("Q11", "Raw rows with timestamps in UTC", "102,224 (legacy_pos)"),
        ("Q12", "Experiment: night orders/assigned user & % lift", "Free Delivery 0.7467 vs Control 0.6501 (+14.85%)"),
    ], columns=["#", "Question", "Answer"])
    st.dataframe(ans_table, width="stretch", hide_index=True)

    with st.expander("ðŸ§¾ View Reproducible SQL Queries (sql/business_questions.sql)"):
        st.code(D["sql_text"], language="sql")
