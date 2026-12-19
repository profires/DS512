# Revised teaching design for B

This exercise reuses previously reviewed data. Freeze these rules for the rerun.

Use two-sided tests. The null is no rank association (Spearman), equal group distributions (Kruskal–Wallis), equal marginal channel shares (Stuart–Maxwell), or independence (χ²). Require Holm-adjusted p < .05 across all P and F questions plus the threshold below. Rank tests address ordered, skewed or tied measurements. Normality alone does not select a test.

| ID | Measurement and method | Minimum effect |
|---|---|---|
| P1 | Observed orders per active customer by acquisition, Kruskal–Wallis | η²H ≥ .01 |
| P2 | Main channel for customers active in both Jan–Sep 2025 and 2026, Stuart–Maxwell | absolute shift ≥ 10 points |
| P3 | Discount and units per order, Spearman | ρ ≥ .10 |
| P4 | Gross order value before returns by channel, Kruskal–Wallis | η²H ≥ .01 |
| P5 | Shipped delivery days and any return, Spearman | ρ ≥ .10 |
| P6 | Sales channel and order return, χ² | V ≥ .10 |
| P7 | Category and line return, χ² | V ≥ .10 |
| P8 | Discount and gross profit per ordered unit, Spearman | ρ ≤ −.10 |

Follow-up thresholds are in EDA_FOLLOWUPS.md. P2 breaks ties by the latest order among tied channels. The 2024 baseline is descriptive context for P2 and F2. Profit per order is a separate descriptive comparison. P1 has unequal exposure time. Associations cannot establish causal effects or equivalence. Repeated customers and lines make ordinary p-values approximate.

## Resolving disagreement

B determines the verdict. A finding that misses either criterion stays inconclusive even if pooled results look strong. Compare direction, absolute change and uncertainty. Investigate opposite directions by year and channel. Never redraw the split. A+B estimates historical magnitude only. Compare the log contributions with the direct gross-sales and returned-value accounting identity.

Resample customers with all their orders 10,000 times within each half, independently, seed 2026. Report percentile 95% intervals for changes in order return rate, revenue loss rate, Marketplace delay share and the shipped return gap. Compare A minus B directly. These are descriptive intervals without multiplicity adjustment. Repeat the full Holm family on B excluding orders above the pooled development gross-value Q3 + 3 IQR fence. This raw-scale stress test is separate from cleaning flags.

Size the Marketplace scenario only if F1 and F2 hold. Use pooled Jan–Sep shipped loss rates and Marketplace mix. Show 25%, 50%, 75% and 100% gap realization, with no effect as the pilot null. The estimates assume stable mix, proportional sales exposure and comparable orders. Measure incremental profit net of intervention costs in a controlled pilot.

## F4 and F5 in the 13-test Holm family

Use January–September in 2025 and 2026. Loss rate r is returned value / gross sales. F4 tests the Marketplace change in r. Order return rate is supplementary. F5 tests within minus mix across all channels. With gross sales weights w, within sums mean(w) × change(r), mix sums mean(r) × change(w). Means give each year equal weight.

Sample customers active in either period with replacement, retaining both years and all their orders, 10,000 draws per half, seed 2026. Report effects in percentage points and unadjusted 95% percentile intervals. For each null of zero, use a centered two-sided bootstrap p = (1 + count(abs(draw – estimate) ≥ abs(estimate))) / 10001. Require a positive estimate and Holm p < .05. No separate minimum practical effect is specified for F4 or F5.
