"""Rows 178 and 189, re-measured as a test instead of a session (16 Dec).

178  save a schema snapshot of a live database, plant a change, save a second one, and
     diff the two files in the panel - the diff must name what changed.
189  the same pair read with no server at all: the two snapshots are files, the backends
     are closed, and the diff still reads them (the offline path).

Both were closed by hand-driving the rig and cited frames that are not on disk.

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_178_189_snapshot_diff.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_178_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

import PyQt5.QtWidgets as QW                                     # noqa: E402
from PyQt5.QtWidgets import QApplication                         # noqa: E402

app = QApplication([])
from zcode import dbstudio as S                                   # noqa: E402
from zcode.dbclient import DBPanel, _CompareDialog, save_conns     # noqa: E402
from backendguard import require                                  # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
LDB, RDB = "zc178left", "zc178right"


def psql(db, sql):
    p = subprocess.run(["psql", "-h", PG["host"], "-p", PG["port"], "-U", PG["user"],
                        "-d", db, "-tAc", sql], capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        raise SystemExit("psql failed on %s: %s" % (db, p.stderr.strip()[:300]))
    return p.stdout.strip()


for db in (LDB, RDB):
    psql("postgres", "drop database if exists %s with (force)" % db)
    psql("postgres", "create database %s" % db)
psql(LDB, "create table zz_shared(id int primary key, note text)")
psql(RDB, "create table zz_shared(id int primary key, note text)")

save_conns([dict(name=LDB, type="PostgreSQL", db=LDB, **PG),
            dict(name=RDB, type="PostgreSQL", db=RDB, **PG)])
panel = DBPanel()
panel._passwords[LDB] = ""
panel._passwords[RDB] = ""
bl = require(panel._fresh_backend(LDB), "PostgreSQL")
br = require(panel._fresh_backend(RDB), "PostgreSQL")

dlg = _CompareDialog({LDB: bl, RDB: br})
dlg.lb.setCurrentText(LDB)
dlg.rb.setCurrentText(RDB)

names = ["zc178A", "zc178B"]
_pick = {"i": 0}
QW.QInputDialog.getText = staticmethod(
    lambda *a, **k: (names[_pick["i"]], True))

# ---------------------------------------------------------------- 178: snapshot A of the left
dlg.save_snapshot()
_pick["i"] = 1
out_a = dlg.out.toPlainText()
path_a = os.path.join(S.SNAP_DIR, "zc178A.json")
ck("snapshot saved" in out_a, "the panel said the snapshot was saved", out_a.strip()[:120])
ck(os.path.exists(path_a), "the file is on disk, not just named", path_a)
snap_a = json.load(open(path_a, encoding="utf-8"))
ck(any("zz_shared" in str(k) for k in json.dumps(snap_a).split('"')[:2000]) or "zz_shared" in json.dumps(snap_a),
   "the snapshot carries the real table")

# save_snapshot() snapshots the LEFT picker, so the change has to land there
psql(LDB, "create table zz_late(added int)")
dlg.save_snapshot()
path_b = os.path.join(S.SNAP_DIR, "zc178B.json")
ck(os.path.exists(path_b), "the second snapshot is on disk", path_b)

# ---------------------------------------------------------------- 178: diff the two files
seq = [path_a, path_b]
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (seq.pop(0), "JSON (*.json)"))
dlg.diff_files()
diff_text = dlg.out.toPlainText()
ck("zc178A.json" in diff_text and "zc178B.json" in diff_text,
   "the diff names both files it compared", diff_text.splitlines()[0][:140])
ck("zz_late" in diff_text, "the diff names the table that appeared between them")
ck(not diff_text.lstrip().startswith("--"), "the diff did not fall into its error branch")
live_diffs = S.diff_snapshots(S.snapshot_load(path_a), S.snapshot_load(path_b))
ck(len(live_diffs) >= 1 and any("zz_late" in str(d) for d in live_diffs),
   "the diff's own count is not zero and carries zz_late", "diffs=%d" % len(live_diffs))

# ---------------------------------------------------------------- 189: the same pair, offline
try:
    bl.close()
except Exception:
    pass
try:
    br.close()
except Exception:
    pass
offline = S.diff_snapshots(S.snapshot_load(path_a), S.snapshot_load(path_b))
ck(offline == live_diffs, "with both servers closed the same two files give the same diff",
   "offline=%d live=%d" % (len(offline), len(live_diffs)))
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (path_a, "JSON (*.json)"))
seq2 = [path_a, path_b]
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (seq2.pop(0), "JSON (*.json)"))
dlg.diff_files()
ck("zz_late" in dlg.out.toPlainText(),
   "the panel's diff button still works with no connection open")

ck(n >= 10, "the run really made its checks (a test that checks nothing passes on a broken tree)",
   "n=%d" % n)
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
