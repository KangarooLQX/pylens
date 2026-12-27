"""Renderers producing JSON, Markdown and a self-contained HTML dashboard."""

from __future__ import annotations

import html
import json
from typing import Dict, List

from .models import Finding, ProjectReport


def render_json(report: ProjectReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)


def _md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(report: ProjectReport) -> str:
    lines: List[str] = []
    lines.append("# PyLens 代码质量分析报告\n")
    lines.append("- 分析目录：`%s`" % report.root)
    lines.append("- 生成时间：%s" % report.generated_at)
    lines.append("- 工具版本：%s v%s" % (report.tool_name, report.tool_version))
    lines.append("- 耗时：%.3f 秒\n" % report.duration_seconds)

    lines.append("## 1. 概览\n")
    lines.append("| 指标 | 数值 |")
    lines.append("| --- | --- |")
    summary = report.summary_dict()
    lines.append("| 分析文件数 | %d |" % summary["files"])
    lines.append("| 总行数 / 代码行 | %d / %d |" % (summary["lines"], summary["code_lines"]))
    lines.append("| 函数 / 类 | %d / %d |" % (summary["functions"], summary["classes"]))
    lines.append("| 问题总数 | %d |" % summary["findings"])
    lines.append("| 严重度分布 | error=%d, warning=%d, info=%d |" % (
        summary["by_severity"].get("error", 0),
        summary["by_severity"].get("warning", 0),
        summary["by_severity"].get("info", 0),
    ))
    lines.append("| 平均圈复杂度 | %.2f |" % summary["average_complexity"])
    lines.append("| 最大圈复杂度 | %d |" % summary["max_complexity"])
    lines.append("| 函数文档字符串覆盖率 | %.1f%% |" % (summary["docstring_coverage"] * 100))
    lines.append("")

    lines.append("## 2. 规则命中分布\n")
    lines.append("| 规则 | 名称 | 类别 | 数量 |")
    lines.append("| --- | --- | --- | --- |")
    meta_by_rule = {m.rule_id: m for m in report_rule_catalog()}
    counts = report.count_by_rule()
    for rule_id, count in counts.items():
        meta = meta_by_rule.get(rule_id)
        name = meta.name if meta else rule_id
        category = meta.category if meta else "-"
        lines.append("| %s | %s | %s | %d |" % (rule_id, _md_escape(name), category, count))
    if not counts:
        lines.append("| - | 未发现问题 | - | 0 |")
    lines.append("")

    lines.append("## 3. 圈复杂度最高的函数（Top 15）\n")
    lines.append("| 函数 | 位置 | 复杂度 | 行数 | 嵌套 | 参数 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    top = sorted(report.functions, key=lambda f: (-f.complexity, f.file, f.line))[:15]
    for fn in top:
        lines.append(
            "| %s | %s:%d | %d | %d | %d | %d |"
            % (
                _md_escape(fn.qualified_name),
                fn.file,
                fn.line,
                fn.complexity,
                fn.line_count,
                fn.nesting_depth,
                fn.parameter_count,
            )
        )
    if not top:
        lines.append("| - | - | - | - | - | - |")
    lines.append("")

    lines.append("## 4. 问题明细\n")
    if not report.findings:
        lines.append("未发现问题。\n")
    grouped: Dict[str, List[Finding]] = {}
    for finding in report.findings:
        grouped.setdefault(finding.file, []).append(finding)
    for file in sorted(grouped):
        lines.append("### %s（%d）\n" % (file, len(grouped[file])))
        lines.append("| 行 | 规则 | 严重度 | 符号 | 说明 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for f in grouped[file]:
            lines.append(
                "| %d | %s %s | %s | %s | %s |"
                % (
                    f.line,
                    f.rule_id,
                    _md_escape(f.name),
                    f.severity,
                    _md_escape(f.symbol),
                    _md_escape(f.message),
                )
            )
        lines.append("")

    if report.errors:
        lines.append("## 5. 解析失败的文件\n")
        for err in report.errors:
            lines.append("- `%s`：%s" % (err.get("file", "?"), err.get("error", "?")))
        lines.append("")
    return "\n".join(lines)


def report_rule_catalog():
    from .detectors import all_rule_metas

    return all_rule_metas()


_CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:"Microsoft YaHei","PingFang SC","Segoe UI",sans-serif;background:#f5f7fb;color:#1c2533;line-height:1.6}
header{background:linear-gradient(120deg,#1d3557,#457b9d);color:#fff;padding:28px 36px}
header h1{margin:0 0 6px;font-size:26px}
header p{margin:2px 0;opacity:.88;font-size:13px}
main{max-width:1180px;margin:0 auto;padding:24px 20px 60px}
h2{font-size:19px;margin:30px 0 12px;padding-left:10px;border-left:4px solid #457b9d}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:-6px}
.card{background:#fff;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.card .num{font-size:24px;font-weight:700;color:#1d3557}
.card .lbl{font-size:12px;color:#6b7789}
section{background:#fff;border-radius:10px;padding:18px 20px;margin-top:18px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.bar-row{display:flex;align-items:center;gap:10px;margin:6px 0;font-size:13px}
.bar-label{width:240px;flex:0 0 240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar-track{flex:1;background:#edf1f7;border-radius:5px;height:16px;overflow:hidden}
.bar-fill{height:100%;background:linear-gradient(90deg,#457b9d,#6fa8c9);border-radius:5px}
.bar-count{width:52px;text-align:right;font-variant-numeric:tabular-nums;color:#34445c}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:7px 8px;border-bottom:1px solid #e8edf4;text-align:left;vertical-align:top}
th{background:#f0f4f9;color:#34445c;font-weight:600;position:sticky;top:0}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.mono{font-family:Consolas,"SFMono-Regular",Menlo,monospace;font-size:12px}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600;white-space:nowrap}
.severity-error{background:#fde8e8;color:#b42318}
.severity-warning{background:#fff3d6;color:#9a6700}
.severity-info{background:#e7f1fb;color:#1e5e9c}
.rule-id{font-weight:600;color:#33415c}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.filters button{border:1px solid #cbd5e1;background:#fff;border-radius:16px;padding:4px 14px;cursor:pointer;font-size:12px}
.filters button.active{background:#1d3557;color:#fff;border-color:#1d3557}
.small{font-size:12px;color:#6b7789}
.rec{font-size:12px;color:#5a6a80;margin-top:2px}
footer{max-width:1180px;margin:20px auto;color:#7b8798;font-size:12px;text-align:center}
.scroll{overflow-x:auto}
.hidden{display:none}
"""

_JS = """
document.querySelectorAll('.filters button').forEach(function(btn){
  btn.addEventListener('click', function(){
    document.querySelectorAll('.filters button').forEach(function(b){b.classList.remove('active');});
    btn.classList.add('active');
    var sev = btn.getAttribute('data-sev');
    document.querySelectorAll('#findings tbody tr').forEach(function(tr){
      tr.classList.toggle('hidden', sev !== 'all' && tr.getAttribute('data-sev') !== sev);
    });
  });
});
"""


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def render_html(report: ProjectReport) -> str:
    s = report.summary_dict()
    parts: List[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="zh-CN"><head><meta charset="utf-8">')
    parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">")
    parts.append("<title>PyLens 代码质量分析报告</title>")
    parts.append("<style>%s</style></head><body>" % _CSS)
    parts.append("<header><h1>PyLens 代码质量分析报告</h1>")
    parts.append("<p>分析目录：%s　｜　生成时间：%s</p>" % (_esc(report.root), _esc(report.generated_at)))
    parts.append("<p>%s v%s　｜　耗时 %.3f 秒　｜　阈值：复杂度&gt;%d、函数行数&gt;%d、嵌套&gt;%d、参数&gt;%d</p></header>" % (
        _esc(report.tool_name), _esc(report.tool_version), report.duration_seconds,
        report.thresholds.max_complexity, report.thresholds.max_function_lines,
        report.thresholds.max_nesting, report.thresholds.max_parameters,
    ))
    parts.append("<main>")
    cards = [
        ("分析文件", s["files"]),
        ("代码行", s["code_lines"]),
        ("函数", s["functions"]),
        ("类", s["classes"]),
        ("问题总数", s["findings"]),
        ("平均圈复杂度", "%.2f" % s["average_complexity"]),
        ("最大圈复杂度", s["max_complexity"]),
        ("文档覆盖率", "%.1f%%" % (s["docstring_coverage"] * 100)),
    ]
    parts.append('<div class="cards">')
    for label, value in cards:
        parts.append('<div class="card"><div class="num">%s</div><div class="lbl">%s</div></div>' % (_esc(value), _esc(label)))
    parts.append("</div>")

    # rule distribution
    meta_by_rule = {m.rule_id: m for m in report_rule_catalog()}
    counts = report.count_by_rule()
    max_count = max(counts.values()) if counts else 1
    parts.append("<section><h2>规则命中分布</h2>")
    if counts:
        for rule_id, count in counts.items():
            meta = meta_by_rule.get(rule_id)
            name = meta.name if meta else rule_id
            width = max(4, round(count / max_count * 100))
            parts.append(
                '<div class="bar-row"><div class="bar-label" title="%s">%s %s</div>'
                '<div class="bar-track"><div class="bar-fill" style="width:%d%%"></div></div>'
                '<div class="bar-count">%d</div></div>'
                % (_esc(rule_id + " " + name), _esc(rule_id), _esc(name), width, count)
            )
    else:
        parts.append('<p class="small">未发现问题。</p>')
    parts.append("</section>")

    # top complex functions
    parts.append("<section><h2>圈复杂度最高的函数（Top 15）</h2>")
    parts.append('<div class="scroll"><table><thead><tr><th>函数</th><th>位置</th>'
                 '<th class="num">复杂度</th><th class="num">行数</th><th class="num">嵌套</th>'
                 '<th class="num">参数</th></tr></thead><tbody>')
    top = sorted(report.functions, key=lambda f: (-f.complexity, f.file, f.line))[:15]
    for fn in top:
        parts.append(
            '<tr><td class="mono">%s</td><td class="mono">%s:%d</td>'
            '<td class="num">%d</td><td class="num">%d</td><td class="num">%d</td><td class="num">%d</td></tr>'
            % (_esc(fn.qualified_name), _esc(fn.file), fn.line, fn.complexity, fn.line_count, fn.nesting_depth, fn.parameter_count)
        )
    if not top:
        parts.append('<tr><td colspan="6" class="small">没有函数。</td></tr>')
    parts.append("</tbody></table></div></section>")

    # findings table with filter
    sev_counts = report.count_by_severity()
    parts.append("<section><h2>问题明细（%d）</h2>" % len(report.findings))
    parts.append('<div class="filters">'
                 '<button class="active" data-sev="all">全部 %d</button>'
                 '<button data-sev="error">error %d</button>'
                 '<button data-sev="warning">warning %d</button>'
                 '<button data-sev="info">info %d</button></div>'
                 % (len(report.findings), sev_counts.get("error", 0), sev_counts.get("warning", 0), sev_counts.get("info", 0)))
    parts.append('<div class="scroll"><table id="findings"><thead><tr><th>严重度</th><th>规则</th>'
                 '<th>位置</th><th>符号</th><th>说明</th></tr></thead><tbody>')
    for f in report.findings:
        parts.append(
            '<tr data-sev="%s"><td><span class="badge severity-%s">%s</span></td>'
            '<td><span class="rule-id">%s</span> %s</td>'
            '<td class="mono">%s:%d:%d</td><td class="mono">%s</td>'
            '<td>%s<div class="rec">建议：%s</div></td></tr>'
            % (
                _esc(f.severity), _esc(f.severity), _esc(f.severity),
                _esc(f.rule_id), _esc(f.name), _esc(f.file), f.line, f.column,
                _esc(f.symbol), _esc(f.message), _esc(f.recommendation),
            )
        )
    if not report.findings:
        parts.append('<tr><td colspan="5" class="small">未发现问题。</td></tr>')
    parts.append("</tbody></table></div></section>")

    if report.errors:
        parts.append("<section><h2>解析失败的文件（%d）</h2><ul>" % len(report.errors))
        for err in report.errors:
            parts.append("<li><span class=\"mono\">%s</span>：%s</li>" % (_esc(err.get("file", "?")), _esc(err.get("error", "?"))))
        parts.append("</ul></section>")
    parts.append("</main><footer>PyLens · 基于 Python AST 的开源项目代码质量静态分析工具</footer>")
    parts.append("<script>%s</script></body></html>" % _JS)
    return "\n".join(parts)
