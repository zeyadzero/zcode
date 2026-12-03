#!/usr/bin/env python3
"""smoke_3741: ML suite core (3.84.0). Real persistent python subprocess:
state across cells, expression results, tracebacks, timeout + death
recovery, .ipynb round-trip, and csv stats with real files."""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


from zcode import mltools  # noqa: E402

# 1. kernel: state persists across cells
k = mltools.PyKernel()
check("kernel starts", k.start() == "" and k.alive())
r = k.exec_cell("x = 41")
check("exec ok", r["error"] == "" and r["stderr"] == "")
r = k.exec_cell("x + 1")
check("state persists + expr result", "42" in r["stdout"])
r = k.exec_cell("print('hello out')")
check("stdout captured", "hello out" in r["stdout"])
r = k.exec_cell("1/0")
check("traceback honest", "ZeroDivisionError" in r["stderr"])
r = k.exec_cell("import sys; print(sys.version_info[0])")
check("still alive after error", "3" in r["stdout"])

# 2. timeout -> kernel restarted, next run works
r = k.exec_cell("import time; time.sleep(30)", timeout=2)
check("timeout reported", "timed out" in r["error"])
r = k.exec_cell("7*6")
check("kernel recovered", "42" in r["stdout"])

# 3. restart clears state
k.restart()
r = k.exec_cell("x")
check("restart clears state", "NameError" in r["stderr"])
k.stop()

# 4. notebook round-trip
tmp = tempfile.mkdtemp()
p = os.path.join(tmp, "t.ipynb")
nb, err = mltools.load_notebook(os.path.join(ROOT, "test", "sample.ipynb")) \
    if os.path.exists(os.path.join(ROOT, "test", "sample.ipynb")) else (None, "")
if nb is None:
    nb = mltools.new_notebook()
    nb["cells"] = [{"type": "markdown", "source": "# Title\n", "outputs": []},
                   {"type": "code", "source": "a = 1\n", "outputs": []}]
    nb["path"] = p
err = mltools.save_notebook(nb, p)
check("save ok", err == "")
raw = json.load(open(p))
check("nbformat 4", raw["nbformat"] == 4 and len(raw["cells"]) == 2)
check("markdown kept", raw["cells"][0]["cell_type"] == "markdown")
nb2, err = mltools.load_notebook(p)
check("load ok", err == "" and len(nb2["cells"]) == 2)
check("source joined", nb2["cells"][1]["source"] == "a = 1\n")

# 5. load a real nbformat file with list-source + outputs
nbj = {"cells": [{"cell_type": "code", "source": ["print(", "1)"],
                  "outputs": [{"output_type": "stream", "name": "stdout",
                               "text": ["1", "\n"]}]}],
       "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
p2 = os.path.join(tmp, "real.ipynb")
json.dump(nbj, open(p2, "w"))
nb3, err = mltools.load_notebook(p2)
check("list source joined", nb3["cells"][0]["source"] == "print(1)")
check("stream output read", nb3["cells"][0]["outputs"] == ["1\n"])
bad, err = mltools.load_notebook(os.path.join(tmp, "missing.ipynb"))
check("missing file honest", bad is None and err != "")

# 6. csv stats
csvp = os.path.join(tmp, "d.csv")
open(csvp, "w").write("name,age,score\nali,30,1.5\nmona,,2.5\nzeyad,24,x\n")
cols, n, stats, err = mltools.csv_stats(csvp)
check("csv cols", cols == ["name", "age", "score"] and err == "")
check("csv rows", n == 3)
check("age numeric", stats["age"]["numeric"] and stats["age"]["mean"] == 27.0)
check("age empty counted", stats["age"]["empty"] == 1)
check("name not numeric", not stats["name"]["numeric"])
check("score not numeric", not stats["score"]["numeric"])
cols, n, stats, err = mltools.csv_stats(os.path.join(tmp, "nope.csv"))
check("csv missing honest", err != "")

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
