"""Rules about function size, parameters, nesting and cyclomatic complexity."""

from __future__ import annotations

from typing import List

from ..models import Finding, ModuleInfo, RuleMeta, Severity, Thresholds
from .base import file_rule, function_nodes, make_finding

_META = {
    "P001": RuleMeta(
        rule_id="P001",
        name="函数过长",
        category="复杂度",
        severity=Severity.WARNING,
        description="函数体物理行数超过阈值，可读性和可测试性下降。",
        recommendation="按职责拆分函数，或抽取辅助函数、早返回降低分支。",
    ),
    "P002": RuleMeta(
        rule_id="P002",
        name="参数过多",
        category="函数设计",
        severity=Severity.INFO,
        description="函数参数个数超过阈值，调用成本和出错概率增加。",
        recommendation="把相关参数封装为对象或数据类，或拆分职责。",
    ),
    "P003": RuleMeta(
        rule_id="P003",
        name="嵌套过深",
        category="复杂度",
        severity=Severity.WARNING,
        description="函数内控制流嵌套层级超过阈值，阅读时需要在脑中维护过多上下文。",
        recommendation="使用早返回、卫语句（guard clause）或提取子函数降低嵌套。",
    ),
    "P004": RuleMeta(
        rule_id="P004",
        name="圈复杂度过高",
        category="复杂度",
        severity=Severity.WARNING,
        description="函数的 McCabe 圈复杂度超过阈值，分支路径过多难以完整测试。",
        recommendation="拆分复杂条件与分支，抽取独立函数，并用测试覆盖各条路径。",
    ),
}


@file_rule(_META["P001"])
def long_function(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for info, _node in function_nodes(module):
        if info.line_count > config.max_function_lines:
            findings.append(
                make_finding(
                    _META["P001"],
                    module,
                    info.line,
                    message="函数 %s 共 %d 行，超过阈值 %d 行"
                    % (info.qualified_name, info.line_count, config.max_function_lines),
                    symbol=info.qualified_name,
                )
            )
    return findings


@file_rule(_META["P002"])
def too_many_parameters(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for info, _node in function_nodes(module):
        if info.parameter_count > config.max_parameters:
            findings.append(
                make_finding(
                    _META["P002"],
                    module,
                    info.line,
                    message="函数 %s 有 %d 个参数，超过阈值 %d 个"
                    % (
                        info.qualified_name,
                        info.parameter_count,
                        config.max_parameters,
                    ),
                    symbol=info.qualified_name,
                )
            )
    return findings


@file_rule(_META["P003"])
def deep_nesting(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for info, _node in function_nodes(module):
        if info.nesting_depth > config.max_nesting:
            findings.append(
                make_finding(
                    _META["P003"],
                    module,
                    info.line,
                    message="函数 %s 的控制流嵌套深度为 %d，超过阈值 %d"
                    % (info.qualified_name, info.nesting_depth, config.max_nesting),
                    symbol=info.qualified_name,
                )
            )
    return findings


@file_rule(_META["P004"])
def high_complexity(module: ModuleInfo, config: Thresholds) -> List[Finding]:
    findings: List[Finding] = []
    for info, _node in function_nodes(module):
        if info.complexity > config.max_complexity:
            findings.append(
                make_finding(
                    _META["P004"],
                    module,
                    info.line,
                    message="函数 %s 的圈复杂度为 %d，超过阈值 %d"
                    % (info.qualified_name, info.complexity, config.max_complexity),
                    symbol=info.qualified_name,
                )
            )
    return findings
