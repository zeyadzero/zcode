"""Row 363: the data studio query-tab toolbar must fit the pane it is in.

The row (Run, cancel, format, snippets, Explain, save query, export) asks for 801 px of
button width. The query tab is the right pane of the studio's splitter: it gets the pane
width minus the schema side, and it never reaches 801 px at any pane width the app can be
put in (measured: 666 px at a 1200 px pane). So the row has to wrap or collapse; it must
not run past the tab's right edge and it must not squeeze a label below its own text.

Measured on this build before the fix (pane 900, tab 366): 5 of the 7 buttons sat past the
tab's right edge and the row carried a horizontal scrollbar.

    python3 test/audit_querybar_width.py
    QBAR_MUTATION=old python3 test/audit_querybar_width.py   # the same run, on the old row
"""
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_qbar_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QPoint, QRect                 # noqa: E402
from PyQt5.QtWidgets import QApplication, QPushButton, QToolButton   # noqa: E402

app = QApplication([])
from zcode.dbclient import save_conns                  # noqa: E402
from zcode.datapanel import DataTabsPanel              # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


db = os.path.join(os.environ["HOME"], "t.db")
con = sqlite3.connect(db)
con.execute("create table orders(id integer primary key, name text)")
con.commit()
con.close()
save_conns([{"name": "t", "kind": "SQLite", "path": db}])

panel = DataTabsPanel()
panel.resize(1200, 700)
panel.show()
app.processEvents()
tab = panel.client.open_query("t", "select * from orders")
app.processEvents()


def toolbar():
    """Every button in the query tab's action row, whatever line it wrapped onto.

    Before row 359 the row was a single line and taking the widest line was enough. The row
    now wraps, so the measurement has to follow the row itself (tab.actions_bar) instead of
    guessing from the y coordinate - otherwise a wrapped row would look like two short rows
    and the test would stop seeing the buttons it exists to watch.
    """
    bar = getattr(tab, "actions_bar", None)
    if bar is not None:
        found = bar.findChildren(QPushButton) + bar.findChildren(QToolButton)
    else:
        lines = {}
        for w in tab.findChildren(QPushButton) + tab.findChildren(QToolButton):
            if not w.isVisible():
                continue
            r = QRect(w.mapTo(tab, QPoint(0, 0)), w.size())
            lines.setdefault(r.top(), []).append((w, r))
        if not lines:
            return []
        found = [w for w, r in max(lines.values(), key=len)]
    out = []
    for w in found:
        if not w.isVisible():
            continue
        out.append((w, QRect(w.mapTo(tab, QPoint(0, 0)), w.size())))
    return sorted(out, key=lambda t: (t[1].top(), t[1].left()))


def label(w):
    return w.text().replace("\n", " ")[:24] or w.objectName() or "?"


first = toolbar()
ck(len(first) >= 6, "the query tab has a toolbar row", "%d buttons" % len(first))
_lines = {}
for _w, _r in first:
    _lines.setdefault(_r.top(), []).append(_r)
_widest = max([max(r.right() for r in v) - min(r.left() for r in v) for v in _lines.values()] or [0])
ck(_widest <= tab.width(), "the widest line of the row fits the tab (%d px of %d)"
   % (_widest, tab.width()), "%d line(s)" % len(_lines))

for width in (1200, 1100, 1000, 900, 800, 700, 600, 500, 430, 400, 360):
    panel.resize(width, 700)
    app.processEvents()
    items = toolbar()
    past = [label(w) for w, r in items if r.right() > tab.width()]
    squeezed = [(label(w), w.width(), w.sizeHint().width())
                for w, r in items if w.width() + 1 < w.sizeHint().width()]
    hits = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            iv = items[i][1].intersected(items[j][1])
            if iv.width() > 1 and iv.height() > 1:
                hits.append((label(items[i][0]), label(items[j][0])))
    ck(not past, "pane %d: every toolbar button is inside the tab (%d px)" % (width, tab.width()),
       "past the edge: %s" % ", ".join(past[:4]) if past else "")
    ck(not hits, "pane %d: no two buttons overlap" % width,
       "overlapping: %s" % hits[:2] if hits else "")
    ck(not squeezed, "pane %d: no label squeezed below its own text" % width,
       "squeezed: %s" % squeezed[:2] if squeezed else "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
