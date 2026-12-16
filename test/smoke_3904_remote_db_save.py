#!/usr/bin/env python3
"""smoke_3904 (3.90.4): (1) SSH file browser actions; (2) Ctrl+S inside database tabs and
statement-by-statement commit, on SQLite + MariaDB + PostgreSQL. bash /tmp/srv/start.sh first.
The SSH side uses a stand-in `ssh` on PATH that runs the remote command in a local sh (no sshd here)."""
import os
import sys, sys, tempfile, time, stat
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
shim = tempfile.mkdtemp()
open(shim + "/docker", "w").write('#!/bin/sh\n# stand-in docker: logs argv, runs CMD here as the non-root sandbox user\necho "$*" >> \"'+shim+'/dlog\"\nfor a; do last="$a"; done\nexec sh -c "$last"\n')
os.chmod(shim + "/docker", 0o755)
open(shim + "/ssh", "w").write('#!/bin/sh\nfor a; do last="$a"; done\nexec sh -c "$last"\n')
os.chmod(shim + "/ssh", 0o755)
os.environ["PATH"] = shim + ":" + os.environ["PATH"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QMessageBox, QInputDialog, QFileDialog
app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
def pump(s=1.0):
    t = time.time()
    while time.time() - t < s: app.processEvents(); time.sleep(0.02)
def names(w): return [w.item(i).text() for i in range(w.count())]

# ---------- (1) SSH browser ----------
from zcode.remotepanel import SSHBrowser
root = tempfile.mkdtemp(); open(root + "/a.txt", "w").write("hello")
os.mkdir(root + "/sub")
b = SSHBrowser()
b.bind_form(lambda: ("tester", "example.invalid", 22, ""))
opened = []
b.open_remote.connect(lambda t, p, c: opened.append((p, c)))
b.connect_here(root); pump()
check("lists remote files", "a.txt" in names(b.list) and "sub/" in names(b.list))
for lbl in ("New file", "New folder", "Rename", "Delete", "Upload", "Download"):
    check("button visible: " + lbl, any(x.text().startswith(lbl) and not x.isHidden() for x in b.findChildren(type(b.new_btn))))
b.create_file("n.txt"); pump()
check("new file created on server", os.path.exists(root + "/n.txt"))
b.new_folder("d2"); pump()
check("new folder created on server", os.path.isdir(root + "/d2"))
for i in range(b.list.count()):
    if b.list.item(i).text() == "n.txt": b.list.setCurrentRow(i)
b.rename_selected("m.txt"); pump()
check("rename on server", os.path.exists(root + "/m.txt") and not os.path.exists(root + "/n.txt"))
src = tempfile.mkdtemp() + "/up.bin"; open(src, "wb").write(b"\x00\x01payload")
b.upload(src); pump()
check("upload on server", open(root + "/up.bin", "rb").read() == b"\x00\x01payload")
for i in range(b.list.count()):
    if b.list.item(i).text() == "up.bin": b.list.setCurrentRow(i)
dl = tempfile.mkdtemp(); b.download(dl); pump()
check("download to local", os.path.exists(dl + "/up.bin") and open(dl + "/up.bin", "rb").read() == b"\x00\x01payload")
for i in range(b.list.count()):
    if b.list.item(i).text() == "m.txt": b.list.setCurrentRow(i)
b.delete_selected(); pump()
check("delete on server", not os.path.exists(root + "/m.txt"))
for i in range(b.list.count()):
    if b.list.item(i).text() == "a.txt": b.list.setCurrentRow(i); b._open_item(b.list.item(i))
pump()
check("open file emits content", opened and opened[-1][1] == "hello")

# ---------- (1b) non-root container: lands somewhere writable, read-only gives a sentence ----------
from zcode.remotepanel import WorkspacePanel
from zcode import remotefs
wp = WorkspacePanel(); wp.kind.setCurrentIndex(1); wp.cont.setEditText("demo")
wp.connect_target(); pump(1.5)
check("container panel opens in a writable folder (not /)", wp.cwd != "/" and wp.writable is True)
check("start dir is home or /tmp", wp.cwd in (remotefs.home(wp.target), "/tmp"))
wp.browse("/"); pump(1.5)
check("/ is detected read-only for the non-root user", wp.writable is False)
wp.new_folder("sss"); pump(0.5)
txt = wp.status.text()
check("New folder in a read-only dir says so in a sentence", "read-only" in txt and "mkdir" not in txt)
check("no raw docker/mkdir text in the status line", "cannot create directory" not in txt)
wp.upload(src); pump(0.5)
check("Upload in read-only dir gives the sentence too", "read-only" in wp.status.text())
# a failing action that passes the pre-check shows path + reason, raw behind Details
wp.writable = True; wp.cwd = "/"; wp.new_folder("sss"); pump(1.5)
check("late failure: sentence with the path", "/sss" in wp.status.text() and "read-only" in wp.status.text())
check("late failure: raw output kept behind Details", "Permission denied" in wp._raw and not wp.details_btn.isHidden() and wp.details.isHidden())
wp.details_btn.setChecked(True)
check("Details toggle shows the raw error", not wp.details.isHidden() and "mkdir" in wp.details.text())

# ---------- (1c) Root / sudo toggle ----------
check("root is off after connecting", wp.root_btn.isChecked() is False and wp.target.elevated is False)
check("mode shown plainly (user)", "connected as" in wp.mode_lbl.text() and "ROOT" not in wp.mode_lbl.text())
wp.root_btn.setChecked(True); pump(1.5)
check("root on: target elevated and the warning is visible", wp.target.elevated and "ROOT" in wp.mode_lbl.text())
check("root on: docker exec carries -u 0", "-u 0" in open(shim + "/dlog").read().splitlines()[-1])
wp.root_btn.setChecked(False); pump(1.0)
check("root off again: no -u 0 and mode back to the user", not wp.target.elevated and "ROOT" not in wp.mode_lbl.text())
wp.connect_target(); pump(1.5)
check("a new connection starts with root off", wp.root_btn.isChecked() is False)
# ssh sudo: with NOPASSWD and without
for nm, body in (("sudo", "#!/bin/sh\nshift; shift; shift; exec sh -c \"$1\"\n" if False else "#!/bin/sh\n[ \"$1\" = -n ] && shift\nexec \"$@\"\n"),):
    open(shim + "/sudo", "w").write(body); os.chmod(shim + "/sudo", 0o755)
wp.kind.setCurrentIndex(0); wp.host.setText("h"); wp.user.setText("u"); wp.connect_target(); pump(1.5)
wp.root_btn.setChecked(True); pump(1.5)
check("ssh sudo -n (NOPASSWD): elevation on, warning shown", wp.target.elevated and "ROOT" in wp.mode_lbl.text())
wp.root_btn.setChecked(False); pump(1.0)
open(shim + "/sudo", "w").write("#!/bin/sh\necho 'sudo: a password is required' >&2\nexit 1\n")
wp.root_btn.setChecked(True); pump(1.5)
check("ssh sudo needing a password: one sentence, stays off", not wp.target.elevated and not wp.root_btn.isChecked()
      and "password" in wp.status.text() and "sudo: a" not in wp.status.text())
os.remove(shim + "/sudo")
wp.root_btn.setChecked(True); pump(1.5)
check("ssh without sudo at all: says so", not wp.target.elevated and "sudo" in wp.status.text())
wp.kind.setCurrentIndex(1)

import tempfile
ed = tempfile.mkdtemp(); ud = tempfile.mkdtemp(); os.chmod(ud, 0)
wp.browse(ed); pump(1.5)
check("empty dir shows (empty folder)", wp.list.count() == 1 and "empty folder" in wp.list.item(0).text())
wp.browse(ud); pump(1.5)
check("unreadable dir: sentence with path, not a silent empty list", ud in wp.status.text() and "read-only" in wp.status.text())
os.chmod(ud, 0o700)
# ---------- (2) DB saves ----------
from zcode.dbclient import DBBackend, DBPanel, DataTab, QueryTab
tmp = tempfile.mkdtemp()
cfgs = {"SQLite": ({"type": "SQLite", "path": tmp + "/s.db"}, "")}
try:
    m0 = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    m0.execute("DROP DATABASE IF EXISTS zc_s4"); m0.execute("CREATE DATABASE zc_s4"); m0.close()
    cfgs["MySQL"] = ({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "zc_s4"}, "")
except Exception as e:
    print("MariaDB skipped:", e)
pgcfg = None
try:
    import pgserver, re
    srv = pgserver.get_server(tempfile.mkdtemp())
    host = re.search(r"host=([^&]+)", srv.get_uri()).group(1)
    def pgconn():
        try:
            import psycopg2; db = psycopg2.connect(host=host, user="postgres", dbname="postgres")
        except ImportError:
            import pg8000.dbapi as pg8; db = pg8.connect(user="postgres", unix_sock=host + "/.s.PGSQL.5432", database="postgres")
        bb = DBBackend({"type": "PostgreSQL"}); bb._db = db; return bb
    pgcfg = pgconn
except Exception as e:
    print("PostgreSQL skipped:", e)
engines = {k: (lambda c=c, p=p: DBBackend(c, p).connect()) for k, (c, p) in cfgs.items()}
if pgcfg: engines["PostgreSQL"] = pgcfg
panel = DBPanel()
for kind, mk in engines.items():
    be = mk()
    be.execute("DROP TABLE IF EXISTS g"); be.execute("CREATE TABLE g (id INTEGER PRIMARY KEY, name VARCHAR(40))")
    be.execute("INSERT INTO g VALUES (1,'a')")
    panel._backends[kind] = be
    panel.open_query(kind, "INSERT INTO g VALUES (2,'b'); INSERT INTO g VALUES (3,'c'); INSERT INTO g VALUES (1,'dup'); INSERT INTO g VALUES (4,'d');")
    qt = panel.tabs.currentWidget()
    panel.run_query(qt)
    be2 = mk()
    # run_query goes to a worker, so reading the file in the same tick sees the state
    # before the script ran; wait for the run to land instead.
    _end = time.time() + 20
    ids = []
    while time.time() < _end:
        app.processEvents()
        _c, rows, _m = be2.execute("SELECT id FROM g ORDER BY id")
        ids = [r[0] for r in rows]
        if len(ids) > 1:
            break
        time.sleep(0.05)
    want = [1, 2, 3] if kind == "SQLite" else [1]   # SQLite runs statement by statement; MariaDB/PG run the script as one transaction
    check(kind + ": failing script: committed/rolled back as documented, visible to a new connection (%s)" % ids, ids == want)
    txt = " ".join(str(x) for x in (qt.__dict__.get("_sets_text", ""),))
    # connection still usable (no aborted txn)
    _c, rows, _m = be.execute("SELECT count(*) FROM g")
    check(kind + ": connection usable after the failure", rows[0][0] == len(want))
    # grid edit saved with Ctrl+S routing
    panel.open_table(kind, "g")
    dt = panel.tabs.currentWidget()
    check(kind + ": data tab opened", isinstance(dt, DataTab))
    # the grid fills from a worker, so wait for the row instead of reading it in the same tick
    _end = time.time() + 15
    while time.time() < _end and dt.grid.rowCount() < 1:
        app.processEvents()
        time.sleep(0.02)
    check(kind + ": data grid filled", dt.grid.rowCount() >= 1)
    dt.grid.item(0, 1).setText("CTRL-S")
    dt.grid.setFocus()
    from zcode.mainwindow import MainWindow
    # route exactly like MainWindow.save_current does
    class FakeWin: pass
    FakeWin._db_save_target = MainWindow._db_save_target
    panel.resize(900, 600); panel.show(); panel.activateWindow(); panel.raise_(); dt.grid.setFocus(); pump(0.3)
    t = FakeWin()._db_save_target()
    check(kind + ": Ctrl+S routing finds the data tab from the grid", t is dt)
    t.save_edits()
    # the save also runs on a worker
    _end = time.time() + 20
    got = None
    while time.time() < _end:
        app.processEvents()
        _c, rows, _m = mk().execute("SELECT name FROM g WHERE id=1")
        got = rows[0][0]
        if got == "CTRL-S":
            break
        time.sleep(0.05)
    check(kind + ": grid edit persisted (fresh connection)", got == "CTRL-S")
# query tab Ctrl+S writes the .sql
qt = QueryTab(panel, "SQLite"); qt.sql.setText("SELECT 42;")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (tmp + "/my.sql", ""))
qt.ctrl_s()
check("query tab Ctrl+S saved .sql", open(tmp + "/my.sql").read() == "SELECT 42;")
qt.sql.setText("SELECT 43;")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
qt.ctrl_s()
check("second Ctrl+S overwrites same file without asking", open(tmp + "/my.sql").read() == "SELECT 43;")

# ---------- (3) completion in the real query editor ----------
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt
sq = DBBackend({"type": "SQLite", "path": tmp + "/c.db"}, "").connect()
sq.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
sq.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total REAL)")
panel._backends["C"] = sq
panel.open_query("C"); q = panel.tabs.currentWidget()
panel.resize(900, 600); panel.show(); panel.activateWindow(); q.sql.setFocus(); pump(0.3)
q.sql.setText(""); QTest.keyClicks(q.sql, "SELECT * FROM us"); pump(0.3)
check("typing after FROM opens a popup", q.sql.isListActive())
QTest.keyClick(q.sql, Qt.Key_Tab); pump(0.2)
check("Tab accepts the table name", q.sql.text() == "SELECT * FROM users")
q.sql.setText(""); QTest.keyClicks(q.sql, "SELECT u. FROM users u"); pump(0.2)
q.sql.setCursorPosition(0, 9); QTest.keyClicks(q.sql, "n"); pump(0.3)
check("alias dot lists that table's columns", q.sql.isListActive())
QTest.keyClick(q.sql, Qt.Key_Return); pump(0.2)
print("   text:", repr(q.sql.text()))
check("Enter accepts the column", q.sql.text().startswith("SELECT u.name FROM users u"))
q.sql.setText(""); QTest.keyClicks(q.sql, "SEL"); pump(0.3)
check("keywords complete", q.sql.isListActive())
QTest.keyClick(q.sql, Qt.Key_Escape)

# ---------- (4) tree never empty ----------
from PyQt5.QtWidgets import QTreeWidgetItem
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



def wait_real_child(item, sec=15):
    """_populate_schema fills the node from a worker and starts with a '…' placeholder,
    so the child has to be waited for instead of read in the same tick."""
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        if item.childCount() >= 1 and item.child(0).text(0).strip() not in ("\u2026", "..."):
            return True
        time.sleep(0.02)
    return False


def real_node(name, cfg):
    """A connection node built the way the app builds one: add_connection sets node_group,
    which is what refresh_node needs, and save_conns lets the worker connect."""
    from zcode import dbclient as _dbc
    _dbc.save_conns([cfg])
    it = panel.tree.add_connection(cfg)
    panel._populate_schema(it, name)
    return panel.tree.connection_item(name)


# an empty database must say so instead of showing nothing
# an empty database must say so instead of showing nothing. SQLite goes
# connection -> database -> table groups -> tables, so the levels have to be opened the way a
# person opens them and the note looked for in the subtree, not in the first child.
def _subtree(root):
    out, stack = [], [root]
    while stack:
        n = stack.pop()
        for i in range(n.childCount()):
            out.append(n.child(i))
            stack.append(n.child(i))
    return out


def _open_levels(root, rounds=8):
    for _ in range(rounds):
        opened = False
        for n in _subtree(root):
            if n.childCount() == 1 and n.child(0).text(0).strip() in ("\u2026", "..."):
                d = n.data(0, Qt.UserRole) or {}
                if d.get("node_group"):
                    panel.tree.refresh_node(n)
                n.setExpanded(True)
                # wait for THIS node to fill: the root's first child is real from the start,
                # so waiting on the root returned at once and the note never had time to land
                wait_real_child(n, 5)
                opened = True
        if not opened:
            break
        app.processEvents()
    return [n.text(0) for n in _subtree(root)]


it = real_node("E", {"name": "E", "type": "SQLite", "path": tmp + "/empty.db"})
wait_real_child(it)
labels = _open_levels(it)
check("empty database shows a note, not nothing", any("(empty)" in t for t in labels))
# a level that cannot be read must show an error node, not silence: this path is a directory
notes = []
panel.tree.note.connect(lambda s: notes.append(s))
it = real_node("B", {"name": "B", "type": "SQLite", "path": tmp})
wait_real_child(it)
check("list failure shows a visible error node",
      it is not None and it.childCount() >= 1 and "\u26a0" in it.child(0).text(0))
# row 370: the app does report the failure on the status line, but its words are
# "schema error: ..." / "خطأ في المخطط: ..." - the string this test asked for never existed in
# the source, so the check failed against an app that was doing the right thing twice (the
# warning node above and this note).
check("the failure is also reported as a note, not swallowed",
      any(("schema error" in n) or ("خطأ في المخطط" in n) for n in notes))
if "MySQL" in engines:
    mm = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": ""}, "").connect()
    it = root_for("M", mm); panel._populate_schema(it, "M")
    labels = [it.child(i).text(0) for i in range(it.childCount())]
    check("MariaDB without a database lists databases to pick", any("zc_s4" in l for l in labels))
    tgt = next(it.child(i) for i in range(it.childCount()) if "zc_s4" in it.child(i).text(0))
    panel._connect_item(tgt)
    labels = [it.child(i).text(0) for i in range(it.childCount())]
    check("double-click on a database loads its tables", "g" in labels)
print("FAILS:", FAIL or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if FAIL else 0)
