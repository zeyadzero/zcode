#!/usr/bin/env python3
"""smoke_3952: driving the REAL tree-menu actions (row 162).

The rig used to hang whenever it went through the context menu, because
_tree_menu ended in QMenu.exec_() and waited for a click nobody makes. The menu
is now built by _build_tree_menu() and shown separately, so a rig can build it,
find the real QAction and trigger it. This drives two server actions that way
and checks the dialogs they open, without ever opening the menu itself.
"""
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond, detail=""):
    print(("ok  " if cond else "FAIL") + " " + name + ((" :: " + detail) if (detail and not cond) else ""))
    if not cond:
        FAIL.append(name)


from PyQt5.QtWidgets import (QApplication, QDialog, QTreeWidgetItem, QMessageBox,  # noqa: E402
                             QTableWidget)
from PyQt5.QtCore import Qt  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.dbclient import DBPanel  # noqa: E402
from zcode.dbclient import DBBackend  # noqa: E402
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


tmp = tempfile.mkdtemp()
b = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()
b._db.executescript("CREATE TABLE t (id INTEGER PRIMARY KEY, code TEXT);"
                    "INSERT INTO t (code) VALUES ('a');")

panel = DBPanel()
panel._backends = {"c1": b}
item = QTreeWidgetItem(panel.tree)
item.setData(0, Qt.UserRole, {"name": "c1", "type": "SQLite"})

opened = []
seen_warnings = []


def fake_exec(self):
    opened.append(self)
    return 0


def fake_warn(parent, title, text, *a, **k):
    seen_warnings.append((title, text))
    return QMessageBox.Ok


real_exec, real_warn = QDialog.exec_, QMessageBox.warning
QDialog.exec_ = fake_exec
QMessageBox.warning = staticmethod(fake_warn)
try:
    # building the menu must not block: no exec_ here at all
    menu = panel._build_tree_menu(item)
    acts = [a.text() for a in menu.actions() if a.text()]
    check("the menu builds without being shown", menu is not None and len(acts) >= 5,
          "%d actions" % len(acts))
    check("the menu carries the server actions",
          any("server status" in t for t in acts) and any("slow queries" in t for t in acts),
          str(acts)[:300])

    def trigger(fragment):
        for a in menu.actions():
            if fragment in a.text():
                a.trigger()
                app.processEvents()
                return True
        return False

    check("server status action was found and triggered", trigger("server status"))
    check("it opened a real dialog", len(opened) == 1, "%d dialogs" % len(opened))
    if opened:
        d = opened[0]
        tbl = d.findChild(QTableWidget)
        rows = tbl.rowCount() if tbl is not None else -1
        check("the dialog came from the server, with rows", rows > 0, "rows=%s" % rows)
        check("the dialog names the connection",
              "c1" in (d.windowTitle() or ""), d.windowTitle() or "")
    n_before = len(opened)
    check("slow queries action was found and triggered", trigger("slow queries"))
    check("the second real action ran too (dialog or an honest message)",
          len(opened) > n_before or seen_warnings, "dialogs=%d warnings=%d" % (len(opened), len(seen_warnings)))
finally:
    QDialog.exec_ = real_exec
    QMessageBox.warning = real_warn

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
