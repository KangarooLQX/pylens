"""Tests for P005-P007 (bare except, mutable default, wildcard import)."""

from __future__ import annotations

from .helpers import ProjectTestCase


class StyleRuleTests(ProjectTestCase):
    def test_bare_except_is_reported(self):
        report = self.analyze_one("def f():\n    try:\n        pass\n    except:\n        pass\n")
        findings = self.findings_for(report, "P005")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 4)
        self.assertEqual(findings[0].symbol, "f")

    def test_typed_except_is_not_reported(self):
        report = self.analyze_one(
            "def f():\n    try:\n        pass\n    except ValueError:\n        pass\n"
        )
        self.assertRuleCount(report, "P005", 0)

    def test_except_tuple_is_not_reported(self):
        report = self.analyze_one(
            "def f():\n    try:\n        pass\n    except (ValueError, TypeError):\n        pass\n"
        )
        self.assertRuleCount(report, "P005", 0)

    def test_bare_except_at_module_level_symbol_is_module(self):
        report = self.analyze_one("try:\n    import os\nexcept:\n    os = None\n")
        findings = self.findings_for(report, "P005")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].symbol, "<module>")

    def test_list_default_is_reported(self):
        report = self.analyze_one("def f(items=[]):\n    return items\n")
        findings = self.findings_for(report, "P006")
        self.assertEqual(len(findings), 1)
        self.assertIn("items", findings[0].message)

    def test_dict_set_and_constructor_defaults_are_reported(self):
        source = (
            "def f(a={}, b=set(), *, c=dict()):\n    return a, b, c\n"
        )
        report = self.analyze_one(source)
        self.assertRuleCount(report, "P006", 3)

    def test_none_default_is_not_reported(self):
        report = self.analyze_one("def f(items=None):\n    return items\n")
        self.assertRuleCount(report, "P006", 0)

    def test_tuple_constant_default_is_not_reported(self):
        report = self.analyze_one("def f(items=(1, 2)):\n    return items\n")
        self.assertRuleCount(report, "P006", 0)

    def test_mutable_default_in_method(self):
        report = self.analyze_one(
            "class C:\n    def m(self, cache={}):\n        return cache\n"
        )
        findings = self.findings_for(report, "P006")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].symbol, "C.m")

    def test_wildcard_import_is_reported(self):
        report = self.analyze_one("from math import *\n\n\ndef f(x):\n    return sin(x)\n")
        findings = self.findings_for(report, "P007")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 1)

    def test_relative_wildcard_import_is_reported(self):
        self.write("pkg/__init__.py", "")
        self.write("pkg/a.py", "from .b import *\n")
        self.write("pkg/b.py", "X = 1\n")
        report = self.analyze()
        findings = [f for f in self.findings_for(report, "P007") if f.file == "pkg/a.py"]
        self.assertEqual(len(findings), 1)

    def test_explicit_imports_are_not_reported(self):
        report = self.analyze_one("from math import sin, cos\n\n\ndef f(x):\n    return sin(x) + cos(x)\n")
        self.assertRuleCount(report, "P007", 0)


if __name__ == "__main__":
    import unittest

    unittest.main()
