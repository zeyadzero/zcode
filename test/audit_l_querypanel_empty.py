"""Row 252: the right pane says what it is waiting for when no query tab is open.

Driven through the app's own path: the panel loads a real SQLite connection from the
saved list, a query tab is opened by open_query() exactly as the tree opens it, and the
empty state is read from the widget that is actually on screen.

    python3 test/audit_l_querypanel_empty.py
    QPANEL_MUTATION=old python3 test/audit_l_querypanel_empty.py   # must go red
"""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_qp_k_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import i18n                          # noqa: E402
from zcode.dbclient import DBPanel, save_conns   # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def plain(text):
    """The label's own words with the bidi marks Qt inserts around Latin runs removed."""
    return "".join(ch for ch in text if ch not in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e")


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


# the string r139 actually showed: a newline inside the pair, so the pick keeps both
os.environ.setdefault("QPANEL_MUTATION_TEXT",
                      "مفيش تاب استعلام مفتوح | no query tab is open\n"
                      "افتح تاب من الشجرة: دوس مرتين على اتصال أو على جدول، أو افتح ملف .db | "
                      "open one from the tree: double-click a connection or a table, or open a .db file")

db = os.path.join(os.environ["HOME"], "empty_state.db")
con = sqlite3.connect(db)
con.execute("create table orders (id integer primary key, code text)")
con.execute("insert into orders (code) values ('ORD-1')")
con.commit()
con.close()
save_conns([{"name": "empty_state.db", "dbtype": "sqlite", "path": db}])

p = DBPanel()
p.resize(780, 720)
p.show()
i18n.apply_language(p, "ar")
pump(0.6)

lab = p.empty_state
print("mutation: %r" % (os.environ.get("QPANEL_MUTATION", "none"),))
print("empty state: visible=%s text=%r tabs=%d"
      % (lab.isVisible(), lab.text()[:60], p.tabs.count()))

ck(p.tabs.count() == 0, "no query tab is open at the start", "tabs=%d" % p.tabs.count())
ck(lab.isVisible(), "the pane shows its empty state while nothing is open")
ck(len(plain(lab.text()).strip()) > 20, "the empty state says something, not a blank label",
   "%d chars" % len(plain(lab.text()).strip()))
ck("مفيش تاب" in lab.text() and "no query tab" not in plain(lab.text()),
   "in Arabic it reads Arabic only, the way the tabs above it do",
   plain(lab.text()).split("\n")[0][:40])
i18n.apply_language(p, "en")
pump(0.4)
en_text = plain(p.empty_state.text())
print("english mode: %r" % en_text[:60])
ck("no query tab is open" in en_text and "مفيش" not in en_text,
   "in English it reads English only")
i18n.apply_language(p, "ar")
pump(0.4)
lab = p.empty_state
ck("الشجرة" in lab.text() and ".db" in plain(lab.text()),
   "it names where to go: the tree, or a .db file")

# the real path: the panel opens a query tab on the connection it loaded from the list
p.open_query("empty_state.db", "select count(*) from orders;")
pump(0.8)
print("after open_query: visible=%s tabs=%d" % (lab.isVisible(), p.tabs.count()))
ck(p.tabs.count() == 1, "opening a query really adds a tab", "tabs=%d" % p.tabs.count())
ck(not lab.isVisible(), "the empty state steps aside once a query tab exists")

p.tabs.removeTab(0)
pump(0.4)
print("after close: visible=%s tabs=%d" % (lab.isVisible(), p.tabs.count()))
ck(p.tabs.count() == 0, "closing the last tab leaves the strip empty")
ck(lab.isVisible(), "the empty state comes back when the last tab closes")
p.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
