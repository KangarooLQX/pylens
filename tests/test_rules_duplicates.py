"""Tests for P009 (duplicate functions)."""

from __future__ import annotations

from pylens.models import Thresholds

from .helpers import ProjectTestCase


class DuplicateFunctionTests(ProjectTestCase):
    SOURCE = """
        def first(items):
            total = 0
            for item in items:
                if item > 0:
                    total += item
            return total

        def second(values):
            result = 0
            for value in values:
                if value > 10:
                    result += value
            return result
    """

    def test_structurally_identical_functions_are_reported(self):
        report = self.analyze_one(self.SOURCE)
        findings = self.findings_for(report, "P009")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].symbol, "second")
        self.assertIn("first", findings[0].message)

    def test_same_source_twice_is_reported(self):
        report = self.analyze_one(self.SOURCE, thresholds=Thresholds(min_duplicate_statements=4))
        self.assertRuleCount(report, "P009", 1)

    def test_different_structure_is_not_reported(self):
        source = self.SOURCE + """
        def third(items):
            return [x for x in items if x]
        """
        report = self.analyze_one(source)
        findings = self.findings_for(report, "P009")
        for finding in findings:
            self.assertNotEqual(finding.symbol, "third")

    def test_docstring_is_ignored_during_normalisation(self):
        source = """
            def first(items):
                \"\"\"first doc\"\"\"
                total = 0
                for item in items:
                    if item > 0:
                        total += item
                return total

            def second(values):
                \"\"\"a different docstring\"\"\"
                result = 0
                for value in values:
                    if value > 10:
                        result += value
                return result
        """
        report = self.analyze_one(source)
        self.assertRuleCount(report, "P009", 1)

    def test_small_function_below_statement_threshold_is_ignored(self):
        report = self.analyze_one(
            "def a(x):\n    return x + 1\n\n\ndef b(y):\n    return y + 1\n"
        )
        self.assertRuleCount(report, "P009", 0)

    def test_cross_file_duplicates_are_reported(self):
        body = (
            "def {name}(items):\n"
            "    total = 0\n"
            "    for item in items:\n"
            "        if item > 0:\n"
            "            total += item\n"
            "    return total\n"
        )
        self.write("a.py", body.format(name="first"))
        self.write("sub/b.py", body.format(name="second"))
        report = self.analyze()
        findings = self.findings_for(report, "P009")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].file, "sub/b.py")

    def test_three_copies_produce_two_findings(self):
        body = (
            "def {name}(items):\n"
            "    total = 0\n"
            "    for item in items:\n"
            "        if item > 0:\n"
            "            total += item\n"
            "    return total\n"
        )
        source = "\n\n".join(body.format(name=n) for n in ("one", "two", "three"))
        report = self.analyze_one(source)
        self.assertRuleCount(report, "P009", 2)


if __name__ == "__main__":
    import unittest

    unittest.main()
