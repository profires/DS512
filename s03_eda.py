"""Run explore, confirm, robustness and summarize in order. See ANALYSIS_PLAN.md."""
import hashlib
import s03_robustness as rb
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.tree import DecisionTreeClassifier
from statsmodels.stats.contingency_tables import SquareTable
from statsmodels.stats.multitest import multipletests

SRC = Path(__file__).parent
CLEAN = SRC / "data" / "clean"
HERE = Path(os.environ.get("S03_EDA_HOME", SRC))  # where questions and outputs live; overridable for checks
OUT = HERE / "eda_outputs"
SEED = 2026
TEST_START = pd.Timestamp("2026-10-01")
HYP = HERE / "EDA_QUESTIONS.md"
RULES = HERE / "EDA_DECISION_RULES.md"
FUP = HERE / "EDA_FOLLOWUPS.md"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jdump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x), ensure_ascii=False), encoding="utf-8")


# ============================================================ load, reconcile, split
def load():
    orders = pd.read_csv(CLEAN / "orders_clean.csv", parse_dates=["order_date", "receipt_date", "order_return_date", "signup_date"])
    lines = pd.read_csv(CLEAN / "lines_clean.csv", parse_dates=["order_date", "receipt_date", "return_date"], keep_default_na=False, na_values=[""])
    results = json.loads((CLEAN / "cleaning_results.json").read_text(encoding="utf-8"))
    return orders, lines, results


def reconcile(orders, lines, results):
    """Counts must match the cleaning results, and order totals must equal line totals."""
    c = results["counts"]
    s = {"orders": int(orders.order_id.nunique()), "customers": int(orders.customer_id.nunique()), "lines": len(lines),
         "net_revenue": round(float(orders.order_net_revenue.sum()), 2), "net_revenue_lines": round(float(lines.net_revenue.sum()), 2)}
    bad = [k for k, want in [("orders", c["orders"]), ("customers", c["customers_with_orders"]), ("lines", c["clean_lines"])] if s[k] != want]
    if abs(s["net_revenue"] - s["net_revenue_lines"]) > 0.01:
        bad.append("net_revenue orders vs lines")
    if bad:
        raise SystemExit(f"reconcile failed: {bad} {s}")
    return s


def make_splits(orders):
    """Q4 2026 → test; training customers split 50/50 by SEED; a customer's training orders all go to one half."""
    o = orders.copy()
    train = o.order_date < TEST_START
    cust = np.array(sorted(o.loc[train, "customer_id"].unique()))
    np.random.default_rng(SEED).shuffle(cust)
    half = dict(zip(cust, ["A"] * (len(cust) // 2) + ["B"] * (len(cust) - len(cust) // 2)))
    o["set"] = np.where(train, o.customer_id.map(half), "test")
    return o


def split_summary(orders):
    """Sizes only, never outcomes: orders, customers, years and channel mix per set."""
    o = orders
    out = {}
    for s, g in o.groupby("set"):
        out[s] = {"orders": len(g), "customers": int(g.customer_id.nunique()),
                  "orders_by_year": g.order_date.dt.year.value_counts().sort_index().to_dict(),
                  "channel_share": g.sales_channel.value_counts(normalize=True).round(4).sort_index().to_dict()}
    out["adds_up"] = sum(out[s]["orders"] for s in ("test", "A", "B")) == len(o)
    return out


# ============================================================ profiles (training rows, one variable at a time)
def _q(s):
    return {k: round(float(v), 2) for k, v in s.quantile([0.05, 0.25, 0.5, 0.75, 0.95]).items()} | {"mean": round(float(s.mean()), 2), "n": int(s.size)}


def profiles(orders, lines):
    """Single-variable profiles on half A, after the questions are written (decision 13); delivery uses shipped orders only (decision 10)."""
    o, l = orders.assign(year=orders.order_date.dt.year), lines.assign(year=lines.order_date.dt.year)
    sh = o[o.sales_channel != "Store"]
    dbc = sh[sh.order_date.dt.month <= 9].groupby(["sales_channel", "year"]).delivery_days.agg(["median", "mean", "count"]).reset_index()
    dbc.columns = ["channel", "year", "median", "mean", "n"]
    trig = []
    for ch, g in dbc.groupby("channel"):
        g = g.sort_values("year")
        for (y0, m0), (y1, m1) in zip(g[["year", "median"]].values[:-1], g[["year", "median"]].values[1:]):
            trig.append({"channel": ch, "from": int(y0), "to": int(y1), "move_days": float(m1 - m0), "tripped": bool(abs(m1 - m0) > 2)})
    rr = o[o.order_date.dt.month <= 9].groupby("year").agg(return_rate=("any_return", "mean"), n=("order_id", "count"), last_month=("order_date", lambda d: int(d.dt.month.max()))).reset_index()
    c = o.groupby("customer_id").agg(orders=("order_id", "count"), spend=("order_net_revenue", "sum"), signup=("signup_date", "first"), first=("order_date", "min"))
    q = o.assign(quarter=o.order_date.dt.to_period("Q").astype(str)).pivot_table(index="quarter", columns="sales_channel", values="order_net_revenue", aggfunc="sum")
    q = q.reindex(columns=CHANNELS).fillna(0).sort_index()
    return {
        "missing": o.isna().sum().to_dict(),
        "gross_order": _q(o.order_value),
        "frequencies": {k: o[k].value_counts().to_dict() for k in ["sales_channel", "any_return", "region_at_order"]},
        "category_lines": l.category_at_sale.value_counts().to_dict(),
        "customer_types": o.drop_duplicates("customer_id").customer_type.value_counts().to_dict(),
        "channel_revenue_by_quarter": [{"quarter": k} | {c: round(float(r[c]), 2) for c in CHANNELS} for k, r in q.iterrows()],
        "delivery_by_channel": dbc.round(2).to_dict("records"),
        "delivery_trigger": trig,
        "return_rate_by_year": rr.round(4).to_dict("records"),
        "gross_profit": _q(o.order_gross_profit) | {"share_negative": round(float((o.order_gross_profit < 0).mean()), 4)},
        "grain_distributions": {
            "order": {"net_revenue": _q(o.order_net_revenue), "units": _q(o.total_quantity), "lines": o.line_count.value_counts().sort_index().to_dict(),
                      "discount": o.discount_pct.value_counts().sort_index().to_dict(), "delivery_shipped": _q(sh.delivery_days),
                      "share_returned": _q((o.total_returned_quantity / o.total_quantity))},
            "line": {"price_vs_list": _q(l.price_vs_list), "quantity": _q(l.quantity), "line_revenue": _q(l.line_revenue),
                     "line_margin": _q((l.gross_profit / l.net_revenue).where(l.net_revenue > 0).dropna())},
            "customer": {"orders": _q(c.orders), "spend": _q(c.spend), "tenure_days_at_first_order": _q((c["first"] - c.signup).dt.days)},
        },
        "flags_by_ctype": o.groupby("customer_type").agg(flag_rate=("flag_any", "mean"), n=("order_id", "count")).round(4).reset_index().to_dict("records"),
    }


def distributions(orders_h):
    """Shape of each tested measure on half A: histogram, mean, median, skew, normality p, share held by the top 5%."""
    o = orders_h
    m = {"order_net_revenue": (o.order_net_revenue, False), "units": (o.total_quantity, True),
         "gp_per_unit": (o.order_gross_profit / o.total_quantity, False),
         "delivery_days_shipped": (o[o.sales_channel != "Store"].delivery_days, True),
         "orders_per_customer": (o.groupby("customer_id").size(), True)}
    out = {}
    for k, (v, disc) in m.items():
        v = v.dropna().astype(float)
        edges = np.arange(v.min() - 0.5, v.max() + 1.5, 1.0) if disc else np.histogram_bin_edges(v, bins=40)
        counts, _ = np.histogram(v, bins=edges)
        top = v.sort_values(ascending=False).head(max(1, len(v) // 20))
        out[k] = {"n": int(v.size), "mean": round(float(v.mean()), 2), "median": round(float(v.median()), 2), "skew": round(float(stats.skew(v)), 4),
                  "normal_p": float(stats.normaltest(v).pvalue), "top5_share": round(float(top.sum() / v.sum()), 4), "discrete": disc,
                  "edges": [round(float(x), 2) for x in edges], "counts": [int(x) for x in counts]}
    return out


def mean_vs_rank(orders_h):
    """Mean-based vs rank-based versions of three tests on half A, to show whether the choice changes the answer (comparison only, no model)."""
    o = orders_h
    gpu = o.order_gross_profit / o.total_quantity
    pair = lambda x, y: {"pearson": round(float(stats.pearsonr(x, y)[0]), 4), "spearman": round(float(stats.spearmanr(x, y)[0]), 4)}
    g = [x.values for _, x in o.groupby("sales_channel").order_value]
    return {"discount_units": pair(o.discount_pct, o.total_quantity), "discount_gp_unit": pair(o.discount_pct, gpu),
            "value_by_channel": {"anova_p": float(stats.f_oneway(*g).pvalue), "kruskal_p": float(stats.kruskal(*g).pvalue)}}


def company_totals(orders):
    """Full-year company totals the business already knows (trigger and SMART baseline only)."""
    y = orders.groupby(orders.order_date.dt.year).agg(gross=("order_value", "sum"), net=("order_net_revenue", "sum"), gp=("order_gross_profit", "sum"), orders=("order_id", "count"))
    y["margin"] = y.gp / y.net
    return y.round(4).reset_index(names="year").to_dict("records")


# ============================================================ KPI tree (half A, Jan–Sep like-for-like)
def _shift_share(s0, r0, s1, r1):
    """Midpoint shift-share: change in Σ s·r = Σ s̄·Δr (within) + Σ Δs·r̄ (mix), exact."""
    idx = s0.index.union(s1.index)
    s0, r0, s1, r1 = (x.reindex(idx).fillna(0) for x in (s0, r0, s1, r1))
    within, mix = float(((s0 + s1) / 2 * (r1 - r0)).sum()), float(((s1 - s0) * (r0 + r1) / 2).sum())
    return {"r0": float((s0 * r0).sum()), "r1": float((s1 * r1).sum()), "change": float((s1 * r1).sum() - (s0 * r0).sum()), "within": within, "mix": mix,
            "by_channel": {c: {"share0": round(float(s0[c]), 4), "share1": round(float(s1[c]), 4), "rate0": round(float(r0[c]), 4), "rate1": round(float(r1[c]), 4)} for c in idx}}


def kpi_tree(orders_h, y0, y1):
    """net = customers × orders per customer × average order (gross) × kept share; log contributions scaled to THB add up exactly."""
    o = orders_h[orders_h.order_date.dt.month <= 9]
    lv = {}
    for y in (y0, y1):
        g = o[o.order_date.dt.year == y]
        lv[y] = {"customers": g.customer_id.nunique(), "orders": len(g), "gross": g.order_value.sum(), "net": g.order_net_revenue.sum()}
        lv[y] |= {"orders_per_customer": lv[y]["orders"] / lv[y]["customers"], "avg_order": lv[y]["gross"] / lv[y]["orders"], "kept_share": lv[y]["net"] / lv[y]["gross"]}
    a, b = lv[y0], lv[y1]
    total = float(b["net"] - a["net"])
    logs = {k: np.log(b[k] / a[k]) for k in ("customers", "orders_per_customer", "avg_order", "kept_share")}
    lt = float(np.log(b["net"] / a["net"]))
    branches = {k: float(v / lt * total) for k, v in logs.items()}
    ch = {}
    for y in (y0, y1):
        g = o[o.order_date.dt.year == y].groupby("sales_channel").agg(n=("order_id", "count"), gross=("order_value", "sum"), net=("order_net_revenue", "sum"))
        ch[y] = g
    a_, b_ = ch[y0], ch[y1]
    wm = {"avg_order": _shift_share(a_.n / a_.n.sum(), a_.gross / a_.n, b_.n / b_.n.sum(), b_.gross / b_.n),
          "kept_share": _shift_share(a_.gross / a_.gross.sum(), a_.net / a_.gross, b_.gross / b_.gross.sum(), b_.net / b_.gross)}
    return {"years": [y0, y1], "levels": {str(y): {k: round(float(v), 4) for k, v in lv[y].items()} for y in lv}, "total": total, "branches": branches, "within_mix": wm}


# ============================================================ questions (EDA_QUESTIONS.md P, EDA_FOLLOWUPS.md F); simple tests only
PRELIM = [f"P{i}" for i in range(1, 9)]
CHANNELS = ["Marketplace", "Store", "Website"]


def eta2_kw(df, g, y):
    groups = [x.dropna().values for _, x in df.groupby(g)[y]]
    h, p = stats.kruskal(*groups)
    n, k = sum(len(x) for x in groups), len(groups)
    return {"p": float(p), "effect": round(float(max(0.0, (h - k + 1) / (n - k))), 4), "metric": "eta2_H", "n": int(n)}


def cramer(df, a, b):
    ct = pd.crosstab(df[a], df[b])
    chi2, p, _, _ = stats.chi2_contingency(ct)
    return {"p": float(p), "effect": round(float(np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))), 4), "metric": "cramers_v", "n": int(ct.values.sum())}


def spear(x, y):
    r = stats.spearmanr(x, y)
    return {"p": float(r.pvalue), "effect": round(float(r.statistic), 4), "metric": "spearman", "n": int(len(x))}


def _ord(orders_h, cutoff=8):
    o = orders_h.copy()
    o["ret"] = o.any_return.astype(int)
    o["year"] = o.order_date.dt.year
    o["slow"] = (o.delivery_days >= cutoff).astype(int)
    return o


def gini_cutoff(orders_h):
    """First delivery day counted as slow: the depth-1 Gini split of returns on shipped orders."""
    sh = orders_h[orders_h.sales_channel != "Store"]
    t = DecisionTreeClassifier(max_depth=1, criterion="gini", random_state=0).fit(sh[["delivery_days"]], sh.any_return.astype(int)).tree_.threshold[0]
    return int(np.floor(t)) + 1


def main_channel(orders_h, year):
    """Each customer's channel with most Jan–Sep orders that year; a tie goes to the channel of their latest order in that period."""
    o = orders_h[(orders_h.order_date.dt.year == year) & (orders_h.order_date.dt.month <= 9)].sort_values("order_date", kind="stable")

    def pick(c):
        n = c.value_counts()
        return c[c.isin(n[n == n.max()].index)].iloc[-1]
    return o.groupby("customer_id").sales_channel.agg(pick)


def p2_switch(orders_h, start=2025):
    """Customers active in Jan–Sep start and 2026: Stuart–Maxwell on their main channel, start (rows) vs 2026 (columns)."""
    m0, m1 = main_channel(orders_h, start), main_channel(orders_h, 2026)
    ids = m0.index.intersection(m1.index)
    tab = pd.crosstab(m0[ids], m1[ids]).reindex(index=CHANNELS, columns=CHANNELS, fill_value=0)
    n = int(tab.values.sum())
    shifts = {c: round(float((tab[c].sum() - tab.loc[c].sum()) / n * 100), 2) for c in CHANNELS}
    p = float(SquareTable(tab.values.astype(float), shift_zeros=False).homogeneity(method="stuart_maxwell").pvalue)
    js = orders_h[(orders_h.order_date.dt.month <= 9) & orders_h.customer_id.isin(ids)]
    sh = pd.crosstab([js.customer_id, js.order_date.dt.year.rename("year")], js.sales_channel, normalize="index").reindex(columns=CHANNELS, fill_value=0)
    sh = sh[sh.index.get_level_values("year").isin([start, 2026])]
    d = sh.xs(2026, level="year") - sh.xs(start, level="year")
    return {"p": p if np.isfinite(p) else 1.0, "effect": max(abs(v) for v in shifts.values()), "metric": "stuart_maxwell_max_shift", "n": n,
            "table": {r: {c: int(tab.loc[r, c]) for c in CHANNELS} for r in CHANNELS}, "shifts": shifts,
            "mean_share_shift": {c: round(float(d[c].mean() * 100), 2) for c in CHANNELS}}


def _rate(df, by, y="ret"):
    return {str(k): round(float(v), 4) for k, v in df.groupby(by)[y].mean().items()}


def value_tests(js):
    """Paired years per customer. All three channels contribute to F5."""
    channels = ['Marketplace', 'Website', 'Store']
    totals = js.groupby(['customer_id','year','sales_channel'])[['order_value','order_net_revenue']].sum()
    cols = pd.MultiIndex.from_product([['order_value','order_net_revenue'],[2025,2026],channels])
    a = totals.unstack(['year','sales_channel']).reindex(columns=cols).fillna(0).to_numpy(float)
    # สุ่มลูกค้าทั้งคน เพื่อเก็บทุกออเดอร์ของลูกค้าคนเดิมข้ามปีไว้ด้วยกัน
    rng = np.random.default_rng(SEED)
    weights = rng.multinomial(len(a), np.full(len(a), 1/len(a)), size=10000)
    sums = np.vstack((a.sum(0), weights @ a)).reshape(-1, 2, 2, 3)
    sales, net = sums[:,0], sums[:,1]
    if (sales <= 0).any():
        raise ValueError("A channel has no sales in a resample")
    w = sales / sales.sum(2, keepdims=True)
    loss = 1 - net / sales
    delta = loss[:,1] - loss[:,0]
    within = (w.mean(1) * delta).sum(1)
    mix = (loss.mean(1) * (w[:,1]-w[:,0])).sum(1)
    def result(values):
        obs, draws = values[0]*100, values[1:]*100
        # เทียบระยะห่างจากศูนย์กับความคลาดเคลื่อนของ Bootstrap แบบสองด้าน
        p = (1 + np.count_nonzero(abs(draws-obs) >= abs(obs))) / (1+len(draws))
        return dict(n=len(a), effect=float(obs), p=float(p), ci95=np.percentile(draws,[2.5,97.5]).tolist(),
                    draws=len(draws), units="pp", sampling_unit="customer")
    return {'F4':result(delta[:,0]), 'F5':result(within-mix)}


def run_tests(orders_h, lines_h, cutoff, ids):
    o = _ord(orders_h, cutoff)
    sh = o[o.sales_channel != "Store"]
    js = o[(o.order_date.dt.month <= 9) & o.year.isin([2025, 2026])]
    boot = value_tests(js) if set(ids) & {"F4","F5"} else {}
    T = {
        "F4": lambda: boot["F4"], "F5": lambda: boot["F5"],
        "P1": lambda: (lambda c: eta2_kw(c, "acq", "n_orders") | {"means": _rate(c, "acq", "n_orders")})(
                       o.groupby("customer_id").agg(n_orders=("order_id", "count"), acq=("acquisition_channel", "first")).reset_index()),
        "P2": lambda: p2_switch(orders_h),
        "P3": lambda: spear(o.discount_pct, o.total_quantity) | {"units_by_discount": _rate(o, "discount_pct", "total_quantity")},
        "P4": lambda: eta2_kw(o, "sales_channel", "order_value") | {"medians": {k: round(float(v), 2) for k, v in o.groupby("sales_channel").order_value.median().items()}},
        "P5": lambda: spear(sh.delivery_days, sh.ret) | {"rate_by_day": _rate(sh, "delivery_days")},
        "P6": lambda: cramer(o, "sales_channel", "ret") | {"rates": _rate(o, "sales_channel")},
        "P7": lambda: cramer(lines_h.assign(ret_line=(lines_h.returned_quantity > 0).astype(int)), "category_at_sale", "ret_line")
                       | {"rates": _rate(lines_h.assign(r=(lines_h.returned_quantity > 0).astype(int)), "category_at_sale", "r")},
        "F1": lambda: cramer(sh, "slow", "ret") | {"rates": _rate(sh, "slow"), "gap_points": round(float((sh[sh.slow == 1].ret.mean() - sh[sh.slow == 0].ret.mean()) * 100), 2),
                                                  "cutoff": cutoff, "rates_marketplace": _rate(sh[sh.sales_channel == "Marketplace"], "slow")},
        "F2": lambda: (lambda m: cramer(m, "year", "slow") | {"shares": _rate(m, "year", "slow"), "rise_points": round(float((m[m.year == 2026].slow.mean() - m[m.year == 2025].slow.mean()) * 100), 2)})(
                       js[js.sales_channel == "Marketplace"]),
        "F3": lambda: (lambda f: cramer(f, "year", "ret") | {"rates": _rate(f, "year")})(js[(js.sales_channel != "Store") & (js.slow == 0)]),
        "P8": lambda: spear(o.discount_pct, o.order_gross_profit / o.total_quantity)
                       | {"gp_per_unit": {str(k): round(float(g.order_gross_profit.sum() / g.total_quantity.sum()), 2) for k, g in o.groupby("discount_pct")},
                          "gp_per_order": _rate(o, "discount_pct", "order_gross_profit")},
    }
    return {k: T[k]() for k in ids}


THRESHOLDS = {
    "F4": ("Marketplace loss rate rose", lambda r: r["effect"] > 0),
    "F5": ("Within exceeds mix", lambda r: r["effect"] > 0),
    "P1": ("Acquisition channel relates to observed order counts", lambda r: r["effect"] >= 0.01),
    "P2": ("The same customers shifted between channels", lambda r: r["effect"] >= 10),
    "P3": ("Discount is positively associated with units", lambda r: r["effect"] >= 0.10),
    "P4": ("Gross order value differs by channel", lambda r: r["effect"] >= 0.01),
    "P5": ("Slower deliveries are returned more", lambda r: r["effect"] >= 0.10),
    "P6": ("Return rates differ by channel", lambda r: r["effect"] >= 0.10),
    "P7": ("Return rates differ by category", lambda r: r["effect"] >= 0.10),
    "P8": ("Discount is negatively associated with profit per unit", lambda r: r["effect"] <= -0.10),
    "F1": ("Returns jump past a delivery cutoff", lambda r: r["effect"] >= 0.10 and r["gap_points"] >= 10),
    "F2": ("Marketplace delivery got slower", lambda r: r["rise_points"] >= 20),
    "F3": ("Returns rose even on fast deliveries", lambda r: r["effect"] >= 0.10 and r["rates"]["2026"] > r["rates"]["2025"]),
}
FOLLOWUP_TESTS = {"F1": "cutoff", "F2": "chi2", "F3": "chi2", "F4": "bootstrap", "F5": "bootstrap"}  # kind per follow-up, as in EDA_FOLLOWUPS.md


def verdicts(raw):
    """Holm across every test given; holds = adjusted p < 0.05 and effect past threshold in the predicted direction."""
    out = {k: dict(v) for k, v in raw.items()}
    padj = multipletests([v["p"] for v in out.values()], method="holm")[1]
    for (k, v), pa in zip(out.items(), padj):
        ok = bool(THRESHOLDS[k][1](v))
        v |= {"question": THRESHOLDS[k][0], "p_holm": float(pa), "effect_ok": ok, "holds": bool(pa < 0.05 and ok)}
    return out


# ============================================================ stages
def _setup():
    o, l, r = load()
    rec = reconcile(o, l, r)
    o = make_splits(o)
    l = l.merge(o[["order_id", "set"]], on="order_id")
    return o, l, r, rec


def extras(orders_h, cutoff):
    """Half-A-only looks that may suggest follow-ups."""
    o = _ord(orders_h, cutoff)
    sh = o[o.sales_channel != "Store"]
    disc = o.groupby("discount_pct").agg(n=("order_id", "count"), units=("total_quantity", "mean"), gp=("order_gross_profit", "mean"), gp_sum=("order_gross_profit", "sum"), u_sum=("total_quantity", "sum"))
    disc["gp_per_unit"] = disc.gp_sum / disc.u_sum
    return {"return_by_delivery_day": sh.groupby("delivery_days").agg(n=("order_id", "count"), return_rate=("ret", "mean")).round(4).reset_index().to_dict("records"),
            "discount": disc.drop(columns=["gp_sum", "u_sum"]).round(2).reset_index().to_dict("records"),
            "orders_channel_year": o[o.order_date.dt.month <= 9].pivot_table(index="year", columns="sales_channel", values="order_id", aggfunc="count").fillna(0).astype(int).to_dict(),
            "return_channel_year": o[o.order_date.dt.month <= 9].pivot_table(index="year", columns="sales_channel", values="ret", aggfunc="mean").round(4).to_dict()}


def explore():
    if not HYP.exists():
        raise SystemExit("EDA_QUESTIONS.md missing: write the preliminary questions before exploring")
    OUT.mkdir(exist_ok=True)
    o, l, _, rec = _setup()
    A, lA, train = o[o.set == "A"], l[l.set == "A"], o[o.set != "test"]
    cut = gini_cutoff(A)
    X = {"inputs": inputs(), "questions_sha": sha(HYP), "seed": SEED, "reconcile": rec, "splits": split_summary(o),
         "company_totals": company_totals(o), "profiles": profiles(A, lA),
         "tree": {"2025_2026": kpi_tree(A, 2025, 2026), "2024_2025": kpi_tree(A, 2024, 2025)},
         "cutoff": cut, "gini": (lambda sh: {"cutoff": cut, "rate_below": round(float(sh[sh.delivery_days < cut].any_return.mean()), 4),
                                             "rate_at_or_above": round(float(sh[sh.delivery_days >= cut].any_return.mean()), 4)})(A[A.sales_channel != "Store"]),
         "distributions": distributions(A), "mean_vs_rank": mean_vs_rank(A), "tests_A": verdicts(run_tests(A, lA, cut, PRELIM)), "extras_A": extras(A, cut), "tests_A_order_ids": A.order_id.tolist()}
    jdump(X, OUT / "explore.json")
    print(f"explore: half A {len(A)} orders; wrote {OUT / 'explore.json'}")


# ============================================================ preliminary features (final selection in DS514)
CATS = ["Accessories", "Electronics", "Home", "Office", "Outdoor"]
FEATURE_SPEC = (
    [{"name": "sales_channel", "group": "Order", "level": "category", "known_at_prediction": True, "transform": "one-hot"},
     {"name": "discount_pct", "group": "Order", "level": "number", "known_at_prediction": True, "transform": "none"},
     {"name": "line_count", "group": "Order", "level": "count", "known_at_prediction": True, "transform": "none"},
     {"name": "log_units", "group": "Order", "level": "number", "known_at_prediction": True, "transform": "log of total units"}]
    + [{"name": f"share_{c.lower()}", "group": "Order", "level": "share", "known_at_prediction": True, "transform": "units in category / total units"} for c in CATS]
    + [{"name": "customer_type", "group": "Customer", "level": "category", "known_at_prediction": True, "transform": "one-hot"},
       {"name": "acquisition_channel", "group": "Customer", "level": "category", "known_at_prediction": True, "transform": "one-hot"},
       {"name": "region_at_order", "group": "Customer", "level": "category", "known_at_prediction": True, "transform": "one-hot"},
       {"name": "region_filled", "group": "Customer", "level": "flag", "known_at_prediction": True, "transform": "1 if region was filled in cleaning"},
       {"name": "tenure_days", "group": "Customer", "level": "number", "known_at_prediction": True, "transform": "order date − signup date"},
       {"name": "month", "group": "Time", "level": "category", "known_at_prediction": True, "transform": "one-hot or cyclic"},
       {"name": "year", "group": "Time", "level": "category", "known_at_prediction": True, "transform": "one-hot"},
       {"name": "delivery_days", "group": "Delivery", "level": "number", "known_at_prediction": True, "transform": "0 for Store, read with shipped (decision 10)"},
       {"name": "shipped", "group": "Delivery", "level": "flag", "known_at_prediction": True, "transform": "1 unless Store"},
       {"name": "slow", "group": "Delivery", "level": "flag", "known_at_prediction": True, "transform": "delivery at or past the cutoff follow-up; only if it holds"},
       {"name": "prior_orders", "group": "History", "level": "count", "known_at_prediction": True, "transform": "orders strictly before this order date"},
       {"name": "prior_return_rate", "group": "History", "level": "share", "known_at_prediction": True, "transform": "earlier orders returned before this receipt date; blank for a first order"}])


def _history(o):
    """Earlier orders and their return rate, counting only returns dated before this order's receipt date."""
    n, r = pd.Series(0, index=o.index), pd.Series(np.nan, index=o.index)
    for _, g in o.groupby("customer_id"):
        d, rec, ret = g.order_date.values, g.receipt_date.values, g.order_return_date.values
        for j, idx in enumerate(g.index):
            prev = d < d[j]
            k = int(prev.sum())
            n[idx] = k
            if k:
                r[idx] = float((ret[prev] < rec[j]).sum() / k)
    return n, r


def build_features(orders, lines, cutoff, slow_ok):
    """One row per training order; target any_return; the prediction moment is after delivery (decision 5)."""
    o = orders[orders.set != "test"].copy()
    lt = lines[lines.order_id.isin(o.order_id)]
    sh = lt.pivot_table(index="order_id", columns="category_at_sale", values="quantity", aggfunc="sum").reindex(columns=CATS).fillna(0)
    sh = sh.div(sh.sum(axis=1), axis=0)
    sh.columns = [f"share_{c.lower()}" for c in sh.columns]
    filled = lt.groupby("order_id").region_at_order_fill_source.apply(lambda x: int(x.notna().any())).rename("region_filled")
    o = o.merge(sh, left_on="order_id", right_index=True, how="left").merge(filled, left_on="order_id", right_index=True, how="left")
    o["log_units"] = np.log(o.total_quantity)
    o["tenure_days"] = (o.order_date - o.signup_date).dt.days
    o["month"], o["year"] = o.order_date.dt.month, o.order_date.dt.year
    o["shipped"] = (o.sales_channel != "Store").astype(int)
    if slow_ok:
        o["slow"] = ((o.delivery_days >= cutoff) & (o.shipped == 1)).astype(int)
    o["prior_orders"], o["prior_return_rate"] = _history(o)
    o["any_return"] = o.any_return.astype(int)
    names = [f["name"] for f in FEATURE_SPEC if f["name"] in o.columns]
    return o[["order_id", "customer_id", "set", "order_date"] + names + ["any_return"]].sort_values("order_date").reset_index(drop=True)


def screen_A(F):
    """Half A only: blanks, skew, association with any_return, highly overlapping pairs. Nothing is dropped here."""
    a = F[F.set == "A"]
    names = [f["name"] for f in FEATURE_SPEC if f["name"] in a.columns]
    cat = [f["name"] for f in FEATURE_SPEC if f["level"] == "category" and f["name"] in a.columns]
    num = [c for c in names if c not in cat]
    rows = {}
    for c in names:
        row = {"blank_share": round(float(a[c].isna().mean()), 4)}
        if c in num:
            x = a[[c, "any_return"]].dropna()
            row |= {"skew": round(float(x[c].skew()), 2), "assoc": spear(x[c], x.any_return)["effect"], "assoc_metric": "spearman"}
        else:
            row |= {"assoc": cramer(a, c, "any_return")["effect"], "assoc_metric": "cramers_v"}
        rows[c] = row
    rho = a[num].corr(method="spearman")
    pairs = [{"a": x, "b": y, "rho": round(float(rho.loc[x, y]), 3)} for i, x in enumerate(num) for y in num[i + 1:] if abs(rho.loc[x, y]) >= 0.8]
    return {"n": int(len(a)), "features": rows, "overlap_pairs": pairs}


# ============================================================ confirm (half B, once)
def large_orders(orders_train):
    """Raw-scale fence Q3 + 3×IQR on training order value; returns (flag, fence)."""
    q1, q3 = orders_train.order_value.quantile([0.25, 0.75])
    fence = float(q3 + 3 * (q3 - q1))
    return orders_train.order_value > fence, round(fence, 2)


def followup_ids():
    if not FUP.exists():
        raise SystemExit("EDA_FOLLOWUPS.md missing: write the follow-ups from half A before confirm")
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in FUP.read_text(encoding="utf-8").splitlines() if re.match(r"^\|\s*F\d+\s*\|", l)]
    ids = [r[0] for r in rows]
    unknown = [r[0] for r in rows if r[0] not in THRESHOLDS or r[0] not in FOLLOWUP_TESTS or len(r) < 6 or r[5] != FOLLOWUP_TESTS[r[0]]]
    if unknown:
        raise SystemExit(f"follow-up IDs with no test or a different kind: {unknown}")
    return ids


def cutoff_id():
    """The follow-up that tests the frozen delivery cutoff, if any was written."""
    return next((i for i in (followup_ids() if FUP.exists() else []) if FOLLOWUP_TESTS[i] == "cutoff"), None)


def sensitivity(B, lB, cut, tests_B, ids, train):
    """Recompute the complete family and Holm ordering after exclusions."""
    _, fence = large_orders(train)
    flag = B.order_value > fence
    keep = B[~flag]
    retest = verdicts(run_tests(keep, lB[lB.order_id.isin(keep.order_id)], cut, ids))
    out = {"fence": fence, "n_large_B": int(flag.sum()), "rows": {}, "retest": retest}
    for k, r in retest.items():
        out["rows"][k] = {"effect_all": tests_B[k]["effect"], "effect_typical": r["effect"],
                          "p_holm_typical": r["p_holm"], "status": "holds" if r["holds"] else "inconclusive"}
    return out


def sizing(B, cut, tests_B, totals, gate):
    """One lever: faster Marketplace delivery, gated by the cutoff follow-up. Marketplace only, Jan–Sep. Use company gross solely to annualize exposure."""
    if gate is None:
        return {"lever": None, "reason": "No cutoff follow-up was written, so delivery is not a confirmed lever"}
    if not tests_B[gate]["holds"] or not tests_B.get("F2", {}).get("holds"):
        return {"lever": None, "reason": f"{gate} (the delivery cutoff) does not hold on half B, so delivery is not a confirmed lever"}
    o = _ord(B, cut)
    o = o[(o.sales_channel == "Marketplace") & (o.order_date.dt.month <= 9)]
    loss = lambda g: float(1 - g.order_net_revenue.sum() / g.order_value.sum())
    n26 = o[o.year == 2026]
    slow, fast = n26[n26.slow == 1], n26[n26.slow == 0]
    gap = loss(slow) - loss(fast)
    mk = lambda y: o[(o.year == y) & (o.sales_channel == "Marketplace")]
    x, y = float(mk(2026).slow.mean()), float(mk(2025).slow.mean())
    slow_mkt = mk(2026)[mk(2026).slow == 1]
    share_gross = float(slow_mkt.order_value.sum() / B[(B.order_date.dt.year == 2026) & (B.order_date.dt.month <= 9)].order_value.sum())
    t26 = next(t for t in totals if t["year"] == 2026)
    full_fix = t26["gross"] * share_gross * gap
    shifted = t26["gross"] * share_gross * (x - y) / x if x > 0 else 0.0
    z = shifted * gap
    groups = {k: dict(orders=len(g), gross=round(float(g.order_value.sum()), 2),
                      returned=round(float((g.order_value - g.order_net_revenue).sum()), 2),
                      loss_pct=round(100 * loss(g), 2))
              for k, g in (("fast", fast), ("slow", slow))}
    per_order = (1 - slow_mkt.order_net_revenue / slow_mkt.order_value)
    top = slow_mkt.order_value.sort_values(ascending=False)
    return {"lever": "Faster Marketplace delivery", "cutoff_days": cut,
            "marketplace_groups": groups, "shifted_gross": round(shifted),
            "loss_rate_slow": round(loss(slow), 4), "loss_rate_fast": round(loss(fast), 4), "gap": round(gap, 4),
            "mkt_slow_share_2026": round(x, 4), "mkt_slow_share_2025": round(y, 4), "slow_mkt_share_of_gross": round(share_gross, 4),
            "baseline_net_2026": t26["net"], "gross_2026": t26["gross"], "full_fix_thb": round(full_fix), "target_thb": round(z),
            "target_pct_of_net": round(z / t26["net"] * 100, 2), "gate": gate, "cap_note": "gap uses the 2026 Marketplace fast-delivery loss rate, so the rise in fast-order returns (F3) is not counted",
            "check_mean": {"median_order_loss_slow_mkt": round(float(per_order.median()), 4), "mean_order_loss_slow_mkt": round(float(per_order.mean()), 4),
                           "top1pct_gross_share": round(float(top.head(max(1, len(top) // 100)).sum() / top.sum()), 4)},
            "n_slow_mkt": int(len(slow_mkt))}


def inputs():
    return {p.name: sha(p) for p in (CLEAN / "orders_clean.csv", CLEAN / "lines_clean.csv",
                                     CLEAN / "cleaning_results.json", Path(__file__), SRC / "s03_robustness.py", HYP)}


def read_stage(name):
    path = OUT / (name + ".json")
    if not path.exists():
        raise SystemExit(f"Missing {name}. Run earlier stages first.")
    return json.loads(path.read_text(encoding="utf-8"))


def frozen():
    X = read_stage("explore")
    if X["inputs"] != inputs():
        raise SystemExit("Inputs changed since explore")
    if not RULES.exists() or not FUP.exists():
        raise SystemExit("Freeze follow-ups and decision rules before B")
    return dict(questions_sha=sha(HYP), followups_sha=sha(FUP), rules_sha=sha(RULES),
                explore_sha=sha(OUT / "explore.json"), cutoff=X["cutoff"])


def checked_results():
    R = read_stage("results")
    if any(R[k] != v for k, v in frozen().items()):
        raise SystemExit("Frozen inputs changed since confirm")
    return R


def confirm():
    lock = frozen()
    prev = OUT / "results.json"
    if prev.exists():
        checked_results()
    ids = PRELIM + followup_ids()
    o, l, _, _ = _setup()
    A, B = o[o.set == "A"], o[o.set == "B"]
    cut = lock["cutoff"]
    tests = verdicts(run_tests(B, l[l.set == "B"], cut, ids))
    jdump(lock | dict(holm_family=len(ids), followups=ids[len(PRELIM):], tests_B=tests,
                     explore_effects=run_tests(A, l[l.set == "A"], cut, ids),
                     tests_B_order_ids=B.order_id.tolist()), prev)
    log = OUT / "run_log.csv"
    new = not log.exists()
    with log.open("a", encoding="utf-8") as f:
        if new:
            f.write("timestamp,stage," + ",".join(lock) + "\n")
        f.write(datetime.now().isoformat(timespec="seconds") + ",confirm," + ",".join(map(str, lock.values())) + "\n")
    print(f"confirm: {len(B)} orders, {len(ids)} tests")


def robustness():
    R = checked_results()
    o, l, _, _ = _setup()
    halves = {k: o[o.set == k] for k in ("A", "B")}
    dev = o[o.set != "test"]
    cut, tests = R["cutoff"], R["tests_B"]
    result = dict(results_sha=sha(OUT / "results.json"), draws=rb.N, seed=SEED,
                  composition={k: rb.composition(g, l[l.set == k]) for k, g in halves.items()},
                  intervals_pp=rb.bootstrap(halves, cut, SEED),
                  trees={k: kpi_tree(g, 2025, 2026) for k, g in halves.items()},
                  switch_2024={k: p2_switch(g, 2024) for k, g in halves.items()},
                  sensitivity=sensitivity(halves["B"], l[l.set == "B"], cut, tests, list(tests), dev),
                  sizing={k: sizing(g, cut, tests, company_totals(o), cutoff_id()) for k, g in halves.items()})
    jdump(result, OUT / "robustness.json")
    print(f"robustness: {rb.N} customer resamples per half")


def summarize():
    R, U = checked_results(), read_stage("robustness")
    if U["results_sha"] != sha(OUT / "results.json"):
        raise SystemExit("Re-run robustness after confirm")
    o, l, _, _ = _setup()
    d = o[o.set != "test"]
    cut, tests = R["cutoff"], R["tests_B"]
    sm = sizing(d, cut, tests, company_totals(o), cutoff_id())
    if sm["lever"]:
        sm["scenarios"] = {str(v): (sm["target_thb"] * v + 50) // 100 for v in (0, 25, 50, 51, 75, 100)}
    F = build_features(d, l[l.set != "test"], cut, tests.get("F1", {}).get("holds", False))
    F.to_csv(OUT / "features_prelim.csv", index=False)
    jdump([f for f in FEATURE_SPEC if f["name"] in F.columns], OUT / "features_spec.json")
    features = dict(n_rows=len(F), n_features=sum(f["name"] in F for f in FEATURE_SPEC), screen_A=screen_A(F))
    jdump(dict(robustness_sha=sha(OUT / "robustness.json"), tree=kpi_tree(d, 2025, 2026),
               smart=sm, features=features), OUT / "combined.json")
    print("summarize:", len(F), "development orders")


if __name__ == "__main__":
    stages = {f.__name__: f for f in (explore, confirm, robustness, summarize)}
    if len(sys.argv) != 2 or sys.argv[1] not in stages:
        raise SystemExit("usage: python s03_eda.py {explore,confirm,robustness,summarize}")
    stages[sys.argv[1]]()
