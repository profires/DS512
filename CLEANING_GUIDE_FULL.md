# Scenario 03 cleaning guide: full specification

The complete checklist for `s03_clean.ipynb`, in the run order of `DATA_DICTIONARY_DETAILED.md` §13. It replaces `CLEANING_GUIDE.md`.

Rule IDs such as `[K2]` point to the dictionary.

---

## Golden rules

1. **Read everything as text:** `pd.read_csv(path, dtype=str, keep_default_na=False)`.
2. **Never edit `raw`;** clean a copy.
3. **Log every break,** even if you change nothing.
4. **Flag, don't drop.** Only exact duplicates `[K2]` are dropped.
5. **Keep the raw value** in `<field>_raw` when you change a field.
6. **Fill only from a measured dependency:** check A → B on non-blank rows before filling B from A.
7. **Derive last,** after every check.
8. **One pipeline:** write it as `clean(raw, customers, products)`, so it can rerun on `order_lines.csv`.

## Kinds of rule break

| Kind | When | Treatment | Keep |
|---|---|---|---|
| `format` | Right value, wrong spelling or type | Normalize | `<field>_raw`, flag |
| `recoverable` | Wrong or missing, and a source you've measured gives the right value | Fill | `<field>_raw`, flag, `<field>_fill_source` |
| `unresolved` | Wrong, and no trustworthy fix | Keep and flag | `flag_<rule_id>` |
| `legitimate` | Unusual but valid | Keep | Issue-log row marked Report |

Hard breaks get fixed or flagged; Soft breaks get investigated; Report rules never change data.

---

## Setup

- Paths: `DATA = data/raw`, `OUT = data/clean`.
- Dates: `SALE_START = 2024-01-01`, `SALE_END = 2026-12-31`, `OBS_END = 2027-02-28`, `TRAIN_END = 2026-09-30` (values estimated from data learn from orders up to here; Q4 2026 is the test set).
- `ALLOWED`, `ID_PATTERNS`, `SPEC`: already in the notebook.
- `HAS_REF = (DATA / "order_lines.csv").exists()`: turns the reference-copy checks on.
- `log_issue(...)` writes these columns: `rule_id, table, field, rule, source, strength, kind, rows_affected, orders_affected, treatment, rows_after_cleaning, notes`.
- `STAGES`: row count after each stage.

## Check style

| Call | For | On failure |
|---|---|---|
| `check(df, rules, stage)` | Dictionary rules on the **data** | Records it; never stops |
| `gate(stage, {...})` | The **pipeline's** own requirements | `assert` stops the notebook |

Raw data is expected to break rules, so rules are recorded, not asserted.

```python
# A rule: name -> function that is True where the row passes. Write A ⇒ B as (not A) | B.
LINE_ROW_RULES = {
    "R1  returned_quantity <= quantity":   lambda d: d.returned_quantity <= d.quantity,
    "R2  return_date blank <=> no return": lambda d: d.return_date.isna() == (d.returned_quantity == 0),
    ...
}

RESULTS = []  # becomes rule_summary.csv

def check(df, rules, stage, table="lines", when="before"):
    """Record each rule's break count; return the break masks."""
    breaks = {name: ~rule(df).fillna(False).astype(bool) for name, rule in rules.items()}
    for name, mask in breaks.items():
        RESULTS.append(dict(rule_id=name.split()[0], rule=name, table=table, stage=stage,
                            when=when, rows_broken=int(mask.sum()),
                            status="pass" if mask.sum() == 0 else "broken"))
    return breaks

def not_applicable(rule_ids, stage, reason):
    """Record rules that couldn't run."""
    for rid in rule_ids:
        RESULTS.append(dict(rule_id=rid, rule=rid, table="lines", stage=stage, when="before",
                            rows_broken=None, status=f"n/a: {reason}"))

# Rules each stage must run (F, K, V, G, R, T, C, P only; see "Rule coverage").
STAGE_RULES = {1: ["F1", "F2", "F3", "F6", "F7"], 2: ["V1", "V2", "V3", "V4", "V17"], ...}

def gate(stage, conditions):
    """Stop unless every stage rule ran and every condition holds."""
    ran = {r["rule_id"] for r in RESULTS if r["stage"] == stage}
    missing = set(STAGE_RULES.get(stage, [])) - ran
    assert not missing, f"Stage {stage}: rules not run: {sorted(missing)}"
    for message, ok in conditions.items():
        assert ok, f"Stage {stage}: {message}"
    STAGES.append(dict(stage=stage, rows=len(lines)))
    print(f"Stage {stage} passed")
```

- Call `check()` before a fix and again after it (`when="after"`).
- Report rules (R7, R10, T6, T7, P1–P17) are never gated.

---

## Stage 0: Load and add lineage `[F5]`

- [ ] Load the 3 annual files, `customers.csv` and `products.csv` as text.
- [ ] Add `source_file`, `source_row` (header is row 1) and `audit_id`.
- [ ] Stack into `raw`.
- [ ] If `HAS_REF`, load `order_lines.csv` as `ref`; never append it.
- [ ] **Exit gate:** rows = sum of the 3 files; `audit_id` is unique.

## Stage 1: Files line up `[F1–F3, F6, F7]`

- [ ] `[F1]` Same columns, same order, no repeats, in all 3 files.
- [ ] `[F2]` Total rows = rows in `ref`. *(No `ref`: `not_applicable`.)*
- [ ] `[F3]` Same `line_id` set as `ref`. *(No `ref`: `not_applicable`.)*
- [ ] `[F6]` UTF-8, no BOM, no stray whitespace in headers or values.
- [ ] `[F7]` Count `NA`, `null`, `-` and similar placeholders; log them, don't convert them.
- [ ] **Exit gate:** F1 passes, because files with different columns can't be stacked.

## Stage 2: Values parse `[V1–V4, V17]`

Run V1, V2, V4 and V17 on the text, before parsing.

- [ ] `[V1]` IDs match their pattern (`L00000`, `O00000`, `C0000`, `P000`) in all 3 tables.
- [ ] `[V2]` Numbers are plain: no symbols, commas or text.
- [ ] `[V4]` Dates are strictly `YYYY-MM-DD`.
- [ ] `[V17]` Required fields aren't blank (only `return_date` may be; blank regions go to Stage 9b).
- [ ] Parse with `parse()`; failures become NaN and stay flagged.
- [ ] `[V3]` Counts and `delivery_days` are whole numbers.
- [ ] **Exit gate:** every column has its target type; new NaNs = V2 + V4 breaks.

## Stage 3: Duplicates and keys `[K2 → K1 → K3, K4–K6]`

- [ ] `[K2]` Drop the later copy of exact duplicates (ignore lineage columns); move it to `dropped` with its `audit_id`.
- [ ] `[K1]` `line_id` is unique after K2.
- [ ] `[K3]` A `line_id` still repeated is a conflict: flag both rows, drop neither.
- [ ] `[K4]` `(order_id, line_number)` is unique.
- [ ] `[K5]` `customer_id` is unique in customers; `[K6]` `product_id` is unique in products.
- [ ] **Exit gate:** no exact duplicates left; `lines` + `dropped` = `raw`.

## Stage 4: Match the reference copy `[F8]` *(only if `HAS_REF`)*

Needs unique keys, so it runs after Stage 3.

- [ ] Drop the same duplicates from `ref`, join on `line_id`, and count mismatches per column.
- [ ] **Exit gate:** the join kept the row count.

**No reference copy:** call `not_applicable(["F8", "RC6"], 4, "no reference copy")`, then use the best independent check you have:

1. Control totals from the source system (rows or revenue per month).
2. A second extract of the same period, used as `ref`.
3. Neither: record it as a limitation in the Decisions section.

## Stage 5: Allowed values and ranges `[V5–V16, V18]`

- [ ] `[V8–V11]` Allowed values: fix case-only breaks (`home`, kind `format`); flag the rest (`Furniture`, kind `unresolved`).
- [ ] `[V5]` `order_date` in 2024-01-01 … `SALE_END`.
- [ ] `[V6]` `return_date` ≤ `OBS_END` (blank passes).
- [ ] `[V7]` `signup_date` < 2024-01-01.
- [ ] `[V12]` `quantity` ≥ 1; `[V13]` 0 ≤ `discount_pct` < 1; `[V14]` discount in {0, 0.05, 0.10, 0.15, 0.20} (Soft).
- [ ] `[V15]` Prices and costs > 0.
- [ ] `[V16]` `delivery_days` ≥ 0.
- [ ] `[V18]` Money has at most 2 decimals (Soft, on the text).
- [ ] **Exit gate:** only not-allowed values still break V8–V11; rows changed = rows logged as `format`.

## Stage 6: Foreign keys `[T1, T2]`

- [ ] `[T1]` Every `customer_id` is in customers; `[T2]` every `product_id` is in products.
- [ ] **Exit gate:** joining customers and products keeps the row count.

## Stage 7: Consistency within groups `[G1–G15]`

Use `nunique(dropna=False)` so blanks count, except in G5.

Per order:
- [ ] `[G1]` one `customer_id` · `[G2]` one `order_date` · `[G3]` one `sales_channel` · `[G4]` one `delivery_days`
- [ ] `[G5]` one non-blank `region_at_order`.
- [ ] `[G6]` `line_number` runs 1 … n with no gaps.
- [ ] `[G7]` no product twice (Soft) · `[G8]` one `return_date` among returned lines (Soft, Q1)
- [ ] `[G11]` one `discount_pct` (Soft, Q6) · `[G12]` 1–3 lines (Soft)

Per customer:
- [ ] `[G9]` `signup_date` < first `order_date`.
- [ ] `[G10]` Same region on every order (Soft).

Per product:
- [ ] `[G13]` Same category on every line, ignoring case (Soft).
- [ ] `[G14]` Same `unit_cost_at_sale` across years (Soft).
- [ ] `[G15]` Same `unit_price` per year × channel (Soft).
- [ ] **Exit gate:** all 15 rules ran, with group breaks mapped back to their lines.

## Stage 8: Within-row logic `[R1–R13, F4]`

- [ ] First add `receipt_date = order_date + delivery_days` `[D7]`.
- [ ] `[F4]` `order_date` year matches the file's year.
- [ ] `[R1]` 0 ≤ `returned_quantity` ≤ `quantity` · `[R12]` `kept_quantity` ≥ 0
- [ ] `[R2]` `return_date` blank ⇔ nothing returned.
- [ ] `[R3]` return ≥ order date · `[R4]` return ≥ receipt (Soft) · `[R11]` return ≥ receipt + 1 day (Soft)
  - R3 passes but R4 fails → suspect `delivery_days`; both fail → suspect `return_date`.
- [ ] `[R5]` Store ⇒ 0 days · `[R6]` shipped ⇒ ≥ 1 day (Soft)
- [ ] `[R7]` Count lines sold below cost (Report).
- [ ] `[R8]` `line_number` ≤ lines in the order.
- [ ] `[R9]` `receipt_date` ≤ `OBS_END`.
- [ ] `[R10]` Report the return lag (`return_date − receipt_date`); its max on training rows is `MAX_LAG`, C2's return window.
- [ ] `[R13]` Products: `unit_cost` < `list_price` (Soft).
- [ ] **Exit gate:** no missing `receipt_date`; the max return lag is stored.

## Stage 9: Compare with lookup tables `[T3–T9]`

- [ ] `[T3]` Category matches the catalog: count exact and case-insensitive mismatches.
- [ ] `[T4]` `unit_cost_at_sale` matches the catalog cost.
- [ ] `[T5]` Region matches the customer's region on non-blank rows; store the agreement rate from training rows (and all rows, for the record).
- [ ] `[T6]` Report `unit_price / list_price` by year × channel (Q4).
- [ ] `[T7]` Count customers with no orders (Report).
- [ ] `[T8]` `unit_price` ≥ `list_price` (Soft).
- [ ] `[T9]` Take `signup_date` from customers, never from lines.
- [ ] **Exit gate:** the T5 agreement rate is stored.

## Stage 9b: Fix what's recoverable

- [ ] Blank `region_at_order`:
  1. Fill from the same order's other lines (source `order`).
  2. Else fill from the customer's region, if T5 agreement is high enough; record the rate and cutoff (source `customer`).
  3. Else leave blank and flag `unresolved`.
- [ ] Fix any other `recoverable` break the same way.
- [ ] Rerun Stages 5–9 with `when="after"`.
- [ ] Add `flag_<rule_id>` for every rule still broken.
- [ ] **Exit gate:** recoverable Hard rules show 0; blanks before = from order + from customer + still blank.

## Stage 10: Derived measures `[D1–D10]`

Round each line to 2 dp with `ROUND_HALF_UP` before summing.

| ID | Measure | Formula | Check |
|---|---|---|---|
| D1 | `line_revenue` | `quantity × unit_price × (1 − discount_pct)` | > 0 |
| D2 | `net_revenue` | `kept_quantity × unit_price × (1 − discount_pct)` | 0 ≤ D2 ≤ D1 |
| D3 | `gross_profit` | `kept_quantity × (net unit price − unit_cost_at_sale)` | may be < 0 (R7) |
| D4 | `order_value` | sum of D1 per order | — |
| D5 | `customer_order_count` | distinct orders per customer | not lines |
| D6 | `price_vs_list` | `unit_price / list_price` | Report |
| D7 | `receipt_date` | `order_date + delivery_days` | added in Stage 8 |
| D8 | `return_lag_days` | `return_date − receipt_date` | ≥ 0 |
| D9 | `kept_quantity` | `quantity − returned_quantity` | ≥ 0 |
| D10 | `is_returned` | `returned_quantity > 0` | matches `return_date` present |

- [ ] **Exit gate:** `gross_profit = net_revenue − kept_quantity × unit_cost_at_sale` on every line (±0.01); 0 ≤ D2 ≤ D1.

## Stage 11: Censoring and plausibility `[C1–C4, P1–P9]`

- [ ] `[C1]` `receipt_date` ≤ `OBS_END` (same as R9).
- [ ] `[C2]` Flag `return_window_complete = receipt_date + MAX_LAG ≤ OBS_END`, with `MAX_LAG` from training rows; incomplete lines under-count returns. Record whether C2 matches the all-row lag.
- [ ] `[C3]`, `[C4]` Note for DS514: labels past `SALE_END` stay blank, and history uses only earlier orders.
- [ ] Line outliers, fences from training rows: `[P1]` quantity (raw), `[P8]` quantity (log), `[P9]` `line_revenue` (log).
- [ ] Data-quality reports on training rows, with triggers (dictionary §12):
  - `[P3]` return lag; trigger: any lag outside 0…`MAX_LAG`
  - `[P4]` lines and orders per month; trigger: a month below half the median
  - `[P5]` blank rate by year and channel; trigger: more than 2× apart
  - `[P7]` customers and products per year, with months covered (report only)
- [ ] Record `[P2]`, `[P6]` as not applicable: moved to EDA.
- [ ] **Exit gate:** `return_window_complete` has no missing values; P1 and the raw side of P8 flag the same lines.

---

## Build the orders table

One row per `order_id`:

| Column | From lines | Valid if |
|---|---|---|
| `customer_id`, `order_date`, `sales_channel`, `delivery_days`, `region_at_order` | the single value | G1–G5 pass, else flag |
| `discount_pct` | the single value | G11 passes |
| `receipt_date` | `order_date + delivery_days` | — |
| `line_count` | count | G6 passes |
| `total_quantity`, `total_returned_quantity` | sum | — |
| `order_value`, `order_net_revenue`, `order_gross_profit` | sum of rounded lines | — |
| `any_return` | any `is_returned` | — |
| `order_return_date` | the single value | G8 passes, else latest date and flag (Q1) |
| `customer_type`, `acquisition_channel`, `region` | from customers | T1 passes |
| `flag_any` | any line flag | — |

## Stage 12: Outliers by level `[P10–P17]`

Runs after the orders table, because order and customer fields don't exist before it. The rule is fixed in the dictionary (§12): 3×IQR on the log scale, fences from orders up to `TRAIN_END`; zeros are a separate group, counted, not flagged.

- [ ] Order: `[P10]` `order_value`, `[P11]` `total_quantity`, `[P12]` `order_net_revenue` among orders with net > 0.
- [ ] Customer, training orders only: `[P14]` orders per customer (raw), `[P15]` total spend.
- [ ] Returns: `[P16]` lost revenue, returned orders only.
- [ ] Record `[P13]`, `[P17]` as not applicable: moved to EDA.
- [ ] Show raw and log flag counts side by side for every field.
- [ ] **Exit gate:** nothing in `lines` or `orders` changed; order totals equal line totals (quantity, revenue).

## Reconcile

Every check is an `assert`.

- [ ] `RC1` Raw rows − dropped rows = clean rows.
- [ ] `RC2` Quantity and D1 totals change only by the dropped rows.
- [ ] `RC3` Recoverable Hard rules show 0 breaks.
- [ ] `RC4` Distinct orders unchanged (unless a whole order was dropped).
- [ ] `RC5` Distinct customers and products unchanged.
- [ ] `RC6` `clean()` on `order_lines.csv` gives the same output. *(No `ref`: n/a.)*

## Export

To `OUT/`:

- [ ] `lines_clean.csv`: parsed fields, D1–D3, D6–D10, lineage, flags, `return_window_complete`
- [ ] `orders_clean.csv`
- [ ] `issue_log.csv`
- [ ] `dropped_rows.csv`: K2 rows with `audit_id`
- [ ] `rule_summary.csv`: `RESULTS`, before and after
- [ ] `cleaning_results.json`: every number the page shows

## Decisions

Answer each in a markdown cell, citing the evidence.

| ID | Question | Evidence |
|---|---|---|
| Q1 | Is `return_date` per order or per line? | G8 |
| Q2 | Can order region differ from the registered region? | T5, G10 |
| Q3 | Can category differ from the catalog beyond case? | T3, G13 |
| Q4 | Is a price above list a policy or an error? | T6, T8, G15 |
| Q5 | Keep, split or flag orders with some invalid lines? | flags per order |
| Q6 | Is discount an order-level field? | G11 |
| Q7 | Can sale cost differ from catalog cost? | T4, G14 |
| Q8 | Are outlier flags errors or real values? | P1, P8–P16, `flag_any` (buying process: EDA) |

---

## What the page reads

| Page section | Source |
|---|---|
| Sources and grain | Stage 0 |
| Row-count waterfall | `STAGES`, reconciliation |
| Rule scoreboard | `rule_summary.csv` |
| Issue log | `issue_log.csv` |
| Fixes, raw → clean | `<field>_raw`, region fill counts, T5 rate |
| Timeline, quantity, money models | R and D checks |
| Censoring | R10 max lag, C2 count |
| Outliers | P1, P8–P17 summary in `cleaning_results.json` |
| Decisions | Q1–Q8 cells |
| Reconciliation | RC1–RC6 |
| Charts (lag, quantity, monthly orders, blank regions, order value, flags) | `page_charts.json`, written by `page_charts.py` from the cleaned CSVs and `cleaning_results.json` |
| Rule list (90 rules) | `page_rules.json` |

Build: edit `cleaning_page.src.html`, then run `python page_charts.py && python build_page.py && python check_page.py`; the build fills `/*RULES*/` and `/*CHARTS*/` and writes `cleaning_page.html`, and the checks must report 8/8.

---

## Rule coverage

| Rules | Stage |
|---|---|
| F5 | 0 |
| F1, F2, F3, F6, F7 | 1 |
| V1, V2, V3, V4, V17 | 2 |
| K1, K2, K3, K4, K5, K6 | 3 |
| F8 (n/a without `ref`, like F2, F3, RC6) | 4 |
| V5, V6, V7, V8, V9, V10, V11, V12, V13, V14, V15, V16, V18 | 5 |
| T1, T2 | 6 |
| G1, G2, G3, G4, G5, G6, G7, G8, G9, G10, G11, G12, G13, G14, G15 | 7 |
| F4, R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13 | 8 |
| T3, T4, T5, T6, T7, T8, T9 | 9 |
| D1, D2, D3, D4, D5, D6, D7, D8, D9, D10 | 10 (D7 in 8) |
| C1, C2, C3, C4, P1, P3, P4, P5, P7, P8, P9 (P2, P6 n/a: EDA) | 11 |
| P10, P11, P12, P14, P15, P16 (P13, P17 n/a: EDA) | 12 |
| Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8 | Decisions |
