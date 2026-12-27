"""Rules covering exception handling, defaults and wildcard imports."""

from __future__ import annotations

import ast
from typing import List

from ..models import Finding, ModuleInfo, RuleMeta, Severity, Thresholds
from .base import enclosing_symbol, file_rule, function_nodes, make_finding

_META = {
    "P005": RuleMeta(
        rule_id="P005",
        name="裸 except",
        category="异常处理",
        severity=Severity.WARNING,
        description="except 没有指定异常类型，会吞掉所有异常（含 KeyboardInterrupt）。",
        recommendation="捕获具体异常类型，例如 except ValueError，必要时记录日志。",
    ),
    "P006": RuleMeta(
        rule_id="P006",
        name="可变默认参数",
        category="函数设计",
        severity=Severity.WARNING,
        description="使用可变对象（列表、字典、集合）作为参数默认值，会在多次调用间共享状态。",
        recommendation="默认值使用 None，在函数体内创建新的可变对象。",
    ),
    "P007": RuleMeta(
        rule_id="P007",
        name="通配符导入",
        category="导入",
        severity=Severity.WARNING,
        description="from x import * 会把大量名称注入命名空间，污染作用域、妨碍静态检查。",
        recommendation="显式导入需要的名称，或改为 import x 后使用限定名。",
    ),
}


@file_rule(_META["P005"])
def bare_except(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for node in ast.walk(module.tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(
                make_finding(
                    _META["P005"],
                    module,
                    node.lineno,
                    node.col_offset + 1,
                    "未指定异常类型的 except",
                    enclosing_symbol(module, node.lineno),
                )
            )
    return findings


def _is_mutable_default(node: ast.expr) -> bool:
    if isinstance(node, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id in ("list", "dict", "set")
    return False


@file_rule(_META["P006"])
def mutable_default_argument(
    module: ModuleInfo, config: Thresholds
) -> List[Finding]:
    findings: List[Finding] = []
    for info, node in function_nodes(module):
        args = node.args
        positional = list(getattr(args, "posonlyargs", [])) + list(args.args)
        defaults = list(args.defaults)
        pairs = []
        if defaults:
            pairs.extend(zip(positional[-len(defaults):], defaults))
        for kwarg, default in zip(args.kwonlyargs, args.kw_defaults):
            if default is not None:
                pairs.append((kwarg, default))
        for arg, default in pairs:
            if _is_mutable_default(default):
                findings.append(
                    make_finding(
                        _META["P006"],
                        module,
                        getattr(default, "lineno", info.line),
                        getattr(default, "col_offset", 0) + 1,
                        "函数 %s 的参数 %s 使用了可变默认值"
                        % (info.qualified_name, arg.arg),
                        info.qualified_name,
                    )
                )
    return findings


@file_rule(_META["P007"])
def wildcard_import(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for ref in module.imports:
        if ref.module is None and ref.level == 0:
            continue
        if any(name == "*" for name, _ in ref.names):
            findings.append(
                make_finding(
                    _META["P007"],
                    module,
                    ref.line,
                    1,
                    "通配符导入：from %s%s import *"
                    % ("." * ref.level, ref.module or ""),
                    "<module>",
                )
            )
    return findings
