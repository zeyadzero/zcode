"""Rows 121 and 122, re-measured as a test instead of a session (16 Dec).

Row 121 said "run sync wrote to the other database with no confirmation" and was closed
by driving the rig by hand. Row 122 said "compare data reads real rows" and was closed
the same way. Both cited frames that are not on disk, so neither had an artifact that
repeats. This file drives the real dialog against two real PostgreSQL databases and
reads the planted rows back with psql, not through the app that just wrote them.

What it asserts, on the widget the user sees:
  122  compare data on a table with one shared row and one row on each side reports the
       planted counts and names the two differing keys.
  121  run sync asks first, the question names the RIGHT-HAND database, cancel leaves the
       right-hand database untouched, and continue is what actually creates the table.

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_121_122_compare_write_guard.py
    ZC121_MUTATION=noask xvfb-run -a python3 test/audit_121_122_compare_write_guard.py   # must go red

The mutation replaces the question with "yes" - the pre-fix behaviour, where the button
wrote straight away - so a run that cannot go red is a run that proves nothing.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_121_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode import danger                       # noqa: E402
from zcode.dbclient import DBPanel, _CompareDialog, save_conns   # noqa: E402
from backendguard import require               # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
LDB, RDB = "zc121left", "zc121right"
MUT = os.environ.get("ZC121_MUTATION", "")
print("mutation: %r" % (MUT or "none",))


def psql(db, sql):
    """Ask the server itself. Every write claim is read back here, never from the app."""
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql],
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise SystemExit("psql failed on %s: %s" % (db, p.stderr.strip()[:400]))
    return p.stdout.strip()


def has_table(db, name):
    return psql(db, "select count(*) from information_schema.tables "
                    "where table_schema='public' and table_name='%s'" % name) == "1"


# ---------------------------------------------------------------- the two databases
for db in (LDB, RDB):
    psql("postgres", "drop database if exists %s with (force)" % db)
    psql("postgres", "create database %s" % db)
psql(LDB, "create table zz_sync_probe(id int primary key, note text)")
psql(LDB, "create table zz_data_probe(id int primary key, note text)")
psql(LDB, "insert into zz_data_probe values (1,'same'),(2,'only left')")
psql(RDB, "create table zz_data_probe(id int primary key, note text)")
psql(RDB, "insert into zz_data_probe values (1,'same'),(3,'only right')")
ck(has_table(LDB, "zz_sync_probe") and not has_table(RDB, "zz_sync_probe"),
   "planted: zz_sync_probe exists only on the left", "left=1 right=%s"
   % psql(RDB, "select count(*) from information_schema.tables "
               "where table_schema='public' and table_name='zz_sync_probe'"))

# ---------------------------------------------------------------- the app's own connector
save_conns([dict(name=LDB, type="PostgreSQL", db=LDB, **PG),
            dict(name=RDB, type="PostgreSQL", db=RDB, **PG)])
panel = DBPanel()
panel._passwords[LDB] = ""
panel._passwords[RDB] = ""
bl = require(panel._fresh_backend(LDB), "PostgreSQL")
br = require(panel._fresh_backend(RDB), "PostgreSQL")
ck(bl is not None and br is not None, "both connections open through the app's connector")
if bl is None or br is None:
    raise SystemExit(2)

dlg = _CompareDialog({LDB: bl, RDB: br})
dlg.lb.setCurrentText(LDB)
dlg.rb.setCurrentText(RDB)
dlg.fill_tables()
ck(dlg.rb.currentText() == RDB, "the right-hand picker is the right-hand database",
   dlg.rb.currentText())
dlg.tb.setCurrentText("zz_data_probe")

# ---------------------------------------------------------------- row 122: compare data
dlg.do_data()
data_text = dlg.out.toPlainText()
ck(not data_text.lstrip().startswith("--"), "compare data did not fall into its error branch",
   data_text.splitlines()[0][:120] if data_text else "(empty)")
ck("only in left" in data_text and "only in right" in data_text,
   "the panel names both sides of the difference")
lines = [l for l in data_text.splitlines() if l.startswith("  ")]
ck(len(lines) == 2, "the panel lists exactly the two differing rows", "listed=%d" % len(lines))
ck(any(re.match(r"\s+2\s+only in left", l) for l in lines), "key 2 is the left-only row",
   str([l.strip() for l in lines]))
ck(any(re.match(r"\s+3\s+only in right", l) for l in lines), "key 3 is the right-only row")
m = re.search(r"(\d+) row\(s\) on the left, (\d+) on the right, (\d+) difference", data_text)
ck(bool(m), "the counts line is on screen", (m.group(0) if m else data_text[:120]))
if m:
    ck((m.group(1), m.group(2), m.group(3)) == ("2", "2", "2"),
       "the counts are the planted ones, not a guess", str(m.groups()))

# ---------------------------------------------------------------- row 121: run sync asks
dlg.do_schema()
ck("zz_sync_probe" in dlg.out.toPlainText(), "compare schema sees the table that is only on the left")
dlg.show_sync()
sync_text = dlg.out.toPlainText()
ck("zz_sync_probe" in sync_text and "CREATE TABLE" in sync_text.upper(),
   "the sync script carries the CREATE TABLE for it", sync_text.splitlines()[0][:90])

asks = []


def fake_ask(parent, title, text, note=""):
    asks.append((title, text))
    return fake_ask.answer


fake_ask.answer = False
if MUT == "noask":
    # the pre-fix code: no question, the button writes
    danger.ask = lambda *a, **k: True
else:
    danger.ask = fake_ask

dlg.run_sync()
if MUT == "noask":
    ck(False, "run sync asked before writing (mutation: it did not)")
else:
    ck(len(asks) == 1, "run sync asked exactly one question", "asked=%d" % len(asks))
    ck(bool(asks) and RDB in asks[0][1],
       "the question names the right-hand database it is about to write",
       (asks[0][1][:160] if asks else "(no question)"))
ck(not has_table(RDB, "zz_sync_probe"),
   "cancel wrote nothing: the right-hand database still has no zz_sync_probe")

fake_ask.answer = True
danger.ask = fake_ask
dlg.run_sync()
ck(len(asks) == 2, "continue asked too (the question is not a one-off)", "asked=%d" % len(asks))
ck(has_table(RDB, "zz_sync_probe"),
   "continue is what wrote: zz_sync_probe is now in the right-hand database (read with psql)")
out = dlg.out.toPlainText()
ck("statement(s) ran" in out, "the panel reported the run", out.splitlines()[0][:120])
ck(re.search(r"\b1 statement\(s\) ran, 0 failed", out) is not None,
   "1 statement ran and 0 failed, as the panel says it")

# ---------------------------------------------------------------- the run itself
ck(n >= 14, "the run really made its checks (a test that checks nothing passes on a broken tree)",
   "n=%d" % n)
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
