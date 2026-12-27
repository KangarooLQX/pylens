"""Tests for P001-P004 (function size / params / nesting / complexity)."""

from __future__ import annotations

from pylens.models import Thresholds

from .helpers import ProjectTestCase


class StructureRuleTests(ProjectTestCase):
    def test_long_function_is_reported(self):
        body = "\n".join("    x%d = %d" % (i, i) for i in range(8))
        report = self.analyze_one(
            "def huge():\n%s\n    return x0\n" % body,
            thresholds=Thresholds(max_function_lines=5),
        )
        findings = self.findings_for(report, "P001")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].symbol, "huge")
        self.assertEqual(findings[0].line, 1)
        self.assertIn("阈值 5", findings[0].message)

    def test_short_function_not_reported(self):
        report = self.analyze_one(
            "def small():\n    return 1\n",
            thresholds=Thresholds(max_function_lines=5),
        )
        self.assertRuleCount(report, "P001", 0)

    def test_long_method_symbol_is_qualified(self):
        body = "\n".join("        x%d = %d" % (i, i) for i in range(7))
        report = self.analyze_one(
            "class C:\n    def long_method(self):\n%s\n        return x0\n" % body,
            thresholds=Thresholds(max_function_lines=6),
        )
        findings = self.findings_for(report, "P001")
        self.assertEqual([f.symbol for f in findings], ["C.long_method"])

    def test_too_many_parameters(self):
        report = self.analyze_one(
            "def many(a, b, c, d, e):\n    return a\n",
            thresholds=Thresholds(max_parameters=3),
        )
        findings = self.findings_for(report, "P002")
        self.assertEqual(len(findings), 1)
        self.assertIn("5 个参数", findings[0].message)
        self.assertEqual(findings[0].severity, "info")

    def test_parameter_threshold_is_inclusive(self):
        report = self.analyze_one(
            "def exact(a, b, c):\n    return a\n",
            thresholds=Thresholds(max_parameters=3),
        )
        self.assertRuleCount(report, "P002", 0)

    def test_self_is_excluded_from_parameter_count(self):
        report = self.analyze_one(
            "class C:\n    def m(self, a, b):\n        return a\n",
            thresholds=Thresholds(max_parameters=2),
        )
        self.assertRuleCount(report, "P002", 0)

    def test_deep_nesting_is_reported(self):
        source = (
            "def nested(items):\n"
            "    if items:\n"
            "        for item in items:\n"
            "            if item:\n"
            "                return item\n"
            "    return 0\n"
        )
        report = self.analyze_one(source, thresholds=Thresholds(max_nesting=2))
        findings = self.findings_for(report, "P003")
        self.assertEqual(len(findings), 1)
        self.assertIn("3", findings[0].message)

    def test_nesting_at_threshold_not_reported(self):
        source = "def f(x):\n    if x:\n        return 1\n    return 0\n"
        report = self.analyze_one(source, thresholds=Thresholds(max_nesting=1))
        self.assertRuleCount(report, "P003", 0)

    def test_deep_elif_chain_not_reported_as_nesting(self):
        source = (
            "def f(x):\n"
            "    if x == 1:\n        return 1\n"
            "    elif x == 2:\n        return 2\n"
            "    elif x == 3:\n        return 3\n"
            "    return 0\n"
        )
        report = self.analyze_one(source, thresholds=Thresholds(max_nesting=1))
        self.assertRuleCount(report, "P003", 0)

    def test_high_complexity_is_reported(self):
        lines = ["def branches(x):"]
        for value in range(6):
            lines.append("    if x == %d:" % value)
            lines.append("        return %d" % value)
        lines.append("    return -1")
        report = self.analyze_one(
            "\n".join(lines) + "\n", thresholds=Thresholds(max_complexity=5)
        )
        findings = self.findings_for(report, "P004")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].symbol, "branches")
        self.assertIn("圈复杂度为 7", findings[0].message)

    def test_nested_function_does_not_inflate_outer_complexity(self):
        source = (
            "def outer(x):\n"
            "    def inner(y):\n"
            "        if y:\n            return 1\n"
            "        if y > 1:\n            return 2\n"
            "        return 0\n"
            "    return inner(x)\n"
        )
        report = self.analyze_one(source, thresholds=Thresholds(max_complexity=1))
        symbols = [f.symbol for f in self.findings_for(report, "P004")]
        self.assertEqual(symbols, ["outer.inner"])

    def test_rules_can_be_disabled(self):
        report = self.analyze_one(
            "def many(a, b, c, d, e):\n    return a\n",
            thresholds=Thresholds(max_parameters=3),
            exclude_rules=["P002"],
        )
        self.assertRuleCount(report, "P002", 0)

    def test_only_selected_rules_run(self):
        source = (
            "def bad(a, b, c, d, e):\n"
            "    try:\n        return a\n    except:\n        return 0\n"
        )
        report = self.analyze_one(
            source,
            thresholds=Thresholds(max_parameters=3),
            include_rules=["P002"],
        )
        self.assertEqual({f.rule_id for f in report.findings}, {"P002"})


if __name__ == "__main__":
    import unittest

    unittest.main()
