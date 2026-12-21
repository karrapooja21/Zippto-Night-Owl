import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW = Path("data/raw")

print("=" * 80)
print("COST SHEET & RIDER COSTS")
print("=" * 80)
with open(RAW / "cost_sheet.json") as f:
    print(json.dumps(json.load(f), indent=2))
print(pd.read_csv(RAW / "cost_rider_by_hour.csv").to_string(index=False))

print("\n" + "=" * 80)
print("LOADING TABLES")
print("=" * 80)
orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)

for name, df in [("orders", orders), ("customers", customers), ("stores", stores), ("riders", riders), ("experiment_assignment", exp)]:
    print(f"\n--- {name}: shape={df.shape} ---")
    print("Columns:", list(df.columns))
    print(df.head(3).to_string(index=False))
    empty_counts = {c: int((df[c].str.strip() == "").sum()) for c in df.columns}
    print("Empty/blank counts:", {k: v for k, v in empty_counts.items() if v > 0} or "None")
    na_like = {c: int(df[c].str.lower().isin(["nan", "null", "none", "na", "n/a"]).sum()) for c in df.columns}
    print("NA-like string counts:", {k: v for k, v in na_like.items() if v > 0} or "None")

print("\n" + "=" * 80)
print("CUSTOMERS AUDIT")
print("=" * 80)
print("Unique customer_id:", customers["customer_id"].nunique(), "vs rows:", len(customers))
for c in customers.columns:
    if c != "customer_id" and customers[c].nunique() <= 30:
        print(f"\nValue counts [{c}]:")
        print(customers[c].value_counts(dropna=False).to_string())
for c in customers.columns:
    if "date" in c.lower() or "time" in c.lower():
        print(c, "min:", customers[c].min(), "max:", customers[c].max())

print("\n" + "=" * 80)
print("EXPERIMENT ASSIGNMENT AUDIT")
print("=" * 80)
print("Unique customer_id:", exp["customer_id"].nunique(), "vs rows:", len(exp))
for c in exp.columns:
    if c != "customer_id" and exp[c].nunique() <= 30:
        print(f"\nValue counts [{c}]:")
        print(exp[c].value_counts(dropna=False).to_string())
print("Duplicate customer_ids in exp:", exp["customer_id"].duplicated().sum())
cust_set = set(customers["customer_id"])
exp_set = set(exp["customer_id"])
print("In customers not in exp:", len(cust_set - exp_set))
print("In exp not in customers:", len(exp_set - cust_set))

print("\n" + "=" * 80)
print("STORES & RIDERS AUDIT")
print("=" * 80)
print("Stores unique store_id:", stores["store_id"].nunique(), "vs rows:", len(stores))
print(stores.to_string(index=False))
print("Riders unique rider_id:", riders["rider_id"].nunique(), "vs rows:", len(riders))
print(riders["city"].value_counts().to_string())

print("\n" + "=" * 80)
print("ORDERS DETAILED AUDIT")
print("=" * 80)
print("Total raw rows:", len(orders))
print("Exact duplicate rows (all columns):", orders.duplicated().sum())
print("Duplicate order_id rows (all statuses):", orders["order_id"].duplicated().sum())
print("Unique order_id:", orders["order_id"].nunique())

for col in ["status", "city", "source_system", "promo_code", "is_test"]:
    if col in orders.columns:
        print(f"\nValue counts [{col}] (n_unique={orders[col].nunique()}):")
        print(orders[col].value_counts(dropna=False).head(40).to_string())

for col in orders.columns:
    if col not in ["status", "city", "source_system", "promo_code", "is_test"] and orders[col].nunique() <= 20:
        print(f"\nValue counts [{col}] (n_unique={orders[col].nunique()}):")
        print(orders[col].value_counts(dropna=False).to_string())

print("\n--- Order ID patterns (potential test orders) ---")
print("Sample order_ids:", orders["order_id"].head(5).tolist())
print("order_id lengths:", orders["order_id"].str.len().value_counts().to_string())
print("order_id prefix (first 4 chars):", orders["order_id"].str[:4].value_counts().head(20).to_string())

print("\n--- Customer ID patterns in orders ---")
print("customer_id lengths:", orders["customer_id"].str.len().value_counts().to_string())
print("customer_id prefix (first 4 chars):", orders["customer_id"].str[:4].value_counts().head(20).to_string())
ord_cust = set(orders["customer_id"])
print("order customer_ids NOT in customers.csv:", len(ord_cust - cust_set))
missing_cust_sample = list(ord_cust - cust_set)[:15]
print("Sample missing customer_ids:", missing_cust_sample)
if missing_cust_sample:
    print("Rows with customer_id NOT in customers.csv:", (~orders["customer_id"].isin(cust_set)).sum())
    print(orders[~orders["customer_id"].isin(cust_set)].head(10).to_string(index=False))

print("\n--- Store ID & Rider ID integrity ---")
ord_store = set(orders["store_id"])
print("order store_ids NOT in stores.csv:", ord_store - set(stores["store_id"]))
ord_rider = set(orders["rider_id"])
print("order rider_ids NOT in riders.csv:", ord_rider - set(riders["rider_id"]))
print("Rows with empty store_id:", (orders["store_id"].str.strip() == "").sum())
print("Rows with empty rider_id:", (orders["rider_id"].str.strip() == "").sum())

print("\n--- Timestamp column samples & formats ---")
ts_cols = [c for c in orders.columns if "time" in c.lower() or "date" in c.lower() or "at" in c.lower() or "ts" in c.lower()]
print("Candidate timestamp cols:", ts_cols)
for c in ts_cols:
    print(f"\n[{c}] sample by source_system:")
    for ss in orders["source_system"].unique():
        sub = orders[orders["source_system"] == ss][c]
        print(f"  source_system={ss!r} (n={len(sub)}): min={sub.min()!r} max={sub.max()!r} sample={sub.head(3).tolist()}")

print("\n--- Numeric columns audit ---")
num_cols = [c for c in orders.columns if any(k in c.lower() for k in ["gmv", "amount", "discount", "fee", "min", "qty", "item", "price", "cost", "val"])]
print("Candidate numeric cols:", num_cols)
for c in num_cols:
    s = pd.to_numeric(orders[c], errors="coerce")
    bad = s.isna() & (orders[c].str.strip() != "")
    print(f"\n[{c}]: non-numeric={bad.sum()}, empty={(orders[c].str.strip()=='').sum()}")
    print(f"  min={s.min()}, p1={s.quantile(0.01)}, median={s.median()}, p99={s.quantile(0.99)}, max={s.max()}")
    print(f"  neg={(s < 0).sum()}, zero={(s == 0).sum()}, pos={(s > 0).sum()}")

print("\n--- Breakdown of duplicates by status ---")
dup_exact = orders[orders.duplicated(keep=False)]
print("Total rows participating in exact duplicate groups:", len(dup_exact))
print("Excess exact duplicate rows (keep='first'):", orders.duplicated(keep="first").sum())
print("Excess exact duplicate rows by status:")
print(orders[orders.duplicated(keep="first")]["status"].value_counts().to_string())

dup_id = orders[orders.duplicated(subset=["order_id"], keep=False)].sort_values("order_id")
print("\nOrder IDs appearing >1 time:", dup_id["order_id"].nunique())
print("Distribution of count per order_id:")
print(orders["order_id"].value_counts().value_counts().sort_index().to_string())
print("\nStatus combinations for order_ids appearing >1 time:")
combos = dup_id.groupby("order_id")["status"].apply(lambda x: tuple(sorted(x))).value_counts()
print(combos.to_string())

print("\n--- Check non-exact duplicate order_ids with same status ---")
dedup_exact = orders.drop_duplicates()
print("After drop_duplicates(), rows:", len(dedup_exact))
print("Duplicate order_id + status after drop_duplicates():", dedup_exact.duplicated(subset=["order_id", "status"], keep=False).sum())
same_st_dup = dedup_exact[dedup_exact.duplicated(subset=["order_id", "status"], keep=False)].sort_values("order_id")
if len(same_st_dup) > 0:
    print(same_st_dup.head(20).to_string(index=False))
