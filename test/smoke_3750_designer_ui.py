#!/usr/bin/env python3
"""smoke_3750: table designer in the REAL UI (3.87.0): NewTableDialog creates a
two-table PK/FK schema on a real SQLite connection through the dialog widgets,
EditTableDialog adds a column, creates a UNIQUE index and drops it, renames the
table - everything against the real backend."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
# 19 Dec 14:18: zcode.confirm answers every dialog "no" by itself under the offscreen
# platform (its own rule, printed on stderr), and that runs BEFORE any exec_() stub, so the
# QDialog.exec_ patch below never decided anything. The migration preview then said no and
# three checks failed on a change the operator never refused. ZCODE_DIALOG_ANSWER=yes is the
# app's own hook for exactly this, and it is what the offscreen run has to use.
os.environ.setdefault("ZCODE_DIALOG_ANSWER", "yes")
# the migration preview has its own non-interactive switch (dbmigrate.py:367); the
# dialog it draws is a plain QDialog, not a confirm, so the exec_ stub is not enough.
os.environ.setdefault("ZCODE_MIGRATE_PREVIEW", "off")
from PyQt5.QtWidgets import QApplication, QMessageBox, QInputDialog
# the migration preview is a modal dialog and nobody can answer it under the
# offscreen platform, so the test hung at exec_() instead of failing. Accept it.
from PyQt5.QtWidgets import QDialog as _QDialog
_QDialog.exec_ = lambda self: _QDialog.Accepted
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.dbclient import DBBackend
from zcode import dbstudio as S
from zcode.dbtabledesign import NewTableDialog, EditTableDialog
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


b = DBBackend({"type": "SQLite", "path": os.path.join(home, "x.db")}).connect()

# --- new table dialog: authors ---
d = NewTableDialog(b)
d.tname.setText("authors")
# 3 default rows exist; fill them
names = ["id", "name", "born"]
types = ["INTEGER", "TEXT", "INTEGER"]
for r in range(3):
    d.cols.item(r, 1).setText(names[r])
    d.cols.cellWidget(r, 2).setCurrentText(types[r])
d.cols.item(0, 0).setCheckState(Qt.Checked)          # PK on id
d.cols.item(0, 3).setCheckState(Qt.Checked)          # NOT NULL
d._create()
check("NewTableDialog created authors", d.created and d.created[0] == "authors" and "authors" in b.list_tables())

# books with an FK to authors through the dialog
d2 = NewTableDialog(b)
d2.tname.setText("books")
for r, (n, t) in enumerate([("id", "INTEGER"), ("title", "TEXT"), ("author_id", "INTEGER")]):
    d2.cols.item(r, 1).setText(n)
    d2.cols.cellWidget(r, 2).setCurrentText(t)
d2.cols.item(0, 0).setCheckState(Qt.Checked)
d2._add_fk()
d2.fks.item(0, 0).setText("author_id")
d2.fks.item(0, 1).setText("authors")
d2.fks.item(0, 2).setText("id")
d2._create()
check("NewTableDialog created books with FK", d2.created and any(rt == "authors" for t, c, rt, rc in S.list_fks(b, "books")))

# --- edit dialog ---
e = EditTableDialog(b, "books")
check("edit dialog lists the 3 columns", e.cols.rowCount() == 3)
e.new_name.setText("pages")
e.new_type.setCurrentText("INTEGER")
e.new_default.setText("0")
e._add_col()
check("add column through the dialog", "pages" in [c[0] for c in b.list_columns("books")])
e.idx_name.setText("ux_pages")
e.idx_cols.setText("pages")
e.idx_unique.setChecked(True)
e._create_idx()
check("unique index created through the dialog", "ux_pages" in [r[0] for r in b.list_indexes("books")])
# select it in the indexes table and drop it
for r in range(e.idxs.rowCount()):
    if e.idxs.item(r, 0).text() == "ux_pages":
        e.idxs.setCurrentCell(r, 0)
e._drop_idx()
check("index dropped through the dialog", "ux_pages" not in [r[0] for r in b.list_indexes("books")])
# rename
QInputDialog.getText = staticmethod(lambda *a, **k: ("volumes", True))
e._rename()
check("table renamed through the dialog", e.table == "volumes" and "volumes" in b.list_tables())
# drop a column with confirm = Yes
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
for r in range(e.cols.rowCount()):
    if e.cols.item(r, 0).text() == "pages":
        e.cols.setCurrentCell(r, 0)
e._drop_col()
check("drop column through the dialog", "pages" not in [c[0] for c in b.list_columns("volumes")])
print()
if FAIL: print("FAILURES:", FAIL); sys.exit(1)
print("ALL CHECKS PASSED")
