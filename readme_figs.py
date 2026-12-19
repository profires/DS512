"""Render the README figures (PNG) from eda_outputs/charts.json and explore.json."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "readme_figs"
OUT.mkdir(exist_ok=True)
C = json.loads((HERE / "eda_outputs" / "charts.json").read_text())
R = json.loads((HERE / "eda_outputs" / "results.json").read_text())
CUT = R["cutoff"]
INK, TEAL, RUST = "#142F35", "#006F65", "#BA4625"
fonts = {f.name for f in fm.fontManager.ttflist}
thai = next((font for font in ("Thonburi", "Noto Sans Thai", "Tahoma", "Garuda") if font in fonts), None)
plt.rcParams.update({"font.family": thai or "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
                     "figure.facecolor": "#FCFBF6", "axes.facecolor": "#FCFBF6", "axes.titlepad": 15})
def label(th, en):
    return th if thai else en

A = TEAL
CH = {"Marketplace": RUST, "Store": "#426AA0", "Website": TEAL}
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "axes.axisbelow": True})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)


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
fig.suptitle(label("กลุ่ม A  การกระจายของข้อมูลก่อนเลือกวิธีวิเคราะห์", "Distributions in A"), fontsize=16, weight="bold")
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
ax.set_title(label("กลุ่ม A  รายได้สุทธิรายไตรมาส แยกตามช่องทาง", "A   Net revenue by quarter and channel"), weight="bold")
ax.set_xlim(-0.5, len(q) + 1.5)
save(fig, "fig1_channel_quarter.png")

def panel(title, size=(9, 3.6)):
    fig, ax = plt.subplots(figsize=size)
    ax.set_title(title, loc="left", weight="bold", fontsize=15)
    ax.grid(axis="x", visible=False)
    return fig, ax


def rates(name, title, labels, values, colors):
    fig, ax = panel(title)
    bars = ax.bar(labels, values, color=colors, width=.54)
    ax.bar_label(bars, [f"{v:.1%}" for v in values], padding=4, weight="bold")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.set_ylim(0, max(values)*1.26)
    save(fig, name)


# ส่วนที่ทำให้รายได้เปลี่ยนใน A ก่อนดู B
t = C["tree"]
steps = [v/1000 for _, v in t["steps"]]
start = t["start"]/1000
levels = np.cumsum([start, *steps])
fig, ax = panel(label("กลุ่ม A  รายได้สุทธิ ม.ค.–ก.ย. (พันบาท)", "A   Net revenue, Jan–Sep (THB thousands)"), (10, 4.3))
labels = ["2025", label("ลูกค้า", "Customers"), label("ครั้งต่อคน", "Frequency"),
          label("ยอดต่อครั้ง", "Order value"), label("ส่วนที่เหลือหลังคืน", "Kept share"), "2026"]
for i, height in enumerate([start, *steps, t["end"]/1000]):
    base = 0 if i in (0,5) else levels[i-1]
    color = INK if i in (0,5) else TEAL if height>0 else RUST
    ax.bar(i, height, bottom=base, color=color, width=.68)
    ax.text(i, max(base, base+height)+35, f"{height:,.0f}" if base==0 else f"{height:+,.0f}",
            ha="center", weight="bold", color=color)
    if i<5:
        ax.plot([i+.34,i+.66],[levels[i]]*2,ls="--",color=INK,lw=.8)
ax.set_xticks(range(6), labels)
ax.set_ylim(0,max(levels)*1.13)
save(fig, "fig2_kpi_tree.png")

ch = ["Marketplace", "Website", "Store"]
counts = C["channel_counts_A"]
rates("fig5_ret_channel.png", label("P6   กลุ่ม A  อัตราคืนต่อออเดอร์", "P6   A   Return rate by channel"),
      [f"{k}\n{counts[k][0]} / {counts[k][1]}" for k in ch],
      [counts[k][0]/counts[k][1] for k in ch], [CH[k] for k in ch])

# ความกว้างของเส้นแสดงจำนวนคน สีบอกช่องทางหลักในปีแรก
moves = R["explore_effects"]["P2"]["table"]
matrix = np.array([[moves[x][y] for y in ch] for x in ch])
fig, ax = panel(label("P2   กลุ่ม A  ช่องทางหลักของลูกค้าเดิมในช่วง ม.ค.–ก.ย.", "P2   A   Primary channel, matched customers in Jan–Sep"), (10,5.2))
ax.axis("off")
gap = 7
x = np.linspace(0,1,150)
blend = x*x*(3-2*x)
starts = []
for side, totals in enumerate([matrix.sum(axis=1),matrix.sum(axis=0)]):
    starts.append(np.cumsum([0,*totals[:-1]])+gap*np.arange(3))
    ax.text(side,-5,str(2025+side),weight="bold",ha="center")
    for i, channel in enumerate(ch):
        mid = starts[side][i]+totals[i]/2
        ax.bar(side, totals[i], bottom=starts[side][i], width=.018, color=CH[channel], zorder=3)
        ax.text(1.035 if side else -.035,mid,f"{channel}\n{totals[i]}",ha="left" if side else "right",va="center",weight="bold")
for i, src in enumerate(ch):
    for j in range(3):
        count = matrix[i,j]
        y = starts[0][i]*(1-blend)+starts[1][j]*blend
        ax.fill_between(x,y,y+count,color=CH[src],alpha=.85,lw=0)
        starts[0][i]+=count
        starts[1][j]+=count
ax.set(xlim=(-.31,1.31),ylim=(matrix.sum()+2*gap+1,-14))
save(fig,"fig6_switch.png")

days = C["ret_day"]
rates("fig3_ret_day.png",label("P5   กลุ่ม A  อัตราคืนตามจำนวนวันส่ง เฉพาะออเดอร์จัดส่ง", "P5   A   Return rate by delivery day"),
      days["days"], days["A"]["rate"], [TEAL if i<CUT else RUST for i in range(1,len(days["days"])+1)])

# ตรวจคำถามเพิ่มแยกกันใน B
tests = R["tests_B"]
rates("fig7_cutoff.png",label("F1   กลุ่ม B  อัตราคืนของ Website และ Marketplace", "F1   B   Return rate on shipped orders"),
      [label("ต่ำกว่า 8 วัน","Under 8 days"),label("ตั้งแต่ 8 วัน","8+ days")],
      [tests["F1"]["rates"][str(i)] for i in [0,1]],[TEAL,RUST])
for key, field, title, name in [
        ("F2","shares",label("สัดส่วนที่ส่งตั้งแต่ 8 วันบน Marketplace","Marketplace share taking 8+ days"),"fig4_slow_share.png"),
        ("F3","rates",label("อัตราคืนเมื่อส่งต่ำกว่า 8 วัน","Return rate under 8 days"),"fig8_fast_returns.png")]:
    rates(name, key+label("   กลุ่ม B  ม.ค.–ก.ย.  ","   B   Jan–Sep   ")+title,
          ["2025","2026"],[tests[key][field][year] for year in ("2025","2026")],[TEAL,RUST])

scenarios = json.loads((HERE / "eda_outputs/combined.json").read_text())["smart"]["scenarios"]
fig, ax = panel(label("A+B   รายได้สุทธิที่อาจเพิ่มต่อปี (บาท) หากลดส่วนต่างการสูญเสียจากการคืน","A+B   Scenario: annual net revenue gain (THB)"), (10,4))
xs = [0,25,50,75,100]
values = [scenarios[str(x)] for x in xs]
ax.plot(xs,values,marker="o",color=TEAL,lw=2)
for x,v in zip(xs,values):
    ax.annotate(f"{v:,}",(x,v),xytext=(0,8 if x!=50 else -20),textcoords="offset points",ha="center")
ax.axhline(168000,color=RUST,ls="--")
ax.text(1,176000,label("เป้าหมาย 168,000 บาท","Target 168,000"), color=RUST)
ax.set_ylim(0,max(values)*1.15)
ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(100))
ax.set_xticks(xs)
ax.set_xlabel(label("สัดส่วนของส่วนต่างที่ลดได้","Share of loss-rate gap closed"))
save(fig,"fig9_opportunity.png")

# Show A for discovery. Compare A and B only after the test table.
channels = ["Marketplace", "Website", "Store"]
desc = C["descriptive"]
for field, title, name in [
    ("return_rate", label("ออเดอร์ที่คืนอย่างน้อยหนึ่งชิ้น / ออเดอร์ทั้งหมด", "Orders with a return / orders"), "fig10_returns_yoy.png"),
    ("loss_rate", label("มูลค่าคืน / ยอดขายก่อนหักคืน", "Returned value / gross sales"), "fig11_loss_yoy.png"),
]:
    fig, ax = plt.subplots(figsize=(9, 3.6))
    for offset, year, color in [(-.18, "2025", TEAL), (.18, "2026", RUST)]:
        vals = [desc["A"]["F4"][year][ch][field] for ch in channels]
        rects = ax.bar(np.arange(3) + offset, vals, width=.35, label=year, color=color)
        ax.bar_label(rects, labels=[f"{v:.1%}" for v in vals], padding=3)
    ax.set_xticks(range(3), channels)
    ax.set_ylim(0, .46 if field == "return_rate" else .28)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    ax.legend(ncols=2, frameon=False)
    ax.set_title(label("F4   กลุ่ม A   ม.ค.–ก.ย.   ", "F4   A   Jan–Sep   ") + title, weight="bold")
    save(fig, name)

fig, ax = plt.subplots(figsize=(9, 2.9))
for j, key in enumerate(("B", "A")):
    f = desc[key]["F5"]
    for part, start, color, title in [
        ("within", 0, TEAL, "Within-channel"), ("mix", f["within"], "#385F89", "Channel mix")]:
        ax.barh(j, f[part], left=start, height=.57, color=color, label=title if not j else None)
        ax.text(start + f[part]/2, j, f'{f[part]:.2f}', color="white", ha="center", va="center", weight="bold")
    ax.text(f["change"]+.15, j, f'+{f["change"]:.2f} pp', va="center")
ax.set_yticks([0,1], ["B","A"])
ax.set_xlim(0,13.5)
ax.set_xticks([])
ax.legend(loc="upper center", bbox_to_anchor=(.5, .03), ncols=2, frameon=False)
ax.set_title(label("F5   ส่วนที่ทำให้สัดส่วนมูลค่าคืนเพิ่มขึ้น (จุดเปอร์เซ็นต์)   ม.ค.–ก.ย. 2025 เทียบ 2026", "F5   Change in revenue loss rate (pp)   Jan–Sep 2025 vs 2026"), weight="bold")
save(fig, "fig12_within_mix.png")
