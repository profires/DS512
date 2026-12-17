"""Build cleaning_page.html from cleaning_page.src.html, page_rules.json and page_charts.json."""
import json
from pathlib import Path

HERE = Path(__file__).parent


def build():
    src = (HERE / "cleaning_page.src.html").read_text(encoding="utf-8")
    rules = json.loads((HERE / "page_rules.json").read_text(encoding="utf-8"))
    out = src.replace("/*RULES*/", json.dumps(rules, ensure_ascii=False))
    charts = HERE / "page_charts.json"
    if "/*CHARTS*/" in out and charts.exists():
        out = out.replace("/*CHARTS*/", json.dumps(json.loads(charts.read_text(encoding="utf-8")), ensure_ascii=False))
    (HERE / "cleaning_page.html").write_text(out, encoding="utf-8")
    print("built cleaning_page.html")


if __name__ == "__main__":
    build()
