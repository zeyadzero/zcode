"""Row 365: every toolbar in the studio keeps its buttons inside the pane, at every width.

One toolbar at a time is how row 359 got fixed and the table-data toolbar stayed broken: the
audit measured the query toolbar down to 700 px and never looked at the next tab. This walks
both toolbars of the studio at 1200, 900, 700, 500, 430 and 400 px and requires, for every
button: inside the tab, not overlapping another, and never narrower than its own text.

    python3 test/audit_toolbars_wide.py
    TOOLBAR_MUTATION=old python3 test/audit_toolbars_wide.py   # must go red
"""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_tbw_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QPoint, QRect                 # noqa: E402
from PyQt5.QtWidgets import QApplication, QPushButton, QToolButton   # noqa: E402

app = QApplication([])
from zcode.dbclient import DBBackend, load_conns, save_conns   # noqa: E402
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
con.execute("create table orders(id integer primary key, customer text, total real)")
con.executemany("insert into orders values (?,?,?)",
                [(1001 + i, "c%d" % i, float(i * 10)) for i in range(8)])
con.commit()
con.close()
save_conns([{"name": "orders.db", "dbtype": "sqlite", "path": db}])

panel = DataTabsPanel()
panel.resize(1200, 700)
panel.show()
app.processEvents()
cfg = [c for c in load_conns() if c.get("name") == "orders.db"][0]
panel.client._backends["orders.db"] = DBBackend(cfg, "").connect()
qtab = panel.client.open_query("orders.db", "select * from orders")
dtab = panel.client.open_table("orders.db", "orders")
for _ in range(8):
    app.processEvents()
    time.sleep(0.04)


def buttons_in(widget, host):
    out = []
    for w in widget.findChildren(QPushButton) + widget.findChildren(QToolButton):
        if not w.isVisible():
            continue
        out.append((w, QRect(w.mapTo(host, QPoint(0, 0)), w.size())))
    return out


def audit_row(name, widget, host):
    for width in (1200, 900, 700, 500, 430, 400):
        panel.resize(width, 700)
        for _ in range(3):
            app.processEvents()
        items = buttons_in(widget, host)
        if not items:
            ck(False, "%s at %d px: the row has buttons to check" % (name, width))
            continue
        past = [w.text().replace("\n", " ")[:18] for w, r in items if r.right() > host.width() or r.left() < 0]
        thin = [(w.text().replace("\n", " ")[:14], w.width(), w.sizeHint().width())
                for w, r in items if w.width() + 1 < w.sizeHint().width()]
        hits = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                iv = items[i][1].intersected(items[j][1])
                if iv.width() > 1 and iv.height() > 1:
                    hits.append((items[i][0].text()[:12], items[j][0].text()[:12]))
        ck(not past, "%s at %d px: every button inside the pane (%d px)" % (name, width, host.width()),
           "outside: %s" % past[:3] if past else "")
        ck(not thin, "%s at %d px: no button narrower than its own text" % (name, width),
           "thin: %s" % thin[:3] if thin else "")
        ck(not hits, "%s at %d px: no two buttons overlap" % (name, width),
           "overlap: %s" % hits[:2] if hits else "")


panel.client.tabs.setCurrentWidget(dtab)
app.processEvents()
# before row 365 these two rows were plain QHBoxLayouts with no widget of their own, so the
# fallback keeps the test able to see them on the old code and go red instead of crashing
audit_row("table-data toolbar", getattr(dtab, "top_row", None) or dtab, dtab)
audit_row("find / replace row", getattr(dtab, "find_row", None) or dtab, dtab)
panel.client.tabs.setCurrentWidget(qtab)
app.processEvents()
audit_row("query toolbar", qtab.actions_bar, qtab)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
