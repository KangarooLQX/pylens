"""Import hygiene rules: unused imports and cyclic imports."""

from __future__ import annotations

import ast
from typing import Dict, List, Optional, Set, Tuple

from ..models import Finding, ImportRef, ModuleInfo, RuleMeta, Severity, Thresholds
from .base import file_rule, make_finding, module_exports, project_rule

_META = {
    "P008": RuleMeta(
        rule_id="P008",
        name="未使用导入",
        category="导入",
        severity=Severity.INFO,
        description="导入的名称在模块内从未被引用，增加加载开销并干扰阅读。",
        recommendation="删除未使用的导入；若用于再导出，请写入 __all__。",
    ),
    "P011": RuleMeta(
        rule_id="P011",
        name="循环导入",
        category="依赖结构",
        severity=Severity.WARNING,
        description="模块之间存在循环导入，可能导致初始化顺序问题和导入失败。",
        recommendation="抽取公共依赖到独立模块，或把导入移到函数内部延迟加载。",
    ),
}


def _bound_names(ref: ImportRef) -> List[Tuple[str, int]]:
    """Return ``(bound_name, name_index)`` for one import statement."""
    result = []
    for index, (name, asname) in enumerate(ref.names):
        if name == "*":
            continue
        if ref.module is None:
            bound = asname or name.split(".")[0]
        else:
            bound = asname or name
        result.append((bound, index))
    return result


@file_rule(_META["P008"])
def unused_import(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    used: Set[str] = set()
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)
    exported = module_exports(module.tree)
    findings: List[Finding] = []
    reported: Set[str] = set()
    for ref in module.imports:
        if ref.module == "__future__" or ref.type_checking:
            continue
        if ref.in_try:
            # optional imports in try/except ImportError are intentionally unused
            # in the fallback path; skipping them avoids systematic false positives.
            continue
        for bound, _index in _bound_names(ref):
            if bound in used or bound in exported or bound in reported:
                continue
            reported.add(bound)
            findings.append(
                make_finding(
                    _META["P008"],
                    module,
                    ref.line,
                    1,
                    "导入的名称 %s 在模块内未被引用" % bound,
                    bound,
                )
            )
    return findings


def _resolve_relative(
    current: str, is_package: bool, level: int, module: Optional[str]
) -> str:
    if level == 0:
        return module or ""
    parts = current.split(".") if current else []
    base = parts if is_package else parts[:-1]
    if level > 1:
        drop = level - 1
        base = base[:-drop] if drop <= len(base) else []
    if module:
        base = base + module.split(".")
    return ".".join(base)


def _import_targets(module: ModuleInfo, ref: ImportRef) -> List[str]:
    """Resolve one import statement to candidate absolute module names."""
    if ref.module is None and ref.level == 0:
        return [imported for imported, _asname in ref.names]
    base = _resolve_relative(
        module.module_name, module.is_package, ref.level, ref.module
    )
    targets: List[str] = [base] if base else []
    for imported, _asname in ref.names:
        if imported != "*":
            targets.append((base + "." + imported) if base else imported)
    return targets


def build_import_graph(
    modules: List[ModuleInfo],
) -> Tuple[Dict[str, Dict[str, int]], Dict[str, str]]:
    """Return ``edges[source][target] = line`` and ``name -> relpath``."""
    by_name: Dict[str, ModuleInfo] = {
        m.module_name: m for m in modules if m.module_name
    }
    edges: Dict[str, Dict[str, int]] = {name: {} for name in by_name}
    for module in modules:
        name = module.module_name
        if not name:
            continue
        for ref in module.imports:
            if ref.type_checking:
                continue
            for target in _import_targets(module, ref):
                if target in by_name and target != name:
                    edges.setdefault(name, {}).setdefault(target, ref.line)
    relpath_by_name = {name: m.relpath for name, m in by_name.items()}
    return edges, relpath_by_name


def _find_cycles(edges: Dict[str, Dict[str, int]]) -> List[List[str]]:
    """Tarjan SCC; return one concrete simple cycle for each non-trivial SCC."""
    index_counter = [0]
    stack: List[str] = []
    on_stack: Set[str] = set()
    indices: Dict[str, int] = {}
    lowlink: Dict[str, int] = {}
    sccs: List[List[str]] = []

    def strongconnect(node: str) -> None:
        indices[node] = lowlink[node] = index_counter[0]
        index_counter[0] += 1
        stack.append(node)
        on_stack.add(node)
        for nxt in sorted(edges.get(node, {})):
            if nxt not in indices:
                strongconnect(nxt)
                lowlink[node] = min(lowlink[node], lowlink[nxt])
            elif nxt in on_stack:
                lowlink[node] = min(lowlink[node], indices[nxt])
        if lowlink[node] == indices[node]:
            component = []
            while True:
                item = stack.pop()
                on_stack.discard(item)
                component.append(item)
                if item == node:
                    break
            sccs.append(component)

    for node in sorted(edges):
        if node not in indices:
            strongconnect(node)

    cycles: List[List[str]] = []
    for component in sccs:
        if len(component) < 2:
            continue
        members = set(component)
        start = min(component)
        # DFS inside the SCC to recover one simple cycle starting at `start`
        path: List[str] = [start]
        visited: Set[str] = {start}

        def dfs(current: str) -> bool:
            for nxt in sorted(edges.get(current, {})):
                if nxt not in members:
                    continue
                if nxt == start:
                    path.append(start)
                    return True
                if nxt in visited:
                    continue
                visited.add(nxt)
                path.append(nxt)
                if dfs(nxt):
                    return True
                path.pop()
            return False

        if dfs(start):
            cycles.append(path)
    return cycles


@project_rule(_META["P011"])
def cyclic_import(modules: List[ModuleInfo], config: Thresholds) -> List[Finding]:
    edges, relpath_by_name = build_import_graph(modules)
    cycles = _find_cycles(edges)
    by_name = {m.module_name: m for m in modules if m.module_name}
    findings: List[Finding] = []
    for cycle in cycles:
        chain = " -> ".join(relpath_by_name.get(name, name) for name in cycle)
        first = cycle[0]
        target = cycle[1]
        module = by_name[first]
        line = edges.get(first, {}).get(target, 1)
        findings.append(
            make_finding(
                _META["P011"],
                module,
                line,
                1,
                "检测到循环导入：%s" % chain,
                chain,
            )
        )
    return findings
