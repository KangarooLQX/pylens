"""Discovering, reading and parsing Python source files."""

from __future__ import annotations

import ast
import fnmatch
import os
import time
import tokenize
from pathlib import Path, PurePosixPath
from typing import Iterable, List, Optional, Sequence, Tuple

from .astutils import collect_function_infos
from .models import ImportRef, ModuleInfo

DEFAULT_EXCLUDES: Tuple[str, ...] = (
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "build",
    "dist",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    ".idea",
    ".vscode",
    "site-packages",
)


class ParseFailure(Exception):
    """Raised when a Python file cannot be read or parsed."""


def _is_excluded(relpath: str, name: str, excludes: Sequence[str]) -> bool:
    for pattern in excludes:
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(relpath, pattern):
            return True
    return False


def discover_python_files(
    root: Path,
    excludes: Optional[Sequence[str]] = None,
    include_hidden: bool = False,
) -> List[Path]:
    """Return sorted ``*.py`` files below *root* (or ``[root]`` for a file)."""
    root = Path(root).resolve()
    patterns = list(DEFAULT_EXCLUDES)
    if not include_hidden:
        patterns.append(".*")
    if excludes:
        patterns.extend(excludes)
    if root.is_file():
        if root.suffix != ".py":
            raise ValueError("输入路径不是 .py 文件或目录: %s" % root)
        return [root]
    if not root.is_dir():
        raise ValueError("路径不存在或不是目录: %s" % root)

    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(root).as_posix()
        kept_dirs = []
        for name in sorted(dirnames):
            rel = name if rel_dir == "." else rel_dir + "/" + name
            if _is_excluded(rel, name, patterns):
                continue
            kept_dirs.append(name)
        dirnames[:] = kept_dirs
        for filename in sorted(filenames):
            if not filename.endswith(".py"):
                continue
            rel = filename if rel_dir == "." else rel_dir + "/" + filename
            if _is_excluded(rel, filename, patterns):
                continue
            found.append(current / filename)
    found.sort()
    return found


def read_source(path: Path) -> str:
    """Read a source file honouring PEP 263 encoding cookies."""
    try:
        with open(path, "rb") as handle:
            encoding, _ = tokenize.detect_encoding(handle.readline)
        raw = path.read_bytes()
        text = raw.decode(encoding, errors="replace")
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        raise ParseFailure("无法读取文件: %s (%s)" % (path, exc)) from exc
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def module_name_for(relpath: str) -> Tuple[str, bool]:
    """Map ``pkg/mod.py`` to ``("pkg.mod", False)`` and packages to ``True``."""
    pure = PurePosixPath(relpath)
    parts = list(pure.parts)
    if parts and parts[-1] == "__init__.py":
        return ".".join(parts[:-1]), True
    if parts:
        parts[-1] = parts[-1][:-3] if parts[-1].endswith(".py") else parts[-1]
    return ".".join(parts), False


class _ImportCollector(ast.NodeVisitor):
    """Collect module-level imports, remembering try/except and TYPE_CHECKING."""

    def __init__(self) -> None:
        self.imports: List[ImportRef] = []
        self._in_try = False
        self._type_checking = False

    @staticmethod
    def _is_type_checking(test: ast.expr) -> bool:
        if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
            return True
        if isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING":
            return True
        return False

    def visit_Import(self, node: ast.Import) -> None:
        names = [(alias.name, alias.asname) for alias in node.names]
        self.imports.append(
            ImportRef(
                module=None,
                names=names,
                level=0,
                line=node.lineno,
                in_try=self._in_try,
                type_checking=self._type_checking,
            )
        )
    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        names = [(alias.name, alias.asname) for alias in node.names]
        self.imports.append(
            ImportRef(
                module=node.module,
                names=names,
                level=node.level,
                line=node.lineno,
                in_try=self._in_try,
                type_checking=self._type_checking,
            )
        )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # imports inside functions are local and lazily executed; skip them
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_Try(self, node: ast.Try) -> None:
        previous = self._in_try
        self._in_try = True
        self.generic_visit(node)
        self._in_try = previous

    # PEP 654 "except*" shares the same handling as a regular try statement
    visit_TryStar = visit_Try

    def visit_If(self, node: ast.If) -> None:
        if self._is_type_checking(node.test):
            previous = self._type_checking
            self._type_checking = True
            for stmt in node.body:
                self.visit(stmt)
            self._type_checking = previous
            for stmt in node.orelse:
                self.visit(stmt)
            return
        self.generic_visit(node)


def collect_imports(tree: ast.Module) -> List[ImportRef]:
    collector = _ImportCollector()
    collector.visit(tree)
    return collector.imports


def build_module_info(path: Path, root: Path, relpath: str) -> ModuleInfo:
    """Read, parse and analyse one Python file."""
    started = time.perf_counter()
    start = time.perf_counter()
    source = read_source(path)
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        raise ParseFailure(
            "语法错误: %s:%s (%s)" % (relpath, exc.lineno, exc.msg)
        ) from exc
    parse_time = time.perf_counter() - started
    lines = source.splitlines()
    module_name, is_package = module_name_for(relpath)
    functions = collect_function_infos(tree, relpath)
    class_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    imports = collect_imports(tree)
    return ModuleInfo(
        path=path,
        relpath=relpath,
        source=source,
        tree=tree,
        lines=lines,
        module_name=module_name,
        is_package=is_package,
        functions=functions,
        class_names=class_names,
        imports=imports,
        parse_time=parse_time,
    )


def count_line_kinds(lines: Iterable[str]) -> Tuple[int, int, int]:
    """Return (code_lines, comment_lines, blank_lines)."""
    code = comment = blank = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            blank += 1
        elif stripped.startswith("#"):
            comment += 1
        else:
            code += 1
    return code, comment, blank
