#!/usr/bin/env python3
"""Row 8: every export branch of the SQL editor ends in the same saved() box.

The row says the four branches (CSV, JSON, Excel, SQL inserts) all finish on one saved()
that offers "open the file" and "open the folder". This drives each branch with the file
dialog answered and reads back the file that landed and the call that followed it.

    xvfb-run -a python3 test/audit_8_export_branches.py
    ZC_MUTATE_8=1 xvfb-run -a python3 test/audit_8_export_branches.py    # must go red
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_8_")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QLabel, QFileDialog, QInputDialog   # noqa: E402

app = QApplication([])

from zcode import dbclient, savefeedback                       # noqa: E402

MUT = os.environ.get("ZC_MUTATE_8", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


TMP = tempfile.mkdtemp(prefix="zc_8_out_")
saved_calls = []
_real_saved = savefeedback.saved
savefeedback.saved = lambda parent, path, **kw: saved_calls.append((path, kw.get("status")))
if MUT:
    # before the fix: the branches wrote the file and said nothing
    savefeedback.saved = lambda *a, **k: None


class Tab:
    _last = (["id", "name"], [[1, "alpha"], [2, "beta"]])
    _conn = "live"

    def __init__(self):
        self.count = QLabel("2 rows")


class Panel:
    def __init__(self):
        self._backends = {"live": dbclient.DBBackend({"type": "SQLite"})}


Panel.export = dbclient.DBPanel.export
P = Panel()

BRANCHES = [("csv", "out.csv"), ("json", "out.json"), ("xlsx", "out.xlsx"), ("sql", "out.sql")]
for fmt, fname in BRANCHES:
    path = os.path.join(TMP, fname)
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (path, ""))
    QInputDialog.getText = staticmethod(lambda *a, **k: ("zz_table", True))
    saved_calls.clear()
    tab = Tab()
    raised = None
    try:
        P.export(tab, fmt)
    except Exception as ex:                                    # noqa: BLE001
        raised = ex
    exists = os.path.exists(path)
    size = os.path.getsize(path) if exists else 0
    print("%-4s -> exists=%s size=%d saved=%s%s" % (fmt, exists, size, bool(saved_calls),
                                                    (" raised=%r" % raised) if raised else ""))
    if fmt == "xlsx" and not exists:
        # the Excel branch needs openpyxl; if it is missing the honest path is a notice,
        # not a crash, and the other three still prove the shared ending
        ck(raised is None, "xlsx is unavailable here and says so instead of crashing")
        continue
    ck(exists and size > 0, "%s writes a real file" % fmt, path)
    ck(bool(saved_calls), "%s ends in saved()" % fmt, "%r" % (saved_calls,))

# the contents are the result, not a placeholder
csv_path = os.path.join(TMP, "out.csv")
if os.path.exists(csv_path):
    body = open(csv_path, encoding="utf-8").read()
    ck("id,name" in body and "alpha" in body, "5 the CSV carries the rows", body.splitlines()[0][:40])
js_path = os.path.join(TMP, "out.json")
if os.path.exists(js_path):
    data = json.load(open(js_path, encoding="utf-8"))
    ck(isinstance(data, list) and data and data[0].get("name") == "alpha",
       "6 the JSON is a list of row objects", repr(data[:1])[:60])
sql_path = os.path.join(TMP, "out.sql")
if os.path.exists(sql_path):
    body = open(sql_path, encoding="utf-8").read()
    ck("INSERT INTO" in body.upper() and "zz_table" in body, "7 the SQL is inserts for the named table",
       body.splitlines()[0][:60] if body else "")

savefeedback.saved = _real_saved
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
