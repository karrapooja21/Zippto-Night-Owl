from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)

print("=== ALL UNIQUE RAW CITY VALUES (with repr) ===")
for val, cnt in orders["city"].value_counts().items():
    print(f"{val!r}: {cnt}")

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
orders["city_clean"] = orders["city"].str.strip().str.lower().map(CITY_MAP)
print("\nUnmapped after strip+lower:", orders["city_clean"].isna().sum())
m = orders.merge(stores[["store_id", "city"]].rename(columns={"city": "store_city"}), on="store_id", how="left")
m = m.merge(customers[["customer_id", "city"]].rename(columns={"city": "cust_city"}), on="customer_id", how="left")
print("order city_clean != store_city:", (m["city_clean"] != m["store_city"]).sum())
print("order city_clean != cust_city (excl test):", ((m["is_test"] == "False") & (m["city_clean"] != m["cust_city"])).sum())

# Check duplicate order_id with corrected city_clean
utc_mask = orders["source_system"] == "legacy_pos"
orders["created_at_ist"] = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
orders.loc[utc_mask, "created_at_ist"] = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
orders.loc[~utc_mask, "created_at_ist"] = pd.to_datetime(orders.loc[~utc_mask, "created_at"]).dt.tz_localize("Asia/Kolkata")
orders["hour_ist"] = orders["created_at_ist"].dt.hour
orders["gmv_num"] = pd.to_numeric(orders["gmv"])
orders["discount_num"] = pd.to_numeric(orders["discount"])
orders["fee_num"] = pd.to_numeric(orders["delivery_fee"])
orders["prom_num"] = pd.to_numeric(orders["promised_minutes"])
orders["deliv_num"] = pd.to_numeric(orders["delivered_minutes"], errors="coerce")

dup_mask = orders.duplicated(subset=["order_id"], keep=False)
compare_cols = ["customer_id", "store_id", "rider_id", "city_clean", "created_at_ist", "status", "gmv_num", "discount_num", "fee_num", "promo_code", "prom_num", "deliv_num", "is_test"]
g = orders[dup_mask].groupby("order_id")[compare_cols].nunique(dropna=False)
print("\nAfter strip+lower city_clean, columns differing within any duplicate order_id:")
print((g > 1).sum())

# Check refunds with -R stripped
dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
deliv = dedup[dedup["status"] == "DELIVERED"].copy()
canc = dedup[dedup["status"] == "CANCELLED"].copy()
ref = dedup[dedup["status"] == "REFUNDED"].copy()
ref["base_order_id"] = ref["order_id"].str.replace(r"-R$", "", regex=True)

print("\n=== REFUND LINKAGE (-R) ===")
print("Total dedup REFUNDED:", len(ref))
print("base_order_id in DELIVERED:", ref["base_order_id"].isin(set(deliv["order_id"])).sum())
print("base_order_id in CANCELLED:", ref["base_order_id"].isin(set(canc["order_id"])).sum())
print("base_order_id duplicated:", ref["base_order_id"].duplicated().sum())

rm = ref.merge(
    deliv[["order_id", "created_at_ist", "hour_ist", "gmv_num", "discount_num", "fee_num", "city_clean", "store_id", "is_test"]],
    left_on="base_order_id", right_on="order_id", suffixes=("_ref", "_orig"), how="left"
)
rm["ratio"] = (-rm["gmv_num_ref"]) / rm["gmv_num_orig"]
print("Refund ratio (-refund_gmv / orig_gmv):")
print(rm["ratio"].describe())
print("Full refunds (|ratio-1|<0.01):", ((rm["ratio"] - 1.0).abs() < 0.01).sum())
print("Partial refunds (ratio<0.99):", (rm["ratio"] < 0.99).sum())
print("Refunds > 100%:", (rm["ratio"] > 1.0001).sum())
print("Refunds on test orders:", (rm["is_test_orig"] == "True").sum())
print("Refunds with city_ref != city_orig:", (rm["city_clean_ref"] != rm["city_clean_orig"]).sum())
print("Refunds with store_ref != store_orig:", (rm["store_id_ref"] != rm["store_id_orig"]).sum())
diff_min = (rm["created_at_ist_ref"] - rm["created_at_ist_orig"]).dt.total_seconds() / 60
print("Refund time diff (minutes) stats:")
print(diff_min.describe())
print("Refunds crossing night/day boundary:", ((rm["hour_ist_ref"] < 4) != (rm["hour_ist_orig"] < 4)).sum())
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
print("Refunds crossing launch boundary:", ((rm["created_at_ist_ref"] >= LAUNCH) != (rm["created_at_ist_orig"] >= LAUNCH)).sum())
print("Refunds where orig >= launch:", (rm["created_at_ist_orig"] >= LAUNCH).sum())
print("Refunds where ref >= launch:", (rm["created_at_ist_ref"] >= LAUNCH).sum())

# Check UTC misclassified as night vs day if NOT converted!
raw_hour = pd.to_numeric(deliv["created_at"].str.slice(11, 13))
clean_deliv = deliv[deliv["is_test"] == "False"].copy()
clean_deliv["raw_hour"] = pd.to_numeric(clean_deliv["created_at"].str.slice(11, 13))
clean_deliv["raw_is_night"] = clean_deliv["raw_hour"].between(0, 3)
clean_deliv["ist_is_night"] = clean_deliv["hour_ist"].between(0, 3)
since = clean_deliv["created_at_ist"] >= LAUNCH
print("\n=== UTC MISCLASSIFICATION IMPACT (since launch, clean DELIVERED) ===")
print(pd.crosstab(clean_deliv.loc[since, "raw_is_night"], clean_deliv.loc[since, "ist_is_night"], margins=True))
print("\nUTC rows that shift across night/day boundary (all 16 weeks, clean DELIVERED):")
print(pd.crosstab(clean_deliv["raw_is_night"], clean_deliv["ist_is_night"], margins=True))

# Check raw_hour vs hour_ist across launch boundary
raw_ts_naive = pd.to_datetime(clean_deliv["created_at"].str.replace("T", " ").str.replace("Z", ""))
raw_since = raw_ts_naive >= pd.Timestamp("2026-09-28 00:00:00")
print("\nOrders shifting across launch boundary (2026-09-28 00:00) if UTC not converted:")
print(pd.crosstab(raw_since, since, margins=True))
