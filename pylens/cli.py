"""Command line interface for PyLens."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .detectors import all_rule_metas
from .models import Thresholds
from .qwerty import qwerty
from .report import render_html, render_json, render_markdown
from .tracer import trace_script
from .version import __version__

_RANK = {"info": 0, "warning": 1, "error": 2}


def _split_csv(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pylens",
        description="PyLens：基于 Python AST 的开源项目代码质量静态分析工具",
    )
    parser.add_argument("--version", action="version", version="PyLens %s" % __version__)
    sub = parser.add_subparsers(dest="command")

    scan = sub.add_parser("scan", help="分析一个 Python 项目并生成报告")
    scan.add_argument("path", help="项目目录或单个 .py 文件")
    scan.add_argument("--format", choices=["html", "json", "md"], default="html",
                      help="报告格式（默认 html）")
    scan.add_argument("-o", "--output", help="输出文件路径；省略时 html 写入 pylens-report.html，其它打印到标准输出")
    scan.add_argument("--exclude", action="append", default=[],
                      help="排除的目录/文件 glob 模式，可重复使用")
    scan.add_argument("--disable", default="", help="禁用的规则 ID，逗号分隔，如 P008,P010")
    scan.add_argument("--only", default="", help="只启用这些规则 ID，逗号分隔")
    scan.add_argument("--min-severity", choices=["info", "warning", "error"], default="info")
    scan.add_argument("--max-function-lines", type=int, default=None)
    scan.add_argument("--max-parameters", type=int, default=None)
    scan.add_argument("--max-nesting", type=int, default=None)
    scan.add_argument("--max-complexity", type=int, default=None)
    scan.add_argument("--min-duplicate-statements", type=int, default=None)

    sub.add_parser("list-rules", help="列出全部内置规则")

    trace = sub.add_parser("trace", help="动态追踪一个脚本的函数调用")
    trace.add_argument("script", help="要运行的 Python 脚本")
    trace.add_argument("--root", default=None, help="只统计该目录下的函数（默认脚本所在目录）")
    trace.add_argument("-o", "--output", help="把追踪结果写入 JSON 文件")

    return parser


def _cmd_scan(args) -> int:
    defaults = Thresholds()
    thresholds = Thresholds(
        max_function_lines=args.max_function_lines if args.max_function_lines is not None else defaults.max_function_lines,
        max_parameters=args.max_parameters if args.max_parameters is not None else defaults.max_parameters,
        max_nesting=args.max_nesting if args.max_nesting is not None else defaults.max_nesting,
        max_complexity=args.max_complexity if args.max_complexity is not None else defaults.max_complexity,
        min_duplicate_statements=(
            args.min_duplicate_statements
            if args.min_duplicate_statements is not None
            else defaults.min_duplicate_statements
        ),
    )
    analyzer = qwerty(
        args.path,
        thresholds=thresholds,
        excludes=args.exclude,
        include_rules=_split_csv(args.only),
        exclude_rules=_split_csv(args.disable),
        min_severity=args.min_severity,
    )
    report = analyzer.analyze()
    if args.format == "html":
        text = render_html(report)
        output = args.output or "pylens-report.html"
    elif args.format == "json":
        text = render_json(report)
        output = args.output
    else:
        text = render_markdown(report)
        output = args.output

    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(
            "PyLens %s：分析 %d 个文件、%d 个函数，发现 %d 个问题，耗时 %.2f 秒 -> %s"
            % (__version__, report.file_count, report.function_count, len(report.findings), report.duration_seconds, output)
        )
    else:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")
        print(
            "PyLens %s：分析 %d 个文件，发现 %d 个问题"
            % (__version__, report.file_count, len(report.findings)),
            file=sys.stderr,
        )
    return 0


def _cmd_list_rules(_args) -> int:
    rows = [("ID", "名称", "类别", "严重度", "说明")]
    for meta in sorted(all_rule_metas(), key=lambda m: m.rule_id):
        rows.append((meta.rule_id, meta.name, meta.category, meta.severity.value, meta.description))
    widths = [max(len(str(row[i])) for row in rows) for i in range(5)]
    for row in rows:
        print("  ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
    return 0


def _cmd_trace(args) -> int:
    result = trace_script(args.script, root=args.root)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(
            "追踪完成：%d 次函数调用，%d 个不同函数，退出码 %s -> %s"
            % (result["total_calls"], result["unique_functions"], result["exit_code"], args.output)
        )
    else:
        print(text)
    return 0 if result["error"] is None else 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _cmd_scan(args)
    if args.command == "list-rules":
        return _cmd_list_rules(args)
    if args.command == "trace":
        return _cmd_trace(args)
    parser.print_help()
    return 0
