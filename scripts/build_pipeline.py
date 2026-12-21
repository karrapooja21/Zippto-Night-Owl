import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path("data/raw")
CLEAN = Path("data/cleaned")
OUT = Path("outputs")
CLEAN.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

with open(RAW / "cost_sheet.json", encoding="utf-8") as f:
    cost_sheet = json.load(f)

GM_RATE = float(cost_sheet["gross_margin_on_goods"])          # 0.22
PKG_COST = float(cost_sheet["packaging_cost_per_order"])      # 7.0
NIGHT_STORE_COST = float(cost_sheet["night_store_cost_per_store_per_night_inr"])  # 2300.0
LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
START_TS = pd.Timestamp("2026-08-03 00:00:00", tz="Asia/Kolkata")

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

def hour_band(h: int) -> str:
    if 0 <= h <= 3:
        return "Night (00-04)"
    elif 4 <= h <= 5:
        return "Closed (04-06)"
    elif 6 <= h <= 11:
        return "Morning (06-12)"
    elif 12 <= h <= 16:
        return "Afternoon (12-17)"
    elif 17 <= h <= 21:
        return "Evening Peak (17-22)"
    else:
        return "Late Evening (22-24)"

# 1. Load raw data
raw_orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv")
stores = pd.read_csv(RAW / "stores.csv")
riders = pd.read_csv(RAW / "riders.csv")
exp = pd.read_csv(RAW / "experiment_assignment.csv")
rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv")

n_raw = len(raw_orders)
n_utc_raw = int((raw_orders["source_system"] == "legacy_pos").sum())
n_exact_dups = int(raw_orders.duplicated().sum())
n_city_dirty_raw = int((raw_orders["city"] != raw_orders["city"].str.strip().str.lower().map(CITY_MAP)).sum())
n_test_raw = int((raw_orders["is_test"] == "True").sum())
n_refund_raw = int((raw_orders["status"] == "REFUNDED").sum())
n_cancel_raw = int((raw_orders["status"] == "CANCELLED").sum())
n_deliv_raw = int((raw_orders["status"] == "DELIVERED").sum())

# 2. Standardize city & timestamps before deduplicating (so cross-system dupes collapse cleanly)
df = raw_orders.copy()
df["city_clean"] = df["city"].str.strip().str.lower().map(CITY_MAP)
assert df["city_clean"].isna().sum() == 0, "Unmapped city found!"

# Record timezone before converting
df["is_utc_raw"] = (df["source_system"] == "legacy_pos").astype(int)
utc_mask = df["is_utc_raw"] == 1
ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
ts_ist.loc[utc_mask] = pd.to_datetime(df.loc[utc_mask, "created_at"], format="%Y-%m-%dT%H:%M:%SZ", utc=True).dt.tz_convert("Asia/Kolkata")
ts_ist.loc[~utc_mask] = pd.to_datetime(df.loc[~utc_mask, "created_at"], format="%Y-%m-%d %H:%M:%S").dt.tz_localize("Asia/Kolkata")
df["created_at_ist"] = ts_ist
df["raw_hour"] = pd.to_numeric(df["created_at"].str.slice(11, 13))
df["hour_ist"] = df["created_at_ist"].dt.hour
df["date_ist"] = df["created_at_ist"].dt.strftime("%Y-%m-%d")
df["created_at_ist_str"] = df["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
df["gmv"] = pd.to_numeric(df["gmv"])
df["discount"] = pd.to_numeric(df["discount"])
df["delivery_fee"] = pd.to_numeric(df["delivery_fee"])
df["promised_minutes"] = pd.to_numeric(df["promised_minutes"]).astype(int)
df["delivered_minutes"] = pd.to_numeric(df["delivered_minutes"], errors="coerce")
df["is_test_bool"] = df["is_test"] == "True"

# Sort deterministically: prefer 'app' source_system and canonical city spelling when deduplicating
df["_pref"] = (df["source_system"] != "app").astype(int) * 2 + (df["city"] != df["city_clean"]).astype(int)
df_sorted = df.sort_values(["order_id", "_pref"]).drop(columns=["_pref"])

# Track duplicates removed by status
dup_rows = df_sorted[df_sorted.duplicated(subset=["order_id"], keep="first")]
n_dups_removed = len(dup_rows)
dups_by_status = dup_rows["status"].value_counts().to_dict()
n_test_dups = int(dup_rows["is_test_bool"].sum())

dedup = df_sorted.drop_duplicates(subset=["order_id"], keep="first").copy()
n_after_dedup = len(dedup)

# Separate refunds
refunds_clean = dedup[dedup["status"] == "REFUNDED"].copy()
refunds_clean["base_order_id"] = refunds_clean["order_id"].str.replace(r"-R$", "", regex=True)
refunds_clean["refund_gmv"] = -refunds_clean["gmv"]
assert (refunds_clean["refund_gmv"] > 0).all()
assert refunds_clean["base_order_id"].nunique() == len(refunds_clean)

# Filter out test orders
test_unique = dedup[dedup["is_test_bool"]].copy()
n_test_unique = len(test_unique)
test_unique_by_status = test_unique["status"].value_counts().to_dict()

real_non_refund = dedup[(~dedup["is_test_bool"]) & (dedup["status"] != "REFUNDED")].copy()
n_cancel_clean = int((real_non_refund["status"] == "CANCELLED").sum())

# Enrich real_non_refund (delivered + cancelled) with dimensions, refunds, flags
real_non_refund = real_non_refund.merge(
    refunds_clean[["base_order_id", "refund_gmv", "created_at_ist_str"]].rename(
        columns={"base_order_id": "order_id", "created_at_ist_str": "refund_created_at_ist"}
    ),
    on="order_id", how="left"
)
real_non_refund["refund_gmv"] = real_non_refund["refund_gmv"].fillna(0.0)
real_non_refund["is_refunded"] = (real_non_refund["refund_gmv"] > 0).astype(int)
real_non_refund["net_gmv"] = real_non_refund["gmv"] - real_non_refund["refund_gmv"]
real_non_refund = real_non_refund.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
real_non_refund["night_enabled"] = real_non_refund["night_enabled"].astype(int)
real_non_refund = real_non_refund.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
real_non_refund = real_non_refund.merge(customers[["customer_id", "signup_date"]], on="customer_id", how="left")
real_non_refund = real_non_refund.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left").drop(columns=["hour"])

real_non_refund["is_night"] = real_non_refund["hour_ist"].between(0, 3).astype(int)
real_non_refund["since_launch"] = (real_non_refund["created_at_ist"] >= LAUNCH_TS).astype(int)
real_non_refund["period"] = np.where(real_non_refund["since_launch"] == 1, "Since Launch (W9-W16)", "Pre-Launch (W1-W8)")
real_non_refund["day_or_night"] = np.where(real_non_refund["is_night"] == 1, "Night", "Day")
real_non_refund["hour_band"] = real_non_refund["hour_ist"].map(hour_band)
real_non_refund["week_num"] = ((real_non_refund["created_at_ist"] - START_TS).dt.days // 7) + 1
real_non_refund["day_of_week"] = real_non_refund["created_at_ist"].dt.day_name()
real_non_refund["dow_num"] = real_non_refund["created_at_ist"].dt.dayofweek
real_non_refund["is_weekend"] = real_non_refund["dow_num"].isin([5, 6]).astype(int)
real_non_refund["on_time"] = np.where(
    real_non_refund["status"] == "DELIVERED",
    (real_non_refund["delivered_minutes"] <= real_non_refund["promised_minutes"]).astype(float),
    np.nan,
)

# Delivered clean orders only
orders_clean = real_non_refund[real_non_refund["status"] == "DELIVERED"].copy()
assert len(orders_clean) == 316981, f"Unexpected clean delivered count: {len(orders_clean)}"

# Build full store-nights grid (16 night-enabled stores x 56 nights since launch)
night_stores = stores[stores["night_enabled"] == True]["store_id"].tolist()
night_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").strftime("%Y-%m-%d").tolist()
grid = pd.MultiIndex.from_product([night_stores, night_dates], names=["store_id", "date_ist"]).to_frame(index=False)
grid = grid.merge(stores[["store_id", "city"]], on="store_id", how="left")
night_order_counts = (
    orders_clean[(orders_clean["since_launch"] == 1) & (orders_clean["is_night"] == 1)]
    .groupby(["store_id", "date_ist"], as_index=False)
    .size()
    .rename(columns={"size": "night_orders"})
)
store_nights = grid.merge(night_order_counts, on=["store_id", "date_ist"], how="left")
store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
store_nights["night_store_cost"] = NIGHT_STORE_COST
store_nights["cost_per_order"] = np.where(
    store_nights["night_orders"] > 0,
    store_nights["night_store_cost"] / store_nights["night_orders"],
    np.nan,
)
store_nights["week_num"] = ((pd.to_datetime(store_nights["date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1

n_store_nights = len(store_nights)
n_zero_store_nights = int((store_nights["night_orders"] == 0).sum())
total_night_store_cost = float(store_nights["night_store_cost"].sum())

print(f"Store-nights grid: {n_store_nights} total, {n_zero_store_nights} zero-order store-nights")
print(f"Total night store cost: INR {total_night_store_cost:,.2f}")
print(f"Min/Median/Max night orders per store-night: {store_nights['night_orders'].min()} / {store_nights['night_orders'].median()} / {store_nights['night_orders'].max()}")

# Allocate store-night cost to night orders
orders_clean = orders_clean.merge(
    store_nights[["store_id", "date_ist", "cost_per_order"]].rename(columns={"cost_per_order": "night_store_cost_alloc"}),
    on=["store_id", "date_ist"], how="left"
)
orders_clean["night_store_cost"] = np.where(
    (orders_clean["since_launch"] == 1) & (orders_clean["is_night"] == 1),
    orders_clean["night_store_cost_alloc"].fillna(0.0),
    0.0,
)
orders_clean = orders_clean.drop(columns=["night_store_cost_alloc"])

# Unit economics per order
orders_clean["packaging_cost"] = PKG_COST
orders_clean["net_goods_gmv"] = orders_clean["gmv"] - orders_clean["discount"]
orders_clean["goods_margin"] = GM_RATE * orders_clean["net_goods_gmv"]
orders_clean["net_revenue"] = orders_clean["goods_margin"] + orders_clean["delivery_fee"]
# Primary CM per cost_sheet.json: net_revenue - rider_cost - packaging_cost - night_store_cost
orders_clean["contribution_margin"] = (
    orders_clean["net_revenue"]
    - orders_clean["rider_cost_per_order"]
    - orders_clean["packaging_cost"]
    - orders_clean["night_store_cost"]
)
# Sensitivity: if refunds also reduce net revenue (22% * (gmv - refund_gmv - discount) + fee) OR full refund loss
orders_clean["net_revenue_net_of_refund_gm"] = GM_RATE * (orders_clean["gmv"] - orders_clean["refund_gmv"] - orders_clean["discount"]) + orders_clean["delivery_fee"]
orders_clean["cm_net_of_refund_gm"] = (
    orders_clean["net_revenue_net_of_refund_gm"]
    - orders_clean["rider_cost_per_order"]
    - orders_clean["packaging_cost"]
    - orders_clean["night_store_cost"]
)
# Sensitivity: full refunded GMV loss deducted (strict cash basis if goods unsalvageable)
orders_clean["cm_full_refund_loss"] = orders_clean["contribution_margin"] - orders_clean["refund_gmv"]
# Also CM before fixed night store cost (variable CM)
orders_clean["variable_cm"] = (
    orders_clean["net_revenue"]
    - orders_clean["rider_cost_per_order"]
    - orders_clean["packaging_cost"]
)

# Verify zero-order store nights check
assert np.isclose(
    orders_clean.loc[(orders_clean["since_launch"] == 1) & (orders_clean["is_night"] == 1), "night_store_cost"].sum(),
    total_night_store_cost,
), "Night store cost allocation mismatch!"

# 3. Also check city-by-city counts of dirty values
city_audit = (
    raw_orders.assign(city_clean=raw_orders["city"].str.strip().str.lower().map(CITY_MAP))
    .groupby(["city_clean", "city"], as_index=False)
    .size()
    .rename(columns={"size": "raw_rows"})
    .sort_values(["city_clean", "raw_rows"], ascending=[True, False])
)
city_audit.to_csv(OUT / "city_spelling_audit.csv", index=False)

# 4. Data quality reconciliation summary
dq_summary = {
    "raw_rows": n_raw,
    "exact_duplicate_rows": n_exact_dups,
    "non_exact_duplicate_rows": n_dups_removed - n_exact_dups,
    "total_duplicate_order_id_rows_removed": n_dups_removed,
    "duplicates_removed_by_status": dups_by_status,
    "duplicate_test_rows_removed": n_test_dups,
    "rows_after_dedup": n_after_dedup,
    "utc_rows_raw": n_utc_raw,
    "ist_rows_raw": n_raw - n_utc_raw,
    "city_non_canonical_raw_rows": n_city_dirty_raw,
    "test_rows_raw": n_test_raw,
    "test_rows_unique": n_test_unique,
    "test_unique_by_status": test_unique_by_status,
    "refund_rows_raw": n_refund_raw,
    "refund_rows_unique": len(refunds_clean),
    "cancelled_rows_raw": n_cancel_raw,
    "cancelled_rows_unique_real": n_cancel_clean,
    "delivered_rows_raw": n_deliv_raw,
    "delivered_rows_clean": len(orders_clean),
    "pre_launch_delivered_clean": int((orders_clean["since_launch"] == 0).sum()),
    "since_launch_day_delivered_clean": int(((orders_clean["since_launch"] == 1) & (orders_clean["is_night"] == 0)).sum()),
    "since_launch_night_delivered_clean": int(((orders_clean["since_launch"] == 1) & (orders_clean["is_night"] == 1)).sum()),
    "store_nights_total": n_store_nights,
    "store_nights_zero_orders": n_zero_store_nights,
    "total_night_store_cost_inr": total_night_store_cost,
}
with open(OUT / "dq_summary.json", "w", encoding="utf-8") as f:
    json.dump(dq_summary, f, indent=2)

# Save clean parquet (lightweight columns for Streamlit)
cols_to_drop_for_parquet = ["created_at_ist", "created_at", "city", "is_test", "is_test_bool"]
orders_export = orders_clean.drop(columns=cols_to_drop_for_parquet).rename(columns={"city_clean": "city"})
orders_export.to_parquet(CLEAN / "orders_clean.parquet", index=False)

all_export = real_non_refund.drop(columns=cols_to_drop_for_parquet).rename(columns={"city_clean": "city"})
all_export.to_parquet(CLEAN / "orders_all_clean.parquet", index=False)
store_nights.to_parquet(CLEAN / "store_nights.parquet", index=False)

# 5. Build SQLite database for reproducible SQL queries
db_path = CLEAN / "zippto.db"
if db_path.exists():
    db_path.unlink()
con = sqlite3.connect(db_path)

raw_orders.to_sql("raw_orders", con, index=False, chunksize=50000)
orders_export.to_sql("orders_clean", con, index=False, chunksize=50000)
all_export.to_sql("orders_all_clean", con, index=False, chunksize=50000)
refunds_clean[["order_id", "base_order_id", "customer_id", "store_id", "city_clean", "created_at_ist_str", "refund_gmv"]].rename(
    columns={"city_clean": "city", "created_at_ist_str": "refund_created_at_ist"}
).to_sql("refunds_clean", con, index=False)
customers.to_sql("customers", con, index=False)
stores.to_sql("stores", con, index=False)
riders.to_sql("riders", con, index=False)
exp.to_sql("experiment_assignment", con, index=False)
rider_cost.to_sql("cost_rider_by_hour", con, index=False)
store_nights.to_sql("store_nights", con, index=False)

# Create indexes for snappy queries
con.execute("CREATE INDEX idx_oc_launch_night ON orders_clean(since_launch, is_night)")
con.execute("CREATE INDEX idx_oc_city ON orders_clean(city)")
con.execute("CREATE INDEX idx_oc_cust ON orders_clean(customer_id)")
con.execute("CREATE INDEX idx_ea_cust ON experiment_assignment(customer_id)")
con.execute("CREATE INDEX idx_raw_oid ON raw_orders(order_id)")
con.commit()

# 6. Execute SQL queries for all 12 business questions
queries = {
    "Q01_delivered_orders_all_16w": """
        SELECT COUNT(*) AS delivered_orders_clean
        FROM orders_clean;
    """,
    "Q02_net_gmv_by_city_since_launch": """
        SELECT
            city,
            COUNT(*) AS orders,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
            ROUND(SUM(gmv - refund_gmv), 2) AS net_gmv,
            RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY city
        ORDER BY net_gmv DESC;
    """,
    "Q03_night_order_share_since_launch": """
        SELECT
            SUM(is_night) AS night_orders,
            COUNT(*) AS total_orders,
            ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
        FROM orders_clean
        WHERE since_launch = 1;
    """,
    "Q04_aov_night_vs_day_since_launch": """
        SELECT
            day_or_night,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS avg_gmv_aov,
            ROUND(AVG(gmv - discount), 2) AS avg_net_order_value,
            ROUND(AVG(gmv - refund_gmv), 2) AS avg_net_gmv_after_refunds
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;
    """,
    "Q05_ontime_pct_night_vs_day_since_launch": """
        SELECT
            day_or_night,
            COUNT(*) AS orders,
            SUM(CAST(on_time AS INT)) AS on_time_orders,
            ROUND(100.0 * AVG(on_time), 2) AS on_time_pct,
            ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
            ROUND(AVG(promised_minutes), 2) AS avg_promised_min
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;
    """,
    "Q06_contribution_margin_night_vs_day_since_launch": """
        WITH night_fixed AS (
            SELECT SUM(night_store_cost) AS total_night_store_cost
            FROM store_nights
        )
        SELECT
            o.day_or_night,
            COUNT(*) AS orders,
            ROUND(AVG(o.gmv), 2) AS avg_gmv,
            ROUND(AVG(o.discount), 2) AS avg_discount,
            ROUND(AVG(o.goods_margin), 2) AS avg_goods_gm_22pct,
            ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
            ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
            ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider_cost,
            ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
            ROUND(AVG(o.variable_cm), 2) AS avg_variable_cm,
            ROUND(CASE WHEN o.day_or_night = 'Night' THEN nf.total_night_store_cost / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
            ROUND(AVG(o.net_revenue - o.rider_cost_per_order - o.packaging_cost)
                  - CASE WHEN o.day_or_night = 'Night' THEN nf.total_night_store_cost / COUNT(*) ELSE 0.0 END, 2) AS cm_per_order,
            ROUND(AVG(o.cm_net_of_refund_gm), 2) AS cm_per_order_incl_refund_gm_loss,
            ROUND(AVG(o.cm_full_refund_loss), 2) AS cm_per_order_incl_full_refund_loss,
            ROUND(SUM(o.contribution_margin), 2) AS total_cm
        FROM orders_clean o
        CROSS JOIN night_fixed nf
        WHERE o.since_launch = 1
        GROUP BY o.day_or_night, nf.total_night_store_cost
        ORDER BY o.day_or_night DESC;
    """,
    "Q07_city_most_negative_night_cm": """
        WITH city_fixed AS (
            SELECT city, SUM(night_store_cost) AS city_night_store_cost, COUNT(*) AS store_nights
            FROM store_nights
            GROUP BY city
        )
        SELECT
            o.city,
            COUNT(*) AS night_orders,
            cf.store_nights,
            ROUND(CAST(COUNT(*) AS FLOAT) / cf.store_nights, 2) AS orders_per_store_night,
            ROUND(AVG(o.gmv), 2) AS avg_gmv,
            ROUND(AVG(o.discount), 2) AS avg_discount,
            ROUND(AVG(o.delivery_fee), 2) AS avg_fee,
            ROUND(AVG(o.net_revenue), 2) AS avg_net_rev,
            ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider,
            ROUND(AVG(o.packaging_cost), 2) AS avg_pkg,
            ROUND(AVG(o.variable_cm), 2) AS avg_variable_cm,
            ROUND(cf.city_night_store_cost / COUNT(*), 2) AS avg_night_store_cost,
            ROUND(AVG(o.variable_cm) - cf.city_night_store_cost / COUNT(*), 2) AS cm_per_night_order,
            ROUND(SUM(o.contribution_margin), 2) AS total_night_cm
        FROM orders_clean o
        JOIN city_fixed cf ON o.city = cf.city
        WHERE o.since_launch = 1 AND o.is_night = 1
        GROUP BY o.city, cf.city_night_store_cost, cf.store_nights
        ORDER BY cm_per_night_order ASC;
    """,
    "Q08_night_repeat_rate_since_launch": """
        WITH per_cust AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM orders_clean
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct,
            ROUND(AVG(night_orders), 2) AS avg_night_orders_per_buyer
        FROM per_cust;
    """,
    "Q09_refund_rate_night_vs_day_since_launch": """
        SELECT
            day_or_night,
            COUNT(*) AS orders,
            SUM(is_refunded) AS refunded_orders,
            ROUND(100.0 * SUM(is_refunded) / COUNT(*), 2) AS order_refund_rate_pct,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
            ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS gmv_refund_rate_pct
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;
    """,
    "Q09_naive_by_refund_timestamp_comparison": """
        SELECT
            CASE WHEN CAST(SUBSTR(refund_created_at_ist, 12, 2) AS INT) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS refund_ts_band,
            COUNT(*) AS refund_rows,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv
        FROM refunds_clean
        WHERE refund_created_at_ist >= '2026-09-28 00:00:00'
        GROUP BY refund_ts_band
        ORDER BY refund_ts_band DESC;
    """,
    "Q10_duplicate_order_rows_removed": """
        SELECT
            COUNT(*) AS total_raw_rows,
            COUNT(DISTINCT order_id) AS unique_order_ids,
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
        FROM raw_orders;
    """,
    "Q11_raw_rows_in_utc": """
        SELECT
            source_system,
            COUNT(*) AS raw_rows
        FROM raw_orders
        GROUP BY source_system;
    """,
    "Q12_experiment_night_orders_per_assigned_user": """
        WITH assigned AS (
            SELECT experiment_group, COUNT(*) AS assigned_users
            FROM experiment_assignment
            GROUP BY experiment_group
        ),
        night_by_group AS (
            SELECT
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(DISTINCT customer_id) AS night_buyers
            FROM orders_clean
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY experiment_group
        )
        SELECT
            a.experiment_group,
            a.assigned_users,
            n.night_buyers,
            n.night_orders,
            ROUND(100.0 * n.night_buyers / a.assigned_users, 2) AS night_conversion_pct,
            ROUND(CAST(n.night_orders AS FLOAT) / a.assigned_users, 4) AS night_orders_per_assigned_user,
            ROUND(CAST(n.night_orders AS FLOAT) / n.night_buyers, 4) AS night_orders_per_buyer
        FROM assigned a
        JOIN night_by_group n ON a.experiment_group = n.experiment_group
        ORDER BY a.experiment_group DESC;
    """,
}

print("\n" + "=" * 80)
print("DATA QUALITY RECONCILIATION")
print("=" * 80)
print(json.dumps(dq_summary, indent=2))

q_results = {}
print("\n" + "=" * 80)
print("SQL RESULTS FOR THE 12 BUSINESS QUESTIONS")
print("=" * 80)
for qname, sql in queries.items():
    res = pd.read_sql_query(sql, con)
    print(f"\n--- {qname} ---")
    print(res.to_string(index=False))
    q_results[qname] = res.to_dict(orient="records")

# Compute exact Q12 lift
q12 = pd.read_sql_query(queries["Q12_experiment_night_orders_per_assigned_user"], con).set_index("experiment_group")
fd_rate = q12.loc["free_delivery", "night_orders"] / q12.loc["free_delivery", "assigned_users"]
ct_rate = q12.loc["control", "night_orders"] / q12.loc["control", "assigned_users"]
lift_pct = (fd_rate - ct_rate) / ct_rate * 100
print(f"\nExact Q12 lift: free_delivery={fd_rate:.6f}, control={ct_rate:.6f}, abs_diff={fd_rate-ct_rate:.6f}, lift={lift_pct:.2f}%")
q_results["Q12_lift_exact"] = {
    "free_delivery_per_user": fd_rate,
    "control_per_user": ct_rate,
    "abs_diff": fd_rate - ct_rate,
    "pct_lift": lift_pct,
}

with open(OUT / "q12_answers.json", "w", encoding="utf-8") as f:
    json.dump(q_results, f, indent=2)

# Save clean SQL file with all 12 queries
sql_path = Path("sql/business_questions.sql")
with open(sql_path, "w", encoding="utf-8") as f:
    f.write("-- Zippto Night Owl: Reproducible SQL Queries for the 12 Business Questions\n")
    f.write("-- Database: data/cleaned/zippto.db (SQLite)\n\n")
    for qname, sql in queries.items():
        f.write(f"-- {qname}\n")
        f.write(sql.strip() + "\n\n")

con.close()
print("\nSaved zippto.db, orders_clean.parquet, store_nights.parquet, dq_summary.json, q12_answers.json, business_questions.sql")
