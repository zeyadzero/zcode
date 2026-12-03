"""ML suite core (3.84.0): .ipynb notebooks + a persistent Python runner.

Real tools, no heavy deps: notebooks are plain JSON (nbformat 4), and cells
run in a REAL persistent Python subprocess (the same interpreter or the
project one) speaking JSON lines over pipes. State survives between cells,
like a kernel - but it is honestly NOT Jupyter; heavy outputs (rich HTML,
images) are not rendered, text only.
"""
import json
import subprocess
import sys
import threading

NB_FORMAT = (4, 2)


def new_notebook():
    return {"cells": [], "metadata": {}, "nbformat": NB_FORMAT[0],
            "nbformat_minor": NB_FORMAT[1]}


def load_notebook(path):
    """Returns (nb, error). Cells normalized: {type, source, outputs}."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            nb = json.load(f)
    except Exception as e:
        return None, str(e)
    if not isinstance(nb, dict) or "cells" not in nb:
        return None, "Not a notebook (no cells)."
    cells = []
    for c in nb.get("cells", []):
        src = c.get("source", "")
        if isinstance(src, list):
            src = "".join(src)
        ctype = c.get("cell_type", "code")
        if ctype not in ("code", "markdown"):
            ctype = "code"
        outs = []
        for o in c.get("outputs", []) or []:
            if o.get("output_type") == "stream":
                outs.append(o.get("text", "") if isinstance(o.get("text"), str)
                            else "".join(o.get("text", [])))
            elif o.get("output_type") in ("execute_result", "display_data"):
                d = o.get("data", {}).get("text/plain", "")
                outs.append(d if isinstance(d, str) else "".join(d))
            elif o.get("output_type") == "error":
                outs.append("\n".join(o.get("traceback", []) or
                                      [o.get("evalue", "")]))
        cells.append({"type": ctype, "source": src, "outputs": outs})
    return {"path": path, "cells": cells,
            "metadata": nb.get("metadata", {})}, ""


def save_notebook(nb, path=None):
    """Writes nbformat 4 JSON. Returns error string ("" = ok)."""
    p = path or nb.get("path")
    cells = []
    for c in nb["cells"]:
        cell = {"cell_type": c["type"], "metadata": {},
                "source": c["source"].splitlines(keepends=True)}
        if c["type"] == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
    out = {"cells": cells, "metadata": nb.get("metadata", {}),
           "nbformat": NB_FORMAT[0], "nbformat_minor": NB_FORMAT[1]}
    try:
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        nb["path"] = p
        return ""
    except Exception as e:
        return str(e)


_DRIVER = r"""
import json, sys, io, contextlib, traceback
ns = {"__name__": "__main__"}
while True:
    line = sys.stdin.readline()
    if not line:
        break
    try:
        req = json.loads(line)
    except Exception:
        continue
    out, err = io.StringIO(), io.StringIO()
    code = req.get("code", "")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                res = eval(compile(code, "<cell>", "eval"), ns)
                if res is not None:
                    print(repr(res))
            except SyntaxError:
                exec(compile(code, "<cell>", "exec"), ns)
    except Exception:
        traceback.print_exc(file=err)
    sys.stdout.write(json.dumps({"stdout": out.getvalue(),
                                 "stderr": err.getvalue()}) + "\n")
    sys.stdout.flush()
"""


class PyKernel(object):
    """A persistent Python subprocess. exec_cell keeps variables alive."""

    def __init__(self, python=None):
        self.python = python or sys.executable
        self.proc = None
        self._lock = threading.Lock()

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return ""
        try:
            self.proc = subprocess.Popen(
                [self.python, "-u", "-c", _DRIVER],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True)
            return ""
        except Exception as e:
            self.proc = None
            return str(e)

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def restart(self):
        self.stop()
        return self.start()

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass
            self.proc = None

    def exec_cell(self, code, timeout=60):
        """Returns {"stdout", "stderr", "error"}. error = transport failure."""
        with self._lock:
            if not self.alive():
                err = self.start()
                if err:
                    return {"stdout": "", "stderr": "", "error": err}
            try:
                self.proc.stdin.write(json.dumps({"code": code}) + "\n")
                self.proc.stdin.flush()
            except Exception as e:
                self.proc = None
                return {"stdout": "", "stderr": "", "error": str(e)}
            line = [""]
            err_box = [""]

            def reader():
                try:
                    line[0] = self.proc.stdout.readline()
                except Exception as e:
                    err_box[0] = str(e)
            t = threading.Thread(target=reader, daemon=True)
            t.start()
            t.join(timeout)
            if t.is_alive():
                self.stop()
                return {"stdout": "", "stderr": "",
                        "error": "Cell timed out after %ds; kernel restarted." % timeout}
            if err_box[0]:
                self.proc = None
                return {"stdout": "", "stderr": "", "error": err_box[0]}
            if not line[0]:
                self.proc = None
                return {"stdout": "", "stderr": "",
                        "error": "Kernel died; it restarts on the next run."}
            try:
                r = json.loads(line[0])
                return {"stdout": r.get("stdout", ""),
                        "stderr": r.get("stderr", ""), "error": ""}
            except Exception:
                return {"stdout": "", "stderr": "",
                        "error": "Bad reply from the kernel."}


def csv_stats(path, max_rows=100000):
    """Returns (columns, rows_count, stats, error) with stdlib csv only.
    stats: {col: {"n", "numeric", "min", "max", "mean", "empty"}}."""
    import csv
    try:
        with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
            except csv.Error:
                dialect = csv.excel
            rd = csv.reader(f, dialect)
            cols = next(rd, None)
            if not cols:
                return [], 0, {}, "No header row."
            acc = {c: {"n": 0, "num": 0, "min": None, "max": None,
                       "sum": 0.0, "empty": 0} for c in cols}
            nrows = 0
            for row in rd:
                nrows += 1
                if nrows > max_rows:
                    break
                for i, c in enumerate(cols):
                    v = row[i].strip() if i < len(row) else ""
                    a = acc[c]
                    a["n"] += 1
                    if not v:
                        a["empty"] += 1
                        continue
                    try:
                        x = float(v)
                        a["num"] += 1
                        a["sum"] += x
                        a["min"] = x if a["min"] is None else min(a["min"], x)
                        a["max"] = x if a["max"] is None else max(a["max"], x)
                    except ValueError:
                        pass
    except Exception as e:
        return [], 0, {}, str(e)
    stats = {}
    for c, a in acc.items():
        numeric = a["num"] > 0 and a["num"] >= a["n"] - a["empty"]
        stats[c] = {"n": a["n"], "numeric": numeric, "empty": a["empty"],
                    "min": a["min"], "max": a["max"],
                    "mean": (a["sum"] / a["num"]) if a["num"] else None}
    return cols, nrows, stats, ""
