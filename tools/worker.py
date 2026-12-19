import ast
import base64
import builtins
import contextlib
import io
import json
import os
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


class SandboxError(Exception):
    """Raised when the code tries something that is not allowed."""


BLOCKED_NAMES = {
    "open", "eval", "exec", "compile", "globals", "locals", "vars", "getattr",
    "setattr", "delattr", "input", "breakpoint", "help",
}
BLOCKED_ATTRIBUTES = {
    "to_pickle", "to_parquet", "to_feather", "to_hdf", "to_sql", "to_excel", "to_stata",
    "to_gbq", "to_clipboard", "savefig", "save", "savez", "savez_compressed", "savetxt",
    "load", "loadtxt", "genfromtxt", "fromfile", "tofile", "memmap", "imread", "imsave",
    "system", "popen", "startfile", "unlink", "rmtree", "makedirs", "urlopen", "urlretrieve",
}


def check_code(code):
    """Layer 1: refuse code that names a blocked function or reaches for Python internals."""
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES or node.id.startswith("__"):
                raise SandboxError(f"'{node.id}' is not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise SandboxError("names that start with a double underscore are not allowed")
            if node.attr.startswith("read_") or node.attr in BLOCKED_ATTRIBUTES:
                raise SandboxError(
                    f"'{node.attr}' is not allowed: reading and writing files, "
                    "and running programs, are blocked"
                )
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if "__" in node.value:
                raise SandboxError("text that contains a double underscore is not allowed")


BLOCKED_EVENT_PREFIXES = (
    "socket.", "subprocess.", "ctypes.", "winreg.", "msvcrt.", "shutil.", "tempfile.",
    "webbrowser.", "urllib.Request", "http.client.", "ftplib.", "smtplib.", "telnetlib.",
    "imaplib.", "poplib.", "pty.", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
    "os.fork", "os.kill", "os.startfile", "os.remove", "os.rename", "os.replace",
    "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.truncate", "os.symlink",
    "os.link", "os.mkfifo", "os.mknod", "os.chdir", "os.add_dll_directory",
)
READ_EVENTS = {"os.listdir", "os.scandir", "glob.glob"}
FONT_EXTENSIONS = (".ttf", ".otf", ".ttc", ".pfb", ".pfa", ".afm", ".pcf", ".woff")


def _inside(path, roots):
    try:
        real = os.path.normcase(os.path.realpath(os.fsdecode(path)))
    except (OSError, ValueError, TypeError):
        return False
    for root in roots:
        try:
            if os.path.commonpath([real, root]) == root:
                return True
        except ValueError:
            continue
    return False


def install_sandbox():
    """Layer 2: from now on, Python itself refuses dangerous actions (PEP 578 audit hook)."""
    folders = {
        sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix,
        matplotlib.get_data_path(), matplotlib.get_configdir(), matplotlib.get_cachedir(),
    }
    roots = [os.path.normcase(os.path.realpath(folder)) for folder in folders if folder]
    writing = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            if isinstance(path, int):
                return
            wants_write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & writing
            )
            if wants_write:
                raise PermissionError(f"Sandbox blocked writing the file {path!r}")
            if str(path).lower().endswith(FONT_EXTENSIONS) or _inside(path, roots):
                return
            raise PermissionError(f"Sandbox blocked reading the file {path!r}")
        if event in READ_EVENTS:
            path = args[0] if args and args[0] is not None else "."
            if not isinstance(path, int) and not _inside(path, roots):
                raise PermissionError(f"Sandbox blocked listing the folder {path!r}")
            return
        if event.startswith(BLOCKED_EVENT_PREFIXES):
            raise PermissionError(f"Sandbox blocked this action: {event}")

    sys.addaudithook(hook)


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
        check_code(code)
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
    sys.dont_write_bytecode = True
    folder = Path(sys.argv[1])
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    df = pd.read_pickle(folder / "df.pkl")
    result_file = open(folder / "result.json", "w", encoding="utf-8")  # opened BEFORE the lock
    if os.environ.get("SANDBOX_AUDIT") != "off":
        install_sandbox()
    result = run_code(job["code"], df)
    result_file.write(json.dumps(result))
    result_file.close()


if __name__ == "__main__":
    main()