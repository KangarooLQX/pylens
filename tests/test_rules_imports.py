"""Tests for P008 (unused import) and P011 (cyclic import)."""

from __future__ import annotations

from .helpers import ProjectTestCase


class UnusedImportTests(ProjectTestCase):
    def test_unused_import_is_reported(self):
        report = self.analyze_one("import os\nimport sys\n\n\ndef f():\n    return sys.argv\n")
        findings = self.findings_for(report, "P008")
        self.assertEqual([f.symbol for f in findings], ["os"])
        self.assertEqual(findings[0].line, 1)

    def test_alias_and_used_name(self):
        report = self.analyze_one("import numpy as np\nprint(np)\n")
        self.assertRuleCount(report, "P008", 0)

    def test_unused_alias_is_reported_with_alias_name(self):
        report = self.analyze_one("import numpy as np\nx = 1\n")
        findings = self.findings_for(report, "P008")
        self.assertEqual([f.symbol for f in findings], ["np"])

    def test_dotted_import_binds_first_component(self):
        report = self.analyze_one("import os.path\n\n\ndef f():\n    return os.path.sep\n")
        self.assertRuleCount(report, "P008", 0)

    def test_missing_from_import_is_reported(self):
        report = self.analyze_one("from collections import defaultdict\nx = 1\n")
        findings = self.findings_for(report, "P008")
        self.assertEqual([f.symbol for f in findings], ["defaultdict"])

    def test_from_import_used_in_annotation(self):
        report = self.analyze_one(
            "from typing import List\n\n\ndef f(x: List[int]) -> int:\n    return x[0]\n"
        )
        self.assertRuleCount(report, "P008", 0)

    def test_name_in_all_is_a_reexport(self):
        report = self.analyze_one(
            "from math import sin\n\n__all__ = ['sin']\n"
        )
        self.assertRuleCount(report, "P008", 0)

    def test_future_import_is_ignored(self):
        report = self.analyze_one("from __future__ import annotations\nx = 1\n")
        self.assertRuleCount(report, "P008", 0)

    def test_optional_import_in_try_is_skipped(self):
        report = self.analyze_one(
            "try:\n    import ujson as json\nexcept ImportError:\n    import json\n"
        )
        self.assertRuleCount(report, "P008", 0)

    def test_type_checking_import_is_skipped(self):
        report = self.analyze_one(
            "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from pathlib import Path\n"
        )
        findings = [f for f in self.findings_for(report, "P008") if f.symbol != "TYPE_CHECKING"]
        self.assertEqual(findings, [])

    def test_duplicate_unused_reported_once(self):
        report = self.analyze_one("import os\nimport os\n")
        findings = self.findings_for(report, "P008")
        self.assertEqual(len(findings), 1)

    def test_wildcard_import_not_reported_as_unused(self):
        report = self.analyze_one("from math import *\n")
        self.assertRuleCount(report, "P008", 0)


class CyclicImportTests(ProjectTestCase):
    def test_two_module_cycle_is_detected(self):
        self.write("a.py", "import b\n\n\ndef fa():\n    return b.X\n")
        self.write("b.py", "from a import fa\n\nX = 1\n")
        report = self.analyze()
        findings = self.findings_for(report, "P011")
        self.assertEqual(len(findings), 1)
        self.assertIn("a.py -> b.py -> a.py", findings[0].message)

    def test_three_module_cycle_is_detected(self):
        self.write("a.py", "import b\n")
        self.write("b.py", "import c\n")
        self.write("c.py", "import a\n")
        report = self.analyze()
        findings = self.findings_for(report, "P011")
        self.assertEqual(len(findings), 1)
        self.assertIn("a.py -> b.py -> c.py -> a.py", findings[0].message)
        self.assertEqual(findings[0].file, "a.py")

    def test_acyclic_imports_are_not_reported(self):
        self.write("a.py", "import b\n")
        self.write("b.py", "import c\n")
        self.write("c.py", "X = 1\n")
        report = self.analyze()
        self.assertRuleCount(report, "P011", 0)

    def test_two_independent_cycles_are_both_reported(self):
        self.write("a.py", "import b\n")
        self.write("b.py", "import a\n")
        self.write("c.py", "import d\n")
        self.write("d.py", "import c\n")
        report = self.analyze()
        self.assertRuleCount(report, "P011", 2)

    def test_relative_import_cycle_is_detected(self):
        self.write("pkg/__init__.py", "")
        self.write("pkg/a.py", "from . import b\n")
        self.write("pkg/b.py", "from .a import fa\n")
        report = self.analyze()
        findings = self.findings_for(report, "P011")
        self.assertEqual(len(findings), 1)
        self.assertIn("pkg/a.py", findings[0].message)
        self.assertIn("pkg/b.py", findings[0].message)

    def test_type_checking_import_does_not_create_cycle(self):
        self.write("a.py", "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import b\n")
        self.write("b.py", "import a\n")
        report = self.analyze()
        self.assertRuleCount(report, "P011", 0)

    def test_function_local_import_does_not_create_cycle(self):
        self.write("a.py", "def f():\n    import b\n    return b\n")
        self.write("b.py", "import a\n")
        report = self.analyze()
        self.assertRuleCount(report, "P011", 0)


if __name__ == "__main__":
    import unittest

    unittest.main()
