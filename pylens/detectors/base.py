"""Rule registration primitives."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Callable, List, Optional, Union

from ..models import Finding, ModuleInfo, RuleMeta, Thresholds

FileRuleFunc = Callable[[ModuleInfo, Thresholds], List[Finding]]
ProjectRuleFunc = Callable[[List[ModuleInfo], Thresholds], List[Finding]]


@dataclass
class Rule:
    meta: RuleMeta
    func: Callable
    kind: str  # "file" or "project"


FILE_RULES: List[Rule] = []
PROJECT_RULES: List[Rule] = []


def file_rule(meta: RuleMeta):
    """Decorator registering a rule that analyses a single module."""

    def decorator(func: FileRuleFunc) -> FileRuleFunc:
        FILE_RULES.append(Rule(meta, func, "file"))
        return func

    return decorator


def project_rule(meta: RuleMeta):
    """Decorator registering a rule that analyses the whole project."""

    def decorator(func: ProjectRuleFunc) -> ProjectRuleFunc:
        PROJECT_RULES.append(Rule(meta, func, "project"))
        return func

    return decorator


def all_rule_metas() -> List[RuleMeta]:
    return [r.meta for r in FILE_RULES + PROJECT_RULES]


def make_finding(
    meta: RuleMeta,
    module_or_file: Union[ModuleInfo, str],
    line: int,
    column: int = 0,
    message: str = "",
    symbol: str = "",
    file_override: Optional[str] = None,
) -> Finding:
    relpath = file_override or (
        module_or_file.relpath
        if isinstance(module_or_file, ModuleInfo)
        else str(module_or_file)
    )
    return Finding(
        rule_id=meta.rule_id,
        name=meta.name,
        category=meta.category,
        severity=meta.severity.value,
        message=message,
        file=relpath,
        line=line,
        column=column,
        symbol=symbol,
        recommendation=meta.recommendation,
    )


def enclosing_symbol(module: ModuleInfo, lineno: int) -> str:
    """Return the innermost function qualified name covering *lineno*."""
    best: Optional[str] = None
    best_span = None
    for info in module.functions:
        if info.line <= lineno <= info.end_line:
            span = info.end_line - info.line
            if best_span is None or span < best_span:
                best = info.qualified_name
                best_span = span
    return best or "<module>"


def function_nodes(module: ModuleInfo):
    """Yield ``(FunctionInfo, ast.FunctionDef | ast.AsyncFunctionDef)``."""
    for info in module.functions:
        if info.node is not None:
            yield info, info.node


def module_exports(tree: ast.Module) -> set:
    """Names listed in ``__all__ = [...]``."""
    exports = set()
    for node in ast.walk(tree):
        targets = []
        value = None
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        if value is None:
            continue
        if not any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            continue
        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            for elt in value.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    exports.add(elt.value)
    return exports
