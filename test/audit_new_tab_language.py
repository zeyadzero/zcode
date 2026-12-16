"""Row 366: a tab opened after start-up speaks one language, not both.

The language pass runs once at start-up. A table-data tab opened later from the tree showed
"table: customers | الجدول: customers" on its title and "تحديث | refresh" on every button -
the raw pair, never split, because the widget was built after the pass had already run.

    python3 test/audit_new_tab_language.py
    LANG_MUTATION=old python3 test/audit_new_tab_language.py   # must go red
"""
import os
import re
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_newlang_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QPushButton   # noqa: E402

app = QApplication([])
from zcode import i18n                                    # noqa: E402
from zcode.dbclient import DBBackend, load_conns, save_conns   # noqa: E402
from zcode.datapanel import DataTabsPanel                 # noqa: E402

bad = 0
n = 0
AR = re.compile(r"[\u0600-\u06ff]")
LAT = re.compile(r"[A-Za-z]")


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def plain(t):
    return "".join(ch for ch in t if ch not in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


db = os.path.join(os.environ["HOME"], "t.db")
con = sqlite3.connect(db)
con.execute("create table customers(id integer primary key, name text)")
con.execute("insert into customers (name) values ('nour')")
con.commit()
con.close()
save_conns([{"name": "orders.db", "dbtype": "sqlite", "path": db}])

panel = DataTabsPanel()
panel.resize(1100, 700)
panel.show()
app.processEvents()
cfg = [c for c in load_conns() if c.get("name") == "orders.db"][0]
panel.client._backends["orders.db"] = DBBackend(cfg, "").connect()

i18n.apply_language(panel, "ar")
# both tabs are built AFTER the pass, which is exactly the case that was broken
dtab = panel.client.open_table("orders.db", "customers")
qtab = panel.client.open_query("orders.db", "select * from customers")
for _ in range(6):
    app.processEvents()
    time.sleep(0.04)


def row_texts(widget, with_title=True):
    out = [widget.title_lb.text()] if (with_title and hasattr(widget, "title_lb")) else []
    for b in widget.findChildren(QPushButton):
        if b.isVisible():
            out.append(b.text())
    return [plain(t) for t in out]


texts = row_texts(dtab)
ck(not [t for t in texts if " | " in t], "no raw 'EN | AR' pair left in a tab opened after start-up",
   "pairs: %s" % [t for t in texts if " | " in t][:3])
ck(AR.search(plain(dtab.title_lb.text())) is not None and "table:" not in plain(dtab.title_lb.text()),
   "the table title is Arabic only", "title=%r" % plain(dtab.title_lb.text()))
# the table name is data and stays Latin; only the words around it must be Arabic
_btns = row_texts(dtab, with_title=False)
ck(not [t for t in _btns if LAT.search(t)], "no Latin button label in Arabic mode",
   "latin: %s" % [t for t in _btns if LAT.search(t)][:3])
ck(not [t for t in row_texts(qtab) if " | " in t], "the query tab is Arabic only too",
   "pairs: %s" % [t for t in row_texts(qtab) if " | " in t][:3])

i18n.apply_language(panel, "en")
for _ in range(4):
    app.processEvents()
en = row_texts(dtab)
ck(not [t for t in en if " | " in t], "switching to English still shows one language",
   "pairs: %s" % [t for t in en if " | " in t][:3])
ck(not [t for t in row_texts(dtab, with_title=False) if AR.search(t)], "no Arabic label in English mode",
   "arabic: %s" % [t for t in row_texts(dtab, with_title=False) if AR.search(t)][:3])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
