import json
import html as html_mod
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
REP = ROOT / "report"
REP.mkdir(parents=True, exist_ok=True)

dq = json.loads((OUT / "dq_summary.json").read_text(encoding="utf-8"))
q12 = json.loads((OUT / "q12_answers.json").read_text(encoding="utf-8"))
an = json.loads((OUT / "analysis_summary.json").read_text(encoding="utf-8"))
nv = json.loads((OUT / "naive_vs_clean_and_cuped.json").read_text(encoding="utf-8"))
city_spell = pd.read_csv(OUT / "city_spelling_audit.csv")
ue_band = pd.read_csv(OUT / "ue_by_hour_band.csv")
ue_city_dn = pd.read_csv(OUT / "ue_by_city_day_night.csv")
ue_city_exp = pd.read_csv(OUT / "ue_night_by_city_exp.csv")
ue_store = pd.read_csv(OUT / "ue_night_by_store.csv")
wexp = pd.read_csv(OUT / "experiment_weekly_novelty.csv")
cexp = pd.read_csv(OUT / "experiment_by_city.csv")
scen = pd.read_csv(OUT / "counterfactual_scenarios.csv")
halo_bkt = pd.read_csv(OUT / "bonus_halo_by_bucket.csv")
fc_ss = pd.read_csv(OUT / "bonus_forecast_daily_ss_w17_w20.csv")
hist_d = pd.read_csv(OUT / "daily_night_history.csv")
sql_text = (ROOT / "sql" / "business_questions.sql").read_text(encoding="utf-8")


def inr(x, dec=2):
    s = "−\u2060" if x < 0 else ""
    return f"{s}₹{abs(x):,.{dec}f}"


def svg_novelty_chart():
    # Crisp vector SVG: W9-W16 relative lift % + linear trendline
    w, h, pad_l, pad_r, pad_t, pad_b = 680, 230, 52, 24, 24, 38
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    xs = list(range(len(wexp)))
    ys = wexp["rel_lift_pct"].tolist()
    y_min, y_max = -8, 42

    def sx(i):
        return pad_l + i * pw / (len(xs) - 1)

    def sy(v):
        return pad_t + ph * (y_max - v) / (y_max - y_min)

    grid = []
    for tick in [0, 10, 20, 30, 40]:
        yy = sy(tick)
        col = "#0F172A" if tick == 0 else "#E2E8F0"
        dash = "" if tick == 0 else 'stroke-dasharray="3,3"'
        grid.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w-pad_r}" y2="{yy:.1f}" stroke="{col}" stroke-width="{1.2 if tick==0 else 1}" {dash}/>')
        grid.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-size="10" fill="#475569">{tick}%</text>')

    pts = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(ys))
    # Trend line using W9..W16
    slope = an["novelty_trend"]["rel_lift_slope_pp_per_week"]
    mean_x = np.mean(wexp["week_num"])
    mean_y = np.mean(ys)
    t_y0 = mean_y + slope * (9 - mean_x)
    t_y1 = mean_y + slope * (16 - mean_x)

    dots = []
    for i, row in wexp.iterrows():
        cx, cy = sx(i), sy(row["rel_lift_pct"])
        col = "#EF4444" if row["p_value"] >= 0.05 else "#4F46E5"
        dots.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{col}" stroke="#fff" stroke-width="1.5"/>')
        lbl_y = cy - 9 if i not in (2, 4) else cy + 16
        lbl_x = cx + 14 if i == 0 else cx
        lbl_txt = f"{row['rel_lift_pct']:+.2f}%" if i == 7 else f"{row['rel_lift_pct']:+.1f}%"
        dots.append(f'<text x="{lbl_x:.1f}" y="{lbl_y:.1f}" text-anchor="middle" font-size="9.5" font-weight="600" fill="{col}">{lbl_txt}</text>')
        dots.append(f'<text x="{cx:.1f}" y="{h-16}" text-anchor="middle" font-size="10" fill="#334155">{row["week_label"]}</text>')

    return f'''<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px;font-family:Inter,Segoe UI,Arial,sans-serif;">
      {"".join(grid)}
      <line x1="{sx(0):.1f}" y1="{sy(t_y0):.1f}" x2="{sx(7):.1f}" y2="{sy(t_y1):.1f}" stroke="#EF4444" stroke-width="1.8" stroke-dasharray="6,4"/>
      <polyline fill="none" stroke="#4F46E5" stroke-width="2.5" points="{pts}"/>
      {"".join(dots)}
      <text x="{w-pad_r}" y="{pad_t+12}" text-anchor="end" font-size="9.5" fill="#EF4444">Trend: {slope:.2f} pp/wk (R²={an["novelty_trend"]["rel_lift_r2"]:.2f}, p={an["novelty_trend"]["rel_lift_p"]:.4f})</text>
      <text x="{pad_l}" y="{h-2}" font-size="9" fill="#64748B">Purple dots: p &lt; 0.05 · Red dots (W15–W16): not significant (p ≥ 0.05)</text>
    </svg>'''


def svg_city_cm_chart():
    # Grouped bar: Control (₹25) vs Free Delivery (₹0) CM/order by city
    w, h, pad_l, pad_r, pad_t, pad_b = 680, 230, 52, 24, 24, 40
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    y_min, y_max = -75, 25

    def sy(v):
        return pad_t + ph * (y_max - v) / (y_max - y_min)

    out = []
    for tick in [-60, -40, -20, 0, 20]:
        yy = sy(tick)
        out.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w-pad_r}" y2="{yy:.1f}" stroke="{"#0F172A" if tick==0 else "#E2E8F0"}" stroke-width="{1.2 if tick==0 else 1}"/>')
        out.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-size="10" fill="#475569">₹{tick}</text>')

    group_w = pw / len(cities)
    bw = 36
    y0 = sy(0)
    for i, c in enumerate(cities):
        gx = pad_l + i * group_w + group_w / 2
        ctrl_val = float(ue_city_exp[(ue_city_exp["city"] == c) & (ue_city_exp["experiment_group"] == "control")]["cm_per_order"].iloc[0])
        fd_val = float(ue_city_exp[(ue_city_exp["city"] == c) & (ue_city_exp["experiment_group"] == "free_delivery")]["cm_per_order"].iloc[0])
        for dx, val, col in [(-bw - 3, ctrl_val, "#0F172A"), (3, fd_val, "#6366F1")]:
            top = min(sy(val), y0)
            bh = abs(sy(val) - y0)
            out.append(f'<rect x="{gx+dx:.1f}" y="{top:.1f}" width="{bw}" height="{bh:.1f}" rx="3" fill="{col}"/>')
            ly = sy(val) - 5 if val >= 0 else sy(val) + 12
            out.append(f'<text x="{gx+dx+bw/2:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="9.5" font-weight="600" fill="{col}">{inr(val,1)}</text>')
        out.append(f'<text x="{gx:.1f}" y="{h-16}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#1E293B">{c}</text>')

    legend = (
        f'<rect x="{w-250}" y="4" width="10" height="10" rx="2" fill="#0F172A"/>'
        f'<text x="{w-235}" y="13" font-size="9.5" fill="#0F172A">Control (₹25 fee)</text>'
        f'<rect x="{w-130}" y="4" width="10" height="10" rx="2" fill="#6366F1"/>'
        f'<text x="{w-115}" y="13" font-size="9.5" fill="#4F46E5">Free Delivery (₹0)</text>'
    )
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px;font-family:Inter,Segoe UI,Arial,sans-serif;">
      {"".join(out)}{legend}
    </svg>'''


def svg_forecast_chart():
    w, h, pad_l, pad_r, pad_t, pad_b = 680, 210, 52, 20, 20, 34
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    hvals = hist_d["orders"].tolist()
    fvals = fc_ss["forecast_orders"].tolist()
    plo = fc_ss["pi_95_low"].tolist()
    phi = fc_ss["pi_95_high"].tolist()
    total_n = len(hvals) + len(fvals)
    y_min, y_max = 380, 660

    def sx(i):
        return pad_l + i * pw / (total_n - 1)

    def sy(v):
        return pad_t + ph * (y_max - v) / (y_max - y_min)

    grid = []
    for tick in [400, 450, 500, 550, 600, 650]:
        yy = sy(tick)
        grid.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w-pad_r}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        grid.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-size="9.5" fill="#475569">{tick}</text>')

    hp = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(hvals))
    fp = " ".join(f"{sx(len(hvals)+i):.1f},{sy(v):.1f}" for i, v in enumerate(fvals))
    band_top = " ".join(f"{sx(len(hvals)+i):.1f},{sy(v):.1f}" for i, v in enumerate(phi))
    band_bot = " ".join(f"{sx(len(hvals)+i):.1f},{sy(v):.1f}" for i, v in reversed(list(enumerate(plo))))
    split_x = sx(len(hvals) - 1)

    return f'''<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px;font-family:Inter,Segoe UI,Arial,sans-serif;">
      {"".join(grid)}
      <line x1="{split_x:.1f}" y1="{pad_t}" x2="{split_x:.1f}" y2="{h-pad_b}" stroke="#94A3B8" stroke-dasharray="4,3"/>
      <polygon points="{band_top} {band_bot}" fill="#6366F1" opacity="0.18"/>
      <polyline fill="none" stroke="#0F172A" stroke-width="1.8" points="{hp}"/>
      <polyline fill="none" stroke="#4F46E5" stroke-width="2.2" stroke-dasharray="5,3" points="{fp}"/>
      <text x="{sx(24):.1f}" y="{h-12}" text-anchor="middle" font-size="9.5" fill="#334155">Actual (W9–W16: 28 Sep–22 Nov)</text>
      <text x="{sx(len(hvals)+13):.1f}" y="{h-12}" text-anchor="middle" font-size="9.5" fill="#4F46E5">Forecast + 95% PI (W17–W20)</text>
    </svg>'''


def table_rows(rows):
    return "\n".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)


# Build City spelling audit table rows
spell_rows = []
for _, r in city_spell.iterrows():
    flag = "Canonical" if r["city"] == r["city_clean"] else "Cleaned"
    spell_rows.append([r["city_clean"], f"<code>{html_mod.escape(repr(r['city']))}</code>", f"{int(r['raw_rows']):,}", flag])

# Build Hour Band UE rows
band_rows = []
for _, r in ue_band.iterrows():
    band_rows.append([
        r["hour_band"], f"{int(r['orders']):,}", inr(r["aov"]), inr(r["avg_discount"]),
        inr(r["avg_delivery_fee"]), inr(r["avg_net_revenue"]), inr(r["avg_rider_cost"]),
        inr(r["avg_packaging_cost"]), inr(r["avg_night_store_cost"]),
        f"<b>{inr(r['variable_cm_per_order'])}</b>",
        f"<b style='color:{'#059669' if r['cm_per_order']>=0 else '#DC2626'}'>{inr(r['cm_per_order'])}</b>",
        f"{r['on_time_pct']:.2f}%", f"{r['refund_rate_pct']:.2f}%",
    ])

# Build City x Exp Night rows
ce_rows = []
for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    for g in ["control", "free_delivery"]:
        r = ue_city_exp[(ue_city_exp["city"] == c) & (ue_city_exp["experiment_group"] == g)].iloc[0]
        ce_rows.append([
            c, "Control (₹25)" if g == "control" else "Free Delivery (₹0)", f"{int(r['orders']):,}",
            inr(r["aov"]), inr(r["avg_net_revenue"]), inr(r["variable_cm_per_order"]),
            f"<b style='color:{'#059669' if r['cm_per_order']>=0 else '#DC2626'}'>{inr(r['cm_per_order'])}</b>",
            inr(r["contribution_margin"], 0),
        ])

# Build Experiment ITT + Cond table
exp_all = pd.concat([
    pd.DataFrame(an["itt_tests"]).assign(scope="User ITT"),
    pd.DataFrame(an["cond_tests"]).assign(scope="Order / Buyer"),
], ignore_index=True)
exp_rows = []
for _, r in exp_all.iterrows():
    ci_str = "—" if pd.isna(r["ci_95_low"]) else f"[{r['ci_95_low']:+.4f}, {r['ci_95_high']:+.4f}]"
    p_str = "&lt;0.0001" if r["p_value"] < 1e-4 else f"{r['p_value']:.4f}"
    exp_rows.append([
        r["scope"], r["metric"], f"{r['free_delivery_mean']:.4f}", f"{r['control_mean']:.4f}",
        f"{r['abs_diff']:+.4f}", ci_str, f"{r['rel_lift_pct']:+.2f}%", p_str
    ])

# Build Weekly novelty table
wexp_rows = []
for _, r in wexp.iterrows():
    p_str = "&lt;0.0001" if r["p_value"] < 1e-4 else f"{r['p_value']:.4f}"
    wexp_rows.append([
        r["week_label"], f"{int(r['fd_orders']):,}", f"{int(r['ctrl_orders']):,}",
        f"{r['fd_orders_per_user']:.4f}", f"{r['ctrl_orders_per_user']:.4f}",
        f"<b>{r['rel_lift_pct']:+.2f}%</b>", p_str, inr(r["var_cm_user_diff"]), inr(r["cm_per_order_all"]),
    ])

# Build Counterfactual rows
scen_sel = scen.iloc[[0, 1, 2, 3, 5, 6, 12, 13]]
scen_rows = []
for _, r in scen_sel.iterrows():
    col = "#059669" if r["cm_annual"] >= 0 else "#DC2626"
    scen_rows.append([
        r["scenario"], r["pricing"], f"{int(r['orders_8w']):,}",
        f"{r['orders_per_store_night']:.1f}", inr(r["cm_8w"], 0),
        f"<b style='color:{col}'>{inr(r['cm_annual'], 0)}</b>",
    ])

# Build 12 questions rows
q_rows = [
    ["1", "Delivered orders after cleaning (all 16 weeks)", "<b>316,981</b>", "Q01_delivered_orders_all_16w"],
    ["2", "Net GMV by city since launch (ranked)", "<b>1. Bengaluru ₹32,123,771.74</b> · <b>2. Mumbai ₹29,164,027.49</b> · <b>3. Gurugram ₹17,017,372.66</b> · <b>4. Hyderabad ₹16,815,852.52</b>", "Q02_net_gmv_by_city_since_launch"],
    ["3", "Share of orders since launch that are night (%)", "<b>16.89%</b> (29,343 / 173,726)", "Q03_night_order_share_since_launch"],
    ["4", "Average order value (GMV): Night vs Day", "<b>Night ₹475.08</b> · <b>Day ₹575.30</b> (−17.4%)", "Q04_aov_night_vs_day_since_launch"],
    ["5", "On-time % (within promised min): Night vs Day", "<b>Night 80.31%</b> (15m SLA, 12.51m avg) · <b>Day 66.58%</b> (10m SLA, 9.12m avg)", "Q05_ontime_pct_night_vs_day_since_launch"],
    ["6", "Contribution margin / order: Night vs Day", "<b>Night −₹21.52</b> (var +₹48.71, fixed −₹70.23) · <b>Day +₹97.17</b>", "Q06_contribution_margin_night_vs_day_since_launch"],
    ["7", "City with most negative CM / night order", "<b>Hyderabad (−₹52.14 / order)</b> (Gurugram −₹50.65; Mumbai −₹9.41; Bengaluru −₹1.77)", "Q07_city_most_negative_night_cm"],
    ["8", "Night repeat rate (≥2 orders since launch)", "<b>85.72%</b> (7,687 / 8,968 night buyers; avg 3.27 orders)", "Q08_night_repeat_rate_since_launch"],
    ["9", "Refund rate (refunded GMV % of GMV): Night vs Day", "<b>Night 2.72%</b> (₹3.79L / ₹1.39Cr) · <b>Day 1.81%</b> (₹15.04L / ₹8.31Cr)", "Q09_refund_rate_night_vs_day_since_launch"],
    ["10", "Duplicate order rows removed", "<b>3,702</b> (1,133 exact raw + 2,569 cross-system/spelling)", "Q10_duplicate_order_rows_removed"],
    ["11", "Raw rows stamped in UTC", "<b>102,224</b> (<code>source_system = 'legacy_pos'</code>)", "Q11_raw_rows_in_utc"],
    ["12", "Experiment: night orders/assigned user & % lift", "<b>Free Delivery 0.7467</b> vs <b>Control 0.6501</b> → <b>+14.85% lift</b> (+0.0966, p &lt; 10⁻¹⁰)", "Q12_experiment_night_orders_per_assigned_user"],
]

# Build Bonus halo bucket rows
halo_rows = []
for _, r in halo_bkt.iterrows():
    halo_rows.append([
        r["night_freq_bucket"], f"{int(r['users']):,}", f"{r['pre_day_orders']:.3f}",
        f"{r['post_day_orders']:.3f}", f"{r['day_diff']:+.3f}", f"{r['pct_change']:+.2f}%",
    ])

html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Zippto Night Owl — Analytics Report & CFO Memo</title>
<style>
  @page {{ size: A4; margin: 10mm 12mm 10mm 12mm; }}
  body {{ font-family: 'Inter', 'Segoe UI', Arial, sans-serif; color: #0F172A; font-size: 8.6pt; line-height: 1.36; margin: 0; }}
  .page-break {{ page-break-before: always; }}
  h1 {{ font-size: 17.5pt; margin: 0 0 3px 0; color: #0F172A; letter-spacing: -0.02em; }}
  h2 {{ font-size: 12pt; margin: 12px 0 5px 0; color: #1E293B; border-bottom: 2px solid #4F46E5; padding-bottom: 2px; }}
  h3 {{ font-size: 9.4pt; margin: 8px 0 3px 0; color: #334155; }}
  p {{ margin: 3px 0 6px 0; }}
  ul {{ margin: 3px 0 6px 0; padding-left: 16px; }}
  li {{ margin-bottom: 2.5px; }}
  .memo-header {{ background: #0F172A; color: #F8FAFC; padding: 11px 16px; border-radius: 8px; border-left: 6px solid #6366F1; margin-bottom: 9px; }}
  .memo-header .kicker {{ font-size: 7.5pt; text-transform: uppercase; letter-spacing: 0.1em; color: #A5B4FC; font-weight: 700; }}
  .memo-header h1 {{ color: #FFFFFF; font-size: 15.5pt; margin: 2px 0 3px 0; }}
  .memo-meta {{ display: flex; gap: 16px; font-size: 7.8pt; color: #CBD5E1; margin-top: 4px; }}
  .decision-box {{ background: #EEF2FF; border: 1px solid #C7D2FE; border-left: 5px solid #4F46E5; border-radius: 6px; padding: 8px 12px; margin: 7px 0; font-size: 8.5pt; }}
  .decision-box b.title {{ color: #312E81; font-size: 9.6pt; display: block; margin-bottom: 2px; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; margin: 7px 0; }}
  .kpi {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 6px 9px; }}
  .kpi .lbl {{ font-size: 7pt; text-transform: uppercase; color: #64748B; font-weight: 700; }}
  .kpi .val {{ font-size: 12pt; font-weight: 800; color: #0F172A; margin-top: 1px; }}
  .kpi .sub {{ font-size: 7pt; color: #475569; }}
  .kpi.neg .val {{ color: #DC2626; }}
  .kpi.pos .val {{ color: #059669; }}
  table {{ width: 100%; border-collapse: collapse; margin: 5px 0 8px 0; font-size: 7.5pt; }}
  th {{ background: #1E293B; color: #FFFFFF; text-align: left; padding: 4px 5px; font-weight: 600; white-space: nowrap; }}
  td {{ border-bottom: 1px solid #E2E8F0; padding: 3.2px 5px; vertical-align: top; }}
  .nw {{ white-space: nowrap; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  code {{ font-family: 'Consolas', 'Courier New', monospace; font-size: 7.2pt; background: #F1F5F9; padding: 1px 3px; border-radius: 3px; }}
  pre {{ font-family: 'Consolas', 'Courier New', monospace; font-size: 6.35pt; background: #0F172A; color: #E2E8F0; padding: 8px 10px; border-radius: 6px; white-space: pre-wrap; line-height: 1.28; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .card {{ border: 1px solid #E2E8F0; border-radius: 6px; padding: 9px 11px; background: #FFFFFF; }}
  .callout {{ background: #FEF3C7; border-left: 4px solid #F59E0B; padding: 7px 11px; border-radius: 4px; font-size: 8.3pt; margin: 7px 0; }}
  .foot {{ font-size: 7.4pt; color: #64748B; margin-top: 8px; border-top: 1px solid #E2E8F0; padding-top: 4px; }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: STANDALONE 1-PAGE CFO MEMO ==================== -->
<div class="memo-header">
  <div class="kicker">Executive Decision Memo · M6 (1 Page)</div>
  <h1>Zippto Night Owl: Stop Subsidising, Right-Size the Network</h1>
  <div class="memo-meta">
    <span><b>To:</b> CFO &amp; VP Growth</span>
    <span><b>From:</b> Data Analytics</span>
    <span><b>Period:</b> W1–W16 (Launch: 28 Sep – 22 Nov 2026)</span>
    <span><b>Dataset:</b> 316,981 cleaned delivered orders</span>
  </div>
</div>

<div class="decision-box">
  <b class="title">RECOMMENDED DECISION: Two-Part Action Effective Immediately</b>
  <p style="margin:0;">
    <b>1. End the free-delivery waiver immediately</b> and reinstate the <b>₹25 night delivery fee</b> across all users.<br>
    <b>2. Keep Night Owl open in Bengaluru &amp; Mumbai (8 stores); pause or consolidate Hyderabad &amp; Gurugram (4 stores → 1 hub store each, or close).</b>
    Do <i>not</i> shut down Night Owl globally — it turns cash-positive the moment we stop subsidising it and match dark-store capacity to night demand density.
  </p>
</div>

<div class="kpi-row">
  <div class="kpi neg"><div class="lbl">Status Quo (8 Wks)</div><div class="val">−₹6.32 L</div><div class="sub">−₹21.52/order · −₹41.0 L/yr</div></div>
  <div class="kpi pos"><div class="lbl">Variable CM / Order</div><div class="val">+₹48.71</div><div class="sub">+₹61.99 at ₹25 fee (blended ₹37.26 FD)</div></div>
  <div class="kpi"><div class="lbl">W16 Free-Deliv Lift</div><div class="val">−0.03%</div><div class="sub">Down from +36.6% in W9 (p = 0.994)</div></div>
  <div class="kpi pos"><div class="lbl">Target Annualised CM</div><div class="val">+₹9.6L–₹22L</div><div class="sub">BLR+MUM (+₹9.6L) · +2 Hubs (+₹22.0L)</div></div>
</div>

<h3>Three Pieces of Evidence</h3>
<ul>
  <li><b>1. Unit economics break on fixed-cost density, not demand quality.</b> Every night order earns <b>+₹61.99 variable CM at ₹25 fee</b> (₹126.99 net rev − ₹58 rider − ₹7 packaging) before fixed dark-store cost (₹2,300/store-night). Breakeven is <b>37.1 orders/store-night at ₹25 fee</b> (61.7 at ₹0 fee!). Bengaluru (<b>45.0</b>) and Mumbai (<b>40.1</b>) clear that bar easily and already earn <b>+₹10.58</b> and <b>+₹4.31/order</b> under control pricing. Hyderabad (<b>22.6</b>) and Gurugram (<b>23.4</b>) sit at only 62% of breakeven, driving <b>84% of total night losses (−₹5.29L of −₹6.32L)</b>.</li>
  <li><b>2. The free-delivery waiver’s lift was temporary novelty — it hit zero by Week 16.</b> Pooled over W9–W16, free delivery lifted night orders/user by <b>+14.85%</b> (0.7467 vs 0.6501, p &lt; 10⁻¹⁰). Week by week, however, the lift decayed at <b>−4.26 pp/week</b> (R² = 0.814, p = 0.0022): from <b>+36.6% in W9</b> to <b>+7.5% in W15 (p = 0.062)</b> and <b>−0.03% in W16 (p = 0.994)</b>. Free delivery costs <b>−₹24.73/order in direct margin</b> (total CM/user <b>−₹19.17</b> lower) with no lasting volume gain.</li>
  <li><b>3. There is no daytime habit halo.</b> Growth argued nights build daytime habits. While <b>85.72%</b> of night buyers placed ≥2 night orders (strong night-only retention!), daytime ordering did <b>not</b> rise: observational DiD for night buyers vs non-buyers is <b>−0.053 orders/user</b> (p = 0.089); OLS controlling for baseline frequency and city is <b>−0.033</b> (p = 0.238); and the causal ITT DiD (free delivery vs control on daytime orders) is <b>+0.039</b> (95% CI [−0.011, +0.089], p = 0.125 — not significant).</li>
</ul>

<h3>Annualised P&amp;L Counterfactuals (Full Fixed Costs Included)</h3>
<table>
  <thead><tr><th>Network Scope</th><th>Pricing Policy</th><th>8-Wk Orders</th><th>Orders / Store-Night</th><th>8-Wk CM</th><th>Annualised CM</th></tr></thead>
  <tbody>{table_rows(scen_rows)}</tbody>
</table>

<h3>Key Risks &amp; Mitigations</h3>
<ul>
  <li><b>Churn spike after removing free delivery:</b> W16 shows zero gap between ₹0 and ₹25 groups, but a price re-introduction on habitual users can trigger short-term pushback. <i>Mitigation:</i> Grandfather a 2-week grace promo (e.g., free delivery above ₹599 cart) to lift AOV while transitioning cleanly to ₹25 flat fee.</li>
  <li><b>Hub-consolidation SLA &amp; demand loss (Hyderabad/Gurugram):</b> Cutting 4→1 night store raises delivery radius and could degrade the 15-min SLA (currently 12.51m avg, 80.3% on-time) or lose orders. <i>Mitigation:</i> Break-even retention for 1 hub/city is only <b>40%</b> of current orders; pilot 1 hub per city for 4 weeks with a 20-min SLA guardrail before permanently closing the other 3.</li>
  <li><b>SUTVA / fixed-cost spillover &amp; higher night refund rate:</b> Free-delivery demand slightly diluted fixed store costs for control users during the test; in Bengaluru/Mumbai, steady-state volume clears breakeven even under a conservative 2× control scenario (<b>+₹4.13L/yr</b>). Monitor night refund rate (<b>2.72%</b> vs day 1.81%) and order quality as SLA tightens.</li>
</ul>
<div class="foot">Bottom line: CFO is right that free-delivery nights in low-density cities burn cash (−₹41L/yr run rate). Growth is right that night demand is sticky (85.7% repeat) in dense metros. Repricing to ₹25 and right-sizing HYD/GUR converts a ₹41L/yr drag into a +₹10L to +₹22L/yr profit engine.</div>

<!-- ==================== PAGE 2: M1 DATA QUALITY ==================== -->
<div class="page-break"></div>
<h2>M1. Data Quality Audit &amp; Cleaning Reconciliation</h2>
<p>Raw orders (<code>orders.csv</code>) contain <b>340,249 rows</b> across 16 weeks (3 Aug – 22 Nov 2026 IST). Five planted data quality issues — plus two subtle analytical traps — distort naive metrics severely if missed:</p>

<table>
  <thead><tr><th>Issue</th><th>Rows Affected</th><th>Before</th><th>After</th><th>Fix Applied &amp; Why It Matters</th></tr></thead>
  <tbody>
    <tr><td><b>1. Duplicate <code>order_id</code>s</b></td><td><b>3,702</b> removed</td><td>340,249 raw rows</td><td>336,547 unique IDs</td><td>Deduplicated by <code>order_id</code> <i>after</i> city &amp; IST normalisation. Naive <code>drop_duplicates()</code> catches only <b>1,133</b> exact copies and misses <b>2,569</b> cross-system/spelling duplicates (1,547 <code>app</code>+<code>legacy_pos</code>). Status breakdown: 3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED (incl. 17 test dupes).</td></tr>
    <tr><td><b>2. Mixed UTC &amp; IST timestamps</b></td><td><b>102,224</b> raw UTC rows</td><td><code>legacy_pos</code> in UTC (<code>...Z</code>); <code>app</code> in IST</td><td>All timestamps in IST (<code>Asia/Kolkata</code>)</td><td>Detected 100% alignment: <code>legacy_pos</code> = UTC (+5:30 offset), <code>app</code> = IST. Without conversion, <b>8,835</b> real night orders shift to day, <b>3,329</b> morning orders shift to night (4,377 land in impossible 04:00–06:00 closed hours!), and 171 cross the launch date boundary.</td></tr>
    <tr><td><b>3. City spelling / case / whitespace</b></td><td><b>102,359</b> raw rows</td><td>13 variants across 4 cities</td><td>4 canonical names (0 unmapped)</td><td>Applied <code>strip().lower()</code> + alias map. Caught <b>20,665 rows with trailing spaces</b> (<code>'bengaluru '</code>, <code>'hyderabad '</code>). Verified 0 mismatches vs <code>stores.csv</code> and <code>customers.csv</code>.</td></tr>
    <tr><td><b>4. Refunds as negative rows</b></td><td><b>10,128</b> raw (<b>10,005</b> unique)</td><td>Separate rows with <code>-R</code> suffix &amp; negative GMV</td><td>Linked 1:1 via <code>base_order_id</code></td><td>All 10,005 unique refund rows match a unique real <code>DELIVERED</code> order (0 orphans, 0 test refunds, refund ratio 20–100%, mean 60%). <b>Hidden trap:</b> every refund is stamped <b>exactly +360 min (+6h)</b> after its order — pushing 4,303 across night/day and 33 across launch!</td></tr>
    <tr><td><b>5. Test orders (QA)</b></td><td><b>917</b> raw (<b>900</b> unique)</td><td>886 DELIVERED + 31 CANCELLED</td><td>0 test orders</td><td>100% overlap: <code>is_test=True</code> ↔ <code>order_id</code> starts with <code>T</code> ↔ <code>customer_id='C_TEST_QA'</code> ↔ <code>gmv=₹1.00</code>. Unique: 870 DELIVERED, 30 CANCELLED.</td></tr>
    <tr><td><b>6. Cancelled orders</b></td><td><b>8,793</b> raw (<b>8,661</b> unique real)</td><td>Included in raw export</td><td>Excluded from delivered metrics</td><td>Retained in <code>orders_all_clean</code> for experiment cancellation-rate guardrails (Night: 4.24% FD vs 3.93% Ctrl, p = 0.177).</td></tr>
  </tbody>
</table>

<div class="two-col">
  <div class="card">
    <h3 style="margin-top:0;">City Variant Mapping (All 13 Raw Values)</h3>
    <table style="font-size:7.4pt;margin-bottom:0;">
      <thead><tr><th>Canonical</th><th>Raw Value (repr)</th><th>Raw Rows</th><th>Status</th></tr></thead>
      <tbody>{table_rows(spell_rows)}</tbody>
    </table>
  </div>
  <div class="card">
    <h3 style="margin-top:0;">Naive vs Cleaned Metric Distortion</h3>
    <table style="font-size:7.6pt;">
      <thead><tr><th>Metric</th><th>Naive</th><th>Cleaned</th><th>Error</th></tr></thead>
      <tbody>
        <tr><td>All delivered orders (16w)</td><td>{nv['naive_all_delivered']:,}</td><td>{nv['clean_all_delivered']:,}</td><td>+{nv['naive_all_delivered']-nv['clean_all_delivered']:,}</td></tr>
        <tr><td>Duplicates removed</td><td>{nv['naive_exact_dups']:,}</td><td>{nv['true_order_id_dups']:,}</td><td>−{nv['true_order_id_dups']-nv['naive_exact_dups']:,} missed</td></tr>
        <tr><td>Night orders (since launch)</td><td>{nv['naive_night_orders']:,}</td><td>{nv['clean_night_orders']:,}</td><td>{100*(nv['naive_night_orders']-nv['clean_night_orders'])/nv['clean_night_orders']:+.1f}%</td></tr>
        <tr><td>Night AOV (since launch)</td><td>{inr(nv['naive_night_aov'])}</td><td>{inr(nv['clean_night_aov'])}</td><td>+{inr(nv['naive_night_aov']-nv['clean_night_aov'])}</td></tr>
        <tr><td>Night GMV refund rate</td><td>{nv['naive_night_refund_rate_pct']:.2f}%</td><td>{nv['clean_night_refund_rate_pct']:.2f}%</td><td>+{nv['naive_night_refund_rate_pct']-nv['clean_night_refund_rate_pct']:.2f} pp</td></tr>
      </tbody>
    </table>
    <p class="small-note" style="font-size:7.5pt;color:#475569;margin-top:6px;">
      <b>Reconciliation:</b> 340,249 raw → −3,702 dupes = 336,547 unique → −10,005 refunds = 326,542 → −900 test = 325,642 → −8,661 cancelled = <b>316,981 clean delivered</b> (143,255 pre-launch + 144,383 day + 29,343 night).
    </p>
    <p class="small-note" style="font-size:7.5pt;color:#475569;">
      <b>Store-nights audit:</b> 16 night-enabled stores × 56 nights = <b>896 store-nights</b>. Zero-order store-nights = <b>0</b> (min 10, median 31, max 66). Total fixed cost = <b>₹20,60,800.00</b>.
    </p>
  </div>
</div>

<!-- ==================== PAGE 3: M2 UNIT ECONOMICS ==================== -->
<div class="page-break"></div>
<h2>M2. Unit Economics — Contribution Margin Build-Up</h2>
<p>Formula from <code>cost_sheet.json</code> &amp; <code>cost_rider_by_hour.csv</code>: <b>Net Revenue</b> = 22% × (GMV − Discount) + Delivery Fee. <b>CM</b> = Net Revenue − Rider Cost − Packaging (₹7) − Night Store Fixed Cost (₹2,300/store-night allocated over that store-night’s orders). Note: <i>sensitivity</i> deducts refund gross margin (22% of refunded GMV) or full refunded GMV.</p>

<h3>Contribution Margin by Hour Band (Since Launch, W9–W16)</h3>
<table>
  <thead><tr><th>Hour Band (IST)</th><th>Orders</th><th>AOV</th><th>Disc.</th><th>Fee</th><th>Net Rev</th><th>Rider</th><th>Pkg</th><th>Store Fixed</th><th>Var CM</th><th>Total CM</th><th>On-Time</th><th>Refund%</th></tr></thead>
  <tbody>{table_rows(band_rows)}</tbody>
</table>
<p style="font-size:8pt;color:#475569;"><b>Refund Sensitivity (Night vs Day):</b> Primary CM/order = <b>−₹21.52</b> vs +₹97.17 · Net of refund GM (22%) = <b>−₹24.36</b> vs +₹94.88 · Full refund cash loss = <b>−₹34.44</b> vs +₹86.76. <b>SLA Asymmetry Alert:</b> Night on-time (80.31%) only beats Day (66.58%) because the promised SLA is <b>15 min vs 10 min</b>. Apples-to-apples at 10 min, Night is <b>28.35%</b> on-time vs Day <b>66.58%</b> (mean 12.51m vs 9.12m).</p>

<h3>Night Unit Economics by City × Experiment Group (The Profit Unlock)</h3>
{svg_city_cm_chart()}
<table>
  <thead><tr><th>City</th><th>Experiment Group</th><th>Night Orders</th><th>AOV</th><th>Net Rev</th><th>Var CM / Ord</th><th>Total CM / Ord</th><th>8-Wk Total CM</th></tr></thead>
  <tbody>{table_rows(ce_rows)}</tbody>
</table>

<div class="callout">
  <b>Key Diagnostic:</b> Variable CM per night order is nearly identical across all 4 cities (<b>₹61.08–₹63.28 at ₹25 fee</b>; <b>₹36.47–₹38.37 at ₹0 fee</b>).
  What separates profit from loss is <b>store-night density</b>: breakeven is <b>37.1 orders/store-night at ₹25 fee</b> (vs <b>61.7 at ₹0 fee</b>).
  Bengaluru (45.0/night) and Mumbai (40.1/night) already beat breakeven at ₹25 fee; Hyderabad (22.6/night) and Gurugram (23.4/night) would need +36% higher AOV (₹640–₹656) or 4→1 store consolidation to break even.
</div>

<!-- ==================== PAGE 4: M4 EXPERIMENT READOUT ==================== -->
<div class="page-break"></div>
<h2>M4. Experiment Readout — Free Delivery vs Control (₹25 Fee)</h2>
<div class="kpi-row">
  <div class="kpi pos"><div class="lbl">SRM Check (50/50)</div><div class="val">PASS</div><div class="sub">21,098 vs 20,902 · p = 0.339</div></div>
  <div class="kpi pos"><div class="lbl">City &amp; A/A Balance</div><div class="val">PASS</div><div class="sub">City p = 0.493 · 7/7 A/A p &gt; 0.08</div></div>
  <div class="kpi" style="border-color:#F59E0B;"><div class="lbl">Signup Date Check</div><div class="val" style="color:#B45309;">FLAG</div><div class="sub">+2.95d diff (p = 0.0088); CUPED OK</div></div>
  <div class="kpi neg"><div class="lbl">W16 Novelty Lift</div><div class="val">−0.03%</div><div class="sub">Decayed from +36.6% (p = 0.994)</div></div>
</div>

<p><b>Randomisation &amp; Robustness:</b> All 42,000 customers were assigned on 28 Sep 2026 with perfect compliance (100% of <code>free_delivery</code> night orders paid ₹0; 100% of <code>control</code> night orders paid ₹25; daytime stayed ₹15 for both). SRM, city balance, and all 7 pre-launch A/A metrics pass. <code>signup_date</code> shows a minor +2.95-day imbalance (p = 0.0088); an OLS/CUPED check controlling for <code>signup_days</code>, <code>pre_orders</code>, and <code>city</code> yields <b>+{nv['cuped_ols_is_fd_coef']:.5f}</b> orders/user (SE = {nv['cuped_ols_is_fd_se']:.5f}, p = 1.52×10⁻¹⁰) — virtually identical to the unadjusted +0.09658, confirming zero bias from tenure.</p>

<h3>Novelty Effect Check: Week-by-Week Night Orders / User Lift (W9–W16)</h3>
{svg_novelty_chart()}
<table>
  <thead><tr><th>Week</th><th>FD Orders</th><th>Ctrl Orders</th><th>FD / User</th><th>Ctrl / User</th><th>Rel. Lift</th><th>p-value</th><th>Var CM/User Δ</th><th>All CM/Ord</th></tr></thead>
  <tbody>{table_rows(wexp_rows)}</tbody>
</table>

<h3>Complete ITT, Order-Level &amp; Guardrail Treatment Effects (Pooled W9–W16)</h3>
<table style="font-size:7.35pt;">
  <thead><tr><th>Scope</th><th>Metric</th><th>Free Deliv</th><th>Control</th><th>Abs Δ</th><th>95% CI</th><th>Rel. Lift</th><th>p-value</th></tr></thead>
  <tbody>{table_rows(exp_rows)}</tbody>
</table>
<p style="font-size:7.9pt;color:#475569;"><b>Methodological Caveat (Walkthrough):</b> Because treatment was randomised at the <i>user</i> level while 16 dark stores &amp; riders are shared, <b>SUTVA is slightly violated</b>: incremental orders from <code>free_delivery</code> dilute fixed store costs per order, slightly flattering <code>control</code>'s per-order total CM during the test. All strategic P&amp;L counterfactuals (Page 1) therefore recompute full ₹2,300/store-night fixed costs directly rather than multiplying per-order averages.</p>

<!-- ==================== PAGE 5: M3 THE 12 QUESTIONS ==================== -->
<div class="page-break"></div>
<h2>M3. The 12 Business Questions — Verified Answer Table</h2>
<p>All answers computed via SQLite (<code>data/cleaned/zippto.db</code>) on cleaned, delivered orders (<code>orders_clean</code>; raw audit queries on <code>raw_orders</code>). Night = 00:00–04:00 IST. Since launch = on or after 28 Sep 2026, 00:00 IST.</p>
<table style="font-size:7.9pt;">
  <thead><tr><th>#</th><th>Business Question</th><th>Verified Answer</th><th>SQL Query ID</th></tr></thead>
  <tbody>{table_rows(q_rows)}</tbody>
</table>
<h3>Reproducible SQL Queries (<code>sql/business_questions.sql</code>)</h3>
<pre>{html_mod.escape(sql_text)}</pre>

<!-- ==================== PAGE 6: BONUS + M7 AI JUDGMENT ==================== -->
<div class="page-break"></div>
<h2>Bonus Analyses: Habit Halo &amp; 4-Week Night Demand Forecast</h2>
<div class="two-col">
  <div class="card">
    <h3 style="margin-top:0;">Bonus 1: Do Night Users Order More During the Day?</h3>
    <p style="font-size:8.2pt;"><b>Verdict: No.</b> Heavy night users (4+ orders) ordered slightly <i>fewer</i> daytime orders post-launch (3.466 → 3.434, −0.9%). Three complementary tests reject the daytime habit hypothesis:</p>
    <ul style="font-size:8.1pt;">
      <li><b>Observational DiD:</b> {an['bonus_halo']['obs_did_diff']:+.4f} orders/user (p = {an['bonus_halo']['obs_did_p']:.3f})</li>
      <li><b>OLS (ctrl pre-orders + city):</b> {an['bonus_halo']['ols_night_buyer_coef']:+.4f} orders/user (p = {an['bonus_halo']['ols_night_buyer_p']:.3f})</li>
      <li><b>Causal ITT DiD (FD vs Ctrl):</b> {an['bonus_halo']['causal_itt_day_did']['abs_diff']:+.4f} (95% CI [{an['bonus_halo']['causal_itt_day_did']['ci_95_low']:+.3f}, {an['bonus_halo']['causal_itt_day_did']['ci_95_high']:+.3f}], p = {an['bonus_halo']['causal_itt_day_did']['p_value']:.3f})</li>
    </ul>
    <table style="font-size:7.3pt;">
      <thead><tr><th>Night Bucket</th><th>Users</th><th>Pre Day</th><th>Post Day</th><th>Δ</th><th>%Δ</th></tr></thead>
      <tbody>{table_rows(halo_rows)}</tbody>
    </table>
  </div>
  <div class="card">
    <h3 style="margin-top:0;">Bonus 2: 4-Week Night Forecast (W17–W20)</h3>
    <p style="font-size:8.2pt;">Daily OLS with linear trend + Day-of-Week seasonality fit on steady-state W11–W16 (residual SD = {an['bonus_forecast']['model_ss_resid_sd']:.1f} orders/day; DoW variance is mild: Thu 0.97× to Wed 1.03×).</p>
    {svg_forecast_chart()}
    <ul style="font-size:8pt;margin-bottom:0;">
      <li><b>W17–W20 Steady-State Total:</b> <b>{an['bonus_forecast']['model_ss_4w_total']:,.0f} orders</b> (trend {an['bonus_forecast']['model_ss_daily_trend']:+.2f}/day)</li>
      <li><b>Full W9–W16 Trend Total:</b> {an['bonus_forecast']['model_all_4w_total']:,.0f} orders (trend {an['bonus_forecast']['model_all_daily_trend']:+.2f}/day)</li>
      <li><b>Backtest (Train W9–W14 → Test W15–W16):</b> Daily MAPE = <b>{an['bonus_forecast']['backtest_daily_mape_pct']:.2f}%</b>, RMSE = {an['bonus_forecast']['backtest_rmse']:.1f}/day (predicted {an['bonus_forecast']['backtest_pred_2w']:,.0f} vs actual {an['bonus_forecast']['backtest_actual_2w']:,}).</li>
    </ul>
  </div>
</div>

<h2>M7. AI Judgment — Where AI Helped, How I Checked It, &amp; Where It Was Wrong</h2>
<p>AI accelerated boilerplate, verification scripts, interactive dashboard scaffolding, and exhaustive statistical testing — but every critical join, edge case, and analytical interpretation required explicit human/assertion-driven verification.</p>
<table>
  <thead><tr><th>Dimension</th><th>Specific Examples from This Project</th></tr></thead>
  <tbody>
    <tr><td><b>Where AI Helped</b></td><td>Rapidly generated raw-schema profiling scripts, SQLite ETL + 12 reproducible SQL queries, Welch/CUPED/SRM/DiD statistical tests with CIs, vector SVG charts, and the 5-tab interactive Streamlit dashboard (including a deterministic local “Ask the Data” chat with zero API-key dependency).</td></tr>
    <tr><td><b>How I Checked It</b></td><td>Built hard assertions inside <code>build_pipeline.py</code>: (1) 0 unmapped city strings and 0 mismatches against <code>stores.csv</code>/<code>customers.csv</code>; (2) 0 conflicting business columns across duplicate <code>order_id</code> pairs after city &amp; IST normalisation; (3) exact conservation of fixed night store cost (sum of allocated per-order costs == ₹20,60,800.00); (4) SQLite vs Pandas cross-verification for key KPIs; (5) W15–W16 holdout backtest for the forecast (4.61% MAPE).</td></tr>
    <tr><td><b>Concrete Places AI Was Wrong (Caught &amp; Fixed!)</b></td><td>
      <b>1. Trailing whitespace in city names:</b> First-pass AI city map missed <code>'bengaluru '</code> and <code>'hyderabad '</code>, leaving <b>20,665 rows unmapped</b> and creating 429 phantom duplicate conflicts. Fixed with <code>strip().lower()</code> + assertion.<br>
      <b>2. Wrong refund suffix assumption:</b> First audit script assumed refund IDs ended in <code>_R</code> (underscore) instead of <code>-R</code> (hyphen), silently returning <b>0 matched refunds</b> and <code>NaN</code> ratios. Caught by printing raw samples and checking suffix counts.<br>
      <b>3. Unindexed SQLite LEFT JOIN plan:</b> First Q12 SQL query hung &gt;2 min on a nested-loop scan (42k × 29k). Fixed by pre-aggregating <code>orders_clean</code> in a CTE and indexing <code>experiment_assignment(customer_id)</code>.<br>
      <b>4. Analytical blind spots avoided:</b> Left to default summaries, automated analyses highlight pooled <code>+14.85%</code> lift and <code>80.31%</code> night on-time % — missing that W16 lift decayed to <b>−0.03%</b> and that the 15m night SLA makes night deliveries look “on-time” despite being <b>3.39 min slower</b> than day.
    </td></tr>
  </tbody>
</table>

<div class="foot">Zippto Night Owl Analytics · Full code, SQL queries, cleaned parquet, and Streamlit dashboard available in the accompanying GitHub repository.</div>
</body>
</html>
"""

html_path = REP / "zippto_night_owl_report.html"
html_path.write_text(html_doc, encoding="utf-8")
print(f"Wrote {html_path} ({len(html_doc):,} bytes)")

# Standalone concise CFO Memo markdown
cfo_md = """# Zippto Night Owl — 1-Page CFO Decision Memo

**To:** CFO & VP Growth · **From:** Data Analytics · **Dataset:** 316,981 cleaned delivered orders (W1–W16; Launch W9–W16 = 28 Sep – 22 Nov 2026 IST)

## Decision
1. **End the free-delivery waiver immediately** and reinstate the **₹25 night delivery fee**.
2. **Keep Night Owl open in Bengaluru & Mumbai (8 stores); pause or consolidate Hyderabad & Gurugram (4 stores → 1 hub store each, or close).**

## 3 Pieces of Evidence
1. **Fixed-cost density, not demand quality, drives the loss.** Every night order earns **+₹61.99 variable CM at ₹25 fee** before dark-store cost (₹2,300/store-night). Breakeven is **37.1 orders/store-night at ₹25 fee** (61.7 at ₹0). Bengaluru (**45.0**, **+₹10.58/order**) and Mumbai (**40.1**, **+₹4.31/order**) are already profitable at ₹25. Hyderabad (**22.6**, **−₹38.24** at ₹25) and Gurugram (**23.4**, **−₹37.14** at ₹25) drive **84% of losses**.
2. **Free-delivery lift was pure novelty.** Pooled W9–W16 lift is **+14.85%** (p < 10⁻¹⁰), but week-by-week decay is **−4.26 pp/week** (R² = 0.814, p = 0.0022): **+36.6% in W9 → +7.5% in W15 (p = 0.062) → −0.03% in W16 (p = 0.994)**. Waiving ₹25 destroys **−₹24.73/order** in margin for zero lasting lift.
3. **No daytime habit halo.** Night repeat is strong (**85.72%** ≥2 orders), but daytime order frequency did **not** increase: observational DiD = **−0.053** (p = 0.089), OLS (controlling for baseline & city) = **−0.033** (p = 0.238), causal ITT DiD = **+0.039** (95% CI [−0.011, +0.089], p = 0.125).

## Annualised P&L Impact
- **Status Quo (16 stores, 50/50 FD):** −₹6.32 L / 8 wks (**−₹41.0 L / yr**)
- **100% Free Delivery (16 stores, steady state):** −₹9.68 L / 8 wks (**−₹62.9 L / yr**)
- **BLR + MUM only (8 stores, ₹25 fee):** **+₹1.48 L / 8 wks (+₹9.62 L / yr)** *(+₹4.13 L/yr conservative 2× control)*
- **BLR + MUM (8) + HYD/GUR 1 Hub each (10 stores, ₹25 fee, 70% retention):** **+₹3.39 L / 8 wks (+₹22.01 L / yr)**

## Risks & Mitigations
- **Churn on fee reinstatement:** W16 shows zero gap between ₹0 and ₹25 groups; add a 2-week transition promo (free delivery above ₹599 cart) to lift AOV and soften churn.
- **Hub SLA degradation (HYD/GUR):** Breakeven retention per hub is only **40%**; pilot 1 hub/city for 4 weeks with a 20-min SLA guardrail before closing the other 3 stores.
- **SUTVA / quality monitoring:** Track night refund rate (**2.72%** vs day 1.81%) and apples-to-apples delivery time (**12.51m** night vs 9.12m day).
"""
(REP / "CFO_MEMO.md").write_text(cfo_md, encoding="utf-8")
print("Wrote report/CFO_MEMO.md")
