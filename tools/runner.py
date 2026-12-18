import builtins
import contextlib
import io

import numpy as np
import pandas as pd

ALLOWED_IMPORTS = {"pandas", "numpy", "math", "statistics", "datetime", "json", "re"}

SAFE_NAMES = [
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float",
    "format", "int", "isinstance", "len", "list", "map", "max", "min", "pow", "print",
    "range", "repr", "reversed", "round", "set", "slice", "sorted", "str", "sum",
    "tuple", "zip", "Exception", "ValueError", "KeyError", "TypeError", "IndexError",
    "ZeroDivisionError", "ArithmeticError", "AttributeError",
]
SAFE_BUILTINS = {name: getattr(builtins, name) for name in SAFE_NAMES}

MAX_OUTPUT_CHARS = 5000


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name.split(".")[0] not in ALLOWED_IMPORTS:
        raise ImportError(f"Import of '{name}' is not allowed")
    return builtins.__import__(name, globals, locals, fromlist, level)


SAFE_BUILTINS["__import__"] = _safe_import


def run_python(code: str, df: pd.DataFrame) -> dict:
    """Run pandas code on a COPY of df and return what it printed."""
    namespace = {"__builtins__": SAFE_BUILTINS, "df": df.copy(), "pd": pd, "np": np}
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exec(code, namespace)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        if isinstance(e, (KeyError, AttributeError)):
            error += f"\nHint: the table's exact column names are {list(df.columns)}"
        return {
            "success": False,
            "output": buffer.getvalue()[:MAX_OUTPUT_CHARS],
            "error": error,
        }
    return {"success": True, "output": buffer.getvalue()[:MAX_OUTPUT_CHARS], "error": None}