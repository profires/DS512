"""Named checks for s03_eda.py: python check_eda.py [names]; exit 0 only if all pass."""
import sys

import pandas as pd
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
CHECKS = {}


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


def _eda():
    import s03_eda
    return s03_eda


@check
def reconcile():
    e = _eda()
    o, l, r = e.load()
    s = e.reconcile(o, l, r)
    bad = []
    for k, v in {"orders": 2472, "customers": 444, "lines": 4980}.items():
        if s.get(k) != v:
            bad.append(f"{k} {s.get(k)} != {v}")
    if abs(s.get("net_revenue", 0) - 12289165.48) > 0.01:
        bad.append(f"net_revenue {s.get('net_revenue')}")
    return bad


@check
def questions_file():
    import re
    txt = (HERE / "EDA_QUESTIONS.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\|\s*[^|]+\|\s*(P\d+)\s*\|", txt, flags=re.M)
    q = "\n".join(l for l in txt.splitlines() if re.match(r"^\|\s*[^|]+\|\s*P\d+", l))
    bad = [] if ids == [f"P{i}" for i in range(1, 9)] else [f"ids {ids}"]
    bad += [w for w in ("Marketplace", "Website", "Store", "8 days", "8+") if w in q]
    bad += [f for f in ("EDA_FOLLOWUPS.md", "EDA_DECISION_RULES.md") if not (HERE / f).is_file()]
    return bad


@check
def split():
    e = _eda()
    o, _, _ = e.load()
    a, b = e.make_splits(o), e.make_splits(o)
    bad = []
    n = a["set"].value_counts().to_dict()
    if n.get("test") != 191:
        bad.append(f"test orders {n.get('test')}")
    if n.get("A", 0) + n.get("B", 0) != 2281:
        bad.append(f"A+B orders {n.get('A', 0) + n.get('B', 0)}")
    ca, cb = set(a.loc[a.set == "A", "customer_id"]), set(a.loc[a.set == "B", "customer_id"])
    if ca & cb:
        bad.append(f"{len(ca & cb)} customers in both halves")
    if abs(len(ca) - len(cb)) > 1:
        bad.append(f"customers A {len(ca)} vs B {len(cb)}")
    if (a.loc[a.set.isin(["A", "B"]), "order_date"] >= e.TEST_START).any():
        bad.append("Q4 order in a half")
    if (a.loc[a.set == "test", "order_date"] < e.TEST_START).any():
        bad.append("training order in test")
    if len(a) != len(o) or abs(a.order_net_revenue.sum() - o.order_net_revenue.sum()) > 0.01:
        bad.append("sets do not add up to all orders")
    if not a["set"].equals(b["set"]):
        bad.append("split not reproducible")
    return bad


def _halves():
    e = _eda()
    o, l, _ = e.load()
    o = e.make_splits(o)
    l = l.merge(o[["order_id", "set"]], on="order_id")
    return e, o, l


@check
def tree_adds_up():
    e, o, _ = _halves()
    A = o[o.set == "A"]
    bad = []
    for y0, y1 in [(2025, 2026), (2024, 2025)]:
        t = e.kpi_tree(A, y0, y1)
        if abs(sum(t["branches"].values()) - t["total"]) > 1:
            bad.append(f"{y0}->{y1} branches {sum(t['branches'].values()):.2f} vs total {t['total']:.2f}")
        jan_sep = A[A.order_date.dt.month <= 9]
        want = jan_sep[jan_sep.order_date.dt.year == y1].order_net_revenue.sum() - jan_sep[jan_sep.order_date.dt.year == y0].order_net_revenue.sum()
        if abs(t["total"] - want) > 1:
            bad.append(f"{y0}->{y1} total {t['total']:.2f} vs Jan-Sep change {want:.2f}")
    return bad


@check
def shift_share_exact():
    e, o, _ = _halves()
    t = e.kpi_tree(o[o.set == "A"], 2025, 2026)
    bad = []
    for k in ("avg_order", "kept_share"):
        w = t["within_mix"][k]
        if abs(w["within"] + w["mix"] - w["change"]) > 1e-9:
            bad.append(f"{k} within+mix {w['within'] + w['mix']} vs change {w['change']}")
    return bad


@check
def shipped_profiles():
    e, o, l = _halves()
    p = e.profiles(o[o.set == "A"], l[l.set == "A"])
    bad = []
    if any(r["channel"] == "Store" for r in p["delivery_by_channel"]):
        bad.append("Store in delivery profile")
    yrs = sorted(int(r["year"]) for r in p["return_rate_by_year"])
    if yrs != [2024, 2025, 2026]:
        bad.append(f"return years {yrs}")
    if p["return_rate_by_year"][-1]["last_month"] > 9:
        bad.append("2026 return rate includes Q4")
    return bad


PRELIM = [f"P{i}" for i in range(1, 9)]
import re as _re
FIDS = _re.findall(r"^\|\s*(F\d+)\s*\|", (HERE / "EDA_FOLLOWUPS.md").read_text(encoding="utf-8"), flags=_re.M) if (HERE / "EDA_FOLLOWUPS.md").exists() else []
ALL = PRELIM + FIDS


@check
def tests_shape():
    import math
    e, o, l = _halves()
    A = o[o.set == "A"]
    R = e.run_tests(A, l[l.set == "A"], e.gini_cutoff(A), ALL)
    bad = [] if list(R) == ALL else [f"ids {list(R)}"]
    for k, v in R.items():
        if not (0 <= v["p"] <= 1) or not math.isfinite(v["effect"]):
            bad.append(f"{k} p={v['p']} effect={v['effect']}")
    return bad


@check
def planted_switch():
    e, o, l = _halves()
    A = o[o.set == "A"].copy()
    A.loc[A.order_date.dt.year == 2026, "sales_channel"] = "Website"
    r = e.run_tests(A, l[l.set == "A"], 8, ["P2"])["P2"]
    bad = [] if r["shifts"]["Website"] >= 50 and r["p"] < 1e-6 else [f"planted switch {r['shifts']} p {r['p']}"]
    return bad + ([] if set(r["table"]) == {"Marketplace", "Store", "Website"} else ["table not 3x3"])


@check
def p2_ties():
    e = _eda()
    d = pd.DataFrame({"customer_id": ["c"] * 4, "sales_channel": ["Store", "Website", "Store", "Website"],
                      "order_date": pd.to_datetime(["2024-01-05", "2024-02-05", "2024-03-05", "2024-04-05"])})
    return [] if e.main_channel(d, 2024)["c"] == "Website" else ["tie not broken by latest order"]


@check
def no_regressions():
    src = (HERE / "s03_eda.py").read_text(encoding="utf-8")
    return [w for w in ("smf.", "logit(", "ols(", "RLM", "variance_inflation_factor", "statsmodels.formula") if w in src]


@check
def shipped_only():
    e, o, l = _halves()
    A = o[o.set == "A"]
    R = e.run_tests(A, l[l.set == "A"], e.gini_cutoff(A), ["P5"])
    want = int((A.sales_channel != "Store").sum())
    return [f"{k} n {R[k]['n']} != shipped {want}" for k in ("P5",) if R[k]["n"] != want]


@check
def planted_effect():
    e, o, l = _halves()
    A = o[o.set == "A"].copy()
    A["total_quantity"] = (1 + 20 * A.discount_pct).round().astype(int)
    rho = e.run_tests(A, l[l.set == "A"], 8, ["P3"])["P3"]["effect"]
    return [] if rho >= 0.9 else [f"P3 rho {rho} on planted data"]


@check
def gini_cutoff():
    e, o, _ = _halves()
    A = o[o.set == "A"].copy()
    A["any_return"] = A.delivery_days >= 6
    c = e.gini_cutoff(A)
    return [] if c == 6 else [f"planted cutoff {c} != 6"]


@check
def channel_quarter():
    e, o, l = _halves()
    A = o[o.set == "A"]
    q = e.profiles(A, l[l.set == "A"])["channel_revenue_by_quarter"]
    tot = sum(r[c] for r in q for c in ("Marketplace", "Store", "Website"))
    bad = [] if [r["quarter"] for r in q][::10] == ["2024Q1", "2026Q3"] and len(q) == 11 else ["quarters"]
    return bad + ([] if abs(tot - A.order_net_revenue.sum()) < 0.01 else [f"sum {tot}"])


@check
def distributions_shape():
    e, o, _ = _halves()
    D = e.distributions(o[o.set == "A"])
    want = {"order_net_revenue": 2.52, "units": 2.15, "gp_per_unit": 1.25, "delivery_days_shipped": 0.37, "orders_per_customer": 0.76}
    bad = [f"{k} skew {D[k]['skew']}" for k, s in want.items() if round(D[k]["skew"], 2) != s]
    bad += [f"{k} counts {sum(v['counts'])} != n {v['n']}" for k, v in D.items() if sum(v["counts"]) != v["n"]]
    bad += [f"{k} not integer bins" for k in ("units", "delivery_days_shipped", "orders_per_customer")
            if any(abs(b - a - 1) > 1e-9 for a, b in zip(D[k]["edges"], D[k]["edges"][1:]))]
    return bad + ([] if D["order_net_revenue"]["n"] == 1163 and D["delivery_days_shipped"]["n"] == 840 else ["n"])


@check
def explore_outputs():
    import json, subprocess
    e = _eda()
    r = subprocess.run([sys.executable, str(HERE / "s03_eda.py"), "explore"], capture_output=True, text=True)
    if r.returncode:
        return [f"explore exit {r.returncode}: {r.stderr[-300:]}"]
    X = json.loads((e.OUT / "explore.json").read_text(encoding="utf-8"))
    bad = [] if X["questions_sha"] == e.sha(e.HYP) else ["questions_sha mismatch"]
    _, o, _ = _halves()
    sets = o.set_index("order_id").set
    used = set(X["tests_A_order_ids"])
    if not used or any(sets[i] != "A" for i in used):
        bad.append("explore used orders outside half A")
    if list(X["tests_A"]) != PRELIM:
        bad.append(f"tests_A ids {list(X['tests_A'])}")
    if not isinstance(X.get("cutoff"), int):
        bad.append("cutoff missing")
    n_prof = sum(r["n"] for r in X["profiles"]["return_rate_by_year"])
    if n_prof != len(o[(o.set=="A") & (o.order_date.dt.month<=9)]):
        bad.append(f"profiles cover {n_prof} orders, half A has {len(used)}")
    if not ("distributions" in X and "mean_vs_rank" in X and X.get("gini", {}).get("cutoff") == X["cutoff"]):
        bad.append("explore.json lacks distributions, mean_vs_rank or gini")
    return bad


def _temp_home(fup_text=None, hyp_extra=""):
    """Temp copy of the files confirm reads; data path is unchanged."""
    import shutil, tempfile
    e = _eda()
    d = Path(tempfile.mkdtemp())
    (d / "eda_outputs").mkdir()
    shutil.copy(e.RULES, d)
    shutil.copy(e.OUT / "explore.json", d / "eda_outputs")
    (d / "EDA_QUESTIONS.md").write_text(e.HYP.read_text(encoding="utf-8") + hyp_extra, encoding="utf-8")
    if fup_text is not None:
        (d / "EDA_FOLLOWUPS.md").write_text(fup_text, encoding="utf-8")
    return d


def _confirm(home):
    import os, subprocess
    return subprocess.run([sys.executable, str(HERE / "s03_eda.py"), "confirm"], capture_output=True, text=True, env=os.environ | {"S03_EDA_HOME": str(home)})


@check
def confirm_guard():
    e = _eda()
    fup = e.FUP.read_text(encoding="utf-8")
    bad = []
    if _confirm(_temp_home(None)).returncode == 0:
        bad.append("ran without EDA_FOLLOWUPS.md")
    if _confirm(_temp_home(fup, hyp_extra=" ")).returncode == 0:
        bad.append("ran after EDA_QUESTIONS.md changed by one space")
    if _confirm(_temp_home(fup + "\n| F99 | x | x | x | x | chi2 | x |\n")).returncode == 0:
        bad.append("ran with a follow-up ID that has no test")
    d = _temp_home(fup)
    if _confirm(d).returncode:
        bad.append("clean confirm failed in temp home")
    else:
        (d / "EDA_FOLLOWUPS.md").write_text(fup + " ", encoding="utf-8")
        if _confirm(d).returncode == 0:
            bad.append("reopened half B after EDA_FOLLOWUPS.md changed")
    return bad


@check
def holm_family():
    import json
    e = _eda()
    head = "\n".join(e.FUP.read_text(encoding="utf-8").splitlines()[:4])
    bad = []
    for txt, want in ((head, 8), (e.FUP.read_text(encoding="utf-8"), 8 + len(FIDS))):
        d = _temp_home(txt)
        r = _confirm(d)
        if r.returncode:
            bad.append(f"confirm exit {r.returncode}: {r.stderr[-200:]}")
            continue
        got = json.loads((d / "eda_outputs" / "results.json").read_text())["holm_family"]
        if got != want:
            bad.append(f"family {got} != {want}")
    return bad


@check
def large_orders():
    import json
    e, o, _ = _halves()
    tr = o[o.set != "test"]
    flag, fence = e.large_orders(tr)
    want = json.loads((HERE / "page_charts.json").read_text())["order_value"]["raw_fence"]
    bad = [] if abs(fence - want) <= 0.1 else [f"fence {fence} != {want}"]
    return bad + ([] if int(flag.sum()) == 47 else [f"{int(flag.sum())} flagged != 47"])


@check
def confirm_outputs():
    import json
    e = _eda()
    r = _confirm(e.HERE)
    if r.returncode:
        return [f"confirm exit {r.returncode}: {r.stderr[-300:]}"]
    R = json.loads((e.OUT / "results.json").read_text(encoding="utf-8"))
    bad = [k for k, f in (("questions_sha", e.HYP), ("followups_sha", e.FUP)) if R[k] != e.sha(f)]
    _, o, _ = _halves()
    sets = o.set_index("order_id").set
    if not R["tests_B_order_ids"] or any(sets[i] != "B" for i in R["tests_B_order_ids"]):
        bad.append("tests_B used orders outside half B")
    if R["cutoff"] != json.loads((e.OUT / "explore.json").read_text())["cutoff"]:
        bad.append("cutoff not frozen from explore")
    R = e.read_stage("robustness")
    if abs(R["sensitivity"]["fence"] - 21690.4) > 0.1:
        bad.append(f"sensitivity fence {R['sensitivity']['fence']} not the training fence 21690.4")
    return bad


@check
def marketplace_sizing():
    e = _eda()
    s = e.read_stage("combined")["smart"]
    g = s["marketplace_groups"]
    expected = {"fast": (33, 131362.50, 1144.75), "slow": (351, 1781204.50, 384428.20)}
    bad = [key for key, values in expected.items()
           if tuple(g[key][k] for k in ("orders", "gross", "returned")) != values]
    if s["target_thb"] != 331305 or not s["scenarios"]["50"] < 168000 <= s["scenarios"]["51"]:
        bad.append("Marketplace annual recovery threshold")
    return bad


@check
def smart_no_lever():
    e, o, _ = _halves()
    B = o[o.set == "B"]
    gate = e.cutoff_id()
    fake = {gate: {"holds": False}} if gate else {}
    s = e.sizing(B, 8, fake, e.company_totals(o), gate)
    return [] if s["lever"] is None and "reason" in s else ["sizing ran without a held cutoff follow-up"]


def _features():
    e, o, l = _halves()
    return e, o, e.build_features(o, l, 8, True)


@check
def history_no_lookahead():
    import numpy as np
    e, o, F = _features()
    tr = o[o.set != "test"].set_index("order_id")
    rng = np.random.default_rng(0)
    ids = list(rng.choice(F.order_id.values, 50, replace=False))
    firsts = tr.reset_index().sort_values("order_date").groupby("customer_id").order_id.first()
    ids += list(firsts.values[:5])
    bad = []
    Fi = F.set_index("order_id")
    for i in ids:
        me = tr.loc[i]
        prev = tr[(tr.customer_id == me.customer_id) & (tr.order_date < me.order_date)]
        n = len(prev)
        rate = (prev.order_return_date < me.receipt_date).sum() / n if n else None
        got_n, got_r = Fi.loc[i, "prior_orders"], Fi.loc[i, "prior_return_rate"]
        if got_n != n or (rate is None and got_r == got_r) or (rate is not None and abs(got_r - rate) > 1e-9):
            bad.append(f"{i}: n {got_n}/{n} rate {got_r}/{rate}")
    return bad[:5]


@check
def features_known():
    e, o, F = _features()
    names = [f["name"] for f in e.FEATURE_SPEC]
    bad = [f["name"] for f in e.FEATURE_SPEC if not f["known_at_prediction"]]
    leaky = {"total_returned_quantity", "order_return_date", "order_net_revenue", "order_gross_profit", "returned_quantity", "is_returned", "return_date"}
    bad += [c for c in F.columns if c in leaky]
    extra = set(F.columns) - set(names) - {"order_id", "customer_id", "set", "order_date", "any_return"}
    bad += [f"unspecified column {c}" for c in sorted(extra)]
    if (F.order_date >= pd.Timestamp("2026-10-01")).any():
        bad.append("Q4 orders present")
    return bad


@check
def slow_gate():
    e, o, l = _halves()
    with_, without = e.build_features(o, l, 8, True), e.build_features(o, l, 8, False)
    return [] if "slow" in with_ and "slow" not in without else ["slow column not gated by Q2"]


@check
def screen_on_A():
    e, o, F = _features()
    S = e.screen_A(F)
    want = int((o.set == "A").sum())
    return [] if S["n"] == want else [f"screen n {S['n']} != half A {want}"]


@check
def final_stages():
    import numpy as np
    e, o, l = _halves()
    x, r, u, c = [e.read_stage(k) for k in ("explore","results","robustness","combined")]
    bad = []
    if any("net_revenue" in v for v in x["splits"].values() if isinstance(v, dict)):
        bad.append("split outcome exposed")
    if r["tests_B"]["P4"]["holds"] or r["tests_B"]["P4"]["medians"]["Marketplace"] != 3420:
        bad.append("P4 should use pre-return sales")
    if set(r["tests_B"]["F2"]["shares"]) != {"2025","2026"} or r["tests_B"]["P2"]["n"] != 130:
        bad.append("year alignment")
    fast = l[(l.set == "B") & (l.sales_channel != "Store") & (l.delivery_days < 8)
             & (l.order_date.dt.month <= 9) & l.order_date.dt.year.isin([2025, 2026])]
    returned = fast.groupby([fast.order_date.dt.year, "order_id"]).returned_quantity.sum().gt(0)
    observed = {str(year): round(float(rate), 4) for year, rate in returned.groupby(level=0).mean().items()}
    if r["tests_B"]["F3"]["rates"] != observed or r["tests_B"]["F3"]["n"] != len(returned):
        bad.append("F3 differs from order outcomes reconstructed from lines")
    # Cross-check order-based effects using item quantities and prices.
    for half, tests in [('A', r['explore_effects']), ('B', r['tests_B'])]:
        lines = l[(l.set == half) & l.order_date.dt.month.le(9) & l.order_date.dt.year.isin([2025, 2026])].copy()
        unit = lines.unit_price * (1 - lines.discount_pct)
        lines['gross'] = (unit * lines.quantity).round(2)
        lines['lost'] = (unit * lines.returned_quantity).round(2)
        by = lines.groupby([lines.order_date.dt.year, 'sales_channel'])[['gross','lost']].sum()
        loss = (by.lost / by.gross).unstack()
        sales = by.gross.unstack()
        share = sales.div(sales.sum(axis=1), axis=0)
        f4 = loss.Marketplace[2026] - loss.Marketplace[2025]
        f5 = share.loc[2025] @ loss.loc[2026] - share.loc[2026] @ loss.loc[2025]
        for key, value in [('F4', f4), ('F5', f5)]:
            if abs(tests[key]['effect'] - 100 * value) > 0.0001:
                bad.append(f"{half} {key} differs from item-level calculation")
    if u["results_sha"] != e.sha(e.OUT/"results.json") or c["robustness_sha"] != e.sha(e.OUT/"robustness.json"):
        bad.append("stale stage")
    retest = sorted(u["sensitivity"]["retest"].values(), key=lambda t:t["p"])
    expected = np.minimum(1, np.maximum.accumulate([v["p"]*(len(retest)-i) for i,v in enumerate(retest)]))
    if len(retest)!=13 or not np.allclose(expected, [v["p_holm"] for v in retest], atol=0):
        bad.append("Holm family")
    for k,tree in (u["trees"] | {"AB":c["tree"]}).items():
        v=l[l.set.isin(list(k)) & (l.order_date.dt.month<=9)]
        net=v.groupby(v.order_date.dt.year).net_revenue.sum()
        if abs(sum(tree["branches"].values())-(net[2026]-net[2025]))>.01:
            bad.append(k+" reconciliation")
    z=u["intervals_pp"]
    if not (z["A_minus_B"]["loss_change"]["ci95"][0]<0<z["A_minus_B"]["loss_change"]["ci95"][1] and z["B"]["return_gap"]["ci95"][0]>0):
        bad.append("bootstrap")
    f=pd.read_csv(e.OUT/"features_prelim.csv")
    if set(f.order_id)!=set(o[o.set!="test"].order_id) or len(f)!=2281:
        bad.append("feature handoff")
    return bad


def main(names):
    names = names or list(CHECKS)
    ok = 0
    for n in names:
        try:
            bad = CHECKS[n]()
        except Exception as ex:
            bad = [f"{type(ex).__name__}: {ex}"]
        print(("PASS " if not bad else "FAIL ") + n + ("" if not bad else ": " + "; ".join(map(str, bad))))
        ok += not bad
    print(f"{ok}/{len(names)} checks pass")
    return 0 if ok == len(names) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
