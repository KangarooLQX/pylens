"""AST helpers: complexity, nesting depth and function metadata."""

from __future__ import annotations

import ast
from typing import Dict, List, Optional, Tuple

from .models import FunctionInfo

_FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
_TRY_NODES: Tuple[type, ...] = tuple(
    t for t in (ast.Try, getattr(ast, "TryStar", None)) if t is not None
)
_COMPREHENSION_NODES = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


class ComplexityVisitor(ast.NodeVisitor):
    """McCabe cyclomatic complexity, ignoring nested functions and classes.

    Formula (documented in the report):
      * base 1 per function;
      * +1 for every if / for / async for / while / except handler / if-expression;
      * +1 per extra boolean operand in a bool-op ("a and b and c" adds 2);
      * +1 for every comprehension "if" clause;
      * +1 for every match case;
      * nested function, async function and class definitions are not counted
        in the enclosing function (they are measured separately).
    """

    def __init__(self) -> None:
        self.complexity = 1

    # -- statements ---------------------------------------------------------
    def visit_If(self, node: ast.If) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_Match(self, node: ast.Match) -> None:
        self.complexity += len(node.cases)
        self.generic_visit(node)

    # -- expressions --------------------------------------------------------
    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.complexity += max(0, len(node.values) - 1)
        self.generic_visit(node)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self.complexity += len(node.ifs)
        self.generic_visit(node)

    # -- scopes that must not be counted in the parent ----------------------
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        return


def compute_complexity(node: ast.AST) -> int:
    """Return cyclomatic complexity for a function node."""
    visitor = ComplexityVisitor()
    body = getattr(node, "body", [])
    for stmt in body:
        visitor.visit(stmt)
    return visitor.complexity


def _walk_nesting(stmts: List[ast.stmt], depth: int, in_control: bool) -> int:
    """Recursively compute the deepest control-flow nesting of statements."""
    best = depth
    for stmt in stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            # nested definitions are measured on their own
            continue
        if isinstance(stmt, ast.If):
            # an elif chain is still one nesting level
            body_depth = depth + 1
            best = max(best, _walk_nesting(stmt.body, body_depth, True))
            if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ast.If):
                best = max(best, _walk_nesting(stmt.orelse, depth, True))
            else:
                best = max(best, _walk_nesting(stmt.orelse, body_depth, True))
            best = max(best, depth + 1)
        elif isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
            best = max(best, depth + 1)
            best = max(best, _walk_nesting(stmt.body, depth + 1, True))
            best = max(best, _walk_nesting(stmt.orelse, depth + 1, True))
        elif isinstance(stmt, _TRY_NODES):
            best = max(best, depth + 1)
            best = max(best, _walk_nesting(stmt.body, depth + 1, True))
            for handler in stmt.handlers:
                best = max(best, _walk_nesting(handler.body, depth + 1, True))
            best = max(best, _walk_nesting(stmt.orelse, depth + 1, True))
            best = max(best, _walk_nesting(stmt.finalbody, depth + 1, True))
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            best = max(best, depth + 1)
            best = max(best, _walk_nesting(stmt.body, depth + 1, True))
        elif isinstance(stmt, ast.Match):
            best = max(best, depth + 1)
            for case in stmt.cases:
                best = max(best, _walk_nesting(case.body, depth + 1, True))
        else:
            # compound statements such as "else" of loops live elsewhere;
            # any directly nested statement lists are handled above.
            if hasattr(stmt, "body") and isinstance(getattr(stmt, "body"), list):
                best = max(best, _walk_nesting(stmt.body, depth, in_control))
    return best


def compute_nesting(node: ast.AST) -> int:
    """Return the maximum control-flow nesting depth inside a function."""
    return _walk_nesting(list(getattr(node, "body", [])), 0, False)


def _collect_args(node: ast.AST) -> List[ast.arg]:
    args = node.args  # type: ignore[attr-defined]
    result: List[ast.arg] = []
    result.extend(getattr(args, "posonlyargs", []))
    result.extend(args.args)
    if args.vararg is not None:
        result.append(args.vararg)
    result.extend(args.kwonlyargs)
    if args.kwarg is not None:
        result.append(args.kwarg)
    return result


def count_parameters(node: ast.AST, is_method: bool) -> int:
    """Count parameters; the first self/cls of a method is not counted."""
    names = [a.arg for a in _collect_args(node)]
    if is_method and names and names[0] in ("self", "cls"):
        names = names[1:]
    return len(names)


class _QualnameBuilder(ast.NodeVisitor):
    """Map each function node to a dotted qualified name."""

    def __init__(self) -> None:
        self.parts: List[str] = []
        self.scopes: List[str] = []
        self.qualnames: Dict[int, Tuple[str, Optional[str], bool]] = {}

    def _visit_function(self, node: ast.AST) -> None:
        name = node.name  # type: ignore[attr-defined]
        is_method = bool(self.scopes) and self.scopes[-1] == "class"
        class_name: Optional[str] = None
        if is_method and self.parts:
            class_name = self.parts[-1]
        qualname = ".".join(self.parts + [name])
        self.qualnames[id(node)] = (qualname, class_name, is_method)
        self.parts.append(name)
        self.scopes.append("function")
        self.generic_visit(node)
        self.scopes.pop()
        self.parts.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.parts.append(node.name)
        self.scopes.append("class")
        self.generic_visit(node)
        self.scopes.pop()
        self.parts.pop()


def collect_function_infos(
    tree: ast.Module, relpath: str
) -> List[FunctionInfo]:
    """Create :class:`FunctionInfo` records for all functions in a module."""
    builder = _QualnameBuilder()
    builder.visit(tree)
    infos: List[FunctionInfo] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualname, class_name, is_method = builder.qualnames.get(
                id(node), (node.name, None, False)
            )
            is_private = node.name.startswith("_") and not node.name.startswith("__")
            infos.append(
                FunctionInfo(
                    name=node.name,
                    qualified_name=qualname,
                    file=relpath,
                    line=node.lineno,
                    end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
                    complexity=compute_complexity(node),
                    parameter_count=count_parameters(node, is_method),
                    nesting_depth=compute_nesting(node),
                    line_count=(getattr(node, "end_lineno", node.lineno) or node.lineno)
                    - node.lineno
                    + 1,
                    class_name=class_name,
                    is_private=is_private,
                    is_method=is_method,
                    has_docstring=ast.get_docstring(node) is not None,
                    node=node,
                )
            )
    infos.sort(key=lambda f: (f.line, f.qualified_name))
    return infos
