"""Собирает public/docs/report.html (печатная версия отчёта для сайта) из report.md.

    python tools/build_report_html.py      # нужен пакет markdown: pip install markdown
"""
from pathlib import Path
import shutil

import markdown

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "public" / "docs"

CSS = """
body{font-family:"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;max-width:860px;margin:40px auto;padding:0 24px;
line-height:1.6;color:#1c2633;background:#fff}
h1{font-size:2rem;line-height:1.2;border-bottom:3px solid #14b8a6;padding-bottom:.4em}
h2{margin-top:2.2em;color:#0f3b45;border-bottom:1px solid #d9e2ec;padding-bottom:.25em}
h3{margin-top:1.6em;color:#134e57}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:.94rem}
th,td{border:1px solid #d9e2ec;padding:7px 10px;text-align:left;vertical-align:top}
th{background:#eef6f6}
img{max-width:100%;border:1px solid #e3e8ee;border-radius:6px;margin:.6em 0}
code{background:#f1f5f9;padding:.1em .35em;border-radius:4px;font-size:.9em}
pre{background:#f1f5f9;padding:14px;border-radius:8px;overflow-x:auto;line-height:1.35}
pre code{background:none;padding:0}
a{color:#0d9488}
.bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #e3e8ee;display:flex;gap:10px}
.bar a,.bar button{font:inherit;font-size:.9rem;padding:6px 12px;border-radius:6px;border:1px solid #14b8a6;background:#fff;color:#0d9488;
cursor:pointer;text-decoration:none}
@media print{.bar{display:none}body{margin:0;max-width:none}h2{page-break-after:avoid}img,table{page-break-inside:avoid}}
"""


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    text = (ROOT / "report.md").read_text(encoding="utf-8").replace("](output/charts/", "](../charts/")
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    html = (f"<!DOCTYPE html><html lang=\"ru\"><head><meta charset=\"UTF-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>Отчёт — BondML Analytics</title><style>{CSS}</style></head><body>"
            f"<div class=\"bar\"><a href=\"../index.html\">← На сайт</a>"
            f"<button onclick=\"print()\">Печать / сохранить в PDF</button>"
            f"<a href=\"report.md\" download>Скачать .md</a></div>{body}</body></html>")
    (DOCS / "report.html").write_text(html, encoding="utf-8")
    (DOCS / "report.md").write_text(text, encoding="utf-8")
    print("Готово: public/docs/report.html, public/docs/report.md")


if __name__ == "__main__":
    main()
