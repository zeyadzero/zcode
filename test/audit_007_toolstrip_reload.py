"""Row 7, re-measured as a test instead of a tour (19 Dec).

Row 7 ("V1 tool-strip reload for the DB page") was closed on a 10 Dec tour whose frame,
r7-reload.png, is not on disk, and that tour ran on SQLite only. This drives the same
thing on a live PostgreSQL, so the claim has an artifact that repeats:

  1. plant a row whose note is 'logo' and open that table in the data page
  2. UPDATE the row from outside the app (psql) to 'renamed-outside'
  3. the grid still shows 'logo' - the page does not watch the server by itself
  4. press the tool strip's reload button
  5. the grid now shows 'renamed-outside'

Red proof: ZC_MUTATE_7=1 makes DataTab.reload() a no-op - the state before 613c3e0, where
the button existed but the grid was never refilled - and step 5 goes red.

    sh /workspace/shoot-env/pg-start.sh
    python3 test/audit_007_toolstrip_reload.py
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication                          # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import dbclient as D                                   # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
DB = "zc007"


def psql(db, sql):
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql], capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        raise SystemExit("psql failed on %s: %s" % (db, p.stderr.strip()[:400]))
    return p.stdout.strip()


def wait_until(cond, sec=20):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def grid_has(tab, text):
    for r in range(tab.grid.rowCount()):
        for c in range(tab.grid.columnCount()):
            it = tab.grid.item(r, c)
            if it is not None and it.text() == text:
                return True
    return False


class P:
    def record_history(self, q):
        pass

    def open_query(self, *a, **k):
        raise AssertionError("the reload must not open a query tab")

    def run_query(self, *a, **k):
        pass


# ------------------------------------------------------------------ a real table to reload
psql("postgres", "drop database if exists %s with (force)" % DB)
psql("postgres", "create database %s" % DB)
psql(DB, "create table zz_reload(id int primary key, note text)")
psql(DB, "insert into zz_reload values (1,'logo')")
ck(psql(DB, "select note from zz_reload where id=1") == "logo", "planted: the row says logo")

cfg = dict(name=DB, type="PostgreSQL", db=DB, **PG)
b = D.DBBackend(cfg, "").connect()
tab = D.DataTab(P(), b, "zz_reload")
ck(wait_until(lambda: tab.grid.rowCount() == 1), "the data page shows the planted row")
ck(grid_has(tab, "logo"), "and the note it read from the server is logo")

# 2. somebody else changes the row while the page is open
psql(DB, "update zz_reload set note='renamed-outside' where id=1")
ck(psql(DB, "select note from zz_reload where id=1") == "renamed-outside",
   "changed outside the app: the server now says renamed-outside")

# 3. the page does not watch the server
app.processEvents()
time.sleep(0.3)
app.processEvents()
ck(grid_has(tab, "logo") and not grid_has(tab, "renamed-outside"),
   "the grid still shows the old value - it does not poll the server")

# 4. press the tool strip's own reload button
tab.reload_b.click()
ck(wait_until(lambda: grid_has(tab, "renamed-outside")),
   "after the tool-strip reload the grid shows the server's value")
ck(not grid_has(tab, "logo"), "and the stale value is gone")

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
