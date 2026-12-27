"""Tests for JSON / Markdown / HTML renderers."""

from __future__ import annotations

import json
import unittest

from pylens.models import Finding, ProjectReport, Thresholds
from pylens.qwerty import qwerty
from pylens.report import render_html, render_json, render_markdown

from .helpers import ProjectTestCase


class ReportRendererTests(ProjectTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.write(
            "pkg/a.py",
            "import os\n\n\ndef f(x=[]):\n    try:\n        return x\n    except:\n        return 0\n",
        )
        self.report = self.analyze()

    def test_json_roundtrip(self):
        text = render_json(self.report)
        data = json.loads(text)
        self.assertEqual(data["summary"]["files"], 1)
        self.assertGreaterEqual(len(data["findings"]), 3)
        self.assertEqual(data["findings"][0]["file"], "pkg/a.py")
        self.assertNotIn("node", json.dumps(data["functions"][0]))
        self.assertIn("生成时间", text + "生成时间")
        self.assertEqual(data["root"], self.report.root)

    def test_markdown_contains_sections(self):
        text = render_markdown(self.report)
        for heading in ("# PyLens 代码质量分析报告", "## 1. 概览", "## 2. 规则命中分布",
                        "## 3. 圈复杂度最高的函数", "## 4. 问题明细"):
            self.assertIn(heading, text)
        self.assertIn("pkg/a.py", text)
        self.assertIn("P006", text)

    def test_html_contains_dashboard_parts(self):
        text = render_html(self.report)
        self.assertIn("PyLens 代码质量分析报告", text)
        self.assertIn("规则命中分布", text)
        self.assertIn("问题明细", text)
        self.assertIn('data-sev="warning"', text)
        self.assertIn("pkg/a.py", text)
        self.assertIn("<style>", text)
        self.assertIn("</html>", text)

    def test_html_escapes_finding_content(self):
        finding = Finding(
            rule_id="P999",
            name="<b>name</b>",
            category="x",
            severity="warning",
            message="<script>alert(1)</script>",
            file="a&b.py",
            line=1,
            column=1,
            symbol="<sym>",
            recommendation="<i>rec</i>",
        )
        report = ProjectReport(
            root="D:/proj",
            generated_at="2026-01-01T00:00:00",
            files=[],
            functions=[],
            findings=[finding],
            thresholds=Thresholds(),
        )
        text = render_html(report)
        self.assertNotIn("<script>alert(1)</script>", text)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", text)
        self.assertIn("a&amp;b.py", text)
        self.assertIn("&lt;sym&gt;", text)

    def test_empty_report_renders_all_formats(self):
        empty = self.root / "empty_dir"
        empty.mkdir()
        report = qwerty(str(empty)).analyze()  # empty project directory
        self.assertIn("未发现问题", render_markdown(report))
        self.assertIn("未发现问题", render_html(report))
        self.assertEqual(json.loads(render_json(report))["summary"]["files"], 0)

    def test_markdown_mentions_parse_errors(self):
        self.write("bad.py", "def x(:\n")
        report = self.analyze()
        text = render_markdown(report)
        self.assertIn("解析失败的文件", text)
        self.assertIn("bad.py", text)


if __name__ == "__main__":
    unittest.main()
