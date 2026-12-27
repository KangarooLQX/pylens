"""Shared helpers for the unit tests."""

from __future__ import annotations

import shutil
import textwrap
import unittest
import uuid
from pathlib import Path
from typing import Dict, List

from pylens.models import Finding, Thresholds
from pylens.qwerty import qwerty


class ProjectTestCase(unittest.TestCase):
    """Base class that gives every test an isolated temporary project."""

    def setUp(self) -> None:
        # Keep temporary projects inside the repository workspace so that
        # cleanup also works under restricted Windows sandboxes.
        work_base = Path(__file__).resolve().parent.parent / "work_tmp"
        work_base.mkdir(exist_ok=True)
        self._tmp_path = work_base / ("case_" + uuid.uuid4().hex[:12])
        self._tmp_path.mkdir()
        self.root = self._tmp_path

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_path, ignore_errors=True)

    def write(self, relpath: str, source: str) -> Path:
        path = self.root / relpath
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(source).lstrip("\n"), encoding="utf-8")
        return path

    def analyze(self, **kwargs):
        return qwerty(str(self.root), **kwargs).analyze()

    def analyze_one(self, source: str, **kwargs):
        self.write("mod.py", source)
        return self.analyze(**kwargs)

    def findings_for(self, report, rule_id: str) -> List[Finding]:
        return [f for f in report.findings if f.rule_id == rule_id]

    def assertRuleCount(self, report, rule_id: str, expected: int) -> None:
        actual = len(self.findings_for(report, rule_id))
        self.assertEqual(
            actual,
            expected,
            "rule %s expected %d findings, got %d: %s"
            % (rule_id, expected, actual, self.findings_for(report, rule_id)),
        )
