"""Chart data for cleaning_page.html, computed from the cleaned outputs (never typed by hand)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
CLEAN = HERE / "data" / "clean"
TRAIN_END = pd.Timestamp("2026-09-30")
K = 3  # 3xIQR, as in the notebook


def fence(s, log):
    """Upper 3xIQR fence learned on s (raw or log scale), returned on the raw scale."""
    x = np.log(s) if log else s
    q1, q3 = x.quantile([0.25, 0.75])
    hi = q3 + K * (q3 - q1)
    return float(np.exp(hi) if log else hi)


def main():
    lines = pd.read_csv(CLEAN / "lines_clean.csv", parse_dates=["order_date"], keep_default_na=False, na_values=[""])
    orders = pd.read_csv(CLEAN / "orders_clean.csv", parse_dates=["order_date"])
    res = json.loads((CLEAN / "cleaning_results.json").read_text(encoding="utf-8"))
    tl, to = lines.order_date <= TRAIN_END, orders.order_date <= TRAIN_END

    lag = lines.loc[tl, "return_lag_days"].dropna().astype(int)
    days = list(range(0, 23))
    lag_n = [int((lag == d).sum()) for d in days]

    q = lines.quantity
    qmax = 33
    raw_q, log_q = fence(q[tl], False), fence(q[tl], True)
    qty = dict(q=list(range(1, qmax + 1)), train=[int(((q == v) & tl).sum()) for v in range(1, qmax + 1)],
               test=[int(((q == v) & ~tl).sum()) for v in range(1, qmax + 1)], raw_fence=raw_q, log_fence=round(log_q, 2),
               raw_flags=int((q > raw_q).sum()), max=int(q.max()))

    m = orders[to].groupby(orders.order_date.dt.to_period("M")).size()
    monthly = dict(month=[str(p) for p in m.index], orders=[int(v) for v in m], median=float(m.median()),
                   trigger=float(m.median() / 2), min=int(m.min()), min_month=str(m.idxmin()))

    t = lines[tl]
    blank_row = t.region_at_order_raw.isna()
    yr, mk = t.order_date.dt.year, t.sales_channel == "Marketplace"
    years = sorted(yr.unique().tolist())
    blank = dict(year=years, all=[round(float(blank_row[yr == y].mean()), 4) for y in years],
                 mkt=[round(float(blank_row[(yr == y) & mk].mean()), 4) for y in years],
                 others=[round(float(blank_row[(yr == y) & ~mk].mean()), 4) for y in years],
                 share=[round(float(mk[yr == y].mean()), 4) for y in years], n=int(len(t)))

    v = orders.order_value
    edges = np.round(np.arange(1.875, 6.0001, 0.125), 3)
    raw_v, log_v = fence(v[to], False), fence(v[to], True)
    big = orders.loc[v.idxmax()]
    order_value = dict(lo=edges[:-1].tolist(), hi=edges[1:].tolist(),
                       train=np.histogram(np.log10(v[to]), edges)[0].tolist(), test=np.histogram(np.log10(v[~to]), edges)[0].tolist(),
                       median=float(v[to].median()), raw_fence=round(raw_v, 2), log_fence=round(log_v, 2),
                       raw_flags=int((v > raw_v).sum()), raw_flags_test=int(((v > raw_v) & ~to).sum()),
                       largest=dict(id=big.order_id, value=float(big.order_value)), n=int(len(orders)), n_train=int(to.sum()))

    names = {"P9": ["Line revenue", "รายได้ต่อรายการ"], "P10": ["Order value", "มูลค่าออเดอร์"], "P11": ["Units per order", "จำนวนชิ้นต่อออเดอร์"],
             "P12": ["Net revenue per order", "รายได้สุทธิต่อออเดอร์"], "P14": ["Orders per customer", "จำนวนออเดอร์ต่อลูกค้า"],
             "P15": ["Spend per customer", "ยอดซื้อต่อลูกค้า"], "P16": ["Revenue lost to returns", "รายได้ที่เสียจากการคืน"]}
    flags = [dict(rule="P1/P8", en="Line quantity", th="จำนวนชิ้นต่อรายการ", raw=qty["raw_flags"], log=0)]
    for r in res["outliers"]["rules"]:
        if r["rule_id"] in names:
            flags.append(dict(rule=r["rule_id"], en=names[r["rule_id"]][0], th=names[r["rule_id"]][1], raw=r["raw_flags"],
                              log=r["flags_low"] + r["flags_high"]))

    out = dict(lag=dict(days=days, n=lag_n, n_check=int(lines.loc[tl, "return_date"].notna().sum()), max=int(lag.max()), min=int(lag.min())),
               qty=qty, monthly=monthly, blank=blank, order_value=order_value, flags=flags)
    (HERE / "page_charts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote page_charts.json")


if __name__ == "__main__":
    main()
