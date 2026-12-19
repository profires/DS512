"""Write eda_outputs/charts.json for the EDA page: verdicts come from results.json; per-category breakdowns are recomputed with s03_eda's splits."""
import json
import re

import numpy as np

import s03_eda as e

X = json.loads((e.OUT / "explore.json").read_text(encoding="utf-8"))
R = json.loads((e.OUT / "results.json").read_text(encoding="utf-8"))
D = e.read_stage("combined")
CUT = R["cutoff"]
r4 = lambda v: round(float(v), 4)


def by_half(o, f):
    """Same breakdown on half A and half B."""
    return {"A": f(o[o.set == "A"]), "B": f(o[o.set == "B"])}


def plan_timeline():
    """Gantt tasks parsed from SMART_SUMMARY.md, so the page and the summary share one schedule."""
    block = (e.SRC / "SMART_SUMMARY.md").read_text(encoding="utf-8").split("```mermaid")[1].split("```")[0]
    secs = []
    for line in block.splitlines():
        line = line.strip()
        if line.startswith("section "):
            secs.append({"name": line[8:], "tasks": []})
        elif ":" in line and secs:
            name, spec = (x.strip() for x in line.split(":", 1))
            parts = [x.strip() for x in spec.split(",")]
            done, ms = "done" in parts, "milestone" in parts
            parts = [x for x in parts if x not in ("done", "milestone")]
            secs[-1]["tasks"].append({"id": parts[0], "name": name, "start": parts[1], "end": parts[1] if ms else parts[2], "done": done, "milestone": ms})
    return secs


def migration(o):
    """Match P2 customers, then count all their purchases in both windows."""
    before, after = [e.main_channel(o, year) for year in (2025, 2026)]
    matched = before.index.intersection(after.index)
    before = before.loc[matched].eq("Marketplace")
    after = after.loc[matched].eq("Marketplace")
    out = {}
    for key, mask in {"moved": ~before & after, "stayed": before & after, "other": ~after}.items():
        ids = matched[mask]
        orders = o[o.customer_id.isin(ids) & o.order_date.dt.month.le(9)]
        out[key] = {"n": len(ids)}
        for year in (2025, 2026):
            g = orders[orders.year == year]
            assert g.customer_id.nunique() == len(ids)
            out[key][str(year)] = dict(gross=round(float(g.order_value.sum()), 2),
                                       net=round(float(g.order_net_revenue.sum()), 2),
                                       orders=len(g), returned=int(g.ret.sum()))
    return out


def main():
    o, l, _, _ = e._setup()
    o = e._ord(o[o.set != "test"], CUT)
    sh = o[o.sales_channel != "Store"]
    sh = sh.assign(dbin=sh.delivery_days.clip(upper=12))  # 12+ pooled: days 13 and 14 have under 5 orders per half
    days = list(range(1, 13))
    C = {}
    # Chart inputs for F4 and F5. Bootstrap verdicts are stored in results.json.
    def descriptive(h):
        years = {}
        for y in (2025, 2026):
            rows = h[(h.year == y) & (h.order_date.dt.month <= 9)]
            years[str(y)] = {
                ch: dict(orders=len(g), returned=int(g.ret.sum()),
                         return_rate=float(g.ret.mean()),
                         loss_rate=float(1 - g.order_net_revenue.sum() / g.order_value.sum()),
                         sales_share=float(g.order_value.sum() / rows.order_value.sum()))
                for ch, g in rows.groupby("sales_channel")
            }
        # Loss rate = 1 - kept share, so each contribution changes sign.
        w = e.kpi_tree(h, 2025, 2026)["within_mix"]["kept_share"]
        return {"F4": years, "F5": {k: -100 * w[k] for k in ("within", "mix", "change")}}

    C["descriptive"] = by_half(o, descriptive)
    C["migration"] = by_half(o, migration) | {"AB": migration(o)}
    # Reverse same-day order precedence to identify ambiguous main channels.
    ambiguous = set()
    for year in (2025, 2026):
        baseline = e.main_channel(o, year)
        alternate = e.main_channel(o.iloc[::-1], year)
        ambiguous.update(baseline[baseline != alternate].index)
    C["migration_sensitivity"] = migration(o[~o.customer_id.isin(ambiguous)])["moved"]
    C["trigger"] = [{"year": t["year"], "net": round(t["net"]), "margin": r4(t["margin"])} for t in X["company_totals"]]
    s = X["splits"]
    C["splits"] = [{"set": k, "orders": s[k]["orders"], "customers": s[k]["customers"]} for k in ("A", "B", "test")]
    C["delivery"] = X["profiles"]["delivery_by_channel"]
    C["return_year"] = X["profiles"]["return_rate_by_year"]
    C["channel_quarter"] = X["profiles"]["channel_revenue_by_quarter"]
    a = o[o.set == "A"]
    # Keep the count behind each rate so labels are rounded only once.
    C["channel_counts_A"] = {k: [int(g.ret.sum()), len(g)] for k,g in a.groupby("sales_channel")}
    before, after = (e.main_channel(a, y) for y in (2025, 2026))
    entrants = before[before != "Marketplace"].index.intersection(after[after == "Marketplace"].index)
    moves = a[a.customer_id.isin(entrants) & (a.year == 2026) & a.order_date.dt.month.le(9)]
    C["moved_slow_returns_A"] = int(moves.loc[(moves.sales_channel == "Marketplace") & moves.slow.eq(1),"ret"].sum())
    gross = a.pivot_table(index=a.order_date.dt.to_period("Q"), columns="sales_channel",
                          values="order_value", aggfunc="sum", fill_value=0).sort_index()
    C["gross_quarter"] = [dict(quarter=str(q), **row.round(2).to_dict()) for q, row in gross.iterrows()]
    C["dist"] = X["distributions"]
    C["mean_vs_rank"] = X["mean_vs_rank"]
    t = X["tree"]["2025_2026"]
    C["tree"] = {"start": round(t["levels"]["2025"]["net"]), "end": round(t["levels"]["2026"]["net"]),
                 "steps": [[k, round(v)] for k, v in t["branches"].items()],
                 "within_mix": {k: {x: r4(v[x]) for x in ("change", "within", "mix")} for k, v in t["within_mix"].items()}}
    C["ret_day"] = {"days": [str(d) for d in days[:-1]] + ["12+"]} | by_half(sh, lambda h: {"rate": [r4(h[h.dbin == d].ret.mean()) for d in days],
                                                                                             "n": [int((h.dbin == d).sum()) for d in days]})
    E, T = R["explore_effects"], R["tests_B"]
    pair = lambda q, key: {"A": E[q][key], "B": T[q][key]}
    C["ret_channel"] = pair("P6", "rates")
    js = o[o.order_date.dt.month <= 9]
    mk = js[(js.sales_channel == "Marketplace")]
    C["marketplace_returns"] = {
        str(y): {"orders": len(g), "returned": int(g.ret.sum())}
        for y,g in mk.groupby("year") if y in (2025, 2026)
    }
    C["slow_share"] = by_half(mk, lambda h: {str(y): r4(h[h.year == y].slow.mean()) for y in (2024, 2025, 2026)})
    C["fast_returns"] = by_half(js[js.year.isin([2025, 2026]) & (js.sales_channel != "Store") & (js.slow == 0)], lambda h: {str(y): r4(g.ret.mean()) for y, g in h.groupby("year")})
    C["units_disc"] = pair("P3", "units_by_discount")
    C["gp_unit"] = pair("P8", "gp_per_unit") | {"per_order": pair("P8", "gp_per_order")}
    rows = lambda t: {r: {c: r4(v / max(1, sum(t[r].values()))) for c, v in t[r].items()} | {"n": sum(t[r].values())} for r in t}
    C["switch"] = {h: rows(src["P2"]["table"]) for h, src in (("A", E), ("B", T))} | {"shifts": pair("P2", "shifts")}
    C["value_channel"] = pair("P4", "medians")
    C["acq"] = pair("P1", "means")
    C["q_category"] = pair("P7", "rates")
    sm = D["smart"]
    if sm["lever"]:
        C["smart"] = {"AB": {str(y): r4(g.slow.mean()) for y, g in mk.groupby("year")}, "target": sm["mkt_slow_share_2025"], "loss_fast": sm["loss_rate_fast"], "loss_slow": sm["loss_rate_slow"]}
    f = D["features"]["screen_A"]["features"]
    C["features"] = sorted([{"name": k, "assoc": v["assoc"], "metric": v["assoc_metric"]} for k, v in f.items()], key=lambda r: -abs(r["assoc"]))
    C["plan"] = plan_timeline()
    e.jdump(C, e.OUT / "charts.json")
    print(f"wrote {e.OUT / 'charts.json'} ({len(C)} charts)")


if __name__ == "__main__":
    main()
