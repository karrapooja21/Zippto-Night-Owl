import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

CLEAN = Path("data/cleaned")
OUT = Path("outputs")

orders = pd.read_parquet(CLEAN / "orders_clean.parquet")
raw = pd.read_csv("data/raw/orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv("data/raw/customers.csv")
exp = pd.read_csv("data/raw/experiment_assignment.csv")
store_nights = pd.read_parquet(CLEAN / "store_nights.parquet")

sl = orders[orders["since_launch"] == 1].copy()
pre = orders[orders["since_launch"] == 0].copy()
night_sl = sl[sl["is_night"] == 1].copy()

# 1. Counterfactual P&L Scenarios (8-week and annualized = * 52/8)
print("=== 1. COUNTERFACTUAL P&L SCENARIOS (8 WEEKS & ANNUALIZED) ===")
# In steady state (W16), lift = 0%, so 100% control volume ~= current total volume (29,343 / 8 wks),
# OR conservative lower-bound = 2x control volume (2 * 13,589 = 27,178 / 8 wks, assuming pooled 14.85% lift disappears)
scenarios = []
for city_scope, cities in [
    ("All 4 Cities (16 stores)", ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
    ("Bengaluru + Mumbai Only (8 stores)", ["Bengaluru", "Mumbai"]),
    ("Bengaluru Only (4 stores)", ["Bengaluru"]),
    ("Pause All Night Owl (0 stores)", []),
]:
    sub = night_sl[night_sl["city"].isin(cities)]
    n_stores = 4 * len(cities)
    fixed_8w = n_stores * 56 * 2300.0
    if len(cities) == 0:
        scenarios.append({"scenario": city_scope, "pricing": "Closed", "orders_8w": 0, "cm_8w": 0.0, "cm_annual": 0.0, "orders_per_store_night": 0.0})
        continue
    ctrl = sub[sub["experiment_group"] == "control"]
    fd = sub[sub["experiment_group"] == "free_delivery"]
    # Actual status quo (50/50 split)
    cm_sq = sub["contribution_margin"].sum()
    scenarios.append({"scenario": city_scope, "pricing": "Status Quo (50/50)", "orders_8w": len(sub), "cm_8w": cm_sq, "cm_annual": cm_sq * 52 / 8, "orders_per_store_night": len(sub) / (n_stores * 56)})
    # 100% ₹25 fee at steady-state volume (W16 shows 0% lift)
    ctrl_vcm = ctrl["variable_cm"].mean()
    cm_25_ss = len(sub) * ctrl_vcm - fixed_8w
    scenarios.append({"scenario": city_scope, "pricing": "₹25 Fee (Steady-State Vol)", "orders_8w": len(sub), "cm_8w": cm_25_ss, "cm_annual": cm_25_ss * 52 / 8, "orders_per_store_night": len(sub) / (n_stores * 56)})
    # 100% ₹25 fee at conservative 2x control volume (if full 14.85% lift actually disappeared)
    ord_cons = len(ctrl) * (42000 / 20902)
    cm_25_cons = ord_cons * ctrl_vcm - fixed_8w
    scenarios.append({"scenario": city_scope, "pricing": "₹25 Fee (Conservative 2x Ctrl)", "orders_8w": round(ord_cons), "cm_8w": cm_25_cons, "cm_annual": cm_25_cons * 52 / 8, "orders_per_store_night": ord_cons / (n_stores * 56)})
    # 100% Free Delivery at current total volume (zero lift long-run)
    fd_vcm = fd["variable_cm"].mean()
    cm_0_ss = len(sub) * fd_vcm - fixed_8w
    scenarios.append({"scenario": city_scope, "pricing": "₹0 Free Deliv (Steady-State Vol)", "orders_8w": len(sub), "cm_8w": cm_0_ss, "cm_annual": cm_0_ss * 52 / 8, "orders_per_store_night": len(sub) / (n_stores * 56)})

# Add Hub Consolidation option: Keep 1 store/city in HYD & GUR (if 70% demand retained) + 4 each in BLR & MUM at ₹25 fee
bm = night_sl[night_sl["city"].isin(["Bengaluru", "Mumbai"])]
gh = night_sl[night_sl["city"].isin(["Gurugram", "Hyderabad"])]
ord_hub = len(bm) + 0.70 * len(gh)
cm_hub = len(bm) * bm.loc[bm["experiment_group"]=="control", "variable_cm"].mean() + 0.70 * len(gh) * gh.loc[gh["experiment_group"]=="control", "variable_cm"].mean() - (8 + 2) * 56 * 2300.0
scenarios.append({"scenario": "BLR+MUM (8) + HYD/GUR Hub (2, 70% ret.)", "pricing": "₹25 Fee (Steady-State Vol)", "orders_8w": round(ord_hub), "cm_8w": cm_hub, "cm_annual": cm_hub * 52 / 8, "orders_per_store_night": ord_hub / (10 * 56)})

# Add Peak-Hour Trim option: What if we keep BLR+MUM 00-04 and close HYD/GUR? Already above. What about 100% ₹25 + ₹10 surcharge or ₹500 min cart?
scen_df = pd.DataFrame(scenarios)
print(scen_df.round(0).to_string(index=False))
scen_df.to_csv(OUT / "counterfactual_scenarios.csv", index=False)

# Also compute ₹25 fee breakeven orders/store-night by city!
print("\n=== 2. BREAKEVEN ORDERS/STORE-NIGHT BY CITY (AT ₹25 FEE vs ₹0 FEE) ===")
for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    sub = night_sl[night_sl["city"] == c]
    vcm_25 = sub.loc[sub["experiment_group"] == "control", "variable_cm"].mean()
    vcm_0 = sub.loc[sub["experiment_group"] == "free_delivery", "variable_cm"].mean()
    act = len(sub) / 224
    print(f"{c:10s}: actual={act:5.2f} | vCM@₹25={vcm_25:5.2f} (BE={2300/vcm_25:5.2f}) | vCM@₹0={vcm_0:5.2f} (BE={2300/vcm_0:5.2f})")

# Also calculate min cart / AOV needed at ₹25 fee for HYD & GUR
for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    sub = night_sl[(night_sl["city"] == c) & (night_sl["experiment_group"] == "control")]
    act = len(night_sl[night_sl["city"] == c]) / 224
    fixed_po = 2300.0 / act
    disc = sub["discount"].mean()
    be_aov = ((58.0 + 7.0 + fixed_po - 25.0) / 0.22) + disc
    print(f"{c:10s}: actual AOV={sub['gmv'].mean():.2f}, BE AOV @₹25 & curr vol={be_aov:.2f} (+{100*(be_aov-sub['gmv'].mean())/sub['gmv'].mean():.1f}%)")

# 3. CUPED / Covariate-adjusted check for experiment (controlling for signup_days, pre_orders, city!)
print("\n=== 3. CUPED & COVARIATE-ADJUSTED EXPERIMENT CHECK ===")
ce = customers.merge(exp, on="customer_id")
ce["signup_days"] = (pd.to_datetime(ce["signup_date"]) - pd.to_datetime(ce["signup_date"]).min()).dt.days
pre_u = pre.groupby("customer_id").size().rename("pre_orders")
post_n = night_sl.groupby("customer_id").size().rename("post_night_orders")
p = ce.merge(pre_u, on="customer_id", how="left").merge(post_n, on="customer_id", how="left").fillna(0.0)
p["is_fd"] = (p["experiment_group"] == "free_delivery").astype(float)
X_df = pd.get_dummies(p[["is_fd", "pre_orders", "signup_days", "city"]], drop_first=True, dtype=float)
X = np.column_stack([np.ones(len(X_df)), X_df.values])
y = p["post_night_orders"].values
beta = np.linalg.lstsq(X, y, rcond=None)[0]
resid = y - X @ beta
s2 = np.sum(resid**2) / (len(y) - X.shape[1])
se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
idx = list(X_df.columns).index("is_fd") + 1
print(f"OLS adjusted lift (is_fd controlling for pre_orders, signup_days, city): +{beta[idx]:.5f} (SE={se[idx]:.5f}, t={beta[idx]/se[idx]:.3f}, p={2*(1-stats.t.cdf(abs(beta[idx]/se[idx]), len(y)-X.shape[1])):.2e})")
idx_sd = list(X_df.columns).index("signup_days") + 1
print(f"  signup_days coef: {beta[idx_sd]:.6f} (SE={se[idx_sd]:.6f}, p={2*(1-stats.t.cdf(abs(beta[idx_sd]/se[idx_sd]), len(y)-X.shape[1])):.4f})")
idx_po = list(X_df.columns).index("pre_orders") + 1
print(f"  pre_orders coef:  {beta[idx_po]:.6f} (SE={se[idx_po]:.6f}, p={2*(1-stats.t.cdf(abs(beta[idx_po]/se[idx_po]), len(y)-X.shape[1])):.4f})")

# 4. Naive vs Clean impact quantification (for M1 & M7)
print("\n=== 4. NAIVE VS CLEAN IMPACT QUANTIFICATION ===")
raw_deliv = raw[raw["status"] == "DELIVERED"].copy()
raw_deliv["gmv_num"] = pd.to_numeric(raw_deliv["gmv"])
raw_deliv["raw_hour"] = pd.to_numeric(raw_deliv["created_at"].str.slice(11, 13))
raw_deliv["raw_since"] = pd.to_datetime(raw_deliv["created_at"].str.replace("T", " ").str.replace("Z", "")) >= pd.Timestamp("2026-09-28 00:00:00")
naive_all_deliv = len(raw_deliv)
naive_night_orders = int((raw_deliv["raw_since"] & raw_deliv["raw_hour"].between(0, 3)).sum())
naive_day_orders = int((raw_deliv["raw_since"] & ~raw_deliv["raw_hour"].between(0, 3)).sum())
naive_night_aov = float(raw_deliv.loc[raw_deliv["raw_since"] & raw_deliv["raw_hour"].between(0, 3), "gmv_num"].mean())
naive_drop_exact_only = len(raw.drop_duplicates())
raw_ref_since = raw[(raw["status"] == "REFUNDED") & (pd.to_datetime(raw["created_at"].str.replace("T", " ").str.replace("Z", "")) >= pd.Timestamp("2026-09-28 00:00:00"))].copy()
raw_ref_since["raw_hour"] = pd.to_numeric(raw_ref_since["created_at"].str.slice(11, 13))
raw_ref_since["gmv_num"] = -pd.to_numeric(raw_ref_since["gmv"])
naive_night_refund_gmv = float(raw_ref_since.loc[raw_ref_since["raw_hour"].between(0, 3), "gmv_num"].sum())
naive_night_gmv = float(raw_deliv.loc[raw_deliv["raw_since"] & raw_deliv["raw_hour"].between(0, 3), "gmv_num"].sum())
naive_night_refund_rate = 100 * naive_night_refund_gmv / naive_night_gmv

# Compare exact naive vs clean for report
print(f"Naive delivered rows (no dedup, incl test): {naive_all_deliv:,} vs Clean: {len(orders):,} (+{naive_all_deliv - len(orders):,})")
print(f"Naive drop_duplicates() removes: {len(raw) - naive_drop_exact_only:,} vs True order_id dedup: 3,702 (misses {3702 - (len(raw) - naive_drop_exact_only):,}!)")
print(f"Naive night orders (no UTC->IST): {naive_night_orders:,} vs Clean: {len(night_sl):,} ({100*(naive_night_orders-len(night_sl))/len(night_sl):+.1f}%)")
print(f"Naive night AOV (no UTC->IST, incl test): {naive_night_aov:.2f} vs Clean: {night_sl['gmv'].mean():.2f}")
print(f"Naive night GMV refund rate (by refund ts): {naive_night_refund_rate:.2f}% vs Clean (linked -R): {100*night_sl['refund_gmv'].sum()/night_sl['gmv'].sum():.2f}%")

# Also check if 04:00-06:00 raw timestamps exist (UTC leak!)
utc_leak_4_6 = int((raw_deliv["raw_since"] & raw_deliv["raw_hour"].between(4, 5)).sum())
print(f"Raw timestamps appearing in 04:00-06:00 (impossible in IST; 100% UTC leaks!): {utc_leak_4_6:,}")

# Save naive comparison json
comp = {
    "naive_all_delivered": naive_all_deliv,
    "clean_all_delivered": int(len(orders)),
    "naive_exact_dups": int(len(raw) - naive_drop_exact_only),
    "true_order_id_dups": 3702,
    "naive_night_orders": naive_night_orders,
    "clean_night_orders": int(len(night_sl)),
    "naive_night_aov": naive_night_aov,
    "clean_night_aov": float(night_sl["gmv"].mean()),
    "naive_night_refund_rate_pct": naive_night_refund_rate,
    "clean_night_refund_rate_pct": float(100 * night_sl["refund_gmv"].sum() / night_sl["gmv"].sum()),
    "raw_rows_in_closed_04_06_window": utc_leak_4_6,
    "cuped_ols_is_fd_coef": float(beta[idx]),
    "cuped_ols_is_fd_se": float(se[idx]),
    "cuped_ols_is_fd_p": float(2 * (1 - stats.t.cdf(abs(beta[idx] / se[idx]), len(y) - X.shape[1]))),
    "cuped_ols_signup_days_p": float(2 * (1 - stats.t.cdf(abs(beta[idx_sd] / se[idx_sd]), len(y) - X.shape[1]))),
}
with open(OUT / "naive_vs_clean_and_cuped.json", "w", encoding="utf-8") as f:
    json.dump(comp, f, indent=2)

# Check delivery_time distribution & SLA comparison
print("\n=== 5. DELIVERY TIME & SLA COMPARISON ===")
for dn in ["Night", "Day"]:
    sub = sl[sl["day_or_night"] == dn]
    print(f"{dn}: promised={sub['promised_minutes'].mean():.1f}m | actual mean={sub['delivered_minutes'].mean():.2f}m, p50={sub['delivered_minutes'].median():.1f}m, p90={sub['delivered_minutes'].quantile(0.9):.1f}m | on_time@{int(sub['promised_minutes'].mean())}m={100*sub['on_time'].mean():.2f}% | hypothetically_on_time@10m={100*(sub['delivered_minutes']<=10).mean():.2f}% | @15m={100*(sub['delivered_minutes']<=15).mean():.2f}%")
