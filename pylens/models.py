"""Core data models shared by parsers, rules and reporters."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .version import __version__


class Severity(str, Enum):
    """Finding severity ordered from lowest to highest."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"

    @property
    def rank(self) -> int:
        return {"info": 0, "warning": 1, "error": 2}[self.value]


@dataclass(frozen=True)
class RuleMeta:
    """Static meta information describing one rule."""

    rule_id: str
    name: str
    category: str
    severity: Severity
    description: str
    recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass(frozen=True)
class Finding:
    """A single issue discovered by a rule."""

    rule_id: str
    name: str
    category: str
    severity: str
    message: str
    file: str
    line: int
    column: int
    symbol: str
    recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Thresholds:
    """Configurable numeric thresholds used by the analysis rules."""

    max_function_lines: int = 80
    max_parameters: int = 8
    max_nesting: int = 5
    max_complexity: int = 15
    min_duplicate_statements: int = 4

    def to_dict(self) -> Dict[str, int]:
        return asdict(self)


@dataclass
class ImportRef:
    """An import statement collected from a module."""

    module: Optional[str]
    names: List[Tuple[str, Optional[str]]]
    level: int
    line: int
    in_try: bool = False
    type_checking: bool = False


@dataclass
class FunctionInfo:
    """Metrics and location of one function, method or nested function."""

    name: str
    qualified_name: str
    file: str
    line: int
    end_line: int
    complexity: int
    parameter_count: int
    nesting_depth: int
    line_count: int
    class_name: Optional[str] = None
    is_private: bool = False
    is_method: bool = False
    has_docstring: bool = False
    node: Any = field(default=None, repr=False, compare=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "qualified_name": self.qualified_name,
            "file": self.file,
            "line": self.line,
            "end_line": self.end_line,
            "complexity": self.complexity,
            "parameter_count": self.parameter_count,
            "nesting_depth": self.nesting_depth,
            "line_count": self.line_count,
            "class_name": self.class_name,
            "is_private": self.is_private,
            "is_method": self.is_method,
            "has_docstring": self.has_docstring,
        }


@dataclass
class ModuleInfo:
    """Everything known about one parsed Python module."""

    path: Path
    relpath: str
    source: str
    tree: ast.Module
    lines: List[str]
    module_name: str = ""
    is_package: bool = False
    functions: List[FunctionInfo] = field(default_factory=list)
    class_names: List[str] = field(default_factory=list)
    imports: List[ImportRef] = field(default_factory=list)
    parse_time: float = 0.0


@dataclass
class FileMetrics:
    """Line and structure metrics of one file."""

    path: str
    lines: int
    code_lines: int
    comment_lines: int
    blank_lines: int
    functions: int
    classes: int
    imports: int
    total_complexity: int
    max_complexity: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ProjectReport:
    """Complete analysis result of one project."""

    root: str
    generated_at: str
    files: List[FileMetrics]
    functions: List[FunctionInfo]
    findings: List[Finding]
    thresholds: Thresholds
    errors: List[Dict[str, Any]] = field(default_factory=list)
    duration_seconds: float = 0.0
    tool_name: str = "PyLens"
    tool_version: str = __version__

    # ---- aggregated helpers -------------------------------------------------
    @property
    def file_count(self) -> int:
        return len(self.files)

    @property
    def total_lines(self) -> int:
        return sum(f.lines for f in self.files)

    @property
    def code_lines(self) -> int:
        return sum(f.code_lines for f in self.files)

    @property
    def comment_lines(self) -> int:
        return sum(f.comment_lines for f in self.files)

    @property
    def blank_lines(self) -> int:
        return sum(f.blank_lines for f in self.files)

    @property
    def function_count(self) -> int:
        return len(self.functions)

    @property
    def class_count(self) -> int:
        return sum(f.classes for f in self.files)

    @property
    def average_complexity(self) -> float:
        if not self.functions:
            return 0.0
        return sum(f.complexity for f in self.functions) / len(self.functions)

    @property
    def max_complexity(self) -> int:
        return max((f.complexity for f in self.functions), default=0)

    @property
    def docstring_coverage(self) -> float:
        if not self.functions:
            return 0.0
        covered = sum(1 for f in self.functions if f.has_docstring)
        return covered / len(self.functions)

    def count_by_rule(self) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for f in self.findings:
            result[f.rule_id] = result.get(f.rule_id, 0) + 1
        return dict(sorted(result.items()))

    def count_by_severity(self) -> Dict[str, int]:
        result = {s.value: 0 for s in Severity}
        for f in self.findings:
            result[f.severity] = result.get(f.severity, 0) + 1
        return result

    def summary_dict(self) -> Dict[str, Any]:
        return {
            "files": self.file_count,
            "lines": self.total_lines,
            "code_lines": self.code_lines,
            "comment_lines": self.comment_lines,
            "blank_lines": self.blank_lines,
            "functions": self.function_count,
            "classes": self.class_count,
            "findings": len(self.findings),
            "by_severity": self.count_by_severity(),
            "by_rule": self.count_by_rule(),
            "average_complexity": round(self.average_complexity, 3),
            "max_complexity": self.max_complexity,
            "docstring_coverage": round(self.docstring_coverage, 4),
            "duration_seconds": round(self.duration_seconds, 4),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool": {"name": self.tool_name, "version": self.tool_version},
            "root": self.root,
            "generated_at": self.generated_at,
            "duration_seconds": round(self.duration_seconds, 4),
            "thresholds": self.thresholds.to_dict(),
            "summary": self.summary_dict(),
            "files": [f.to_dict() for f in self.files],
            "functions": [f.to_dict() for f in self.functions],
            "findings": [f.to_dict() for f in self.findings],
            "errors": list(self.errors),
        }
