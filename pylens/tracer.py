"""A small dynamic call tracer built on ``sys.settrace``.

It complements the static analysis: a function that is never executed at
runtime may be dead code, and call counts show which paths are exercised.
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


def trace_script(script: str, root: Optional[str] = None) -> Dict[str, Any]:
    """Execute *script* as ``__main__`` and record function calls below *root*.

    ``sys.settrace`` only receives ``call`` events (the per-frame trace function
    returns ``None``), so line events are not recorded and overhead stays low.
    """
    script_path = Path(script).resolve()
    base = Path(root).resolve() if root else script_path.parent
    records: Dict[Tuple[str, str, int], Dict[str, Any]] = {}

    def _tracer(frame, event, arg):  # pragma: no cover - exercised in subprocess
        if event == "call":
            code = frame.f_code
            filename = code.co_filename
            if filename.startswith("<"):
                return None
            try:
                rel = Path(filename).resolve().relative_to(base).as_posix()
            except ValueError:
                return None
            name = getattr(code, "co_qualname", code.co_name)
            key = (rel, name, code.co_firstlineno)
            record = records.get(key)
            if record is None:
                record = {
                    "file": rel,
                    "qualified_name": name,
                    "line": code.co_firstlineno,
                    "calls": 0,
                }
                records[key] = record
            record["calls"] += 1
        return None

    old_argv = sys.argv
    old_cwd = os.getcwd()
    error = None
    exit_code = 0
    sys.argv = [str(script_path)]
    os.chdir(str(script_path.parent))
    sys.settrace(_tracer)
    try:
        runpy.run_path(str(script_path), run_name="__main__")
    except SystemExit as exc:
        if isinstance(exc.code, int):
            exit_code = exc.code
    except BaseException as exc:  # the traced program may raise anything
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        sys.settrace(None)
        sys.argv = old_argv
        os.chdir(old_cwd)

    executed = sorted(records.values(), key=lambda r: (-r["calls"], r["file"], r["line"]))
    return {
        "script": str(script_path),
        "root": str(base),
        "total_calls": sum(r["calls"] for r in executed),
        "unique_functions": len(executed),
        "exit_code": exit_code,
        "error": error,
        "executed_functions": executed,
    }
