"""Duplicate function detection using normalised AST hashing."""

from __future__ import annotations

import ast
import copy
import hashlib
from collections import defaultdict
from typing import Dict, List, Set, Tuple

from ..models import Finding, ModuleInfo, RuleMeta, Severity, Thresholds
from .base import make_finding, project_rule

_META = RuleMeta(
    rule_id="P009",
    name="重复函数",
    category="重复代码",
    severity=Severity.WARNING,
    description="两个函数的函数体在忽略局部变量名与常量后结构完全相同，属于重复代码。",
    recommendation="抽取公共函数/基类方法复用，或使用参数化消除重复逻辑。",
)


class _LocalCollector(ast.NodeVisitor):
    """Collect names that are local to a function body (params, stores, defs)."""

    def __init__(self) -> None:
        self.names: Set[str] = set()

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.names.add(node.id)

    def visit_arg(self, node: ast.arg) -> None:
        self.names.add(node.arg)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.names.add(node.name)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.names.add(node.name)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.names.add(node.name)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name:
            self.names.add(node.name)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.names.add(alias.asname or alias.name.split(".")[0])

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias.name != "*":
                self.names.add(alias.asname or alias.name)


class _Normalizer(ast.NodeTransformer):
    """Rename local identifiers and erase literal values (Type-II clones)."""

    def __init__(self, local_names: Set[str]) -> None:
        self.local_names = local_names

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id in self.local_names:
            node.id = "_V"
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = "_A"
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node.name in self.local_names:
            node.name = "_F"
        return self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        if node.name in self.local_names:
            node.name = "_F"
        return self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        if node.name in self.local_names:
            node.name = "_C"
        return self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if node.name:
            node.name = "_E"
        return self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        value = node.value
        if isinstance(value, bool) or value is None:
            new_value = value
        elif isinstance(value, (int, float, complex)):
            new_value = 0
        elif isinstance(value, str):
            new_value = ""
        elif isinstance(value, bytes):
            new_value = b""
        else:
            new_value = None
        return ast.Constant(value=new_value)

    def visit_Global(self, node: ast.Global):
        node.names = ["_V" for _ in node.names]
        return node

    def visit_Nonlocal(self, node: ast.Nonlocal):
        node.names = ["_V" for _ in node.names]
        return node


def _count_statements(body: List[ast.stmt]) -> int:
    count = 0
    for stmt in body:
        count += 1
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                count += _count_statements([child])
    return count


def normalized_function_digest(
    node: ast.AST, min_statements: int = 4, min_dump_chars: int = 100
) -> Tuple[str, str] | None:
    """Return ``(sha1, normalised_dump)`` or ``None`` for trivial functions."""
    body = list(getattr(node, "body", []))
    if body and isinstance(body[0], ast.Expr):
        value = body[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            body = body[1:]
    if not body:
        return None
    if _count_statements(body) < min_statements:
        return None
    collector = _LocalCollector()
    arguments = getattr(node, "args", None)
    if arguments is not None:
        for arg in (
            list(getattr(arguments, "posonlyargs", []))
            + list(arguments.args)
            + list(arguments.kwonlyargs)
        ):
            collector.names.add(arg.arg)
        if arguments.vararg is not None:
            collector.names.add(arguments.vararg.arg)
        if arguments.kwarg is not None:
            collector.names.add(arguments.kwarg.arg)
    for stmt in body:
        collector.visit(stmt)
    copied = copy.deepcopy(body)
    normalizer = _Normalizer(collector.names)
    normal_body = [normalizer.visit(stmt) for stmt in copied]
    module = ast.Module(body=normal_body, type_ignores=[])
    dump = ast.dump(module, include_attributes=False)
    if len(dump) < min_dump_chars:
        return None
    return hashlib.sha1(dump.encode("utf-8")).hexdigest(), dump


@project_rule(_META)
def duplicate_function(
    modules: List[ModuleInfo], config: Thresholds
) -> List[Finding]:
    groups: Dict[str, List[Tuple[ModuleInfo, object]]] = defaultdict(list)
    for module in modules:
        for info in module.functions:
            if info.node is None:
                continue
            result = normalized_function_digest(
                info.node,
                min_statements=config.min_duplicate_statements,
            )
            if result is None:
                continue
            digest, _dump = result
            groups[digest].append((module, info))

    findings: List[Finding] = []
    for digest, members in groups.items():
        if len(members) < 2:
            continue
        members.sort(key=lambda pair: (pair[1].file, pair[1].line, pair[1].qualified_name))
        anchor_module, anchor = members[0]
        for module, info in members[1:]:
            findings.append(
                make_finding(
                    _META,
                    module,
                    info.line,
                    message="函数 %s 与 %s:%d 的 %s 结构化重复（哈希 %s）"
                    % (
                        info.qualified_name,
                        anchor.file,
                        anchor.line,
                        anchor.qualified_name,
                        digest[:8],
                    ),
                    symbol=info.qualified_name,
                )
            )
    findings.sort(key=lambda f: (f.file, f.line, f.rule_id))
    return findings
