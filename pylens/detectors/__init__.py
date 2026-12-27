"""Rule registry.  Importing this package registers every built-in rule."""

from __future__ import annotations

import importlib

from .base import FILE_RULES, PROJECT_RULES, Rule, all_rule_metas

# Importing the modules triggers the @file_rule / @project_rule decorators.
# importlib is used instead of ``from . import x`` so the imports are not
# reported as unused by PyLens itself (they exist purely for side effects).
for _module_name in ("callgraph", "duplicates", "imports", "structure", "style"):
    importlib.import_module("." + _module_name, __name__)

__all__ = [
    "FILE_RULES",
    "PROJECT_RULES",
    "Rule",
    "all_rule_metas",
    "get_rule",
]


def get_rule(rule_id: str):
    """Return the function implementing *rule_id* (or ``None``)."""
    for rule in FILE_RULES + PROJECT_RULES:
        if rule.meta.rule_id == rule_id:
            return rule.func
    return None
