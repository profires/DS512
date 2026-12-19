# Scenario 03: SMART objective before and after EDA, with an action timeline

## 1. Pre-EDA SMART (set before looking at the data)

Uses only the trigger: company totals the business already knows.

> By 31 March 2027, find which parts of net revenue (customers, orders per customer, average order, kept share) explain the 2026 fall from 4,332,182 to 3,827,400 THB (−11.7%), and propose at least one lever the business controls that recovers at least 168,000 THB a year (about one third of the decline) in 2027.

| | Pre-EDA |
|---|---|
| Specific | Explain the 2026 fall; find a controllable lever |
| Measurable | Main KPI is net revenue; ≥ 1 proposed lever worth ≥ 168K THB a year |
| Achievable | Evaluate one controllable action against the sales base |
| Relevant | Net revenue is the company's top-line problem |
| Time-bound | Analysis by Q1 2027; recovery over 2027 |

The one-third threshold was set before the analysis, not tuned to the result.

## 2. What the two samples tell us

P1–P8 started with the customer journey. The revised classroom design links A to F1–F5 using previously explored data. Half B supported P2, P3, P5, P6, P8, F1, F2 and F4 after Holm adjustment and the effect thresholds. Gross order value is measured before returns. The paired channel shift and delivery slowdown compare Jan–Sep 2025 with Jan–Sep 2026.

| Jan–Sep comparison | A | B | A+B |
|---|---:|---:|---:|
| Increase in return frequency, points | 17.4 | 14.7 | 16.1 |
| Increase in revenue lost to returns, points | 11.0 | 7.0 | 9.1 |
| Share of net decline attributed to kept share | 75.3% | 29.0% | 46.8% |

The customer bootstrap puts the A minus B difference in loss-rate changes at 4.0 points (95% interval −2.3 to 10.2). Both groups deteriorated. The mix of other drivers differs. The pooled log decomposition attributes ฿307,827 of ฿657,935 to kept share, the largest single component.

F4 narrowly passed (Holm p = 0.0498). The larger within-channel estimate in B (79%) does not establish a difference from mix (F5 Holm p = 0.4435). The delivery pilot follows P5, F1 and F2.

## 3. Post-EDA SMART objective

By 31 December 2027, Marketplace and Logistics aim to cut the share of Marketplace orders taking at least 8 days from 91.4% to at most 31.2%, targeting at least ฿168,000 in additional annual net revenue while keeping quarterly company gross margin at or above 41.9%.

| | Post-EDA |
|---|---|
| Specific | Marketplace and Logistics reduce deliveries taking at least eight days |
| Measurable | Reduce their share from 91.4% to at most 31.2% |
| Achievable | Pilot the 2025 benchmark in comparable areas |
| Relevant | Aim for ฿168,000 additional annual net revenue with gross margin ≥ 41.9% each quarter |
| Time-bound | Evaluate by 31 December 2027 |

Compare Jan–Sep 2027 with Jan–Sep 2026. Monitor the monthly Marketplace order return rate after the return window closes. In Jan–Sep 2026, 144 of 384 orders had a return (37.5%). Estimate annual impact by multiplying the difference in net revenue per randomized order by expected annual orders receiving faster service in qualifying areas. Report realized gains separately.

Measure gross margin as gross profit divided by net revenue. In each pilot arm subtract shipping and return handling costs not already charged from gross profit and divide by all orders. Collect these costs during the pilot. The ฿168K revenue objective is tracked separately from order return frequency.

### Delivery target and business test

By 31 December 2027, aim to bring Marketplace deliveries taking at least eight days from 91.4% to 31.2%, the Jan–Sep 2025 share. Track comparable months and test faster delivery against ordinary service. Across both shipping channels on B, 43/522 fast orders and 104/250 slow orders had a return. The estimated gap is 33.4 points (customer bootstrap 95% interval 27.3 to 39.4).

For the revenue scenario use only Marketplace, A+B, Jan–Sep 2026. Returned value divided by gross sales was ฿1,144.75 / ฿131,362.50 = 0.87% for 33 fast orders and ฿384,428.20 / ฿1,781,204.50 = 21.58% for 351 slow orders. The gap was 20.71 percentage points. The small fast group and differences in sellers, items and areas limit inference.

We reserved Q4 2026 for DS514 model testing, so we compare January–September deliveries across years. The revenue target covers the full year.

| Step | Calculation |
|---|---:|
| Share of slow orders to shift | 1 − (79/253) ÷ (351/384) ≈ 65.8% |
| Slow Marketplace share of store sales | 1,781,204.50 ÷ 3,204,929.67 ≈ 55.6% |
| Annual sales shifted (THB) | 4,371,674.47 × 55.6% × 65.8% ≈ 1,599,655 |
| Annual gain at full closure (THB) | 1,599,655 × (21.58% − 0.87%) ≈ 331,305 |
| Required share of gap closed | 168,000 ÷ 331,305 ≈ 50.71% |

This assumes the first nine months represent annual sales mix and return losses, and shifted orders match the average slow order value. Different Q4 patterns could change the estimate. Calculations use unrounded inputs.

| Realized share of the gap | Annual net revenue scenario |
|---:|---:|
| 0% | ฿0 |
| 25% | ฿82,826 |
| 50% | ฿165,653 |
| 51% | ฿168,966 |
| 75% | ฿248,479 |
| 100% | ฿331,305 |

฿168,000 / ฿331,305 = 50.71% of the gap, or 51% in whole percentage steps. The full-gap estimate varies from ฿256,817 on B to ฿409,849 on A. The pilot determines the actual payoff.

## 4. Action plan

| Phase | When | Action | Owner | Done when |
|---|---|---|---|---|
| 1. Diagnose | Q1 2027 | Split Marketplace delivery time into seller handling, pickup and transit, by region and seller | Marketplace ops | The top 2–3 delay sources are named |
| 2. Pilot | Q1–Q2 2027 | Randomly assign only Marketplace orders within each area to faster or usual service | Logistics | Compare mature returns, net revenue and profit per order |
| 3. Roll out | Q3–Q4 2027 | Expand only in areas with fewer returns per order and higher profit per order after costs | Marketplace and Logistics | 8+ day share ≤ 31.2% |
| 4. Monitor | Monthly and quarterly | Track the metrics below; apply the decision rules | Analytics | Quarterly review |

```mermaid
gantt
    title Marketplace delivery lever, 2027
    dateFormat YYYY-MM-DD
    axisFormat %b %Y
    section Analysis
    Pre-EDA SMART and EDA (done)        :done, a1, 2026-12-01, 2026-12-31
    Diagnose delay sources              :a2, 2027-01-01, 2027-03-31
    section Pilot
    Pilot vs control                     :p1, 2027-02-15, 2027-06-30
    Go or no-go review                   :milestone, m1, 2027-06-30, 0d
    section Roll out
    Seller SLA and carrier changes       :r1, 2027-07-01, 2027-12-31
    Delivery date at checkout            :r2, 2027-07-01, 2027-09-30
    DS514 return-risk follow-up          :r3, 2027-09-01, 2027-12-31
    section Monitor
    Monthly delivery and return metrics  :k1, 2027-01-01, 2027-12-31
    Target check (8+ day share ≤ 31.2%)    :milestone, m2, 2027-12-31, 0d
```

### Metrics and decision rules

Track the 8+ day share and return rate monthly. Review kept share, annualized net revenue and gross margin quarterly. Keep quarterly company gross margin at or above 41.9%.

### Decision rules

- B determines each verdict. P1, P4, P7 and F3 remain inconclusive.
- Keep controls in each area. Pause expansion and review costs if quarterly company gross margin falls below 41.9%.
- Expand only where returns fall and profit per order rises versus control. Investigate other causes if faster service does not reduce returns.
