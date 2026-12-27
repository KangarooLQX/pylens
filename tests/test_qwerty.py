"""Tests for the qwerty facade and requirement-related behaviour."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

import pylens
from pylens.models import Thresholds
from pylens.qwerty import qwerty

from .helpers import ProjectTestCase


class QwertyRequirementTests(unittest.TestCase):
    def test_class_named_qwerty_exists_in_project(self):
        self.assertEqual(qwerty.__name__, "qwerty")
        self.assertTrue(isinstance(qwerty, type))
        self.assertTrue(pylens.qwerty is qwerty)

    def test_qwerty_source_file_declares_class(self):
        source_path = Path(__file__).resolve().parent.parent / "pylens" / "qwerty.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        class_names = [
            node.name for node in tree.body if isinstance(node, ast.ClassDef)
        ]
        self.assertIn("qwerty", class_names)


class AnalyzerFacadeTests(ProjectTestCase):
    def test_analyze_returns_report_with_expected_fields(self):
        self.write("a.py", "import os\ndef f(x):\n    if x:\n        return 1\n    return 0\n")
        report = qwerty(str(self.root)).analyze()
        self.assertEqual(report.file_count, 1)
        self.assertEqual(report.function_count, 1)
        self.assertEqual(report.class_count, 0)
        self.assertEqual(report.root, str(self.root.resolve()))
        self.assertGreaterEqual(report.total_lines, 5)
        self.assertGreater(report.duration_seconds, 0)

    def test_run_is_an_alias_of_analyze(self):
        self.write("a.py", "x = 1\n")
        report = qwerty(str(self.root)).run()
        self.assertEqual(report.file_count, 1)

    def test_min_severity_filters_info_findings(self):
        self.write("a.py", "import os\n")
        info_report = self.analyze(min_severity="info")
        warning_report = self.analyze(min_severity="warning")
        self.assertEqual(len(info_report.findings), 1)
        self.assertEqual(len(warning_report.findings), 0)

    def test_exclude_rules_by_id(self):
        self.write("a.py", "import os\ndef f(x=[]):\n    return x\n")
        report = self.analyze(exclude_rules=["P006"])
        self.assertEqual({f.rule_id for f in report.findings}, {"P008"})

    def test_include_rules_only(self):
        self.write("a.py", "import os\ndef f(x=[]):\n    return x\n")
        report = self.analyze(include_rules=["P006"])
        self.assertEqual({f.rule_id for f in report.findings}, {"P006"})

    def test_custom_excludes(self):
        self.write("a.py", "import os\n")
        self.write("skip/b.py", "import sys\n")
        report = self.analyze(excludes=["skip"])
        self.assertEqual([m.path for m in report.files], ["a.py"])

    def test_rule_catalog_contains_eleven_rules(self):
        metas = qwerty.rule_catalog()
        self.assertEqual(len(metas), 11)
        ids = sorted(m.rule_id for m in metas)
        self.assertEqual(ids, ["P%03d" % i for i in range(1, 12)])

    def test_single_file_report(self):
        path = self.write("only.py", "import os\n")
        report = qwerty(str(path)).analyze()
        self.assertEqual(report.file_count, 1)
        self.assertEqual(report.files[0].path, "only.py")

    def test_missing_path_raises(self):
        with self.assertRaises(ValueError):
            qwerty(str(self.root / "nope")).analyze()

    def test_threshold_config_passed_to_rules(self):
        self.write("a.py", "def f(a, b, c):\n    return a\n")
        report = self.analyze(thresholds=Thresholds(max_parameters=2))
        self.assertEqual(len(self.findings_for(report, "P002")), 1)


if __name__ == "__main__":
    unittest.main()
