"""Tests for P010 (unused private functions)."""

from __future__ import annotations

from .helpers import ProjectTestCase


class CallgraphRuleTests(ProjectTestCase):
    def test_unused_private_function_is_reported(self):
        report = self.analyze_one(
            "def _unused():\n    return 1\n\n\ndef public():\n    return 2\n"
        )
        findings = self.findings_for(report, "P010")
        self.assertEqual([f.symbol for f in findings], ["_unused"])
        self.assertEqual(findings[0].severity, "info")

    def test_called_private_function_is_not_reported(self):
        report = self.analyze_one(
            "def _helper():\n    return 1\n\n\ndef public():\n    return _helper()\n"
        )
        self.assertRuleCount(report, "P010", 0)

    def test_cross_module_call_counts_as_usage(self):
        self.write("helpers.py", "def _helper():\n    return 1\n")
        self.write("main.py", "from helpers import _helper\n\nprint(_helper())\n")
        report = self.analyze()
        self.assertRuleCount(report, "P010", 0)

    def test_attribute_call_counts_as_usage(self):
        self.write("tools.py", "def _helper():\n    return 1\n")
        self.write("main.py", "import tools\n\ndef use():\n    return tools._helper()\n")
        report = self.analyze()
        self.assertRuleCount(report, "P010", 0)

    def test_self_recursive_private_function_is_still_unused(self):
        report = self.analyze_one(
            "def _loop(n):\n    if n:\n        return _loop(n - 1)\n    return 0\n"
        )
        findings = self.findings_for(report, "P010")
        self.assertEqual([f.symbol for f in findings], ["_loop"])

    def test_dunder_and_public_functions_are_ignored(self):
        report = self.analyze_one(
            "def __all__():\n    return 1\n\n\ndef public():\n    return 2\n"
        )
        self.assertRuleCount(report, "P010", 0)

    def test_private_method_is_not_checked_by_this_rule(self):
        report = self.analyze_one(
            "class C:\n    def _method(self):\n        return 1\n"
        )
        self.assertRuleCount(report, "P010", 0)

    def test_private_function_exported_in_all_is_used(self):
        report = self.analyze_one(
            "def _exported():\n    return 1\n\n__all__ = ['_exported']\n"
        )
        self.assertRuleCount(report, "P010", 0)

    def test_reference_inside_own_body_does_not_count(self):
        # The decorator argument mentions the function name outside the body,
        # but the only "call" is inside its own body.
        report = self.analyze_one(
            "def _dec(fn):\n    return fn\n\n\n@_dec\ndef _target():\n    return _target\n"
        )
        findings = [f for f in self.findings_for(report, "P010") if f.symbol == "_target"]
        self.assertEqual(len(findings), 1)


if __name__ == "__main__":
    import unittest

    unittest.main()
