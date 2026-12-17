"""Render the README figures (PNG) from eda_outputs/charts.json and explore.json."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
OUT = HERE / "readme_figs"
OUT.mkdir(exist_ok=True)
C = json.loads((HERE / "eda_outputs" / "charts.json").read_text())
CUT = json.loads((HERE / "eda_outputs" / "results.json").read_text())["cutoff"]
A, B = "#00b894", "#6a4ce2"  # half A explore, half B confirm (same as the page)
CH = {"Marketplace": "#3E4A4F", "Store": "#86939A", "Website": "#C3CBCE"}
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "axes.axisbelow": True})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)


def ab_bars(ax, cats, a, b, fmt):
    x = range(len(cats))
    for off, vals, col, lab in ((-0.2, a, A, "Half A (explore)"), (0.2, b, B, "Half B (confirm)")):
        bars = ax.bar([i + off for i in x], vals, 0.38, color=col, label=lab)
        ax.bar_label(bars, [fmt(v) for v in vals], fontsize=9)
    ax.set_xticks(list(x), cats)
    ax.legend(frameon=False)


# 0. distributions behind the rank-test choice, half A
D = C["dist"]
LBL = {"order_net_revenue": "Order net revenue (THB)", "units": "Units per order",
       "gp_per_unit": "Gross profit per unit (THB)", "delivery_days_shipped": "Delivery days (shipped)",
       "orders_per_customer": "Orders per customer"}
fig, axes = plt.subplots(2, 3, figsize=(12, 6.4))
for ax, (k, lab) in zip(axes.flat, LBL.items()):
    d = D[k]
    e = d["edges"]
    ax.bar(e[:-1], d["counts"], [b - a for a, b in zip(e[:-1], e[1:])], align="edge",
           color=A, alpha=0.85, edgecolor="white", lw=0.4)
    f = (lambda v: f"{v:,.0f}") if d["mean"] > 100 else (lambda v: f"{v:.1f}")
    ax.axvline(d["mean"], color="#d63031", lw=1.6, label=f"mean {f(d['mean'])}")
    ax.axvline(d["median"], color="#222", lw=1.6, ls="--", label=f"median {f(d['median'])}")
    ax.set_title(f"{lab}\nskew {d['skew']:.2f} · n {d['n']:,}", fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="x", visible=False)
ax = axes.flat[-1]
ax.axis("off")
ax.text(0, 0.5, "All five fail the normality test\n(p < 0.001).\n\nRight skew, long tails or two\n"
        "peaks: use rank tests\n(Spearman, Kruskal–Wallis).",
        fontsize=11, va="center", transform=ax.transAxes)
fig.suptitle("Distributions on half A (explore)", fontsize=12.5)
save(fig, "fig0_distributions.png")

# 1. net revenue per quarter by channel, half A
q = C["channel_quarter"]
fig, ax = plt.subplots(figsize=(8, 4))
for k, col in CH.items():
    ys = [r[k] / 1000 for r in q]
    ax.plot(range(len(q)), ys, color=col, lw=2.5, marker="o", ms=4)
    ax.annotate(k, (len(q) - 1, ys[-1]), xytext=(6, 0), textcoords="offset points", va="center")
ax.set_xticks(range(0, len(q), 4), [r["quarter"][:4] for r in q[::4]])
ax.set_ylabel("Net revenue (K THB)")
ax.set_title("Net revenue per quarter by channel, half A")
ax.set_xlim(-0.5, len(q) + 1.5)
save(fig, "fig1_channel_quarter.png")

# 2. KPI tree: what moved net revenue, 2025 -> 2026 (Jan-Sep, half A)
tree = json.loads((HERE / "eda_outputs/combined.json").read_text())["tree"]
t = dict(steps=list(tree["branches"].items()), start=round(tree["levels"]["2025"]["net"]), end=round(tree["levels"]["2026"]["net"]))
names = {"customers": "Customers", "orders_per_customer": "Orders per customer",
         "avg_order": "Average order", "kept_share": "Kept share (returns)"}
steps = t["steps"][::-1]
fig, ax = plt.subplots(figsize=(8, 3.4))
vals = [v / 1000 for _, v in steps]
bars = ax.barh([names[k] for k, _ in steps], vals, color=["#c0392b" if v < 0 else "#2e86c1" for v in vals])
ax.bar_label(bars, [f"{v:+,.0f}K" for v in vals], padding=4)
ax.axvline(0, color="#333", lw=1)
ax.set_xlabel("Change in net revenue (K THB)")
ax.set_title(f"What moved net revenue: {t['start']:,} → {t['end']:,} THB\n(Jan–Sep 2025 → 2026, A+B)")
ax.set_xlim(min(vals) * 1.3, max(0, max(vals) * 2.5))
save(fig, "fig2_kpi_tree.png")

# 3. return rate by delivery day, with the cutoff
r = C["ret_day"]
fig, ax = plt.subplots(figsize=(8, 4))
ab_bars(ax, r["days"], r["A"]["rate"], r["B"]["rate"], lambda v: f"{v:.0%}")
ax.axvline(r["days"].index(str(CUT)) - 0.5, color="#333", ls="--", lw=1.2)
ax.text(r["days"].index(str(CUT)) - 0.6, 0.3, f"cutoff: {CUT} days", fontsize=10, ha="right")
ax.set_xlabel("Delivery days (shipped orders)")
ax.set_ylabel("Return rate")
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.set_title("Return rate jumps at 8+ delivery days")
save(fig, "fig3_ret_day.png")

# 4. Marketplace share of orders taking 8+ days, Jan-Sep
s = C["slow_share"]
yrs = ["2024", "2025", "2026"]
fig, ax = plt.subplots(figsize=(6.5, 3.8))
ab_bars(ax, yrs, [s["A"][y] for y in yrs], [s["B"][y] for y in yrs], lambda v: f"{v:.0%}")
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.set_title(f"Marketplace orders taking {CUT}+ days (Jan–Sep)")
save(fig, "fig4_slow_share.png")

# 5. return rate by channel
rc = C["ret_channel"]
fig, ax = plt.subplots(figsize=(6.5, 3.8))
ab_bars(ax, list(CH), [rc["A"][k] for k in CH], [rc["B"][k] for k in CH], lambda v: f"{v:.0%}")
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.set_title("Share of orders with a return, by channel")
save(fig, "fig5_ret_channel.png")

# 6. where the same customers went: 2025 -> 2026 main channel, half B
sw = C["switch"]["B"]
fig, ax = plt.subplots(figsize=(8, 3))
for i, k0 in enumerate(list(CH)[::-1]):
    left = 0
    for k1, col in CH.items():
        v = sw[k0][k1]
        ax.barh(i, v, left=left, color=col, edgecolor="white", label=k1 if i == 0 else None)
        if v > 0.08:
            ax.text(left + v / 2, i, f"{v:.0%}", ha="center", va="center",
                    color="white" if k1 == "Marketplace" else "#222", fontsize=10)
        left += v
ax.set_yticks(range(3), [f"{k} in 2025 (n={sw[k]['n']})" for k in list(CH)[::-1]])
ax.set_xlim(0, 1)
ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.grid(False)
ax.legend(title="Main channel 2026", frameon=False, bbox_to_anchor=(1.01, 1), loc="upper left")
ax.set_title("Same customers' main channel, Jan–Sep 2025 → 2026 (half B)")
save(fig, "fig6_switch.png")

print(sorted(p.name for p in OUT.glob("*.png")))
