"""Run PyLens over real open-source projects and store summary metrics.

Usage (from the repository root):

    python benchmark/run_benchmark.py \
        --target openpyxl="C:/.../site-packages/openpyxl" \
        --target Jinja2="C:/.../site-packages/jinja2" \
        --out benchmark/results
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pylens.qwerty import qwerty  # noqa: E402
from pylens.version import __version__  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="PyLens benchmark on real projects")
    parser.add_argument("--target", action="append", required=True, help="name=path")
    parser.add_argument("--out", default=str(ROOT / "benchmark" / "results"))
    parser.add_argument("--full-html-for", default="", help="also write an HTML report for this target")
    parser.add_argument("--html-dir", default=str(ROOT / "examples"))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []

    for item in args.target:
        if "=" not in item:
            parser.error("target must be name=path: %s" % item)
        name, path = item.split("=", 1)
        path = Path(path)
        started = time.perf_counter()
        analyzer = qwerty(str(path))
        report = analyzer.analyze()
        elapsed = time.perf_counter() - started
        summary = report.summary_dict()
        summary["project"] = name
        summary["root"] = str(path)
        summary["tool_version"] = __version__
        summary["wall_seconds"] = round(elapsed, 3)
        results.append(summary)
        (out_dir / (name.lower().replace(" ", "_") + ".json")).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(
            "%-14s files=%4d lines=%7d funcs=%5d findings=%5d avgC=%.2f maxC=%3d time=%.2fs"
            % (
                name,
                summary["files"],
                summary["lines"],
                summary["functions"],
                summary["findings"],
                summary["average_complexity"],
                summary["max_complexity"],
                elapsed,
            )
        )
        if args.full_html_for and name == args.full_html_for:
            from pylens.report import render_html

            html_dir = Path(args.html_dir)
            html_dir.mkdir(parents=True, exist_ok=True)
            target = html_dir / ("report_%s.html" % name.lower())
            target.write_text(render_html(report), encoding="utf-8")
            print("  HTML report written to", target)

    (out_dir / "summary.json").write_text(
        json.dumps({"tool": "PyLens", "version": __version__, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
