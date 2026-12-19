# Follow-ups after profiling A

Freeze the first slow day at 8 based on A. Exclude Store only for F1–F3. F2 and F3 compare the same nine months. This teaching redesign groups F1–F5 together. B was previously viewed before revising F3 and adding F4–F5. Results demonstrate the procedure and cannot serve as fresh independent validation.

| ID | What half A showed | Question | Test on half B | Holds if | Kind | Chart |
|---|---|---|---|---|---|---|
| F1 | A depth-1 Gini split on delivery days picks 8 days: shipped orders are returned 8.1% below it and 40.9% at or above it | Is there a delivery cutoff where returns jump? | χ², 8+ days × return, shipped orders (cutoff frozen from half A) | V ≥ 0.10 and return-rate gap ≥ 10 points | cutoff | ret_day |
| F2 | Marketplace orders taking 8+ days, Jan–Sep: 0% (2024), 31% (2025), 93% (2026); Website stays under 4% | Did Marketplace delivery get slower? | χ², year (Jan–Sep 2025 vs 2026) × 8+ days, shipped Marketplace orders | Share rises ≥ 20 points | chi2 | slow_share |
| F3 | Return rate on shipped orders under 8 days, Jan–Sep: 8.3% in 2025 and 12.1% in 2026 | Did returns rise even on fast deliveries? | χ², year (Jan–Sep 2025 vs 2026) × return, shipped orders under 8 days | V ≥ 0.10, 2026 higher | chi2 | fast_returns |

| F4 | P6 highlights Marketplace. Its share of sales lost to returns rises from 4.9% to 22.2% | Did the Marketplace loss rate increase? | Customer bootstrap of Jan–Sep 2026 minus 2025 loss rate | Change > 0 | bootstrap | loss_yoy |
| F5 | P2 and P6 suggest both mix and within-channel changes | Does within exceed mix across all channels? | Customer bootstrap of within minus mix in Jan–Sep 2025–2026 | Difference > 0 | bootstrap | within_mix |
