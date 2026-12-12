"""Every module that calls T() must import it.

Row 271: `dbstudio.compare_data` and `completion.py` both called T(...) with no import, so those
lines raised NameError the moment they ran -- a data compare and a snippet suggestion. The imports
are fixed; this keeps the class from coming back, because a missing import is invisible until the
exact branch that uses it executes.

Run: python3 test/test_t_import_guard.py
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def imports_T(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and any(a.name == "T" for a in n.names):
            return True
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name == "T" or a.name.endswith(".T"):
                    return True
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id == "T":
                    return True
    return False


offenders = []
checked = 0
for fn in sorted(os.listdir(SRC)):
    if not fn.endswith(".py") or fn == "i18n.py":
        continue        # i18n.py is where T is defined
    path = os.path.join(SRC, fn)
    src = open(path, encoding="utf-8").read()
    if not re.search(r"(?<![\w.])T\(", src):
        continue
    checked += 1
    tree = ast.parse(src)
    if not imports_T(tree):
        offenders.append(fn)

print("   modules that call T(): %d" % checked)
print("   calling it without importing it: %r" % offenders)
check("271 every module that calls T() imports it", offenders, [])

# and the two that were broken really are fixed: calling the functions does not raise NameError
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication([])
from zcode import completion, dbstudio  # noqa: E402
try:
    got = completion.T("snippet | مقتطف")
    print("   completion.T(...) -> %r" % got)
    ok = isinstance(got, str) and got != ""
except NameError as e:
    ok = False
    print("   completion raised NameError: %s" % e)
check("271 completion no longer raises NameError on its T() line", ok, True)

try:
    note = dbstudio.compare_data.__doc__ is not None
    import sqlite3, tempfile
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.db")
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE t (id INTEGER, v TEXT)")
    con.commit(); con.close()
    from zcode import dbclient
    A = dbclient.DBBackend({"type": "SQLite", "path": p}, "").connect()
    B = dbclient.DBBackend({"type": "SQLite", "path": p}, "").connect()
    res = dbstudio.compare_data(A, B, "t", ["id"])
    print("   compare_data -> %r" % (res[2][:60] if isinstance(res, tuple) else res))
    ok2 = True
except NameError as e:
    ok2 = False
    print("   compare_data raised NameError: %s" % e)
check("271 compare_data no longer raises NameError on its T() line", ok2, True)

# the two undefined names a pyflakes pass found on top of the T() ones
try:
    from zcode.multiserver import MultiServerPanel
    from PyQt5.QtWidgets import QTableWidgetItem
    panel = MultiServerPanel(); panel.resize(900, 500); panel.show(); app.processEvents()
    panel.table.setRowCount(1)
    panel.table.setItem(0, 4, QTableWidgetItem(""))
    class P(object):
        def readAllStandardOutput(self):
            return b"up\n"
    panel._ping_done(P(), 0)
    cell = panel.table.item(0, 4).text()
    print("   multiserver ping cell -> %r" % cell)
    check("271 the ping status line renders instead of raising NameError", bool(cell.strip()), True)
    panel.close()
except Exception as e:
    check("271 the ping status line renders instead of raising NameError", "%s: %s" % (type(e).__name__, e), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
