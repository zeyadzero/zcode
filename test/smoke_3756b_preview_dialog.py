#!/usr/bin/env python3
"""3.75.6b: the migration preview dialog itself.

dbmigrate.preview_migration shows the exact statements and runs them only when the operator
presses «تطبيق | apply». The dialog is normally opened with exec_(), a nested event loop a test
cannot inspect, so here exec_ is replaced with show(): the same dialog, the same buttons, no loop.
This is the only place the real dialog is driven; smoke_3756 replaces the preview with an
immediate apply and checks what lands in the database.
"""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
if not os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtWidgets import QApplication, QDialog, QPlainTextEdit, QPushButton  # noqa: E402
app = QApplication([])

from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbmigrate  # noqa: E402

FAIL = []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra and not cond else ""))
    if not cond:
        FAIL.append(name)


# show() instead of the modal loop: the dialog is built exactly as in production
QDialog.exec_ = lambda self: (self.show(), QApplication.processEvents(), None)[2]

tmp = tempfile.mkdtemp()
b = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()
b.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, email TEXT)")


def indexes(name="ix_t_email"):
    cols, rows, err = b.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='%s'" % name)
    return [r[0] for r in rows]


def open_dialog(sql):
    before = [w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog)]
    dbmigrate.preview_migration(b, [sql], None, "test preview")
    app.processEvents()
    now = [w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible() and w not in before]
    return now[0] if now else None


d = open_dialog("CREATE INDEX ix_t_email ON t (email)")
check("the preview dialog is on screen", d is not None)
if d is not None:
    check("it carries its title", "test preview" in d.windowTitle(), d.windowTitle())
    te = d.findChildren(QPlainTextEdit)
    check("the exact SQL is shown, statement terminator included",
          bool(te) and "CREATE INDEX ix_t_email ON t (email);" in te[0].toPlainText(),
          te[0].toPlainText() if te else "no text box")
    check("the text is read-only", bool(te) and te[0].isReadOnly())
    texts = {x.text() for x in d.findChildren(QPushButton)}
    check("apply, cancel and copy are all there",
          any("تطبيق" in t for t in texts) and any("إلغاء" in t for t in texts) and any("نسخ" in t for t in texts),
          str(sorted(texts)))
    check("nothing ran before apply", indexes() == [], str(indexes()))
    apply_b = [x for x in d.findChildren(QPushButton) if "تطبيق" in x.text()][0]
    apply_b.click()
    app.processEvents()
    check("apply ran the statement", indexes() == ["ix_t_email"], str(indexes()))
    check("the dialog closed itself after a successful apply", not d.isVisible())
    d.close()

# cancel path: the statement must not run
d2 = open_dialog("CREATE INDEX ix_t_email2 ON t (email)")
check("a second preview opens", d2 is not None)
if d2 is not None:
    cancel_b = [x for x in d2.findChildren(QPushButton) if "إلغاء" in x.text()][0]
    cancel_b.click()
    app.processEvents()
    check("cancel runs nothing", indexes("ix_t_email2") == [], str(indexes("ix_t_email2")))
    check("cancel closes the dialog", not d2.isVisible())
    d2.close()

print("FAILS:", FAIL or "none")
sys.exit(1 if FAIL else 0)
