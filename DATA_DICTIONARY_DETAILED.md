# Scenario 03: detailed data dictionary and validation rules

This extends `data/raw/DATA_DICTIONARY.md` for `data/raw/`. It is a **specification**. It says what the data *should* look like, so each statement can be tested. It does **not** list what the data actually contains. Profiling and counting rule breaks is your job.

**Contents**

1. Tables, grain and keys
2. File-level rules (`F`)
3. Field reference (detailed cards)
4. Key rules (`K`)
5. Single-field rules (`V`)
6. Within-row rules (`R`)
7. Within-group rules (`G`)
8. Cross-table rules (`T`)
9. Inter-field logic models (timeline, quantity, money, which field determines which)
10. Observation window and censoring (`C`)
11. Derived measures (`D`)
12. Plausibility checks (`P`)
13. Rule run order
14. Worked examples
15. Treatment guide, lineage and issue log
16. Clean output schema
17. Open questions

## How to read this document

Every rule has an **ID**, a **source**, and a **strength**.

| Source tag | Meaning | How much to trust the rule |
|---|---|---|
| `DOC` | Stated in the README or `DATA_DICTIONARY.md` | High. A break is a real problem in the data |
| `INF` | Inferred from business logic, not written down | Medium. A break may mean the assumption is wrong. Confirm before fixing |
| `OBS` | A pattern seen when the files were first looked at | Low. Treat it as a hypothesis and confirm it holds before relying on it |

| Strength | Meaning | What to do when it breaks |
|---|---|---|
| **Hard** | Must always hold | Log it. Fix the row if the correct value can be recovered; otherwise flag it as unresolved |
| **Soft** | Should usually hold; real exceptions are possible | Log it and investigate. Decide whether it's an error or a legitimate value |
| **Report** | Describes the data, not a correctness test | Summarize it. Don't change data because of it |

Rule ID prefixes:

- `F` file-level
- `K` keys
- `V` single field
- `R` within one row
- `G` within a group (an order, customer or product)
- `T` across tables
- `C` observation window and censoring
- `D` derived measures
- `P` plausibility

Check expressions are written as logic, not pandas code. Translating them into code is part of the exercise.

Symbols used in this document:

| Symbol | Meaning |
|---|---|
| `⇒` | implies |
| `⇔` | if and only if |
| `∅` | blank or missing |
| `OBS_END` | 2027-02-28, the last day outcomes were observed |
| `SALE_END` | 2026-12-31, the last possible order date |
| `receipt_date` | `order_date + delivery_days` (derived) |

---

## 1. Tables, grain and keys

| Table | File(s) | Grain (one row is…) | Primary key | Foreign keys |
|---|---|---|---|---|
| Order lines | `order_line_2024.csv`, `order_line_2025.csv`, `order_line_2026.csv` | One product line in one order | `line_id` (expected unique) | `customer_id` → customers, `product_id` → products |
| Order lines (reference copy) | `order_lines.csv` | Same as above | — | Used for reconciliation only. **Never appended** |
| Customers | `customers.csv` | One registered customer | `customer_id` | — |
| Products | `products.csv` | One catalog product | `product_id` | — |
| Orders | *(derived)* | One order | `order_id` | Built by aggregating validated lines (see §16) |

Relationships between tables:

```
customers (1) ──< (0..n) orders (1) ──< (1..n) order lines (n) >── (1) products
   customer_id            order_id                 line_id                product_id
```

- One customer has 0 or more orders. Registered customers without orders are allowed [DOC].
- One order has 1 or more lines, and all its lines belong to exactly one customer.
- One product appears on 0 or more lines.
- `(order_id, line_number)` is a second candidate key for lines [INF].
- `(order_id, product_id)` is a possible third candidate key, since a product probably appears only once per order. See G7 [INF].

---

## 2. File-level rules (`F`)

| ID | Rule | Source | Strength |
|---|---|---|---|
| F1 | All three annual files have the same column names, in the same order | DOC | Hard |
| F2 | Total rows across the annual files = rows in `order_lines.csv` | DOC | Hard |
| F3 | The set of `line_id`s across the annual files = the set in `order_lines.csv` | DOC | Hard |
| F4 | Every `order_date` year in a file matches the year in that file's name | DOC | Hard |
| F5 | The raw files are never modified. Every cleaned row can be traced back to `source_file` + `source_row` | DOC | Hard |
| F6 | Encoding is UTF-8 and there are no header or trailing-whitespace artifacts | INF | Hard |
| F7 | Blank cells are the only way a missing value is written. No `N/A`, `null`, `-` and so on | DOC | Soft |
| F8 | Row-for-row, the annual files match `order_lines.csv` on every column, not just `line_id`. Join on `line_id` and compare | INF | Soft |

F2 and F3 can both pass while F8 fails, for example if one copy has a value changed. Also, if `line_id` repeats, an F8 join multiplies rows. Run F8 only after the K rules in §4.

---

## 3. Field reference

Each field has a card with these entries:

- **Definition**: what the field means
- **Parse as**: the target type after cleaning
- **Domain**: the values it is allowed to take
- **Blank means**: how a missing value should be interpreted
- **Level**: line, order, customer or product
- **Constrained by**: rule IDs that involve the field
- **Watch for**: typical ways the field goes wrong

Raw files are read with every column as text (`dtype=str, keep_default_na=False`). The **Parse as** type is the target after cleaning.

### 3.1 Order lines

#### `line_id`
- **Definition:** Identifier for one order line, intended to be unique [DOC].
- **Parse as:** string. Never convert it to a number, because that drops leading characters.
- **Domain:** `^L\d{5}$` [OBS].
- **Blank means:** Not allowed.
- **Level:** Line (primary key).
- **Constrained by:** F3, F8, K1, K2, K3, V1.
- **Watch for:** Repeated IDs. Decide whether a repeat is an exact duplicate row (K2) or a conflict between two different rows that share an ID (K3).

#### `order_id`
- **Definition:** Identifier shared by every line in one order [DOC].
- **Parse as:** string.
- **Domain:** `^O\d{5}$` [OBS].
- **Blank means:** Not allowed.
- **Level:** Line. It is the key you group by to get orders.
- **Constrained by:** K4, V1, every G1–G8 and G11–G12 rule.
- **Watch for:** Fields that should be the same for the whole order disagreeing across its lines.

#### `line_number`
- **Definition:** Position of the line within its order, starting at 1 [DOC].
- **Parse as:** int.
- **Domain:** 1 to the number of lines in the order. Observed maximum is 3 [OBS].
- **Blank means:** Not allowed.
- **Level:** Line.
- **Constrained by:** K4, V3, R8, G6, G12.
- **Watch for:** Gaps or repeats. A repeat is often caused by a duplicate row.

#### `customer_id`
- **Definition:** The purchasing customer.
- **Parse as:** string.
- **Domain:** `^C\d{4}$` [OBS]. Must exist in `customers`.
- **Blank means:** Not allowed.
- **Level:** **Order**.
- **Constrained by:** V1, G1, G9, G10, T1, T5.
- **Watch for:** IDs not found in `customers`, and different customers on lines of the same order.

#### `product_id`
- **Definition:** The product purchased.
- **Parse as:** string.
- **Domain:** `^P\d{3}$` [OBS]. Must exist in `products`.
- **Blank means:** Not allowed.
- **Level:** Line.
- **Constrained by:** V1, G7, G13–G15, T2–T4, T6, T8.
- **Watch for:** IDs not found in `products`, and the same product appearing twice in one order.

#### `order_date`
- **Definition:** Date of sale [DOC].
- **Parse as:** date, read strictly as `%Y-%m-%d`.
- **Domain:** 2024-01-01 to `SALE_END`. The year must match the source file.
- **Blank means:** Not allowed.
- **Level:** **Order**.
- **Constrained by:** F4, V4, V5, G2, G9, R3, R4, R9, C1–C3.
- **Watch for:** Other date formats, out-of-period dates, and lines of one order with different dates.

#### `sales_channel`
- **Definition:** Where the sale happened.
- **Parse as:** category.
- **Domain:** {Website, Marketplace, Store}, exact case [DOC].
- **Blank means:** Not allowed.
- **Level:** **Order**.
- **Constrained by:** V8, G3, R5, R6, G15, T6.
- **Watch for:** Case or spelling variants. It also decides what kind of `delivery_days` value is valid.

#### `quantity`
- **Definition:** Units purchased on this line [DOC].
- **Parse as:** int.
- **Domain:** Whole number ≥ 1.
- **Blank means:** Not allowed.
- **Level:** Line.
- **Constrained by:** V3, V12, R1, R12, D1–D3, P1.
- **Watch for:** Decimals, zero or negative values, and extreme bulk quantities. Review outliers; don't drop them.

#### `unit_price`
- **Definition:** Actual unit selling price **before** discount, in THB, excluding VAT [DOC].
- **Parse as:** decimal with at most 2 dp. Use `Decimal` for money arithmetic.
- **Domain:** > 0.
- **Blank means:** Not allowed.
- **Level:** Line.
- **Constrained by:** V2, V15, V18, R7, G15, T6, T8, D1–D3.
- **Watch for:** Currency text or thousands separators, more than 2 dp, and prices below the catalog list price.

#### `discount_pct`
- **Definition:** Discount as a fraction, so 0.10 means 10% [DOC].
- **Parse as:** decimal.
- **Domain:** 0 ≤ value < 1. Observed set is {0, 0.05, 0.10, 0.15, 0.20} [OBS].
- **Blank means:** Not allowed. A blank is not the same as 0.
- **Level:** Line in the schema. Observed to be constant within an order (G11) [OBS].
- **Constrained by:** V13, V14, G11, R7, D1–D3.
- **Watch for:** Percentages written as whole numbers (10 instead of 0.10), and values outside the observed set.

#### `unit_cost_at_sale`
- **Definition:** Unit cost recorded at the time of sale, in THB.
- **Parse as:** decimal.
- **Domain:** > 0.
- **Blank means:** Not allowed.
- **Level:** Line.
- **Constrained by:** V15, R7, G14, T4, D3.
- **Watch for:** Values that differ from the catalog `unit_cost`, and the same product with different costs over time.

#### `delivery_days`
- **Definition:** Calendar days from sale to receipt. 0 means immediate store pickup. Known only after fulfillment [DOC].
- **Parse as:** int.
- **Domain:** ≥ 0. Must be 0 for Store and ≥ 1 for Website and Marketplace.
- **Blank means:** Not allowed in this scenario, because every order has been fulfilled by `OBS_END`.
- **Level:** **Order**. It repeats across lines [DOC].
- **Constrained by:** V3, V16, G4, R4, R5, R6, R9, P2.
- **Watch for:** Store orders with a delay, and shipped orders with 0 days. Describe distributions only after aggregating to one row per order.

#### `returned_quantity`
- **Definition:** Units returned from this line. Ranges from 0 to `quantity`, and is known after follow-up [DOC].
- **Parse as:** int.
- **Domain:** 0 ≤ value ≤ `quantity`.
- **Blank means:** Not allowed. A blank is not the same as 0.
- **Level:** Line.
- **Constrained by:** V3, R1, R2, R12, D2, D3, C2.
- **Watch for:** Values above `quantity`, and returns that have no `return_date`.

#### `return_date`
- **Definition:** Date on which the returned units were returned together [DOC].
- **Parse as:** date, nullable.
- **Domain:** On or after `receipt_date`, and ≤ `OBS_END`.
- **Blank means:** No return. It must be blank exactly when `returned_quantity` = 0 (R2).
- **Level:** Line in the schema. Whether it's really per order is open (Q1).
- **Constrained by:** V4, V6, R2, R3, R4, R10, G8, C2, P3.
- **Watch for:** A date with no returned units, returned units with no date, a return before receipt, and several dates within one order.

#### `region_at_order`
- **Definition:** Region recorded in the sales extract.
- **Parse as:** category.
- **Domain:** {North, Central, East, South}, exact case [DOC].
- **Blank means:** Missing data. Blanks aren't intended. Whether a blank can be recovered depends on T5.
- **Level:** **Order** [INF].
- **Constrained by:** V9, G5, G10, T5, P5.
- **Watch for:** Blanks, lines of one order disagreeing, and values that differ from the customer's registered region.

#### `category_at_sale`
- **Definition:** Category label recorded in the sales extract.
- **Parse as:** category.
- **Domain:** {Electronics, Home, Office, Outdoor, Accessories}, exact case [DOC].
- **Blank means:** Not allowed.
- **Level:** Line. It should be determined by the product (G13).
- **Constrained by:** V10, G13, T3.
- **Watch for:** Case variants, and labels that differ from the catalog `category`.

### 3.2 Customers

| Field | Parse as | Domain | Blank? | Constrained by | Notes |
|---|---|---|---|---|---|
| `customer_id` | string | `^C\d{4}$`, unique | No | K5, V1, T1, T7 | |
| `signup_date` | date | Before 2024-01-01 | No | V4, V7, G9 | "before the observation window" [DOC] |
| `region` | category | {North, Central, East, South} | No | V9, T5 | Registered region. The source for any region fill |
| `customer_type` | category | {Individual, Business} | No | V11 | |
| `acquisition_channel` | category | {Organic, Advertisement, Referral, Direct} | No | V11 | |

### 3.3 Products

| Field | Parse as | Domain | Blank? | Constrained by | Notes |
|---|---|---|---|---|---|
| `product_id` | string | `^P\d{3}$`, unique | No | K6, V1, T2 | |
| `category` | category | {Electronics, Home, Office, Outdoor, Accessories} | No | V10, T3 | Catalog reference value |
| `list_price` | decimal | > 0 | No | V15, R13, T6, T8 | Reference price before any discount |
| `unit_cost` | decimal | > 0 and < `list_price` | No | V15, R13, T4 | Reference cost |

---

## 4. Key rules (`K`)

| ID | Rule | Source | Strength |
|---|---|---|---|
| K1 | `line_id` is unique across the combined annual files | DOC | Hard |
| K2 | No two rows are identical across all business columns. Lineage columns don't count | INF | Hard |
| K3 | If `line_id` repeats but the rows differ in other fields, it's a key conflict, not a duplicate. Don't drop either row | INF | Hard |
| K4 | `(order_id, line_number)` is unique | INF | Hard |
| K5 | `customers.customer_id` is unique | DOC | Hard |
| K6 | `products.product_id` is unique | DOC | Hard |

Check K2 **before** K1. If a repeated `line_id` belongs to an exact copy of another row, it's a duplicate record (K2). If the rows differ, it's a key conflict (K3). The two need different treatment.

---

## 5. Single-field rules (`V`)

| ID | Field(s) | Rule | Source | Strength |
|---|---|---|---|---|
| V1 | All IDs | Match their pattern from §3; no leading or trailing whitespace | OBS | Hard |
| V2 | Numeric fields | Parse as numbers. No currency symbols, thousands separators or text | DOC | Hard |
| V3 | `quantity`, `returned_quantity`, `line_number`, `delivery_days` | Whole numbers | DOC | Hard |
| V4 | `order_date`, `return_date`, `signup_date` | Parse strictly as `YYYY-MM-DD` | DOC | Hard |
| V5 | `order_date` | 2024-01-01 ≤ value ≤ `SALE_END` | DOC | Hard |
| V6 | `return_date` | ≤ `OBS_END` | DOC | Hard |
| V7 | `signup_date` | < 2024-01-01 | DOC | Hard |
| V8 | `sales_channel` | In the allowed set, exact case | DOC | Hard |
| V9 | `region_at_order`, `region` | In the allowed set, exact case | DOC | Hard |
| V10 | `category_at_sale`, `category` | In the allowed set, exact case | DOC | Hard |
| V11 | `customer_type`, `acquisition_channel` | In the allowed set, exact case | DOC | Hard |
| V12 | `quantity` | ≥ 1 | DOC | Hard |
| V13 | `discount_pct` | 0 ≤ value < 1 | DOC | Hard |
| V14 | `discount_pct` | In the observed set {0, 0.05, 0.10, 0.15, 0.20} | OBS | Soft |
| V15 | `unit_price`, `unit_cost_at_sale`, `list_price`, `unit_cost` | > 0 | INF | Hard |
| V16 | `delivery_days` | ≥ 0 | DOC | Hard |
| V17 | Any required field | Not blank | DOC | Hard |
| V18 | `unit_price`, `unit_cost_at_sale`, `list_price`, `unit_cost` | At most 2 decimal places | INF | Soft |

When checking allowed values (V8–V11), separate **case or whitespace problems**, which are a formatting issue, from **values that aren't in the set at all**, which can't be resolved. Checking `value.strip().title() in ALLOWED` before `value in ALLOWED` tells them apart.

---

## 6. Within-row rules (`R`)

| ID | Rule | Source | Strength | Why |
|---|---|---|---|---|
| R1 | 0 ≤ `returned_quantity` ≤ `quantity` | DOC | Hard | You can't return more than you bought |
| R2 | `return_date` is blank **if and only if** `returned_quantity` = 0 | DOC | Hard | "blank if none" |
| R3 | If `return_date` is present: `return_date` ≥ `order_date` | INF | Hard | You can't return before buying |
| R4 | If `return_date` is present: `return_date` ≥ `receipt_date` | INF | Soft | You return an item after you receive it |
| R5 | `sales_channel` = Store ⇒ `delivery_days` = 0 | DOC | Hard | "0 for immediate store pickup" |
| R6 | `sales_channel` ∈ {Website, Marketplace} ⇒ `delivery_days` ≥ 1 | INF | Soft | Shipped orders take at least one day |
| R7 | `unit_price` × (1 − `discount_pct`) ≥ `unit_cost_at_sale` | INF | Report | Selling below cost may be legitimate, for example a clearance sale |
| R8 | `line_number` ≤ the number of lines in the order | INF | Hard | Follows from G6 |
| R9 | `receipt_date` ≤ `OBS_END` | DOC | Hard | `delivery_days` is "known after fulfillment" and outcomes are observed only through `OBS_END`, so a receipt after that date can't have been recorded |
| R10 | If `return_date` is present: `return_date − receipt_date` falls within one consistent return window | OBS | Report | Measure the minimum and maximum. A value far outside the usual range suggests a date error |
| R11 | `returned_quantity` > 0 ⇒ `return_date` ≥ `receipt_date` + 1 day | INF | Soft | A stricter version of R4. Returning on the day of receipt is unusual for shipped orders |
| R12 | `kept_quantity` = `quantity` − `returned_quantity` ≥ 0 | DOC | Hard | Follows from R1. This is the quantity used in D2 and D3 |
| R13 | In products: `unit_cost` < `list_price` | INF | Soft | The catalog is expected to have a positive margin |

---

## 7. Within-group rules (`G`)

### 7.1 Per order (group by `order_id`)

| ID | Rule | Source | Strength |
|---|---|---|---|
| G1 | Exactly one distinct `customer_id` | DOC | Hard |
| G2 | Exactly one distinct `order_date` | DOC | Hard |
| G3 | Exactly one distinct `sales_channel` | INF | Hard |
| G4 | Exactly one distinct `delivery_days` | DOC | Hard |
| G5 | Exactly one distinct non-blank `region_at_order` | INF | Hard |
| G6 | The `line_number` values form exactly the sequence 1, 2, …, n with no gaps or repeats | DOC | Hard |
| G7 | No product appears twice in the same order | INF | Soft |
| G8 | At most one distinct `return_date` among returned lines | INF | Soft (see Q1) |
| G11 | Exactly one distinct `discount_pct` | OBS | Soft. If it holds, the discount is effectively order-level (Q6) |
| G12 | Number of lines in an order is between 1 and the observed maximum of 3 | OBS | Soft |

When counting distinct values per order, include blanks (for example `nunique(dropna=False)`). Otherwise an order where one line has a region and another line is blank passes the check without anyone noticing. G5 deliberately excludes blanks, because blank regions are tested separately by T5.

### 7.2 Per customer (group by `customer_id`)

| ID | Rule | Source | Strength |
|---|---|---|---|
| G9 | `signup_date` < the customer's first `order_date` | DOC | Hard |
| G10 | `region_at_order` is constant across the customer's orders | OBS | Soft. A customer could move, so confirm before relying on this |

### 7.3 Per product (group by `product_id`)

| ID | Rule | Source | Strength |
|---|---|---|---|
| G13 | `category_at_sale` is the same on every line for the product, ignoring case | INF | Soft. Combined with T3 it shows whether a mismatch is a case problem or a real recategorization |
| G14 | `unit_cost_at_sale` is the same on every line for the product, across all years | OBS | Soft. If it holds, T4 should hold too |
| G15 | `unit_price` is the same within each product × order year × `sales_channel` | OBS | Soft. If it holds, prices follow a schedule. Use it to read T6 and T8 |

---

## 8. Cross-table rules (`T`)

| ID | Rule | Source | Strength | Notes |
|---|---|---|---|---|
| T1 | Every `lines.customer_id` exists in `customers` | DOC | Hard | Referential integrity |
| T2 | Every `lines.product_id` exists in `products` | DOC | Hard | Referential integrity |
| T3 | `category_at_sale` = `products.category` | INF | Soft | "Catalog fields are reference values; transaction fields describe recorded sales" [DOC], so a real recategorization is possible. Compare exactly **and** ignoring case, so that case problems are counted separately from true mismatches |
| T4 | `unit_cost_at_sale` = `products.unit_cost` | INF | Soft | Costs can change over time. A difference isn't automatically an error |
| T5 | `region_at_order` = `customers.region` | INF | Soft | This is the rule that would justify filling blanks from the customer table. Measure how often it holds on non-blank rows **before** using it to fill anything |
| T6 | `unit_price` vs `products.list_price` | INF | Report | Describe the ratio `unit_price / list_price` by year × channel. A consistent pattern suggests a pricing policy rather than an error |
| T7 | Registered customers with no lines exist | DOC | Report | Allowed. Count them and keep them in the customer table |
| T8 | `unit_price` ≥ `products.list_price` | OBS | Soft | `unit_price` is the price *before* discount, so a price below list would mean an undocumented discount. Discounts belong in `discount_pct` |
| T9 | `orders.signup_date` comes from the customer table, never from the lines | DOC | Hard | The signup date is a customer attribute. It doesn't change between orders |

---

## 9. Inter-field logic models

These four models connect the individual rules. Every row should satisfy all of them at once.

### 9.1 Timeline model

```
signup_date  <  2024-01-01  ≤  order_date  ≤  receipt_date  ≤  return_date  ≤  OBS_END
   (V7)                          (V5)     +delivery_days    (R4)            (V6, R9)
                                               ↑
                         Store: delivery_days = 0 (R5); shipped: ≥ 1 (R6)
```

| Pair | Constraint | Rule |
|---|---|---|
| `signup_date` → first `order_date` | Signup comes strictly before the first order | G9 |
| `order_date` → `receipt_date` | Receipt is `order_date` plus `delivery_days`, which is ≥ 0 | V16, R5, R6 |
| `receipt_date` → `return_date` | Return comes on or after receipt | R4, R11 |
| `order_date` → `return_date` | Return comes on or after the order. This still holds if `delivery_days` is wrong | R3 |
| any date → `OBS_END` | Nothing is observed after 2027-02-28 | V6, R9 |
| `order_date` → `SALE_END` | No sales after 2026-12-31 | V5 |

Check R3 as well as R4. If R3 passes but R4 fails, the likely problem is `delivery_days`. If both fail, the likely problem is `return_date`.

### 9.2 Quantity model

```
quantity (≥1)  =  kept_quantity (≥0)  +  returned_quantity (≥0)

returned_quantity = 0   ⇔  return_date = ∅               (R2)
returned_quantity > 0   ⇒  return_date ≥ receipt_date    (R4)
```

The possible combinations, and what each one means:

| `returned_quantity` | `return_date` | Valid? | Interpretation |
|---|---|---|---|
| 0 | ∅ | ✅ | No return |
| 1..`quantity` | a date | ✅ (if R4 holds) | Partial or full return |
| 0 | a date | ❌ R2 | Either the quantity or the date is wrong. Unresolved unless other evidence exists |
| > 0 | ∅ | ❌ R2 | The return date is missing. Unresolved |
| > `quantity` | any | ❌ R1 | Impossible. Unresolved |

### 9.3 Money model

```
products.unit_cost  <  products.list_price  ≤  unit_price               (R13, T8)
net_unit_price  =  unit_price × (1 − discount_pct)
unit_margin     =  net_unit_price − unit_cost_at_sale    (may be < 0, R7)
line_revenue    =  quantity × net_unit_price             (D1)
net_revenue     =  kept_quantity × net_unit_price        (D2)
gross_profit    =  kept_quantity × unit_margin           (D3)
```

What each relationship implies:

- `0 ≤ net_revenue ≤ line_revenue`. The two are equal when nothing was returned.
- `gross_profit = net_revenue − kept_quantity × unit_cost_at_sale`. Check this identity to catch formula slips.
- If G14 and T4 hold, `unit_cost_at_sale` can be taken from the catalog.
- If G15 holds, any T6 premium is a price-schedule effect by year and channel, not something that varies line by line.

### 9.4 Which field determines which

`A → B` means "knowing A fixes B". If two rows have the same A but different B, that's a rule break.

| Determinant | Determined fields | Rules | Source |
|---|---|---|---|
| `line_id` | every column | K1, K2 | DOC |
| `(order_id, line_number)` | every line column | K4 | INF |
| `order_id` | `customer_id`, `order_date`, `sales_channel`, `delivery_days`, `region_at_order` | G1–G5 | DOC / INF |
| `order_id` | `discount_pct` | G11 | OBS |
| `order_id` | `return_date` (among returned lines) | G8 | INF (Q1) |
| `customer_id` | `signup_date`, `region`, `customer_type`, `acquisition_channel` | K5 | DOC |
| `customer_id` | `region_at_order` | G10, T5 | OBS / INF |
| `product_id` | `category`, `list_price`, `unit_cost` | K6 | DOC |
| `product_id` | `category_at_sale` (ignoring case), `unit_cost_at_sale` | G13, G14, T3, T4 | INF / OBS |
| `(product_id, year, sales_channel)` | `unit_price` | G15 | OBS |
| `sales_channel` | whether `delivery_days` is 0 or ≥ 1 | R5, R6 | DOC / INF |

These dependencies are also what make values **recoverable**. A blank B can be filled only from a reliable A → B, and only after you've measured that the dependency holds on the non-blank rows. Examples are T5 for region and G13 for category.

---

## 10. Observation window and censoring (`C`)

Outcomes are observed only through `OBS_END`, so recent orders have had less time to show a return.

| ID | Rule | Source | Strength | Notes |
|---|---|---|---|---|
| C1 | Every order's delivery is observed: `receipt_date` ≤ `OBS_END` | DOC | Hard | Same as R9. Repeated here for completeness |
| C2 | A line's return outcome is **fully observed** only if `receipt_date` + the maximum return window ≤ `OBS_END` | INF | Report | Add a `return_window_complete` flag. Return rates for late-2026 orders may be too low |
| C3 | Future-purchase labels are unavailable when the outcome window extends past `SALE_END` | DOC | Hard (for features) | Leave them blank. Don't fill them with 0 |
| C4 | Historical features use only strictly earlier orders. A customer's first observed order has no history | DOC | Hard (for features) | Prevents data leakage |

Use the maximum lag measured in R10 for C2's "maximum return window".

---

## 11. Derived measures (`D`)

Formulas come from `DATA_DICTIONARY.md`. Round **each line** to 2 decimals before adding anything up. Keep full precision while multiplying, and use half-up rounding (Python's `Decimal` with `ROUND_HALF_UP`) rather than Python's default banker's rounding.

| ID | Measure | Formula | Constraints |
|---|---|---|---|
| D1 | `line_revenue` | `quantity × unit_price × (1 − discount_pct)` | > 0 |
| D2 | `net_revenue` | `(quantity − returned_quantity) × unit_price × (1 − discount_pct)` | 0 ≤ D2 ≤ D1. Equals D1 when `returned_quantity` = 0 |
| D3 | `gross_profit` | `(quantity − returned_quantity) × (unit_price × (1 − discount_pct) − unit_cost_at_sale)` | 0 when everything was returned. Can be negative (see R7) |
| D4 | `order_value` | Sum of D1 over the lines of a validated order | Equals the sum of the order's line revenues |
| D5 | `customer_order_count` | Number of distinct validated `order_id`s | **Not** the number of lines [DOC] |
| D6 | `price_vs_list` | `unit_price / products.list_price` | Report only (T6) |
| D7 | `receipt_date` | `order_date + delivery_days` | Used in R4, R9, C2 |
| D8 | `return_lag_days` | `return_date − receipt_date` | ≥ 0 when present. Used in R10 and P3 |
| D9 | `kept_quantity` | `quantity − returned_quantity` | ≥ 0 (R12) |
| D10 | `is_returned` | `returned_quantity > 0` | Agrees with whether `return_date` is present (R2) |

---

## 12. Plausibility checks (`P`, report only)

Cleaning keeps only data-quality checks, run on training rows (orders up to `TRAIN_END` = 2026-09-30), each with a trigger fixed in advance. A tripped trigger means "look", not "fix". Descriptive reports belong in EDA (marked **EDA**); they are recorded as not applicable in cleaning.

| ID | Check | Why |
|---|---|---|
| P1 | `quantity` outliers above Q3 + 3×IQR (raw scale) | Bulk orders may be legitimate. Review them; don't drop them |
| P2 | **EDA.** `delivery_days` distribution by channel, measured on orders (not lines) | Describes the business (the Marketplace slowdown is a finding), not data quality |
| P3 | Return lag distribution (D8). **Trigger:** any lag outside 0…`MAX_LAG` | Long tails or sudden jumps point to date problems |
| P4 | Lines and orders per month. **Trigger:** a month below half the median monthly orders | Gaps or spikes point to missing or duplicated extracts |
| P5 | Blank rate per field by source year and by channel. **Trigger:** rates differ more than 2× between years or between channels. **Result (training rows):** both tripped on `region_at_order`. Blanks occur only on Marketplace, at a steady 11% (11.4%, 10.9%, 11.3%); the yearly rise (2.5% → 4.9% → 6.9%) is Marketplace's share growing (22% → 45% → 61% of lines). All 250 filled in stage 9b (205 from the order, 45 from the customer) | A blank rate that rises over time suggests the extraction process drifted. A rate tied to one channel suggests a system-specific problem. Here it is a Marketplace system trait plus channel mix, not drift; channel mix goes to EDA (plan decision 11) |
| P6 | **EDA.** Return rate by year (overall only); by channel or category belongs in half-A exploration | Compares a cause with the outcome, so not on cleaning's data |
| P7 | Distinct customers and products per year, with months covered | A sudden drop points to an extract problem rather than a business change. Report only: 2026 has 9 training months |
| P8 | `quantity` outliers outside the log-scale fences (line) | Pairs with P1. Raw-only flags come from the skew, not from bad rows |
| P9 | `line_revenue` outliers outside the log-scale fences (line) | Money is built by multiplying, so judge it on the log scale |
| P10 | `order_value` outliers outside the log-scale fences (order) | Main money field at order grain |
| P11 | `total_quantity` outliers outside the log-scale fences (order) | Bulk buying shows up here, not on single lines |
| P12 | `order_net_revenue` outliers outside the log-scale fences, **orders with net revenue > 0** (order) | Fully returned orders (net 0) are a separate group: count them, don't flag them |
| P13 | **EDA.** `order_gross_profit` distribution and raw 3×IQR counts (order) | Can be negative (R7), so no log; describe only |
| P14 | Orders per customer outside the raw fences (customer, training orders) | A small count, not built by multiplying |
| P15 | Total spend per customer outside the log-scale fences (customer, training orders) | Money at customer grain |
| P16 | Lost revenue (`order_value − order_net_revenue`) outside the log-scale fences, **returned orders only** | Mostly zeros otherwise |
| P17 | **EDA.** Raw-scale flags (P1, P10, P11) by `customer_type` | Asks whether flagged rows come from a different buying process |

### Outlier rule (fixed before running)

- **Rule:** flag below Q1 − 3×IQR or above Q3 + 3×IQR, computed on the log scale. The same rule at every level. Zeros (fully returned orders, non-returned orders' lost revenue) are a separate group: detect among positive values and count the zeros. `log1p` would flag every zero as a low outlier.
- **Why log:** quantities and money grow by multiplying (units × price × discount), so the raw scale over-flags the right tail and its lower fence is usually negative. On the log scale a fence reads as "more than about *x* times the typical value".
- **Why 3, not 1.5:** 1.5×IQR flags about 0.7% of normal data by chance; 3 flags only extreme values.
- **Not used:** median/MAD. On small whole-number quantities the MAD is tiny and flags far too many rows.
- **No rule:** `line_count` (1–3), `discount_pct` (fixed set, V14), `delivery_days` (P2 by channel, in EDA), `unit_price` (T6, T8 against the catalog).
- **Fences from the training period:** Q1 and Q3 come from orders up to `TRAIN_END` (2026-09-30) and the fences are applied to all rows, so nothing estimated sees the Q4 2026 test set. Any later step that drops or caps rows learns its fences the same way.
- **Raw scale is unstable on small counts:** for line quantity, training rows give Q1 = 2 instead of 1, which moves the raw fence from 13 to 10 units and P1 from 25 to 74 flags. The log rule gives 0 either way.
- **Treatment:** report only. A flag that passes every error rule (T4, T6/T8, R, D checks) is a legitimate value and is kept (Q8). Deleting is only for errors. Whether flagged rows come from a different buying process (P17) is answered in EDA.

---

## 13. Rule run order

Run the rules in this order. Each stage assumes the earlier stages already passed.

```
1. F1–F3, F6–F7   files and headers line up
2. V1–V4, V17     values parse, IDs are well-formed, required fields are present
3. K2 → K1 → K3   exact duplicates first, then key conflicts; also K4–K6
4. F8             row-level match against the reference copy (needs unique keys)
5. V5–V16, V18    allowed values and ranges
6. T1–T2          foreign keys (needed for every later join)
7. G1–G15         consistency within orders, customers and products
8. R1–R13, F4     within-row logic (some rules need the products join)
9. T3–T9          comparisons with the reference tables
10. D1–D10        derived measures (only on rows that passed stages 1–9)
11. C1–C4, P1, P3–P5, P7–P9   censoring flags, line outliers, data-quality reports with triggers
12. P10–P12, P14–P16          outliers at order and customer level (after the orders table is built)

Values estimated from data (outlier fences, the T5 agreement rate, `MAX_LAG`) are learned on orders up to `TRAIN_END` (2026-09-30) and applied to all rows. P2, P6, P13 and P17 run in EDA.
```

Why the order matters:

- Duplicates inflate every group count, so K2 runs before the G rules.
- A dropped duplicate can create a gap in an order's line numbers, so run G6 after the K rules, never before.
- Joins to customers and products depend on T1 and T2.
- Derived measures computed on unparsed or duplicated rows silently propagate the errors.

---

## 14. Worked examples

These rows are invented to show how each rule behaves. They are not taken from the files.

### R2, R3, R4: returns

| quantity | returned | order_date | delivery_days | return_date | R1 | R2 | R3 | R4 | Read as |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 0 | 2025-03-01 | 4 | ∅ | ✅ | ✅ | — | — | No return |
| 3 | 1 | 2025-03-01 | 4 | 2025-03-15 | ✅ | ✅ | ✅ | ✅ | Valid partial return |
| 3 | 1 | 2025-03-01 | 4 | 2025-03-03 | ✅ | ✅ | ✅ | ❌ | Returned before receipt. Suspect `delivery_days` or `return_date` |
| 3 | 1 | 2025-03-01 | 4 | 2025-02-20 | ✅ | ✅ | ❌ | ❌ | Returned before the order. The date is wrong |
| 3 | 0 | 2025-03-01 | 4 | 2025-03-15 | ✅ | ❌ | — | — | A date with no returned units |
| 3 | 5 | 2025-03-01 | 4 | 2025-03-15 | ❌ | ✅ | ✅ | ✅ | Returned more than was bought |

### G5 and T5: region (customer C9 is registered as North)

| order | line | region_at_order | G5 | T5 | Treatment |
|---|---|---|---|---|---|
| O1 | 1 | North | ✅ | ✅ | — |
| O1 | 2 | ∅ | ✅ (blanks are excluded) | — | Fill from the same order's other lines ("North"), then fill source = order |
| O2 | 1 | ∅ | ✅ | — | Fill from `customers.region`, but only if T5 holds on non-blank rows. Fill source = customer |
| O3 | 1 | North | ❌ | ✅ | |
| O3 | 2 | South | ❌ | ❌ | A conflict within the order. Unresolved, so flag it rather than guess |

### G6: line numbering

| Lines in the order | `line_number` values | G6 | Likely cause |
|---|---|---|---|
| 3 | 1, 2, 3 | ✅ | — |
| 4 | 1, 2, 2, 3 | ❌ | An exact duplicate of line 2. Recheck after K2 |
| 2 | 1, 3 | ❌ | A missing line (extract incomplete). Unresolved |

---

## 15. Treatment guide, lineage and issue log

### Four kinds of rule break

Classify every break before acting on it. These four kinds match the Scenario 04 cleaning brief.

| Kind | Test question | Typical treatment | What to keep |
|---|---|---|---|
| **Format** | Is the value right but written the wrong way (case, whitespace, type)? | Normalize it | `<field>_raw` column plus a flag |
| **Recoverable** | Is it wrong or missing, but a trusted source gives the correct value, **and you've measured that the source agrees** (see §9.4)? | Fill or correct it from that source | `<field>_raw`, a flag, and a `fill_source` column |
| **Unresolved** | Is it wrong, with no trustworthy way to know the correct value? | Keep it and flag it. Exclude it only in the analyses it affects | Flag only |
| **Legitimate** | Is it unusual but consistent with how the business works? | Keep it unchanged | Note it in the issue log as Report |

Exact duplicates (K2) are the one case where dropping rows is the default. Even then, log the `audit_id`s you dropped and reconcile the totals.

### Lineage and flag columns

| Column | Added at | Meaning |
|---|---|---|
| `source_file` | load | The annual file the row came from |
| `source_row` | load | Row number within that CSV. Starts at 2, because row 1 is the header |
| `audit_id` | load | Unique row number. It stays unique even when `line_id` repeats |
| `<field>_raw` | any fix | The value before cleaning, for every field you change |
| `<field>_fill_source` | fill | Where a filled value came from, e.g. `order`, `customer`, `catalog` |
| `flag_<rule_id>` | validation | `True` where the row breaks that rule after cleaning |
| `is_dropped`, `drop_reason` | K2 | Kept in an audit table for dropped rows, not in the clean output |

### Issue log columns

`rule_id`, `table`, `field`, `rule`, `source`, `strength`, `kind`, `rows_affected`, `orders_affected`, `treatment`, `rows_after_cleaning`, `notes`

### Reconciliation checks after cleaning

1. Raw rows − dropped rows = clean rows.
2. Total `quantity` and total D1 differ from raw only by the dropped rows' share.
3. Every Hard rule that has a recoverable treatment shows 0 rows after cleaning.
4. Distinct `order_id` count is unchanged, unless an order consisted entirely of dropped rows.
5. Distinct `customer_id` and `product_id` counts are unchanged.
6. The clean file matches `order_lines.csv` after the same cleaning steps are applied to it. This is an independent second path through the pipeline.

---

## 16. Clean output schema

### `lines_clean`: one row per validated line

All §3.1 fields with their **Parse as** types, plus:

- D6–D10, and D1–D3 rounded to 2 dp
- every lineage and flag column from §15
- `return_window_complete` (C2)

### `orders_clean`: one row per order

| Column | How it's built from lines | Valid only if |
|---|---|---|
| `order_id` | group key | — |
| `customer_id`, `order_date`, `sales_channel`, `delivery_days`, `region_at_order` | the single value | G1–G5 pass. Otherwise flag the order |
| `discount_pct` | the single value | G11 passes |
| `receipt_date` | `order_date + delivery_days` | — |
| `line_count` | count of lines | G6 passes |
| `total_quantity`, `total_returned_quantity` | sum | — |
| `order_value` (D4), `order_net_revenue`, `order_gross_profit` | sum of the per-line values, each rounded to 2 dp first | — |
| `any_return` | any `is_returned` | — |
| `order_return_date` | the single value among returned lines | G8 passes. Otherwise use the latest date and flag the order (Q1) |
| `customer_type`, `acquisition_channel`, `region` | joined from customers | T1 passes |
| `flag_any` | any line-level flag in the order | — |

---

## 17. Open questions in the documentation

These can't be settled from the documentation alone. Write down your decision and the evidence for it.

| ID | Question | Why it matters |
|---|---|---|
| Q1 | Is `return_date` one value per **order**, like `delivery_days`, or one per **line**? The docs say "Date returned units were returned together". | Decides whether G8 is a Hard rule or a Soft one, and how `order_return_date` is built |
| Q2 | Is `region_at_order` meant to equal the registered region, or can it differ legitimately, for example after a move? | Decides whether T5 can justify filling blank regions |
| Q3 | Is `category_at_sale` allowed to differ from the catalog beyond case differences? | Decides whether T3 breaks are format problems or legitimate history |
| Q4 | Is `unit_price` above `list_price` a pricing policy or an error? | Decides how to treat the T6, T8 and G15 results |
| Q5 | Should orders with only partly valid lines be kept whole, split, or flagged? | Affects D4 and every order-level analysis |
| Q6 | If G11 holds, should `discount_pct` be modelled as an order-level attribute? | Affects feature design and whether discount is analyzed per order or per line |
| Q7 | Does `unit_cost_at_sale` ever legitimately differ from the catalog cost (G14, T4)? | Decides whether gross profit can rely on catalog cost when the line value is missing |
| Q8 | Are rows flagged as outliers errors, or real values from a different buying process? | Decides whether flagged rows are kept as they are or reported as a segment (P1, P8–P17) |
