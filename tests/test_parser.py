"""Tests for file discovery, parsing and helper functions."""

from __future__ import annotations

from pylens.parser import (
    count_line_kinds,
    discover_python_files,
    module_name_for,
    read_source,
)

from .helpers import ProjectTestCase


class ParserTests(ProjectTestCase):
    def test_discover_skips_default_excluded_directories(self):
        self.write("pkg/a.py", "x = 1\n")
        self.write("pkg/.hidden/b.py", "x = 1\n")
        self.write("pkg/__pycache__/c.py", "x = 1\n")
        self.write("pkg/venv/d.py", "x = 1\n")
        self.write("pkg/build/e.py", "x = 1\n")
        self.write("pkg/notes.txt", "not python\n")
        files = discover_python_files(self.root)
        rels = [p.relative_to(self.root).as_posix() for p in files]
        self.assertEqual(rels, ["pkg/a.py"])

    def test_discover_respects_custom_exclude(self):
        self.write("a.py", "x = 1\n")
        self.write("tests/test_a.py", "x = 1\n")
        files = discover_python_files(self.root, excludes=["tests", "tests/*"])
        self.assertEqual([p.name for p in files], ["a.py"])

    def test_discover_single_file(self):
        path = self.write("one.py", "x = 1\n")
        self.assertEqual(discover_python_files(path), [path.resolve()])

    def test_discover_rejects_non_python_file(self):
        path = self.root / "x.txt"
        path.write_text("x", encoding="utf-8")
        with self.assertRaises(ValueError):
            discover_python_files(path)

    def test_module_name_for_regular_and_package_files(self):
        self.assertEqual(module_name_for("pkg/mod.py"), ("pkg.mod", False))
        self.assertEqual(module_name_for("pkg/__init__.py"), ("pkg", True))
        self.assertEqual(module_name_for("mod.py"), ("mod", False))

    def test_count_line_kinds(self):
        lines = ["# comment", "", "x = 1", "    # indented comment", "y = 2  # inline"]
        code, comment, blank = count_line_kinds(lines)
        self.assertEqual((code, comment, blank), (2, 2, 1))

    def test_read_source_handles_crlf(self):
        path = self.root / "win.py"
        path.write_bytes(b"x = 1\r\ny = 2\r\n")
        self.assertEqual(read_source(path), "x = 1\ny = 2\n")

    def test_read_source_honours_encoding_cookie(self):
        path = self.root / "enc.py"
        path.write_bytes("# -*- coding: latin-1 -*-\nname = 'caf\xe9'\n".encode("latin-1"))
        self.assertIn("café", read_source(path))

    def test_line_metrics_and_function_infos_in_report(self):
        self.write(
            "m.py",
            "# top comment\n\nclass C:\n    \"\"\"doc\"\"\"\n\n    def m(self):\n"
            "        return 1\n\n\ndef f(x):\n    if x:\n        return 1\n    return 0\n",
        )
        report = self.analyze()
        self.assertEqual(report.file_count, 1)
        metrics = report.files[0]
        self.assertEqual(metrics.path, "m.py")
        self.assertEqual(metrics.comment_lines, 1)
        self.assertEqual(metrics.blank_lines, 4)
        self.assertEqual(metrics.functions, 2)
        self.assertEqual(metrics.classes, 1)
        self.assertEqual(metrics.max_complexity, 2)
        self.assertEqual(report.class_count, 1)
        self.assertAlmostEqual(report.average_complexity, (1 + 2) / 2)
        self.assertEqual(report.max_complexity, 2)

    def test_syntax_error_is_recorded_and_other_files_still_analyzed(self):
        self.write("bad.py", "def broken(:\n    pass\n")
        self.write("good.py", "import os\n")
        report = self.analyze()
        self.assertEqual(report.file_count, 1)
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.errors[0]["file"], "bad.py")
        self.assertIn("语法错误", report.errors[0]["error"])
        self.assertEqual(self.findings_for(report, "P008")[0].file, "good.py")

    def test_docstring_coverage(self):
        self.write(
            "m.py",
            "def a():\n    \"\"\"doc\"\"\"\n    return 1\n\n\ndef b():\n    return 2\n",
        )
        report = self.analyze()
        self.assertAlmostEqual(report.docstring_coverage, 0.5)

    def test_summary_and_serialisation(self):
        self.write("m.py", "import os\n")
        report = self.analyze()
        data = report.to_dict()
        self.assertEqual(data["tool"]["name"], "PyLens")
        self.assertEqual(data["summary"]["files"], 1)
        self.assertEqual(data["summary"]["findings"], 1)
        self.assertEqual(data["summary"]["by_rule"]["P008"], 1)
        self.assertEqual(len(data["findings"]), 1)
        self.assertIn("thresholds", data)


if __name__ == "__main__":
    import unittest

    unittest.main()
