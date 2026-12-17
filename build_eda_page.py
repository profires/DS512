"""Build eda_page.html from eda_page.src.html and eda_outputs/{explore,results,charts}.json."""
import json
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "eda_outputs"


def build():
    src = (HERE / "eda_page.src.html").read_text(encoding="utf-8")
    j = lambda n: json.loads((OUT / n).read_text(encoding="utf-8"))
    R, X = j("results.json"), j("explore.json")
    import s03_eda as e
    e.checked_results()
    U, D = j("robustness.json"), j("combined.json")
    if U["results_sha"] != e.sha(OUT / "results.json") or D["robustness_sha"] != e.sha(OUT / "robustness.json"):
        raise SystemExit("Rebuild the analysis first")
    R.update(smart=D["smart"], features=D["features"], sensitivity=U["sensitivity"],
             draws=U["draws"], intervals=U["intervals_pp"], trees=U["trees"] | {"AB": D["tree"]})
    for big in ("tests_B_order_ids",):
        R.pop(big, None)
    X.pop("tests_A_order_ids", None)
    data = {"composition": U["composition"], "counts": j("../data/clean/cleaning_results.json")["counts"], "R": R, "X": X, "SPEC": j("features_spec.json")}
    out = src.replace("/*DATA*/", json.dumps(data, ensure_ascii=False)).replace("/*CHARTS*/", json.dumps(j("charts.json"), ensure_ascii=False))
    (HERE / "eda_page.html").write_text(out, encoding="utf-8")
    print("built eda_page.html")


if __name__ == "__main__":
    build()
