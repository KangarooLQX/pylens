"""Call-graph based rule: unused private module level functions."""

from __future__ import annotations

import ast
from typing import Dict, List, Tuple

from ..models import Finding, ModuleInfo, RuleMeta, Severity, Thresholds
from .base import make_finding, module_exports, project_rule

_META = RuleMeta(
    rule_id="P010",
    name="未使用的私有函数",
    category="调用关系",
    severity=Severity.INFO,
    description="以单下划线开头的模块级私有函数在整个项目内没有任何引用，可能是遗留死代码。",
    recommendation="删除不再使用的函数；若是框架回调或动态调用，请补充注释或忽略规则。",
)


def _collect_references(modules: List[ModuleInfo]) -> List[Tuple[str, str, int]]:
    """Return ``(name, relpath, lineno)`` for every possible symbol reference."""
    refs: List[Tuple[str, str, int]] = []
    for module in modules:
        for node in ast.walk(module.tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                refs.append((node.id, module.relpath, node.lineno))
            elif isinstance(node, ast.Attribute):
                refs.append((node.attr, module.relpath, node.lineno))
    for module in modules:
        for ref in module.imports:
            for name, _asname in ref.names:
                if name != "*":
                    refs.append((name, module.relpath, ref.line))
    return refs


def _module_level_private_functions(module: ModuleInfo):
    for stmt in module.tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = stmt.name
            if name.startswith("_") and not name.startswith("__"):
                yield stmt


@project_rule(_META)
def unused_private_function(
    modules: List[ModuleInfo], config: Thresholds
) -> List[Finding]:
    refs = _collect_references(modules)
    refs_by_name: Dict[str, List[Tuple[str, int]]] = {}
    for name, relpath, line in refs:
        refs_by_name.setdefault(name, []).append((relpath, line))

    findings: List[Finding] = []
    for module in modules:
        exported = module_exports(module.tree)
        info_by_node = {
            id(info.node): info
            for info in module.functions
            if info.node is not None
        }
        for node in _module_level_private_functions(module):
            name = node.name
            if name in exported:
                continue
            info = info_by_node.get(id(node))
            if info is None:
                continue
            used = False
            for ref_file, ref_line in refs_by_name.get(name, []):
                if (
                    ref_file == module.relpath
                    and info.line <= ref_line <= info.end_line
                ):
                    continue  # self-recursion or decorator line
                used = True
                break
            if not used:
                findings.append(
                    make_finding(
                        _META,
                        module,
                        info.line,
                        message="私有函数 %s 在项目内没有任何外部引用"
                        % info.qualified_name,
                        symbol=info.qualified_name,
                    )
                )
    findings.sort(key=lambda f: (f.file, f.line))
    return findings
