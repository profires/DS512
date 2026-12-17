"""Check the cleaning page source and build against the design doc and cleaning_results.json. Exit 0 = all pass."""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).parent
SRC = (HERE / "cleaning_page.src.html").read_text(encoding="utf-8")
OUT = (HERE / "cleaning_page.html").read_text(encoding="utf-8")
RULES = json.loads((HERE / "page_rules.json").read_text(encoding="utf-8"))
RES = json.loads((HERE / "data/clean/cleaning_results.json").read_text(encoding="utf-8"))
OUTL = {r["rule_id"]: r for r in RES["outliers"]["rules"]}
CHECKS = {}


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


@check
def rules_total():
    st = {r[0]: r for r in RULES}
    errs = [] if len(RULES) == 90 else [f"{len(RULES)} rules, want 90"]
    errs += [f"{c} not rep" for c in ["P8", "P9", "P10", "P11", "P12", "P14", "P15", "P16"] if st.get(c, [0, ""])[1] != "rep"]
    errs += [f"{c} not na" for c in ["P2", "P6", "P13", "P17"] if st.get(c, [0, ""])[1] != "na"]
    errs += [f"{c} stage" for c in ["P8", "P9"] if st.get(c, [0, 0, 0, ""])[3] != "11"]
    errs += [f"{c} stage" for c in [f"P{i}" for i in range(10, 18)] if st.get(c, [0, 0, 0, ""])[3] != "12"]
    counts = {s: sum(r[1] == s for r in RULES) for s in ["pass", "fix", "keep", "rep", "na"]}
    want = RES["rules"]
    if counts["pass"] != want["pass"] or counts["rep"] != want["report"] or counts["na"] != want["n/a"] or counts["fix"] + counts["keep"] != want["broken"]:
        errs.append(f"status counts {counts} vs results {want}")
    return errs


@check
def thai_complete():
    errs = []
    for m in re.finditer(r'\bL\(\s*(["`])((?:\\.|(?!\1).)*)\1\s*,\s*(["`])((?:\\.|(?!\3).)*)\3\s*\)', SRC, re.S):
        if not m.group(2).strip() or not m.group(4).strip():
            errs.append(m.group(0)[:60])
    return errs


@check
def stage_cards():
    want = ['{k:"12",ids:"P10–P12, P14–P16"', 'ids:"C1–C4, P1, P3–P5, P7–P9"', "Q4 2026 test set shapes nothing", "4,369"]
    plain = re.sub(r"<[^>]+>", "", SRC)
    return [f"missing {w}" for w in want if w not in plain]


def _n(x):
    return f"{x:,.0f}"


@check
def numbers_match():
    raw = {k: OUTL[k]["raw_flags"] for k in OUTL}
    want = ["74", _n(raw["P9"]), _n(raw["P10"]), _n(raw["P11"]), _n(raw["P12"]), _n(raw["P15"]), _n(raw["P16"]),
            "21,690", _n(OUTL["P10"]["upper"]), "65,654", "O01919", "6 in Q4 2026", "2.5%", "6.9%"]
    errs = [f"missing {w}" for w in want if w not in OUT]
    errs += [f"{k} log flags not 0" for k, r in OUTL.items() if r["flags_low"] + r["flags_high"]]
    return errs


@check
def counts():
    want = ["All 90 rules", "8 decided", "5 patterns", "2 of 4 tripped", '["Q8"']
    return [f"missing {w}" for w in want if w not in OUT]


LIGHT = ["#F6F7F7", "#FFFFFF", "#1A1F22", "#5B666A", "#DCE1E2"]
DARK = ["#111618", "#161B1E", "#E4E9EA", "#9AA5A9", "#2A3236"]
KEY_LIGHT = ["#257de0", "#f47230", "#9AA5A9", "#00b894", "#1D5FAF", "#B4501A", "#5B666A", "#00755E"]
KEY_DARK = ["#338ced", "#e76624", "#6B777C", "#00a888", "#7FB2F0", "#F0995F", "#9AA5A9", "#4FD1B0"]


@check
def style_tokens():
    css = SRC.split("<style>")[1].split("</style>")[0]
    errs = [f"missing token {v}" for v in LIGHT + DARK + KEY_LIGHT + KEY_DARK if v.lower() not in css.lower()]
    errs += [w for w, ok in [("prefers-color-scheme block", "prefers-color-scheme:dark" in css),
                             ('[data-theme="dark"] block', ':root[data-theme="dark"]' in css),
                             ("@media print", "@media print" in css), ("prefers-reduced-motion", "prefers-reduced-motion" in css),
                             ("Bricolage removed", "Bricolage" not in SRC), ("no uppercase", "uppercase" not in css)] if not ok]
    errs += [f"font-weight {w}" for w in re.findall(r"font-weight:\s*(\d+)", SRC) if w not in ("400", "600")]
    for m in re.finditer(r'class="ki ki-(train|test)">([^<]*)<', SRC):
        word = {"train": "train", "test": "test"}[m.group(1)]
        th = {"train": "ฝึก", "test": "ทดสอบ"}[m.group(1)]
        if word not in m.group(2).lower() and th not in m.group(2):
            errs.append(f"ki-{m.group(1)} on '{m.group(2)}'")
    return errs


CHART_IDS = {"lag", "qty", "monthly", "blank", "order_value", "flags"}


@check
def charts_data():
    p = HERE / "page_charts.json"
    if not p.exists():
        return ["page_charts.json missing"]
    C = json.loads(p.read_text(encoding="utf-8"))
    errs = []
    q, ov = C["qty"], C["order_value"]
    pairs = [("qty lines", sum(q["train"]) + sum(q["test"]), 4980), ("order_value orders", sum(ov["train"]) + sum(ov["test"]), 2472),
             ("order_value training", sum(ov["train"]), 2281), ("monthly months", len(C["monthly"]["orders"]), 33),
             ("monthly orders", sum(C["monthly"]["orders"]), 2281), ("lag lines", sum(C["lag"]["n"]), C["lag"]["n_check"]),
             ("qty raw flags vs notebook", q["raw_flags"], OUTL["P8"]["raw_flags"]),
             ("order raw flags vs notebook", ov["raw_flags"], OUTL["P10"]["raw_flags"])]
    errs += [f"{n}: {a} != {b}" for n, a, b in pairs if a != b]
    for n, a, b in [("qty log fence", q["log_fence"], OUTL["P8"]["upper"]), ("order log fence", ov["log_fence"], OUTL["P10"]["upper"])]:
        if abs(a - b) > 0.005 * b:
            errs.append(f"{n}: {a} vs notebook {b}")
    errs += [f"flags {r['rule']} {r['raw']} != notebook" for r in C["flags"] if r["rule"] in OUTL and r["raw"] != OUTL[r["rule"]]["raw_flags"]]
    return errs


@check
def charts_present():
    # Mounts are rendered by fig("<id>", ...) at run time (blank has its own panels mount); the browser check confirms they draw.
    found = set(re.findall(r'\bfig\("([a-z_]+)"', OUT)) | set(re.findall(r'data-chart="([a-z_]+)"', OUT))
    errs = [f"missing mount {c}" for c in sorted(CHART_IDS - found)]
    if "/*CHARTS*/" in OUT:
        errs.append("/*CHARTS*/ not filled")
    return errs


if __name__ == "__main__":
    only = sys.argv[1:] or list(CHECKS)
    bad = 0
    for name in only:
        errs = CHECKS[name]()
        print(("PASS " if not errs else "FAIL ") + name + ("" if not errs else ": " + "; ".join(errs[:6])))
        bad += bool(errs)
    print(f"{len(only) - bad}/{len(only)} checks pass")
    sys.exit(1 if bad else 0)
