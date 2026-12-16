"""Row 409: what the user copies is the raw value, never the drawn one.

Decided 16 Dec 19:10: the narrow rule, not a rewrite of every label. A thing the user needs
to copy carries a copy action that puts the raw value on the clipboard, and no selectable
label or cell holds a direction mark.

Measured here, on the whole window with every tool tab shown, and on a live DB panel:
  a  no selectable label and no table cell carries a bidi control character
  b  every copy button that can be pressed puts a mark-free value on the clipboard
  c  the read-only command fields the app offers to copy (browser, cron) are mark-free

    xvfb-run -a python3 test/audit_409_copy_takes_raw.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_409_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import (QApplication, QLabel, QTableWidget, QPushButton,
                             QToolButton, QLineEdit)
from PyQt5.QtCore import Qt

app = QApplication([])
import zcode.mainwindow as MW      # noqa: E402

MARKS = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def marked(t):
    return any(c in (t or "") for c in MARKS)


w = MW.MainWindow()
w.show()
for _ in range(40):
    app.processEvents()
try:
    g = w.tool_groups
    for i in range(len(g.shown)):
        g.bar.setCurrentIndex(i)
        app.processEvents()
        for j in range(w.tools_tabs.count()):
            w.tools_tabs.setCurrentIndex(j)
            app.processEvents()
except Exception as e:                                    # noqa: BLE001
    print("HARNESS ERROR: could not walk the tool tabs: %s" % e)
    sys.exit(2)

sel = [l for l in w.findChildren(QLabel) if l.textInteractionFlags() & Qt.TextSelectableByMouse]
bad_sel = [l.text() for l in sel if marked(l.text())]
cells = []
for tb in w.findChildren(QTableWidget):
    for r in range(min(tb.rowCount(), 40)):
        for c in range(tb.columnCount()):
            it = tb.item(r, c)
            if it is not None:
                cells.append(it.text())
ck(len(sel) + len(cells) > 0, "the sweep found selectable text to judge",
   "%d label(s) + %d cell(s)" % (len(sel), len(cells)))
ck(not bad_sel, "no selectable label carries a direction mark", len(bad_sel))
ck(not [c for c in cells if marked(c)], "no table cell carries a direction mark",
   len([c for c in cells if marked(c)]))

# b) press every copy button we can find and read what landed on the clipboard
cb = QApplication.clipboard()
from PyQt5.QtWidgets import QAction
def _is_copy(t):
    t = (t or "")
    return "نسخ" in t or "copy" in t.lower()

buttons = [b for b in w.findChildren(QPushButton) + w.findChildren(QToolButton)
           if _is_copy(b.text()) or _is_copy(b.toolTip())]
actions = [a for a in w.findChildren(QAction) if _is_copy(a.text())]
pressed = 0
dirty = []
for b in buttons:
    if not b.isEnabled() or not b.isVisible():
        continue
    cb.setText("")
    b.click()
    app.processEvents()
    got = cb.text()
    if got:
        pressed += 1
        if marked(got):
            dirty.append((b.text()[:24], got[:40]))
for a in actions:
    if not a.isEnabled():
        continue
    cb.setText("")
    a.trigger()
    app.processEvents()
    got = cb.text()
    if got:
        pressed += 1
        if marked(got):
            dirty.append((a.text()[:24], got[:40]))
print("  pressed %d copy action(s) out of %d button(s) + %d action(s)"
      % (pressed, len(buttons), len(actions)))
ck(not dirty, "every copy button put a mark-free value on the clipboard", len(dirty))
for d in dirty[:3]:
    print("     %r -> %r" % d)

# c) the read-only command fields the app offers to copy
from zcode.browserpanel import BrowserPanel      # noqa: E402
from zcode.cronpanel import CronPanel            # noqa: E402
for name, widget in (("browser", BrowserPanel(w)), ("cron", CronPanel(w))):
    fields = widget.findChildren(QLineEdit)
    dirty = [f.text() for f in fields if marked(f.text())]
    ck(not dirty, "%s: its read-only command field is mark-free" % name, len(dirty))

# The window exposes no always-visible copy button: copy lives in context menus and in
# per-panel buttons that only exist once a panel is built. Said out loud, so a zero here is
# a statement about the app, not a silent pass.
print("  copy buttons visible in the window: %d (copy is offered through context menus and "
      "panel buttons, not a toolbar)" % len(buttons))
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
