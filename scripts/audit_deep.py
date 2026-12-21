from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path("data/raw")
orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)

# 1. Check UTC / Z / source_system relationship
ends_z = orders["created_at"].str.endswith("Z")
has_t = orders["created_at"].str.contains("T")
print("=== 1. TIMESTAMP FORMAT VS SOURCE_SYSTEM ===")
print(pd.crosstab(orders["source_system"], [ends_z.rename("ends_Z"), has_t.rename("has_T")]))
print("Any other TZ markers (+ or offset):", orders["created_at"].str.contains(r"\+").sum())

# Parse timestamps cleanly
ist_ts = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
utc_mask = orders["source_system"] == "legacy_pos"
parsed_utc = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True)
parsed_app = pd.to_datetime(orders.loc[~utc_mask, "created_at"]).dt.tz_localize("Asia/Kolkata")
orders["created_at_ist"] = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
orders.loc[utc_mask, "created_at_ist"] = parsed_utc.dt.tz_convert("Asia/Kolkata")
orders.loc[~utc_mask, "created_at_ist"] = parsed_app
orders["hour_ist"] = orders["created_at_ist"].dt.hour
orders["hour_raw"] = pd.to_numeric(orders["created_at"].str.slice(11, 13))
print("\nAny NaT after parsing:", orders["created_at_ist"].isna().sum())
print("IST min:", orders["created_at_ist"].min(), "max:", orders["created_at_ist"].max())

# Raw counts of UTC rows (and check after dedup / excluding test / delivered)
print("\nUTC rows (raw all):", utc_mask.sum())
print("UTC rows (raw DELIVERED):", (utc_mask & (orders["status"] == "DELIVERED")).sum())
print("UTC rows (raw is_test=True):", (utc_mask & (orders["is_test"] == "True")).sum())
print("UTC rows (raw REFUNDED):", (utc_mask & (orders["status"] == "REFUNDED")).sum())
print("UTC rows (raw CANCELLED):", (utc_mask & (orders["status"] == "CANCELLED")).sum())

# 2. Check city normalization vs store/rider/customer city
CITY_MAP = {
    "Bengaluru": "Bengaluru", "bengaluru": "Bengaluru", "Bangalore": "Bengaluru", "BLR": "Bengaluru",
    "Mumbai": "Mumbai", "mumbai": "Mumbai", "Bombay": "Mumbai",
    "Gurugram": "Gurugram", "gurugram": "Gurugram", "Gurgaon": "Gurugram",
    "Hyderabad": "Hyderabad", "hyderabad": "Hyderabad", "Hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].map(CITY_MAP)
print("\n=== 2. CITY MAPPING & CROSS-TABLE CONSISTENCY ===")
print("Unmapped cities:", orders["city_clean"].isna().sum())
print("City raw != clean rows:", (orders["city"] != orders["city_clean"]).sum())
m = orders.merge(stores[["store_id", "city", "night_enabled"]].rename(columns={"city": "store_city"}), on="store_id", how="left")
m = m.merge(riders[["rider_id", "city"]].rename(columns={"city": "rider_city"}), on="rider_id", how="left")
m = m.merge(customers[["customer_id", "city"]].rename(columns={"city": "cust_city"}), on="customer_id", how="left")
print("order city_clean != store_city:", (m["city_clean"] != m["store_city"]).sum())
print("order city_clean != rider_city:", (m["city_clean"] != m["rider_city"]).sum())
print("order city_clean != cust_city (excl test):", ((m["is_test"] == "False") & (m["city_clean"] != m["cust_city"])).sum())

# 3. Check test orders thoroughly
print("\n=== 3. TEST ORDERS AUDIT ===")
print("is_test == True:", (orders["is_test"] == "True").sum())
print("order_id starts with T:", orders["order_id"].str.startswith("T").sum())
print("customer_id == C_TEST_QA:", (orders["customer_id"] == "C_TEST_QA").sum())
print("customer_id contains TEST:", orders["customer_id"].str.upper().str.contains("TEST").sum())
print("gmv.abs() < 10:", (pd.to_numeric(orders["gmv"]).abs() < 10).sum())
print("Exact overlap check:")
print(pd.crosstab(orders["is_test"], [orders["order_id"].str.startswith("T").rename("starts_T"), (orders["customer_id"] == "C_TEST_QA").rename("qa_cust")]))
print("Test orders by status:")
print(orders[orders["is_test"] == "True"]["status"].value_counts())
print("Test orders duplicate order_ids:", orders[orders["is_test"] == "True"]["order_id"].duplicated().sum())
print("Any test orders appearing in duplicate order_id set?", orders.loc[orders["order_id"].isin(orders.loc[orders["is_test"]=="True","order_id"]), "order_id"].duplicated().sum())

# 4. Check duplicate order_ids in full detail
print("\n=== 4. DUPLICATE ORDER_IDS AUDIT ===")
dup_mask = orders.duplicated(subset=["order_id"], keep=False)
dups = orders[dup_mask].sort_values(["order_id", "source_system"])
orders["gmv_num"] = pd.to_numeric(orders["gmv"])
orders["discount_num"] = pd.to_numeric(orders["discount"])
orders["fee_num"] = pd.to_numeric(orders["delivery_fee"])
orders["prom_num"] = pd.to_numeric(orders["promised_minutes"])
orders["deliv_num"] = pd.to_numeric(orders["delivered_minutes"], errors="coerce")

compare_cols = ["customer_id", "store_id", "rider_id", "city_clean", "created_at_ist", "status", "gmv_num", "discount_num", "fee_num", "promo_code", "prom_num", "deliv_num", "is_test"]
g = orders[dup_mask].groupby("order_id")[compare_cols].nunique(dropna=False)
print("Columns that differ within any duplicate order_id (after city_clean & IST conversion):")
print((g > 1).sum())

# Also check if any duplicates are UTC vs IST pairs
src_combo = orders[dup_mask].groupby("order_id")["source_system"].apply(lambda s: tuple(sorted(s))).value_counts()
print("\nsource_system combinations in duplicate order_ids:")
print(src_combo)
is_exact_dup = orders[dup_mask].groupby("order_id")[list(orders.columns[:15])].nunique(dropna=False).max(axis=1) == 1
print("Duplicate order_ids that are 100% raw exact duplicates:", is_exact_dup.sum(), "vs differ in city/source/created_at:", (~is_exact_dup).sum())

# 5. Check REFUNDED rows linking to DELIVERED orders
print("\n=== 5. REFUNDED ROWS AUDIT ===")
ref = orders[orders["status"] == "REFUNDED"].copy()
print("Total raw REFUNDED rows:", len(ref))
print("Unique REFUNDED order_id:", ref["order_id"].nunique())
print("Sample REFUNDED rows:")
print(ref[["order_id", "customer_id", "city_clean", "created_at_ist", "gmv", "discount", "delivery_fee", "is_test"]].head(8).to_string(index=False))
print("order_id suffix counts on REFUNDED:", ref["order_id"].str.slice(8).value_counts().to_dict())
ref["base_order_id"] = ref["order_id"].str.replace(r"_R$", "", regex=True)

dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
deliv_ids = set(dedup.loc[dedup["status"] == "DELIVERED", "order_id"])
canc_ids = set(dedup.loc[dedup["status"] == "CANCELLED", "order_id"])
ref_dedup = dedup[dedup["status"] == "REFUNDED"].copy()
ref_dedup["base_order_id"] = ref_dedup["order_id"].str.replace(r"_R$", "", regex=True)
print("Unique dedup REFUNDED:", len(ref_dedup))
print("base_order_id in DELIVERED:", ref_dedup["base_order_id"].isin(deliv_ids).sum())
print("base_order_id in CANCELLED:", ref_dedup["base_order_id"].isin(canc_ids).sum())
print("base_order_id NOT in either:", (~ref_dedup["base_order_id"].isin(deliv_ids | canc_ids)).sum())

# Compare refund timestamp, gmv, discount, fee with base order
rm = ref_dedup.merge(
    dedup[dedup["status"] == "DELIVERED"][["order_id", "created_at_ist", "hour_ist", "gmv_num", "discount_num", "fee_num", "city_clean", "store_id", "is_test"]],
    left_on="base_order_id", right_on="order_id", suffixes=("_ref", "_orig"), how="left"
)
rm["ratio"] = (-rm["gmv_num_ref"]) / rm["gmv_num_orig"]
print("\nRefund ratio (-refund_gmv / orig_gmv) stats:")
print(rm["ratio"].describe())
print("Refunds > 100% of orig gmv:", (rm["ratio"] > 1.0001).sum())
print("Full refunds (ratio ~ 1.0):", ((rm["ratio"] - 1.0).abs() < 0.01).sum())
print("Partial refunds (ratio < 0.99):", (rm["ratio"] < 0.99).sum())
print("Refunds on test orders:", (rm["is_test_orig"] == "True").sum())
print("Refund discount non-zero:", (rm["discount_num_ref"] != 0).sum())
print("Refund delivery_fee non-zero:", (rm["fee_num_ref"] != 0).sum())
print("Refund time diff (ref - orig) minutes describe:")
diff_min = (rm["created_at_ist_ref"] - rm["created_at_ist_orig"]).dt.total_seconds() / 60
print(diff_min.describe())
print("Refunds where hour_ist_ref != hour_ist_orig:", (rm["hour_ist_ref"] != rm["hour_ist_orig"]).sum())
print("Refunds where refund is_night != orig is_night:", ((rm["hour_ist_ref"] < 4) != (rm["hour_ist_orig"] < 4)).sum())
print("Refunds where refund date < launch but orig >= launch:", ((rm["created_at_ist_ref"] < "2026-09-28") & (rm["created_at_ist_orig"] >= "2026-09-28")).sum())
print("Refunds where refund date >= launch but orig < launch:", ((rm["created_at_ist_ref"] >= "2026-09-28") & (rm["created_at_ist_orig"] < "2026-09-28")).sum())

# 6. Check CANCELLED rows
print("\n=== 6. CANCELLED ROWS AUDIT ===")
canc = dedup[dedup["status"] == "CANCELLED"]
print("Unique dedup CANCELLED:", len(canc))
print("Any CANCELLED on test orders:", (canc["is_test"] == "True").sum())
print("CANCELLED with delivered_minutes not null:", canc["deliv_num"].notna().sum())

# 7. Check night orders before launch & night_enabled stores
print("\n=== 7. LAUNCH BOUNDARY & STORE NIGHT_ENABLED AUDIT ===")
dedup_clean = dedup[(dedup["status"] == "DELIVERED") & (dedup["is_test"] == "False")].copy()
dedup_clean = dedup_clean.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
dedup_clean["is_night"] = dedup_clean["hour_ist"].between(0, 3)
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
dedup_clean["since_launch"] = dedup_clean["created_at_ist"] >= LAUNCH
print("Delivered clean orders by since_launch x is_night:")
print(pd.crosstab(dedup_clean["since_launch"], dedup_clean["is_night"]))
print("Night orders on night_enabled=False stores:")
print(pd.crosstab(dedup_clean["is_night"], dedup_clean["night_enabled"]))
print("Hour distribution (pre-launch):")
print(dedup_clean[~dedup_clean["since_launch"]]["hour_ist"].value_counts().sort_index().to_dict())
print("Hour distribution (since_launch):")
print(dedup_clean[dedup_clean["since_launch"]]["hour_ist"].value_counts().sort_index().to_dict())
print("Date range clean delivered:", dedup_clean["created_at_ist"].min(), "to", dedup_clean["created_at_ist"].max())
print("Unique dates since_launch:", dedup_clean[dedup_clean["since_launch"]]["created_at_ist"].dt.date.nunique())
print("Unique dates pre-launch:", dedup_clean[~dedup_clean["since_launch"]]["created_at_ist"].dt.date.nunique())
print("Count of store-nights with orders (since_launch, is_night=True):", dedup_clean[dedup_clean["since_launch"] & dedup_clean["is_night"]].groupby(["store_id", dedup_clean["created_at_ist"].dt.date]).ngroups)

# Check boundary orders near 04:00:00 and 00:00:00
print("Orders with exact time 04:00:00:", (dedup_clean["created_at_ist"].dt.strftime("%H:%M:%S") == "04:00:00").sum())
print("Orders with exact time 00:00:00:", (dedup_clean["created_at_ist"].dt.strftime("%H:%M:%S") == "00:00:00").sum())

# 8. Check promo codes, discounts, delivery fees, promised minutes
print("\n=== 8. PROMO, DISCOUNT, DELIVERY FEE, PROMISED MINUTES ===")
dedup_clean = dedup_clean.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
print("Promo codes by is_night (since_launch):")
print(pd.crosstab(dedup_clean[dedup_clean["since_launch"]]["is_night"], dedup_clean[dedup_clean["since_launch"]]["promo_code"]))
print("Discount > GMV (clean delivered):", (dedup_clean["discount_num"] > dedup_clean["gmv_num"]).sum())
print("Delivery fee by experiment_group x is_night (since_launch):")
print(pd.crosstab([dedup_clean[dedup_clean["since_launch"]]["is_night"], dedup_clean[dedup_clean["since_launch"]]["experiment_group"]], dedup_clean[dedup_clean["since_launch"]]["fee_num"]))
print("Delivery fee pre-launch:")
print(dedup_clean[~dedup_clean["since_launch"]]["fee_num"].value_counts())
print("Promised minutes by is_night (since_launch):")
print(pd.crosstab(dedup_clean[dedup_clean["since_launch"]]["is_night"], dedup_clean[dedup_clean["since_launch"]]["prom_num"]))
print("Promised minutes pre-launch:")
print(dedup_clean[~dedup_clean["since_launch"]]["prom_num"].value_counts())
