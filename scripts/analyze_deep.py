import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

CLEAN = Path("data/cleaned")
OUT = Path("outputs")
OUT.mkdir(parents=True, exist_ok=True)

orders = pd.read_parquet(CLEAN / "orders_clean.parquet")
all_orders = pd.read_parquet(CLEAN / "orders_all_clean.parquet")
store_nights = pd.read_parquet(CLEAN / "store_nights.parquet")
customers = pd.read_csv("data/raw/customers.csv")
exp = pd.read_csv("data/raw/experiment_assignment.csv")
stores = pd.read_csv("data/raw/stores.csv")

cust_exp = customers.merge(exp, on="customer_id", how="inner")

# ==============================================================================
# M2. UNIT ECONOMICS DEEP DIVE
# ==============================================================================
print("=" * 80)
print("M2. UNIT ECONOMICS")
print("=" * 80)

sl = orders[orders["since_launch"] == 1].copy()
pre = orders[orders["since_launch"] == 0].copy()

def summarize_ue(df, group_cols):
    g = df.groupby(group_cols, observed=True).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        refund_gmv=("refund_gmv", "sum"),
        discount=("discount", "sum"),
        goods_margin=("goods_margin", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        variable_cm=("variable_cm", "sum"),
        contribution_margin=("contribution_margin", "sum"),
        cm_net_of_refund_gm=("cm_net_of_refund_gm", "sum"),
        cm_full_refund_loss=("cm_full_refund_loss", "sum"),
        on_time_orders=("on_time", "sum"),
        refunded_orders=("is_refunded", "sum"),
        avg_delivered_min=("delivered_minutes", "mean"),
    ).reset_index()
    g["net_gmv"] = g["gmv"] - g["refund_gmv"]
    g["aov"] = g["gmv"] / g["orders"]
    g["avg_discount"] = g["discount"] / g["orders"]
    g["avg_goods_margin"] = g["goods_margin"] / g["orders"]
    g["avg_delivery_fee"] = g["delivery_fee"] / g["orders"]
    g["avg_net_revenue"] = g["net_revenue"] / g["orders"]
    g["avg_rider_cost"] = g["rider_cost"] / g["orders"]
    g["avg_packaging_cost"] = g["packaging_cost"] / g["orders"]
    g["avg_night_store_cost"] = g["night_store_cost"] / g["orders"]
    g["variable_cm_per_order"] = g["variable_cm"] / g["orders"]
    g["cm_per_order"] = g["contribution_margin"] / g["orders"]
    g["cm_pct_gmv"] = 100 * g["contribution_margin"] / g["gmv"]
    g["cm_net_of_refund_gm_per_order"] = g["cm_net_of_refund_gm"] / g["orders"]
    g["cm_full_refund_loss_per_order"] = g["cm_full_refund_loss"] / g["orders"]
    g["on_time_pct"] = 100 * g["on_time_orders"] / g["orders"]
    g["refund_rate_pct"] = 100 * g["refund_gmv"] / g["gmv"]
    return g

band_order = ["Night (00-04)", "Morning (06-12)", "Afternoon (12-17)", "Evening Peak (17-22)", "Late Evening (22-24)"]
ue_band = summarize_ue(sl, ["hour_band"])
ue_band["_ord"] = ue_band["hour_band"].map({b: i for i, b in enumerate(band_order)})
ue_band = ue_band.sort_values("_ord").drop(columns=["_ord"])
print("\n--- Unit Economics by Hour Band (Since Launch) ---")
print(ue_band[["hour_band", "orders", "aov", "avg_discount", "avg_delivery_fee", "avg_net_revenue", "avg_rider_cost", "avg_packaging_cost", "avg_night_store_cost", "variable_cm_per_order", "cm_per_order", "on_time_pct", "refund_rate_pct"]].round(2).to_string(index=False))
ue_band.to_csv(OUT / "ue_by_hour_band.csv", index=False)

ue_city_dn = summarize_ue(sl, ["city", "day_or_night"]).sort_values(["day_or_night", "cm_per_order"])
print("\n--- Unit Economics by City x Day/Night (Since Launch) ---")
print(ue_city_dn[["city", "day_or_night", "orders", "aov", "avg_discount", "avg_delivery_fee", "avg_net_revenue", "avg_rider_cost", "avg_night_store_cost", "variable_cm_per_order", "cm_per_order", "contribution_margin", "on_time_pct", "refund_rate_pct"]].round(2).to_string(index=False))
ue_city_dn.to_csv(OUT / "ue_by_city_day_night.csv", index=False)

ue_city_band = summarize_ue(sl, ["city", "hour_band"])
ue_city_band.to_csv(OUT / "ue_by_city_hour_band.csv", index=False)

ue_hour = summarize_ue(sl, ["hour_ist"]).sort_values("hour_ist")
print("\n--- Unit Economics by Hour (00-03 Night & 22-23 Late Eve) ---")
print(ue_hour[ue_hour["hour_ist"].isin([0, 1, 2, 3, 22, 23])][["hour_ist", "orders", "aov", "avg_net_revenue", "avg_rider_cost", "avg_night_store_cost", "variable_cm_per_order", "cm_per_order", "on_time_pct"]].round(2).to_string(index=False))
ue_hour.to_csv(OUT / "ue_by_hour.csv", index=False)

ue_week_dn = summarize_ue(orders, ["week_num", "day_or_night"]).sort_values(["day_or_night", "week_num"])
print("\n--- Weekly Night Performance (W9-W16) ---")
print(ue_week_dn[ue_week_dn["day_or_night"] == "Night"][["week_num", "orders", "aov", "avg_net_revenue", "avg_rider_cost", "avg_night_store_cost", "variable_cm_per_order", "cm_per_order", "contribution_margin", "on_time_pct", "refund_rate_pct"]].round(2).to_string(index=False))
ue_week_dn.to_csv(OUT / "ue_by_week_day_night.csv", index=False)

# Night orders per store-night by city
sn_city = store_nights.groupby("city", as_index=False).agg(
    store_nights=("store_id", "count"),
    night_orders=("night_orders", "sum"),
    total_store_cost=("night_store_cost", "sum"),
    zero_nights=("night_orders", lambda x: int((x == 0).sum())),
    min_orders=("night_orders", "min"),
    median_orders=("night_orders", "median"),
    max_orders=("night_orders", "max"),
)
sn_city["orders_per_store_night"] = sn_city["night_orders"] / sn_city["store_nights"]
sn_city["fixed_cost_per_order"] = sn_city["total_store_cost"] / sn_city["night_orders"]
print("\n--- Store-Night Utilization by City ---")
print(sn_city.round(2).to_string(index=False))
sn_city.to_csv(OUT / "store_nights_by_city.csv", index=False)

# Night CM by city x experiment_group
ue_city_exp_night = summarize_ue(sl[sl["is_night"] == 1], ["city", "experiment_group"])
print("\n--- Night Unit Economics by City x Experiment Group ---")
print(ue_city_exp_night[["city", "experiment_group", "orders", "aov", "avg_discount", "avg_delivery_fee", "avg_net_revenue", "variable_cm_per_order", "cm_per_order", "contribution_margin"]].round(2).to_string(index=False))
ue_city_exp_night.to_csv(OUT / "ue_night_by_city_exp.csv", index=False)

# Breakeven analysis for night orders
night_sl = sl[sl["is_night"] == 1]
avg_var_cm_night = night_sl["variable_cm"].mean()
avg_var_cm_ctrl = night_sl.loc[night_sl["experiment_group"] == "control", "variable_cm"].mean()
avg_var_cm_fd = night_sl.loc[night_sl["experiment_group"] == "free_delivery", "variable_cm"].mean()
avg_disc_night = night_sl["discount"].mean()
avg_fee_night = night_sl["delivery_fee"].mean()
avg_rider_night = night_sl["rider_cost_per_order"].mean()
avg_pkg = 7.0
avg_store_per_ord = 2300.0 * 896 / len(night_sl)

# Required AOV for CM = 0 at current fixed cost per order, given discount & delivery fee
be_aov_overall = ((avg_rider_night + avg_pkg + avg_store_per_ord - avg_fee_night) / 0.22) + avg_disc_night
be_aov_ctrl_no_fixed = ((avg_rider_night + avg_pkg - 25.0) / 0.22) + avg_disc_night
be_aov_fd_no_fixed = ((avg_rider_night + avg_pkg - 0.0) / 0.22) + avg_disc_night
be_orders_per_sn_overall = 2300.0 / avg_var_cm_night if avg_var_cm_night > 0 else np.inf
be_orders_per_sn_ctrl = 2300.0 / avg_var_cm_ctrl if avg_var_cm_ctrl > 0 else np.inf
be_orders_per_sn_fd = 2300.0 / avg_var_cm_fd if avg_var_cm_fd > 0 else np.inf

breakeven = {
    "night_avg_variable_cm": float(avg_var_cm_night),
    "night_ctrl_avg_variable_cm": float(avg_var_cm_ctrl),
    "night_fd_avg_variable_cm": float(avg_var_cm_fd),
    "night_avg_fixed_cost_per_order": float(avg_store_per_ord),
    "breakeven_aov_at_current_volume_overall": float(be_aov_overall),
    "breakeven_aov_variable_only_control_fee25": float(be_aov_ctrl_no_fixed),
    "breakeven_aov_variable_only_fd_fee0": float(be_aov_fd_no_fixed),
    "breakeven_orders_per_store_night_overall": float(be_orders_per_sn_overall),
    "breakeven_orders_per_store_night_control": float(be_orders_per_sn_ctrl),
    "breakeven_orders_per_store_night_fd": float(be_orders_per_sn_fd),
    "actual_orders_per_store_night_overall": float(len(night_sl) / 896),
}
print("\n--- Breakeven Analysis (Night Orders) ---")
print(json.dumps({k: round(v, 2) for k, v in breakeven.items()}, indent=2))

# Check individual store-night performance (how many stores are profitable?)
ue_store_night = summarize_ue(night_sl, ["store_id", "city"])
sn_store = store_nights.groupby("store_id", as_index=False)["night_store_cost"].sum()
ue_store_night = ue_store_night.merge(sn_store, on="store_id", suffixes=("_alloc", "_grid"))
ue_store_night["orders_per_night"] = ue_store_night["orders"] / 56
print("\n--- Night Unit Economics by Store (16 Night-Enabled Stores) ---")
print(ue_store_night[["store_id", "city", "orders", "orders_per_night", "aov", "variable_cm_per_order", "avg_night_store_cost", "cm_per_order", "contribution_margin"]].sort_values("cm_per_order", ascending=False).round(2).to_string(index=False))
ue_store_night.to_csv(OUT / "ue_night_by_store.csv", index=False)

# ==============================================================================
# M4. EXPERIMENT READOUT (free_delivery vs control)
# ==============================================================================
print("\n" + "=" * 80)
print("M4. EXPERIMENT READOUT")
print("=" * 80)

# 1. Sample Ratio Mismatch (SRM)
n_fd = int((cust_exp["experiment_group"] == "free_delivery").sum())
n_ct = int((cust_exp["experiment_group"] == "control").sum())
chi2_srm, p_srm = stats.chisquare([n_fd, n_ct])
print(f"\n[Randomisation Check 1] SRM: free_delivery={n_fd} ({100*n_fd/(n_fd+n_ct):.3f}%), control={n_ct} ({100*n_ct/(n_fd+n_ct):.3f}%), chi2={chi2_srm:.4f}, p={p_srm:.4f}")

# 2. City balance check
city_ct = pd.crosstab(cust_exp["city"], cust_exp["experiment_group"])
chi2_city, p_city, _, _ = stats.chi2_contingency(city_ct)
print(f"\n[Randomisation Check 2] City balance: chi2={chi2_city:.4f}, p={p_city:.4f}")
print(city_ct.assign(fd_share=lambda d: (100 * d["free_delivery"] / (d["free_delivery"] + d["control"])).round(2)))

# 3. Signup date balance check
cust_exp["signup_dt"] = pd.to_datetime(cust_exp["signup_date"])
cust_exp["signup_days"] = (cust_exp["signup_dt"] - cust_exp["signup_dt"].min()).dt.days
t_su, p_su = stats.ttest_ind(
    cust_exp.loc[cust_exp["experiment_group"] == "free_delivery", "signup_days"],
    cust_exp.loc[cust_exp["experiment_group"] == "control", "signup_days"],
    equal_var=False,
)
print(f"\n[Randomisation Check 3] Signup date balance: diff={cust_exp.loc[cust_exp['experiment_group']=='free_delivery','signup_days'].mean() - cust_exp.loc[cust_exp['experiment_group']=='control','signup_days'].mean():.3f} days, t={t_su:.4f}, p={p_su:.4f}")

# Build customer-level panel (pre-launch vs since-launch, day vs night)
pre_u = pre.groupby("customer_id", as_index=False).agg(
    pre_orders=("order_id", "count"),
    pre_gmv=("gmv", "sum"),
    pre_net_gmv=("net_gmv", "sum"),
    pre_cm=("contribution_margin", "sum"),
    pre_discount=("discount", "sum"),
    pre_ontime=("on_time", "sum"),
    pre_refund_gmv=("refund_gmv", "sum"),
)
sl_day_u = sl[sl["is_night"] == 0].groupby("customer_id", as_index=False).agg(
    post_day_orders=("order_id", "count"),
    post_day_gmv=("gmv", "sum"),
    post_day_net_gmv=("net_gmv", "sum"),
    post_day_cm=("contribution_margin", "sum"),
    post_day_var_cm=("variable_cm", "sum"),
)
sl_night_u = sl[sl["is_night"] == 1].groupby("customer_id", as_index=False).agg(
    post_night_orders=("order_id", "count"),
    post_night_gmv=("gmv", "sum"),
    post_night_net_gmv=("net_gmv", "sum"),
    post_night_cm=("contribution_margin", "sum"),
    post_night_var_cm=("variable_cm", "sum"),
    post_night_delivery_fee=("delivery_fee", "sum"),
    post_night_discount=("discount", "sum"),
    post_night_refund_gmv=("refund_gmv", "sum"),
    post_night_ontime=("on_time", "sum"),
)

panel = cust_exp.merge(pre_u, on="customer_id", how="left").merge(sl_day_u, on="customer_id", how="left").merge(sl_night_u, on="customer_id", how="left")
for c in panel.columns:
    if c.startswith(("pre_", "post_")):
        panel[c] = panel[c].fillna(0.0)
panel["post_night_converted"] = (panel["post_night_orders"] >= 1).astype(int)
panel["post_night_repeat"] = (panel["post_night_orders"] >= 2).astype(int)
panel["post_total_orders"] = panel["post_day_orders"] + panel["post_night_orders"]
panel["post_total_cm"] = panel["post_day_cm"] + panel["post_night_cm"]
panel["post_total_gmv"] = panel["post_day_gmv"] + panel["post_night_gmv"]
panel["day_orders_diff"] = panel["post_day_orders"] - panel["pre_orders"]

def welch_test(df, col, label):
    a = df.loc[df["experiment_group"] == "free_delivery", col].values
    b = df.loc[df["experiment_group"] == "control", col].values
    ma, mb = a.mean(), b.mean()
    diff = ma - mb
    va, vb = a.var(ddof=1), b.var(ddof=1)
    se = np.sqrt(va / len(a) + vb / len(b))
    # Welch-Satterthwaite df
    df_w = (va / len(a) + vb / len(b))**2 / ((va / len(a))**2 / (len(a) - 1) + (vb / len(b))**2 / (len(b) - 1))
    t_crit = stats.t.ppf(0.975, df_w)
    ci_lo, ci_hi = diff - t_crit * se, diff + t_crit * se
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    lift_pct = (diff / mb * 100) if mb != 0 else np.nan
    return {
        "metric": label,
        "free_delivery_mean": float(ma),
        "control_mean": float(mb),
        "abs_diff": float(diff),
        "ci_95_low": float(ci_lo),
        "ci_95_high": float(ci_hi),
        "rel_lift_pct": float(lift_pct),
        "t_stat": float(t_stat),
        "p_value": float(p_val),
        "n_fd": int(len(a)),
        "n_ctrl": int(len(b)),
    }

print("\n[Randomisation Check 4] Pre-Launch (W1-W8) A/A Balance Tests:")
aa_tests = [
    welch_test(panel, "pre_orders", "Pre-launch orders / user"),
    welch_test(panel, "pre_gmv", "Pre-launch GMV / user (INR)"),
    welch_test(panel, "pre_cm", "Pre-launch CM / user (INR)"),
    welch_test(panel, "pre_discount", "Pre-launch discount / user (INR)"),
]
# Order-level pre-launch AOV & on-time
aa_tests.append(welch_test(pre, "gmv", "Pre-launch AOV (order-level, INR)"))
aa_tests.append(welch_test(pre, "on_time", "Pre-launch on-time rate (order-level)"))
aa_tests.append(welch_test(pre, "is_refunded", "Pre-launch refund incidence (order-level)"))
aa_df = pd.DataFrame(aa_tests)
print(aa_df[["metric", "free_delivery_mean", "control_mean", "abs_diff", "rel_lift_pct", "p_value"]].round(4).to_string(index=False))

print("\n[Treatment Effects - ITT (All 42,000 Assigned Users)]")
itt_tests = [
    welch_test(panel, "post_night_converted", "Night conversion (>=1 order)"),
    welch_test(panel, "post_night_orders", "Night orders / assigned user"),
    welch_test(panel, "post_night_repeat", "Night repeat (>=2 orders, all assigned)"),
    welch_test(panel, "post_night_gmv", "Night GMV / assigned user (INR)"),
    welch_test(panel, "post_night_var_cm", "Night variable CM / assigned user (INR)"),
    welch_test(panel, "post_night_cm", "Night total CM / assigned user (INR)"),
    welch_test(panel, "post_day_orders", "Day orders / assigned user (post)"),
    welch_test(panel, "day_orders_diff", "Day orders DiD (post - pre) / user"),
    welch_test(panel, "post_total_orders", "Total orders (day+night) / user"),
    welch_test(panel, "post_total_cm", "Total CM (day+night) / user (INR)"),
]
itt_df = pd.DataFrame(itt_tests)
print(itt_df[["metric", "free_delivery_mean", "control_mean", "abs_diff", "ci_95_low", "ci_95_high", "rel_lift_pct", "p_value"]].round(4).to_string(index=False))

# Also conditional on night buyers & order-level metrics
buyers = panel[panel["post_night_converted"] == 1].copy()
cond_tests = [
    welch_test(buyers, "post_night_orders", "Night orders / night buyer (cond.)"),
    welch_test(buyers, "post_night_repeat", "Night repeat rate (among buyers)"),
    welch_test(night_sl, "gmv", "Night AOV (order-level, INR)"),
    welch_test(night_sl, "discount", "Night discount / order (INR)"),
    welch_test(night_sl, "delivery_fee", "Night delivery fee / order (INR)"),
    welch_test(night_sl, "variable_cm", "Night variable CM / order (INR)"),
    welch_test(night_sl, "contribution_margin", "Night total CM / order (INR)"),
    welch_test(night_sl, "on_time", "Night on-time rate (order-level)"),
    welch_test(night_sl, "is_refunded", "Night refund incidence (order-level)"),
    welch_test(night_sl, "refund_gmv", "Night refund GMV / order (INR)"),
]
# Cancellation rate (all_orders)
sl_night_all = all_orders[(all_orders["since_launch"] == 1) & (all_orders["is_night"] == 1)].copy()
sl_night_all["is_cancelled"] = (sl_night_all["status"] == "CANCELLED").astype(int)
cond_tests.append(welch_test(sl_night_all, "is_cancelled", "Night cancellation rate (all real orders)"))

cond_df = pd.DataFrame(cond_tests)
print("\n[Conditional / Order-Level & Guardrail Effects]")
print(cond_df[["metric", "free_delivery_mean", "control_mean", "abs_diff", "ci_95_low", "ci_95_high", "rel_lift_pct", "p_value"]].round(4).to_string(index=False))

# City-level experiment lift
city_exp_rows = []
for c in sorted(panel["city"].unique()):
    sub = panel[panel["city"] == c]
    t = welch_test(sub, "post_night_orders", f"Night orders/user - {c}")
    t["city"] = c
    conv = welch_test(sub, "post_night_converted", f"Night conv - {c}")
    t["conv_fd"] = conv["free_delivery_mean"]
    t["conv_ctrl"] = conv["control_mean"]
    t["conv_lift_pct"] = conv["rel_lift_pct"]
    sub_n = night_sl[night_sl["city"] == c]
    aov = welch_test(sub_n, "gmv", f"Night AOV - {c}")
    t["aov_fd"] = aov["free_delivery_mean"]
    t["aov_ctrl"] = aov["control_mean"]
    t["aov_p"] = aov["p_value"]
    cm = welch_test(sub, "post_night_var_cm", f"Var CM/user - {c}")
    t["var_cm_user_diff"] = cm["abs_diff"]
    t["var_cm_user_p"] = cm["p_value"]
    city_exp_rows.append(t)
city_exp_df = pd.DataFrame(city_exp_rows)
print("\n[City-Level Heterogeneous Experiment Effects]")
print(city_exp_df[["city", "free_delivery_mean", "control_mean", "rel_lift_pct", "p_value", "conv_fd", "conv_ctrl", "aov_fd", "aov_ctrl", "var_cm_user_diff", "var_cm_user_p"]].round(4).to_string(index=False))
city_exp_df.to_csv(OUT / "experiment_by_city.csv", index=False)

# Week-by-week novelty effect analysis (W9 - W16)
weekly_exp_rows = []
for w in range(9, 17):
    sub_n = night_sl[night_sl["week_num"] == w]
    oc = sub_n.groupby("customer_id", as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        var_cm=("variable_cm", "sum"),
    )
    pw = cust_exp[["customer_id", "experiment_group"]].merge(oc, on="customer_id", how="left").fillna(0.0)
    pw["conv"] = (pw["orders"] >= 1).astype(int)
    res_o = welch_test(pw, "orders", f"W{w} orders/user")
    res_c = welch_test(pw, "conv", f"W{w} conv")
    res_aov = welch_test(sub_n, "gmv", f"W{w} AOV")
    res_vcm = welch_test(pw, "var_cm", f"W{w} var_cm/user")
    weekly_exp_rows.append({
        "week_num": w,
        "week_label": f"W{w}",
        "fd_orders": int(sub_n[sub_n["experiment_group"] == "free_delivery"].shape[0]),
        "ctrl_orders": int(sub_n[sub_n["experiment_group"] == "control"].shape[0]),
        "total_orders": int(len(sub_n)),
        "fd_orders_per_user": res_o["free_delivery_mean"],
        "ctrl_orders_per_user": res_o["control_mean"],
        "abs_diff": res_o["abs_diff"],
        "ci_95_low": res_o["ci_95_low"],
        "ci_95_high": res_o["ci_95_high"],
        "rel_lift_pct": res_o["rel_lift_pct"],
        "p_value": res_o["p_value"],
        "fd_conv_pct": 100 * res_c["free_delivery_mean"],
        "ctrl_conv_pct": 100 * res_c["control_mean"],
        "fd_aov": res_aov["free_delivery_mean"],
        "ctrl_aov": res_aov["control_mean"],
        "fd_var_cm_per_user": res_vcm["free_delivery_mean"],
        "ctrl_var_cm_per_user": res_vcm["control_mean"],
        "var_cm_user_diff": res_vcm["abs_diff"],
        "cm_per_order_all": float(sub_n["contribution_margin"].mean()),
    })
weekly_exp_df = pd.DataFrame(weekly_exp_rows)
print("\n[Week-by-Week Novelty Effect Check (W9-W16)]")
print(weekly_exp_df[["week_label", "fd_orders", "ctrl_orders", "fd_orders_per_user", "ctrl_orders_per_user", "rel_lift_pct", "ci_95_low", "ci_95_high", "p_value", "fd_aov", "ctrl_aov", "var_cm_user_diff", "cm_per_order_all"]].round(4).to_string(index=False))
weekly_exp_df.to_csv(OUT / "experiment_weekly_novelty.csv", index=False)

# Linear regression of relative lift % on week_num (trend test for novelty decay)
slope, intercept, r_val, p_trend, std_err = stats.linregress(weekly_exp_df["week_num"], weekly_exp_df["rel_lift_pct"])
print(f"\nNovelty trend test (rel_lift_pct vs week_num W9-W16): slope={slope:.3f} pp/week, R2={r_val**2:.4f}, p={p_trend:.4f}")
slope_abs, _, r_abs, p_abs, _ = stats.linregress(weekly_exp_df["week_num"], weekly_exp_df["abs_diff"])
print(f"Novelty trend test (abs_diff orders/user vs week_num W9-W16): slope={slope_abs:.5f} orders/user/week, R2={r_abs**2:.4f}, p={p_abs:.4f}")

# Week-by-week orders/user trend separately for fd and control
for grp in ["free_delivery", "control"]:
    col = "fd_orders_per_user" if grp == "free_delivery" else "ctrl_orders_per_user"
    sl_g, _, r_g, p_g, _ = stats.linregress(weekly_exp_df["week_num"], weekly_exp_df[col])
    print(f"  {grp} trend: W9={weekly_exp_df[col].iloc[0]:.4f} -> W16={weekly_exp_df[col].iloc[-1]:.4f}, slope={sl_g:.5f}/wk, p={p_g:.4f}")

# ==============================================================================
# BONUS 1: DO NIGHT USERS ORDER MORE DURING THE DAY TOO? (HABIT / HALO CHECK)
# ==============================================================================
print("\n" + "=" * 80)
print("BONUS 1: NIGHT-TO-DAY HABIT / HALO EFFECT")
print("=" * 80)

# A. Observational DiD (Night buyers vs non-buyers, pre vs post daytime orders)
panel["is_night_buyer"] = panel["post_night_orders"] >= 1
grp_stats = panel.groupby("is_night_buyer").agg(
    users=("customer_id", "count"),
    pre_day_mean=("pre_orders", "mean"),
    post_day_mean=("post_day_orders", "mean"),
    day_diff_mean=("day_orders_diff", "mean"),
    pre_gmv_mean=("pre_gmv", "mean"),
    post_day_gmv_mean=("post_day_gmv", "mean"),
)
print("\n[A. Observational DiD: Night Buyers vs Non-Buyers (Daytime Orders W1-8 vs W9-16)]")
print(grp_stats.round(4))
a_d = panel.loc[panel["is_night_buyer"], "day_orders_diff"].values
b_d = panel.loc[~panel["is_night_buyer"], "day_orders_diff"].values
t_did, p_did = stats.ttest_ind(a_d, b_d, equal_var=False)
print(f"Observational DiD (night buyers vs non-buyers day order change): diff={a_d.mean()-b_d.mean():.4f} orders/user, t={t_did:.3f}, p={p_did:.2e}")

# Also bucket by night order frequency (0, 1, 2-3, 4+)
panel["night_freq_bucket"] = pd.cut(panel["post_night_orders"], bins=[-1, 0, 1, 3, 1000], labels=["0 night orders", "1 night order", "2-3 night orders", "4+ night orders"])
bkt = panel.groupby("night_freq_bucket", observed=True).agg(
    users=("customer_id", "count"),
    pre_day_orders=("pre_orders", "mean"),
    post_day_orders=("post_day_orders", "mean"),
    day_diff=("day_orders_diff", "mean"),
    pct_change=("day_orders_diff", lambda s: np.nan),
)
bkt["pct_change"] = 100 * (bkt["post_day_orders"] - bkt["pre_day_orders"]) / bkt["pre_day_orders"]
print("\n[Daytime Orders by Night Order Frequency Bucket]")
print(bkt.round(3))
bkt.reset_index().to_csv(OUT / "bonus_halo_by_bucket.csv", index=False)

# B. Causal ITT DiD (free_delivery vs control on DAYTIME orders!)
did_exp = welch_test(panel, "day_orders_diff", "Causal ITT DiD: Day orders (post - pre) / user")
print("\n[B. Causal ITT Check (Eliminates Selection Bias): free_delivery vs control on DAYTIME orders]")
print(json.dumps({k: round(v, 5) if isinstance(v, float) else v for k, v in did_exp.items()}, indent=2))

# Also check post-launch DAY order trend for night buyers (week-by-week before vs after first night order!)
first_night = night_sl.groupby("customer_id", as_index=False)["week_num"].min().rename(columns={"week_num": "first_night_week"})
print("\n[C. Night buyers: Pre-launch baseline frequency vs post-launch daytime orders]")
# Check OLS regression of post_day_orders ~ pre_orders + is_night_buyer + city
from sklearn.linear_model import LinearRegression
X_df = pd.get_dummies(panel[["pre_orders", "is_night_buyer", "city"]].assign(is_night_buyer=panel["is_night_buyer"].astype(int)), drop_first=True, dtype=float)
reg = LinearRegression().fit(X_df, panel["post_day_orders"])
print(f"OLS post_day_orders ~ pre_orders + is_night_buyer + city: night_buyer coef = {reg.coef_[list(X_df.columns).index('is_night_buyer')]:.4f}, pre_orders coef = {reg.coef_[list(X_df.columns).index('pre_orders')]:.4f}")

# Check exact t-stat for OLS is_night_buyer controlling for pre_orders & city
X_mat = np.column_stack([np.ones(len(X_df)), X_df.values])
y_vec = panel["post_day_orders"].values
beta = np.linalg.lstsq(X_mat, y_vec, rcond=None)[0]
resid = y_vec - X_mat @ beta
s2 = np.sum(resid**2) / (len(y_vec) - X_mat.shape[1])
se_beta = np.sqrt(np.diag(s2 * np.linalg.inv(X_mat.T @ X_mat)))
idx_nb = list(X_df.columns).index("is_night_buyer") + 1
t_nb = beta[idx_nb] / se_beta[idx_nb]
p_nb = 2 * (1 - stats.t.cdf(abs(t_nb), len(y_vec) - X_mat.shape[1]))
print(f"  Exact OLS t-stat for is_night_buyer: coef={beta[idx_nb]:.4f}, SE={se_beta[idx_nb]:.4f}, t={t_nb:.3f}, p={p_nb:.2e}")

# Also test OLS using experiment_group as instrument (2SLS-style reduced form / LATE check)
iv_ratio = did_exp["abs_diff"] / welch_test(panel, "post_night_orders", "fs")["abs_diff"]
print(f"  Implied Wald/IV LATE (extra day orders per incremental night order induced by free_delivery): {iv_ratio:.4f}")

# ==============================================================================
# BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (W17-W20: Nov 23 - Dec 20, 2026)
# ==============================================================================
print("\n" + "=" * 80)
print("BONUS 2: 4-WEEK NIGHT DEMAND FORECAST (W17-W20)")
print("=" * 80)

daily_night = (
    night_sl.groupby(["date_ist", "week_num", "dow_num", "day_of_week"], as_index=False)
    .agg(orders=("order_id", "count"), gmv=("gmv", "sum"), cm=("contribution_margin", "sum"))
    .sort_values("date_ist")
)
daily_night["t"] = np.arange(len(daily_night))

# Check day-of-week seasonality
dow_profile = daily_night.groupby(["dow_num", "day_of_week"], as_index=False)["orders"].mean().sort_values("dow_num")
dow_profile["dow_factor"] = dow_profile["orders"] / daily_night["orders"].mean()
print("\nDay-of-Week Seasonality (Night Orders/Day):")
print(dow_profile.round(3).to_string(index=False))

# Check weekly trend
weekly_night = daily_night.groupby("week_num", as_index=False).agg(orders=("orders", "sum"), gmv=("gmv", "sum"), cm=("cm", "sum"))
print("\nHistorical Weekly Night Totals (W9-W16):")
print(weekly_night.round(2).to_string(index=False))

# Fit multiplicative-free OLS on daily orders: trend + day-of-week dummies (both all W9-W16 and steady-state W11-W16)
def fit_forecast(df_hist, name):
    dow_d = pd.get_dummies(df_hist["dow_num"], prefix="dow", drop_first=True, dtype=float)
    X_h = np.column_stack([np.ones(len(df_hist)), df_hist["t"].values, dow_d.values])
    y_h = df_hist["orders"].values
    beta_h = np.linalg.lstsq(X_h, y_h, rcond=None)[0]
    resid_h = y_h - X_h @ beta_h
    sigma_h = np.std(resid_h, ddof=X_h.shape[1])
    # Forecast next 28 days (t=56..83, Nov 23 - Dec 20, 2026)
    f_dates = pd.date_range("2026-11-23", "2026-12-20", freq="D")
    f_t = np.arange(56, 84)
    f_dow = f_dates.dayofweek.values
    f_dow_d = pd.DataFrame({f"dow_{k}": (f_dow == k).astype(float) for k in range(1, 7)})
    X_f = np.column_stack([np.ones(28), f_t, f_dow_d.values])
    y_f = X_f @ beta_h
    # Prediction interval width (per day, simplified)
    pi_lo = np.maximum(0, y_f - 1.96 * sigma_h)
    pi_hi = y_f + 1.96 * sigma_h
    res_df = pd.DataFrame({
        "date_ist": f_dates.strftime("%Y-%m-%d"),
        "week_num": ((f_dates - pd.Timestamp("2026-08-03")).days // 7) + 1,
        "day_of_week": f_dates.day_name(),
        "forecast_orders": y_f,
        "pi_95_low": pi_lo,
        "pi_95_high": pi_hi,
        "model": name,
    })
    return res_df, beta_h[1], sigma_h, resid_h

f_all, trend_all, sig_all, _ = fit_forecast(daily_night, "Trend + DoW (W9-W16)")
f_ss, trend_ss, sig_ss, _ = fit_forecast(daily_night[daily_night["week_num"] >= 11], "Steady-State W11-W16 + DoW")

# Weekly forecast summary (plus city split proportional to W13-W16 share)
city_share_recent = night_sl[night_sl["week_num"] >= 13].groupby("city")["order_id"].count()
city_share_recent = (city_share_recent / city_share_recent.sum()).to_dict()

avg_aov_recent = night_sl[night_sl["week_num"] >= 13]["gmv"].mean()
avg_var_cm_recent = night_sl[night_sl["week_num"] >= 13]["variable_cm"].mean()
weekly_fixed_cost = 16 * 7 * 2300.0  # INR 257,600 / week

print(f"\nModel 1 (W9-W16 Trend + DoW): daily trend = {trend_all:+.2f} orders/day, residual SD = {sig_all:.1f}")
print(f_all.groupby("week_num", as_index=False)[["forecast_orders", "pi_95_low", "pi_95_high"]].sum().round(0).to_string(index=False))
print(f"\nModel 2 (W11-W16 Steady-State + DoW): daily trend = {trend_ss:+.2f} orders/day, residual SD = {sig_ss:.1f}")
wf_ss = f_ss.groupby("week_num", as_index=False)[["forecast_orders", "pi_95_low", "pi_95_high"]].sum()
wf_ss["est_gmv"] = wf_ss["forecast_orders"] * avg_aov_recent
wf_ss["est_cm"] = wf_ss["forecast_orders"] * avg_var_cm_recent - weekly_fixed_cost
print(wf_ss.round(0).to_string(index=False))

# Backtest: train W9-W14 (42 days), predict W15-W16 (14 days)
bt_train = daily_night[daily_night["week_num"] <= 14]
bt_test = daily_night[daily_night["week_num"] >= 15]
dow_tr = pd.get_dummies(bt_train["dow_num"], prefix="dow", drop_first=True, dtype=float)
X_tr = np.column_stack([np.ones(len(bt_train)), bt_train["t"].values, dow_tr.values])
beta_tr = np.linalg.lstsq(X_tr, bt_train["orders"].values, rcond=None)[0]
dow_te = pd.DataFrame({f"dow_{k}": (bt_test["dow_num"].values == k).astype(float) for k in range(1, 7)})
X_te = np.column_stack([np.ones(len(bt_test)), bt_test["t"].values, dow_te.values])
pred_te = X_te @ beta_tr
mape = np.mean(np.abs(bt_test["orders"].values - pred_te) / bt_test["orders"].values) * 100
rmse = np.sqrt(np.mean((bt_test["orders"].values - pred_te)**2))
print(f"\nBacktest (Train W9-W14 -> Test W15-W16): daily MAPE = {mape:.2f}%, RMSE = {rmse:.1f} orders/day")
print(f"  Actual W15-W16 total: {bt_test['orders'].sum():,}, Predicted W15-W16 total: {pred_te.sum():,.0f} (error: {100*(pred_te.sum()-bt_test['orders'].sum())/bt_test['orders'].sum():+.2f}%)")

# Save forecast outputs
f_all.to_csv(OUT / "bonus_forecast_daily_w17_w20.csv", index=False)
f_ss.to_csv(OUT / "bonus_forecast_daily_ss_w17_w20.csv", index=False)
dow_profile.to_csv(OUT / "bonus_dow_profile.csv", index=False)
daily_night.to_csv(OUT / "daily_night_history.csv", index=False)

# Save structured JSON summary of M2, M4, and Bonus results
summary = {
    "breakeven": breakeven,
    "randomisation": {
        "n_free_delivery": n_fd,
        "n_control": n_ct,
        "srm_chi2": float(chi2_srm),
        "srm_p": float(p_srm),
        "city_chi2": float(chi2_city),
        "city_p": float(p_city),
        "signup_t": float(t_su),
        "signup_p": float(p_su),
    },
    "aa_tests": aa_tests,
    "itt_tests": itt_tests,
    "cond_tests": cond_tests,
    "novelty_trend": {
        "rel_lift_slope_pp_per_week": float(slope),
        "rel_lift_r2": float(r_val**2),
        "rel_lift_p": float(p_trend),
        "abs_diff_slope_per_week": float(slope_abs),
        "abs_diff_r2": float(r_abs**2),
        "abs_diff_p": float(p_abs),
    },
    "bonus_halo": {
        "obs_did_diff": float(a_d.mean() - b_d.mean()),
        "obs_did_t": float(t_did),
        "obs_did_p": float(p_did),
        "ols_night_buyer_coef": float(beta[idx_nb]),
        "ols_night_buyer_se": float(se_beta[idx_nb]),
        "ols_night_buyer_t": float(t_nb),
        "ols_night_buyer_p": float(p_nb),
        "causal_itt_day_did": did_exp,
        "implied_iv_late": float(iv_ratio),
    },
    "bonus_forecast": {
        "model_all_daily_trend": float(trend_all),
        "model_all_resid_sd": float(sig_all),
        "model_all_4w_total": float(f_all["forecast_orders"].sum()),
        "model_ss_daily_trend": float(trend_ss),
        "model_ss_resid_sd": float(sig_ss),
        "model_ss_4w_total": float(f_ss["forecast_orders"].sum()),
        "backtest_daily_mape_pct": float(mape),
        "backtest_rmse": float(rmse),
        "backtest_actual_2w": int(bt_test["orders"].sum()),
        "backtest_pred_2w": float(pred_te.sum()),
        "recent_city_shares": city_share_recent,
    },
}
with open(OUT / "analysis_summary.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print("\nSaved all M2, M4, and Bonus outputs to outputs/")
