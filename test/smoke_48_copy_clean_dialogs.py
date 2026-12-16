"""The copy sweep, widened to the dialogs a person actually copies out of (16 Dec).

smoke_47 walks the main window's tool tabs. This walks the screens the parent named:
the save box, a query result, the tool installer, and a confirm dialog - the places where a
path, a command or a sha leaves the app on the clipboard.

Same two measurements as smoke_47: no bidi control character in any text a copy could take,
and every value round-trips through the clipboard byte for byte.

    xvfb-run -a python3 test/smoke_48_copy_clean_dialogs.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_48_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import (QApplication, QLabel, QLineEdit, QPlainTextEdit,
                             QTextEdit, QTableWidget)
from PyQt5.QtCore import Qt

app = QApplication([])

MARKS = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
fails = 0
checked = 0


def check(ok, what, got, want):
    global fails, checked
    checked += 1
    print("  %-56s %-22s %s" % (what, got, "OK" if ok else "FAIL (want %s)" % want))
    if not ok:
        fails += 1


def marked(t):
    return any(c in (t or "") for c in MARKS)


def sweep(root, name):
    """Every text a copy button could take, out of one screen."""
    inputs = [x for x in root.findChildren(QLineEdit)] + \
             [x for x in root.findChildren(QPlainTextEdit)] + \
             [x for x in root.findChildren(QTextEdit)]
    values = []
    for x in inputs:
        values.append(x.text() if hasattr(x, "text") else x.toPlainText())
    cells = []
    for tb in root.findChildren(QTableWidget):
        for r in range(min(tb.rowCount(), 40)):
            for c in range(tb.columnCount()):
                it = tb.item(r, c)
                if it is not None:
                    cells.append(it.text())
    labels = list(root.findChildren(QLabel))
    values += cells + [l.text() for l in labels]
    bad = [v for v in values if marked(v)]
    print("  [%s] %d field(s), %d cell(s), %d selectable label(s)"
          % (name, len(inputs), len(cells), len(labels)))
    check(len(values) > 0, "%s: the sweep found text to judge" % name, len(values), "> 0")
    check(not bad, "%s: nothing carries a bidi mark" % name, len(bad), 0)
    return [v for v in values if v]


def roundtrip(values, name):
    cb = QApplication.clipboard()
    bad = []
    for v in values:
        cb.setText(v)
        got = cb.text()
        if got != v or marked(got):
            bad.append((v[:40], got[:40]))
    check(not bad, "%s: every value copies back byte for byte" % name,
          "%d/%d" % (len(values) - len(bad), len(values)), "all")
    for a, b in bad[:3]:
        print("     %r -> %r" % (a, b))
    return len(values)


# ---------------------------------------------------------------- the save box
from zcode.savefeedback import saved          # noqa: E402
tmp = os.path.join(os.environ["HOME"], "zc48-report-نتيجة.csv")
open(tmp, "w", encoding="utf-8").write("a,b\n")
saved(None, tmp, what="snapshot saved | حُفظت اللقطة")
app.processEvents()
import zcode.savefeedback as SF
boxes = list(SF._OPEN)
print("  [save box] %d live box(es)" % len(boxes))
vals = []
for b in boxes:
    vals += sweep(b, "save box")
total = roundtrip(vals, "save box")

# ---------------------------------------------------------------- a confirm dialog
from zcode import confirm                     # noqa: E402
dlg = confirm.AskDialog(None, "تشغيل المزامنة | run sync",
                        "ستكتب على قاعدة <code>maria-shop2</code> — راجع <code>sync.sql</code>",
                        primary="متابعة | continue", secondary="إلغاء | cancel", danger=True)
app.processEvents()
vals = sweep(dlg, "confirm dialog")
total += roundtrip(vals, "confirm dialog")

# ---------------------------------------------------------------- a query result (SQLite, no server)
from zcode.dbclient import DBBackend, DBPanel, save_conns    # noqa: E402
db = os.path.join(os.environ["HOME"], "zc48.db")
save_conns([dict(name="zc48", type="SQLite", path=db)])
panel = DBPanel()
panel._passwords["zc48"] = ""
# the same registry the UI uses, so the tab has a live connection without a server
panel._backends["zc48"] = DBBackend(dict(name="zc48", type="SQLite", path=db), "").connect()
tab = panel.open_query("zc48", "select '/home/zeyad/.local/bin/terraform' as path, "
                               "'sha256:9f2c1a' as digest, 'نسخة عربية' as note")
panel.run_query(tab)
for _ in range(60):
    app.processEvents()
    if tab._bg is None:
        break
    import time
    time.sleep(0.05)
app.processEvents()
vals = sweep(panel, "query result")
total += roundtrip(vals, "query result")

# ---------------------------------------------------------------- the tool installer
from zcode.toolinstaller import ToolInstallerPanel   # noqa: E402
inst = ToolInstallerPanel(None)
for _ in range(10):
    app.processEvents()
vals = sweep(inst, "tool installer")
total += roundtrip(vals, "tool installer")

check(total >= 12, "the widened sweep covered the dialogs", total, ">= 12")
print("\nchecked %d measurements, %d values round-tripped" % (checked, total))
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.exit(0 if not fails else 1)
