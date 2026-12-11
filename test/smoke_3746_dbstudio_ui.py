#!/usr/bin/env python3
"""smoke_3746: data studio layer I in the REAL UI (3.86.0): DBPanel with two real
SQLite connections - right-click menu offers import/transfer, the import flow
(file dialog + name prompt monkeypatched, everything else real) creates a table,
the transfer flow copies it to the second connection, and the new connection
dialog exposes the SSH tunnel fields."""
import os, sys, tempfile, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)

from PyQt5.QtWidgets import QApplication, QFileDialog, QInputDialog, QMenu, QMessageBox, QDialog
from PyQt5.QtCore import QPoint
app = QApplication([])
from zcode import dbclient as D
D.CONNS_FILE = os.path.join(home, "conns.json")
a, b2 = os.path.join(home, "a.db"), os.path.join(home, "b.db")
D.save_conns([{"name": "A", "type": "SQLite", "path": a}, {"name": "B", "type": "SQLite", "path": b2}])
p = D.DBPanel()
p._reload()
items = {p.tree.topLevelItem(i).data(0, 0x100)["name"]: p.tree.topLevelItem(i) for i in range(p.tree.topLevelItemCount())}
check("two saved connections listed", set(items) == {"A", "B"})
p._connect_item(items["A"]); p._connect_item(items["B"])
check("both connected", "A" in p._backends and "B" in p._backends)

csvp = os.path.join(home, "pets.csv")
open(csvp, "w").write("id,name,age\n1,Rex,3\n2,Tom,5\n3,Zed,1.5\n")
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (csvp, ""))
QInputDialog.getText = staticmethod(lambda *a, **k: ("pets", True))
p.import_file("A", None)
rows = p._backends["A"].execute("select id,name,age from pets order by id")[1]
check("import: 3 rows in A.pets, ints/floats typed", len(rows) == 3 and rows[0][0] == 1 and rows[2][2] == 1.5)
check("import: status says imported", "3" in p.status.text())

QInputDialog.getItem = staticmethod(lambda *a, **k: ("B", True))
QInputDialog.getText = staticmethod(lambda *a, **k: ("pets_copy", True))
p.transfer_table_dialog("A", "pets")
rows = p._backends["B"].execute("select count(*) from pets_copy")[1]
check("transfer: 3 rows landed in B.pets_copy", rows[0][0] == 3)

# failing import rolls back and does not crash the UI
warned = []
QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]))
QInputDialog.getText = staticmethod(lambda *a, **k: ("pets", True))   # exists -> create fails
p.import_file("A", None)
check("failed import shows a rollback warning", len(warned) == 1 and "rolled back" in warned[0])
check("failed import left data unchanged", p._backends["A"].execute("select count(*) from pets")[1][0][0] == 3)

# right-click menu on a table and on a connection
captured = []
QMenu.exec_ = lambda self, *a, **k: captured.append([x.text() for x in self.actions()])
ci = items["A"]
# find a table node: the schema tree fills level by level from a worker, so open the
# levels the way a person does and look through the whole subtree, not just the first one.
def _walk(root):
    out, stack = [], [root]
    while stack:
        n = stack.pop()
        for i in range(n.childCount()):
            c = n.child(i)
            out.append(c)
            stack.append(c)
    return out


import time
from PyQt5.QtWidgets import QApplication as _QA
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass



def pump(sec=0.3):
    _t0 = time.time()
    while time.time() - _t0 < sec:
        _QA.instance().processEvents()
        time.sleep(0.02)


tbl = None
_end = time.time() + 20
while time.time() < _end and tbl is None:
    for n in _walk(ci):
        d = n.data(0, 0x100)
        if isinstance(d, dict) and d.get("table") == "pets":
            tbl = n
            break
    if tbl is not None:
        break
    opened = False
    for n in _walk(ci):
        if n.childCount() == 1 and n.child(0).text(0).strip() in ("\u2026", "..."):
            n.setExpanded(True)
            p.tree._expand_item(n) if hasattr(p.tree, "_expand_item") else p.tree.refresh_node(n)
            opened = True
    if not opened and not ci.isExpanded():
        ci.setExpanded(True)
        p._populate_schema(ci, "A")
    pump(0.3)
p.tree.visualItemRect = lambda it: p.tree.visualItemRect.__class__  # unused
p.tree.itemAt = lambda pos, _it=[tbl, ci]: _it.pop(0)
p._tree_menu(QPoint(1, 1)); p._tree_menu(QPoint(1, 1))
check("table menu has import + transfer", tbl is not None and any("import file into this table" in t for t in captured[0])
      and any("transfer to another connection" in t for t in captured[0]))
check("connection menu has import-as-new-table", any("as a new table" in t for t in captured[1]))
# 3.87.0: designer menu entries
captured.clear()
p.tree.itemAt = lambda pos, _it=[tbl, ci]: _it.pop(0)
p._tree_menu(QPoint(1, 1)); p._tree_menu(QPoint(1, 1))
check("table menu has design / edit table", any("design / edit table" in t for t in captured[0]))
check("connection menu has new table (designer)", any("new table (designer)" in t for t in captured[1]))

# new-connection dialog shows SSH tunnel fields
seen = []
def fake_exec(self):
    from PyQt5.QtWidgets import QLabel
    seen.extend(l.text() for l in self.findChildren(QLabel))
    return 0
QDialog.exec_ = fake_exec
p._add()
check("new-connection dialog has SSH tunnel host/user/port/key rows",
      all(any(k in t for t in seen) for k in ("SSH tunnel host", "SSH user", "SSH port", "SSH key")))
check("dialog has SSL/TLS checkbox, CA row and the honest no-CA note",
      any("CA file" in t for t in seen) and any("NOT verified" in t for t in seen))
def cfg_of(dlg):
    # drive the real cfg() closure: find the checkbox and CA field via the form
    from PyQt5.QtWidgets import QCheckBox, QLineEdit
    cb = [c for c in dlg.findChildren(QCheckBox) if "SSL" in c.text()][0]
    cb.setChecked(True)
    les = dlg.findChildren(QLineEdit)
    les[-1].setText("/tmp/ca.pem")
fake_exec2 = None
QDialog.exec_ = lambda self: (cfg_of(self), 1)[1]
saved = []
orig_save = D.save_conns
D.save_conns = lambda rows: saved.append(rows) or orig_save(rows)
p._add()
D.save_conns = orig_save
row = [r for r in saved[0] if r["name"] not in ("A", "B")][-1]
check("cfg() persists ssl and ssl_ca", row["ssl"] == "1" and row["ssl_ca"] == "/tmp/ca.pem")
print()
if FAIL:
    print("FAILURES:", FAIL); sys.exit(1)
print("ALL CHECKS PASSED")
