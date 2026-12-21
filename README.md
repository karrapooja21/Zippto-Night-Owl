<<<<<<< HEAD
# 🦉 Zippto Night Owl — Midnight Delivery Analytics

**Does midnight-to-4 AM delivery burn cash or build a habit?**  
End-to-end analysis of **340,249 raw order rows** (316,981 cleaned delivered orders across 16 weeks, 4 cities, 28 dark stores, and 42,000 randomised customers) answering the CFO vs Growth debate with reproducible SQL, causal inference, unit economics, an interactive Streamlit dashboard, a 4-week demand forecast, and a 1-page CFO decision memo.

## Headline Decision
1. **End the free-delivery waiver immediately** and reinstate the **₹25 night delivery fee**.
2. **Keep Night Owl open in Bengaluru & Mumbai (8 stores); pause or consolidate Hyderabad & Gurugram (4 stores → 1 hub store each, or close).**

| Scenario | Pricing | 8-Wk CM | Annualised CM |
|---|---|---|---|
| Status Quo (16 stores) | 50/50 FD vs ₹25 | −₹6.32 L | −₹41.0 L |
| 100% Free Delivery (16 stores) | ₹0 steady-state | −₹9.68 L | −₹62.9 L |
| **BLR + MUM Only (8 stores)** | **₹25 fee** | **+₹1.48 L** | **+₹9.62 L** |
| **BLR + MUM (8) + HYD/GUR Hubs (2, 70% ret.)** | **₹25 fee** | **+₹3.39 L** | **+₹22.01 L** |

## Repository Structure
- [`app.py`](app.py) — Interactive 5-tab Streamlit dashboard (Overview, Unit Economics & Drill-Down, Experiment & Novelty, Bonus Habit & 4-Week Forecast, Ask the Data chat & 12 Answers)
- [`report/zippto_night_owl_report.pdf`](report/zippto_night_owl_report.pdf) — Full executive report (Page 1 = standalone 1-page CFO memo, M1–M7 + Bonus)
- [`report/zippto_night_owl_report.html`](report/zippto_night_owl_report.html) — Source HTML report with vector SVG charts
- [`report/CFO_MEMO.md`](report/CFO_MEMO.md) — Standalone 1-page CFO Decision Memo (Markdown)
- [`sql/business_questions.sql`](sql/business_questions.sql) — Reproducible SQLite queries for all 12 business questions
- [`scripts/build_pipeline.py`](scripts/build_pipeline.py) — ETL cleaning pipeline, SQLite DB builder, and SQL answer runner
- [`scripts/analyze_deep.py`](scripts/analyze_deep.py) — Unit economics (M2), experiment readout & novelty decay (M4), halo DiD & 4-week forecast (Bonus)
- [`scripts/counterfactual_and_ai_check.py`](scripts/counterfactual_and_ai_check.py) — P&L counterfactuals, CUPED/OLS check, SLA apples-to-apples, naive vs clean comparisons
- [`scripts/build_report.py`](scripts/build_report.py) — Generates HTML report & CFO memo from live `outputs/` JSON/CSV files
- `outputs/` — Verified CSV/JSON artifacts powering the report and dashboard
- `data/cleaned/` — Cleaned parquet files (`orders_clean.parquet`, `orders_all_clean.parquet`, `store_nights.parquet`) for fast dashboard loading

## Key Findings (The 12 Business Questions)
| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | **1. Bengaluru** ₹3.21 Cr · **2. Mumbai** ₹2.92 Cr · **3. Gurugram** ₹1.70 Cr · **4. Hyderabad** ₹1.68 Cr |
| 3 | Night share of orders since launch | **16.89%** (29,343 / 173,726) |
| 4 | AOV (GMV): Night vs Day | **Night ₹475.08** · **Day ₹575.30** |
| 5 | On-time %: Night vs Day | **Night 80.31%** (15m SLA, 12.51m avg) · **Day 66.58%** (10m SLA, 9.12m avg) |
| 6 | Contribution margin / order: Night vs Day | **Night −₹21.52** (var +₹48.71, fixed −₹70.23) · **Day +₹97.17** |
| 7 | City with most negative night CM / order | **Hyderabad (−₹52.14)** |
| 8 | Night repeat rate (≥2 night orders) | **85.72%** (7,687 / 8,968) |
| 9 | Refund rate (refunded GMV % of GMV) | **Night 2.72%** · **Day 1.81%** |
| 10 | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 cross-system/spelling) |
| 11 | Raw rows stamped in UTC | **102,224** (`legacy_pos`) |
| 12 | Experiment lift (night orders / assigned user) | **0.7467 vs 0.6501 (+14.85%)** *(W16 decayed to −0.03%, p = 0.994)* |

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

To reproduce the entire analysis from the raw dataset zip (`data/raw/`):
```bash
python scripts/build_pipeline.py
python scripts/analyze_deep.py
python scripts/counterfactual_and_ai_check.py
python scripts/build_report.py
```

## Live Links
- **Dashboard (Streamlit Community Cloud):** *(deploy `app.py` from this repo at https://share.streamlit.io)*
- **Report PDF:** [`report/zippto_night_owl_report.pdf`](report/zippto_night_owl_report.pdf)
=======
# Accio
>>>>>>> 473e7070db8fe39f99af25f002f974e012527e2d
