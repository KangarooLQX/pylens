"""The core analyser facade.

The class in this module is deliberately named ``qwerty`` to satisfy the
course requirement "将项目中的某个实体/类/数据库名称设置为 qwerty".
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .detectors import FILE_RULES, PROJECT_RULES
from .models import (
    FileMetrics,
    Finding,
    ModuleInfo,
    ProjectReport,
    RuleMeta,
    Severity,
    Thresholds,
)
from .parser import ParseFailure, build_module_info, count_line_kinds, discover_python_files


class qwerty:
    """PyLens 的核心分析器（门面类）。

    用法::

        from pylens.qwerty import qwerty
        report = qwerty("path/to/project").analyze()

    职责：
      1. 发现并解析项目中的 Python 源文件；
      2. 依次执行文件级规则与项目级规则；
      3. 汇总函数复杂度、代码行数等指标，生成 :class:`ProjectReport`。
    """

    def __init__(
        self,
        root: str,
        thresholds: Optional[Thresholds] = None,
        excludes: Optional[Sequence[str]] = None,
        include_rules: Optional[Sequence[str]] = None,
        exclude_rules: Optional[Sequence[str]] = None,
        min_severity: str = "info",
        include_hidden: bool = False,
    ) -> None:
        self.root = Path(root).resolve()
        self.config = thresholds or Thresholds()
        self.excludes = list(excludes or [])
        self.include_rules = {r.strip().upper() for r in (include_rules or []) if r}
        self.exclude_rules = {r.strip().upper() for r in (exclude_rules or []) if r}
        self.min_severity = Severity(min_severity)
        self.include_hidden = include_hidden
        self._rank = {"info": 0, "warning": 1, "error": 2}

    # ------------------------------------------------------------------ API
    def discover_files(self) -> List[Path]:
        """Return the Python files that will be analysed."""
        return discover_python_files(
            self.root,
            excludes=self.excludes,
            include_hidden=self.include_hidden,
        )

    def selected_file_rules(self) -> List:
        return [r for r in FILE_RULES if self._rule_enabled(r.meta.rule_id)]

    def selected_project_rules(self) -> List:
        return [r for r in PROJECT_RULES if self._rule_enabled(r.meta.rule_id)]

    def _rule_enabled(self, rule_id: str) -> bool:
        rid = rule_id.upper()
        if self.include_rules and rid not in self.include_rules:
            return False
        if rid in self.exclude_rules:
            return False
        return True

    @staticmethod
    def rule_catalog() -> List[RuleMeta]:
        return [r.meta for r in FILE_RULES + PROJECT_RULES]

    def analyze(self) -> ProjectReport:
        """Analyse the project and return a full :class:`ProjectReport`."""
        started = time.perf_counter()
        root_is_dir = self.root.is_dir()
        modules: List[ModuleInfo] = []
        errors: List[Dict[str, str]] = []
        for path in self.discover_files():
            relpath = (
                path.relative_to(self.root).as_posix() if root_is_dir else path.name
            )
            try:
                module = build_module_info(path, self.root, relpath)
            except ParseFailure as exc:
                errors.append({"file": relpath, "error": str(exc)})
                continue
            modules.append(module)

        findings: List[Finding] = []
        file_rules = self.selected_file_rules()
        project_rules = self.selected_project_rules()
        for module in modules:
            for rule in file_rules:
                findings.extend(rule.func(module, self.config))
        for rule in project_rules:
            findings.extend(rule.func(modules, self.config))

        findings = [
            f
            for f in findings
            if self._rank.get(f.severity, 0) >= self.min_severity.rank
        ]
        findings.sort(key=lambda f: (f.file, f.line, f.rule_id, f.column))

        file_metrics: List[FileMetrics] = []
        all_functions = []
        for module in modules:
            code, comment, blank = count_line_kinds(module.lines)
            total_complexity = sum(f.complexity for f in module.functions)
            max_complexity = max((f.complexity for f in module.functions), default=0)
            file_metrics.append(
                FileMetrics(
                    path=module.relpath,
                    lines=len(module.lines),
                    code_lines=code,
                    comment_lines=comment,
                    blank_lines=blank,
                    functions=len(module.functions),
                    classes=len(module.class_names),
                    imports=len(module.imports),
                    total_complexity=total_complexity,
                    max_complexity=max_complexity,
                )
            )
            all_functions.extend(module.functions)
        all_functions.sort(key=lambda f: (f.file, f.line, f.qualified_name))
        duration = time.perf_counter() - started

        return ProjectReport(
            root=str(self.root),
            generated_at=datetime.now().isoformat(timespec="seconds"),
            files=file_metrics,
            functions=all_functions,
            findings=findings,
            thresholds=self.config,
            errors=errors,
            duration_seconds=duration,
        )

    # Friendly alias: qwerty(root).run() reads naturally in scripts too.
    run = analyze
