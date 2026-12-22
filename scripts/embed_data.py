"""Embed the cleaned samples and the replication scripts in index.html.

Reads data/clean/acpl.csv and data/clean/games.csv and rewrites the block
between the BEGIN and END EMBEDDED DATA markers in index.html. Every value is
copied from the CSV text unchanged: numbers as they are written, text in
quotes. Each dataset becomes

    const ACPL = {file: "...", columns: [...], rows: [[...], [...], ...]};

The two replication scripts, scripts/replication.R and scripts/replication.py,
are copied as text into the collapsed sections at the end of the page.

Run it again whenever a clean file or a replication script changes:

    python3 scripts/embed_data.py          # rewrite the block
    python3 scripts/embed_data.py --check  # exit 1 if the block is out of date
"""

import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "index.html"
DATASETS = [("ACPL", "data/clean/acpl.csv"), ("GAMES", "data/clean/games.csv")]
BEGIN = "/* BEGIN EMBEDDED DATA"
END = "/* END EMBEDDED DATA */"
SCRIPTS = [("script-r", "scripts/replication.R"), ("script-python", "scripts/replication.py")]
# A JSON-style number literal: what the CSV writer produced, valid JavaScript as is.
NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?")


def literal(text, where):
    if text == "":
        raise SystemExit(f"{where}: empty value; the clean files have no missing values")
    return text if NUMBER.fullmatch(text) else json.dumps(text)


def build_block():
    parts = [f"{BEGIN}: written by scripts/embed_data.py from data/clean/. Do not edit by hand. */"]
    for name, rel in DATASETS:
        with open(ROOT / rel, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            columns = next(reader)
            rows = list(reader)
        lines = []
        for i, row in enumerate(rows, start=2):
            if len(row) != len(columns):
                raise SystemExit(f"{rel} line {i}: {len(row)} values, expected {len(columns)}")
            lines.append("[" + ",".join(literal(v, f"{rel} line {i}") for v in row) + "]")
        parts.append(
            f"const {name} = {{\n"
            f"  file: {json.dumps(rel)},\n"
            f"  columns: {json.dumps(columns)},\n"
            f"  rows: [\n" + ",\n".join(lines) + "\n  ]\n};"
        )
    parts.append(END)
    return "\n".join(parts)


def embed_scripts(page):
    """The page with each script's text inside its <code id="..."> element."""
    for element, rel in SCRIPTS:
        opening = f'<pre><code id="{element}">'
        if page.count(opening) != 1:
            raise SystemExit(f"index.html needs exactly one {opening}")
        start = page.index(opening) + len(opening)
        stop = page.index("</code></pre>", start)
        page = page[:start] + html.escape((ROOT / rel).read_text(encoding="utf-8"), quote=False) + page[stop:]
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="only report whether the block is current")
    args = parser.parse_args()

    page = PAGE.read_text(encoding="utf-8")
    start = page.find(BEGIN)
    stop = page.find(END)
    if start == -1 or stop == -1 or page.count(BEGIN) != 1 or page.count(END) != 1:
        raise SystemExit("index.html needs exactly one BEGIN and one END EMBEDDED DATA marker")
    stop += len(END)
    block = build_block()

    if args.check:
        data_current, scripts_current = page[start:stop] == block, embed_scripts(page) == page
        for what, current in (("data is", data_current), ("scripts are", scripts_current)):
            print(f"embedded {what} current" if current else f"embedded {what} OUT OF DATE: run scripts/embed_data.py")
        sys.exit(0 if data_current and scripts_current else 1)

    PAGE.write_text(embed_scripts(page[:start] + block + page[stop:]), encoding="utf-8")
    for name, rel in DATASETS:
        with open(ROOT / rel, newline="", encoding="utf-8") as f:
            n_rows = sum(1 for _ in f) - 1
        print(f"{name}: {rel} embedded ({n_rows} rows)")
    for _, rel in SCRIPTS:
        print(f"{rel} embedded")


if __name__ == "__main__":
    main()
