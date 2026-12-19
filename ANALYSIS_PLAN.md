# Scenario 03 • DS512/513 analysis plan

## 1. Define the question before exploring
Annual net revenue fell from ฿4.33m to ฿3.83m. By March 2027 identify a controllable opportunity worth at least ฿168,000 per year (about a third of the decline). Define net sales as active customers × orders per active customer × mean value before returns × share of sales kept. Track gross margin separately.

Read the schema and grain in DATA_DICTIONARY_DETAILED.md. Write P1–P8 in EDA_QUESTIONS.md from the customer journey and the four KPI branches. Keep these business questions separate from the choice of statistical method.

## 2. Profile quality and split
Use the existing cleaning notebook and data/clean/ only. Fixed checks cover keys, duplicates, ranges, consistent order fields, return windows and totals. Preserve original flags and the customer split (seed 2026). Reserve orders dated from October 2026 onward for DS514. Full-year company aggregates are given business context. They cannot determine a cutoff or select features.

## 3. Explore A
Run `python s03_eda.py explore`. Start with distributions of individual variables at order, line and customer level. Examine skew, percentiles, missingness, frequency tables and structural zeros. Keep Store in company totals and exclude it from delivery analyses. Look at quarterly trends and compare Jan–Sep across years. Decompose the net change using log contributions, then split average order and kept share into mix and within-channel movements using midpoint weights.

Explore relationships and compare rank and mean-based summaries. A depth-one Gini split on shipped orders suggests a delivery threshold. Write the follow-ups in EDA_FOLLOWUPS.md and freeze methods in EDA_DECISION_RULES.md before opening B.

## 4. Evaluate B
Run `python s03_eda.py confirm`. Keep all verdicts, including inconclusive results. Run all 13 questions in one Holm family. The revised teaching design uses previously examined B data, including changes to F3 and new F4–F5. Treat the rerun as a demonstration. See EDA_DECISION_RULES.md for bootstrap details.

## 5. Assess stability
Run `python s03_eda.py robustness`. Compare composition, revenue drivers, customer bootstrap intervals and large-order sensitivity across the fixed samples. Distinguish return frequency, value lost and contribution to net change.

## 6. Summarize and decide
Run `python s03_eda.py summarize`. Use pooled A+B for historical estimates after testing. Report assumptions behind the intervention scenarios. Pilot with a control group and track incremental profit before rollout.

## 7. Handoff
The preliminary DS514 table predicts any_return just after receipt. Store has structural zero delivery days. Keep channel if including Store. Use only prior observable history. Fit preprocessing and model choices within development folds. Freeze the decision threshold before final Q4 scoring. No model is trained here.
