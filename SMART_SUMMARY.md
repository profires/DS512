# Scenario 03: SMART objective before and after EDA, with an action timeline

## 1. Pre-EDA SMART (set before looking at the data)

Uses only the trigger: company totals the business already knows.

> By 31 March 2027, find which parts of net revenue (customers, orders per customer, average order, kept share) explain the 2026 fall from 4,332,182 to 3,827,400 THB (−11.7%), and propose at least one lever the business controls that recovers at least a third of that loss (≈ 168,000 THB a year) in 2027.

| | Pre-EDA |
|---|---|
| Specific | Explain the 2026 fall; find a controllable lever |
| Measurable | Main KPI is net revenue; ≥ 1 confirmed lever worth ≥ 168K THB a year |
| Achievable | A third, not all: margin held near 42%, so this is not a crisis |
| Relevant | Net revenue is the company's top-line problem |
| Time-bound | Analysis by Q1 2027; recovery over 2027 |

The one-third threshold was set before the analysis, not tuned to the result.

## 2. What the two samples tell us

P1–P8 started with the customer journey. Half A suggested F1–F3. Half B supported P2, P3, P5, P6, P8, F1 and F2 after Holm adjustment and the effect thresholds. Gross order value is measured before returns. The paired channel shift and delivery slowdown compare Jan–Sep 2025 with Jan–Sep 2026.

| Jan–Sep comparison | A | B | A+B |
|---|---:|---:|---:|
| Increase in return frequency, points | 17.4 | 14.7 | 16.1 |
| Increase in revenue lost to returns, points | 11.0 | 7.0 | 9.1 |
| Share of net decline attributed to kept share | 75.3% | 29.0% | 46.8% |

The customer bootstrap puts the A minus B difference in loss-rate changes at 4.0 points (95% interval −2.3 to 10.2). Both groups deteriorated. The mix of other drivers differs. The pooled log decomposition attributes ฿307,827 of ฿657,935 to kept share, the largest single component.

## 3. Final SMART objective

By 31 December 2027, Marketplace and Logistics aim to reduce the Marketplace order return rate by at least **20% relative**, from **37.5% to 30.0% or lower**. Keep quarterly company gross margin at or above **41.9%**, the rounded 2026 company baseline. Expand only on routes where profit per order after costs beats the control.

Compare January–September 2027 with the same months in 2026 after the return window closes. Count orders with at least one unit returned divided by all Marketplace orders. The baseline was 144/384. The proposed reduction is 7.5 percentage points. The comparable 2025 rate was 46/253 (18.2%). The pilot must establish feasibility.

Measure gross margin as gross profit divided by net revenue. In each pilot arm subtract shipping and return handling costs not already charged from gross profit and divide by all orders. Collect these costs during the pilot. The ฿168K revenue objective is tracked separately from order return frequency.

### Delivery target and business test

By 31 December 2027, aim to bring Marketplace deliveries taking at least eight days from 91.4% to 31.2%, the Jan–Sep 2025 share. Track comparable months and test faster delivery against ordinary service. On B, 43/522 fast orders and 104/250 slow orders had a return. The estimated gap is 33.4 points (customer bootstrap 95% interval 27.3 to 39.4).

For annual sizing, multiply 2026 gross sales by the slow Marketplace share of gross sales, the loss-rate gap across shipped orders, and the proportional reduction in slow orders. Pooled Jan–Sep 2026 estimates assume stable mix and proportional spending. Website orders contribute to the fast comparison. Seller, product or regional differences may explain part of the gap.

| Realized share of the gap | Annual net revenue scenario |
|---:|---:|
| 0% | ฿0 |
| 25% | ฿77,150 |
| 50% | ฿154,300 |
| 75% | ฿231,451 |
| 100% | ฿308,601 |

About 55% of the gap would need to be realized to meet the original business objective. Full-gap scenarios vary from ฿239,407 on B to ฿374,221 on A. These are sensitivity comparisons. The pilot determines the actual payoff.

## 4. Action plan

| Phase | When | Action | Owner | Done when |
|---|---|---|---|---|
| 1. Diagnose | Q1 2027 | Split Marketplace delivery time into seller handling, pickup and transit, by region and seller | Marketplace ops | The top 2–3 delay sources are named |
| 2. Pilot | Q1–Q2 2027 | Faster carrier or seller SLA in one region or seller group, with a control group | Logistics | Estimate incremental profit versus control |
| 3. Roll out | Q3–Q4 2027 | Seller SLA, carrier changes on slow routes, realistic delivery date at checkout, DS514 return-risk flag | Ops, Product, CRM | 8+ day share ≤ 31.2% |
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
- Investigate if delivery improves without a clear decline in returns.
- Expand only when incremental profit covers the extra cost. Keep a control group and monitor effects by route.
