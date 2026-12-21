# Zippto Night Owl — 1-Page CFO Decision Memo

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
