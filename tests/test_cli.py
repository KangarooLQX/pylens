"""Tests for the command line interface and dynamic tracer."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from pylens.cli import main
from pylens.tracer import trace_script

from .helpers import ProjectTestCase


class CliTests(ProjectTestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_scan_json_to_file(self):
        self.write("a.py", "import os\n")
        output = self.root / "out.json"
        code, out, _err = self.run_cli("scan", str(self.root), "--format", "json", "-o", str(output))
        self.assertEqual(code, 0)
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["files"], 1)
        self.assertIn("PyLens", out)

    def test_scan_markdown_to_stdout(self):
        self.write("a.py", "import os\n")
        code, out, err = self.run_cli("scan", str(self.root), "--format", "md")
        self.assertEqual(code, 0)
        self.assertIn("# PyLens 代码质量分析报告", out)
        self.assertIn("发现 1 个问题", err)

    def test_scan_html_default_output_in_cwd(self):
        self.write("a.py", "import os\n")
        old_cwd = Path.cwd()
        import os

        os.chdir(self.root)
        try:
            code, out, _ = self.run_cli("scan", str(self.root))
            self.assertEqual(code, 0)
            self.assertTrue((self.root / "pylens-report.html").exists())
            self.assertIn("PyLens", out)
        finally:
            os.chdir(old_cwd)

    def test_scan_disable_and_min_severity(self):
        self.write("a.py", "import os\nimport sys\n")
        output = self.root / "out.json"
        self.run_cli("scan", str(self.root), "--format", "json", "-o", str(output),
                     "--disable", "P008")
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["findings"], 0)
        self.run_cli("scan", str(self.root), "--format", "json", "-o", str(output),
                     "--min-severity", "warning")
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["findings"], 0)

    def test_scan_custom_threshold(self):
        self.write("a.py", "def f(a, b, c):\n    return a\n")
        output = self.root / "out.json"
        self.run_cli("scan", str(self.root), "--format", "json", "-o", str(output),
                     "--max-parameters", "2")
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["by_rule"].get("P002"), 1)

    def test_list_rules(self):
        code, out, _ = self.run_cli("list-rules")
        self.assertEqual(code, 0)
        for rule_id in ("P001", "P006", "P011"):
            self.assertIn(rule_id, out)

    def test_help_when_no_command(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("PyLens", out)


class TracerTests(ProjectTestCase):
    def test_trace_script_records_function_calls(self):
        script = self.write(
            "demo.py",
            "def add(a, b):\n    return a + b\n\n\ndef main():\n    total = 0\n"
            "    for i in range(3):\n        total = add(total, i)\n    return total\n\n\n"
            "if __name__ == '__main__':\n    main()\n",
        )
        result = trace_script(str(script), root=str(self.root))
        self.assertIsNone(result["error"])
        self.assertEqual(result["exit_code"], 0)
        by_name = {f["qualified_name"]: f for f in result["executed_functions"]}
        self.assertIn("add", by_name)
        self.assertEqual(by_name["add"]["calls"], 3)
        self.assertIn("main", by_name)
        self.assertGreaterEqual(result["total_calls"], 5)
        self.assertEqual(result["unique_functions"], len(result["executed_functions"]))

    def test_trace_reports_exception(self):
        script = self.write("boom.py", "def bad():\n    raise ValueError('boom')\n\nbad()\n")
        result = trace_script(str(script), root=str(self.root))
        self.assertIsNotNone(result["error"])
        self.assertEqual(result["error"]["type"], "ValueError")
        self.assertIn("boom", result["error"]["message"])

    def test_trace_reports_system_exit_code(self):
        script = self.write("exit3.py", "import sys\nprint('hi')\nsys.exit(3)\n")
        result = trace_script(str(script), root=str(self.root))
        self.assertIsNone(result["error"])
        self.assertEqual(result["exit_code"], 3)

    def test_trace_cli_writes_json(self):
        script = self.write("demo.py", "def f():\n    return 1\n\nf()\n")
        output = self.root / "trace.json"
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["trace", str(script), "-o", str(output)])
        self.assertEqual(code, 0)
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertIn("f", [f["qualified_name"] for f in data["executed_functions"]])


if __name__ == "__main__":
    unittest.main()
