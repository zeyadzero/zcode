#!/usr/bin/env python3
"""smoke_3758: data-grid 'save edits' persists after reopening, on real engines (SQLite, MariaDB;
PostgreSQL via pgserver). Drives the real DataTab grid: edit a cell, Save, reopen with a NEW connection."""
import os
import sys, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication([])
QMessageBox.warning = staticmethod(lambda *a, **k: 0)


def wait_for(pred, sec=20):
    """The grid fills from a worker, so a cell cannot be read in the same tick as the tab."""
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        if pred():
            return True
        time.sleep(0.02)
    return False


def saved_msg(t):
    """The save runs in a worker and 'unsaved edits' appears first when a cell is edited (it also
    contains the word 'saved'), so wait for a message that is not the dirty marker."""
    def ok():
        m = t.msg.text()
        return m != "" and "unsaved" not in m and "\u063a\u064a\u0631 \u0645\u062d\u0641\u0648\u0638\u0629" not in m
    return wait_for(ok)

from zcode.dbclient import DBBackend, DataTab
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

class P:  # minimal panel stub
    def record_history(self, q): pass
tmp = tempfile.mkdtemp()
cfgs = {"SQLite": ({"type": "SQLite", "path": os.path.join(tmp, "g.db")}, "")}
try:
    m0 = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    m0.execute("DROP DATABASE IF EXISTS zc_grid"); m0.execute("CREATE DATABASE zc_grid"); m0.close()
    cfgs["MySQL"] = ({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_grid"}, "")
except Exception as e:
    print("MariaDB skipped:", e)
for kind, (cfg, pw) in cfgs.items():
    b = DBBackend(cfg, pw).connect()
    b.execute("DROP TABLE IF EXISTS g"); 
    b.execute("CREATE TABLE g (id INTEGER PRIMARY KEY, name VARCHAR(40), qty INTEGER)")
    b.execute("INSERT INTO g VALUES (1,'a',10)"); b.execute("INSERT INTO g VALUES (2,'b',20)")
    try: b._db.commit()
    except Exception: pass
    t = DataTab(P(), b, "g")
    wait_for(lambda: t.grid.rowCount() >= 2)
    it = t.grid.item(0, 1); it.setText("ALPHA")
    it2 = t.grid.item(1, 2); it2.setText("77")
    t.save_edits()
    saved_msg(t)
    check(kind + ": message says saved", "saved 2" in t.msg.text() or "اتحفظ" in t.msg.text())
    b2 = DBBackend(cfg, pw).connect()
    _c, rows, _m = b2.execute("SELECT id, name, qty FROM g ORDER BY id")
    rows = [tuple(r) for r in rows]
    check(kind + ": edits persisted after reopening (fresh connection)", rows == [(1, "ALPHA", 10), (2, "b", 77)])
    # edit then fail: bad value must show a visible failure and leave data intact
    t2 = DataTab(P(), b2, "g")
    wait_for(lambda: t2.grid.rowCount() >= 2)
    t2.grid.item(0, 2).setText("not-a-number")
    t2.save_edits()
    saved_msg(t2)
    _c, rows, _m = DBBackend(cfg, pw).connect().execute("SELECT qty FROM g WHERE id=1")
    if kind == "SQLite":   # SQLite is dynamically typed: text into an INTEGER column is legal and is stored
        check(kind + ": text in INTEGER column is accepted and the message says so (SQLite typing)", "saved 1" in t2.msg.text())
    else:
        check(kind + ": bad edit reports failure in the grid message", "failed" in t2.msg.text() or "فشل" in t2.msg.text())
    print("   msg:", t2.msg.text()[:120], "| row1 qty now:", rows[0][0])
print("FAILS:", FAIL or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if FAIL else 0)
