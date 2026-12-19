import base64
import builtins
import contextlib
import io
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw charts in memory, without opening any window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ALLOWED_IMPORTS = {"pandas", "numpy", "matplotlib", "math", "statistics", "datetime", "json", "re"}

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


def _collect_charts():
    """Turn every open figure into a base64 PNG string, then close them all."""
    charts = []
    for number in plt.get_fignums():
        figure = plt.figure(number)
        image = io.BytesIO()
        figure.savefig(image, format="png", dpi=100, bbox_inches="tight")
        charts.append(base64.b64encode(image.getvalue()).decode("ascii"))
    plt.close("all")
    return charts


def run_code(code, df):
    """Run pandas code on the table and return what it printed (and any charts)."""
    namespace = {"__builtins__": SAFE_BUILTINS, "df": df, "pd": pd, "np": np, "plt": plt}
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exec(code, namespace)
    except Exception as e:
        plt.close("all")
        error = f"{type(e).__name__}: {e}"
        if isinstance(e, (KeyError, AttributeError)):
            error += f"\nHint: the table's exact column names are {list(df.columns)}"
        return {
            "success": False,
            "output": buffer.getvalue()[:MAX_OUTPUT_CHARS],
            "error": error,
            "charts": [],
        }
    return {
        "success": True,
        "output": buffer.getvalue()[:MAX_OUTPUT_CHARS],
        "error": None,
        "charts": _collect_charts(),
    }


def main():
    folder = Path(sys.argv[1])
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    df = pd.read_pickle(folder / "df.pkl")
    result = run_code(job["code"], df)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()