"""Row 407: every mode of the app must reach ready, and a mode that hangs is named.

The compare2 path of the frames rig never reached zc_ready and left an empty zc_err.log, so
nothing said which mode was stuck. This test runs each mode in its own process with a wall
clock: a mode that does not print "<mode>: ready" inside the budget is a named failure, not
a hang that hides inside one rig action.

    sh /workspace/shoot-env/pg-start.sh
    xvfb-run -a python3 test/audit_407_boot_modes.py            # every mode
    xvfb-run -a python3 test/audit_407_boot_modes.py compare2    # one mode, for a diagnosis

Modes: window (the plain window), query (a query tab runs a statement), sessions (the
sessions dialog opens), compare2 (two databases compared and synced-scripted), installer
(the tool installer panel builds).
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
BUDGET = 60
MODES = ["window", "query", "sessions", "compare2", "installer"]


def child(mode):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, SRC)
    sys.path.insert(0, HERE)
    from PyQt5.QtWidgets import QApplication
    app = QApplication([])
    if mode == "window":
        import zcode.mainwindow as MW
        w = MW.MainWindow()
        w.show()
        for _ in range(40):
            app.processEvents()
        assert w.isVisible()
    elif mode == "query":
        from zcode.dbclient import DBPanel, save_conns
        PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
        save_conns([dict(name="zc407", type="PostgreSQL", db="zc407", **PG)])
        p = DBPanel()
        p._passwords["zc407"] = ""
        b = p._fresh_backend("zc407")
        assert b is not None and b.execute("select 1")[1] == [(1,)]
    elif mode == "sessions":
        from zcode import dbadminui
        from zcode.dbclient import DBPanel, save_conns
        PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
        save_conns([dict(name="zc407", type="PostgreSQL", db="zc407", **PG)])
        p = DBPanel()
        p._passwords["zc407"] = ""
        d = dbadminui.SessionsDialog(p._fresh_backend("zc407"))
        assert d.table.rowCount() >= 1
    elif mode == "compare2":
        from zcode.dbclient import DBPanel, _CompareDialog, save_conns
        PG = dict(host="127.0.0.1", port="5433", user="zcshoot")
        save_conns([dict(name="zc407", type="PostgreSQL", db="zc407", **PG),
                    dict(name="zc407b", type="PostgreSQL", db="zc407b", **PG)])
        p = DBPanel()
        p._passwords["zc407"] = p._passwords["zc407b"] = ""
        bl, br = p._fresh_backend("zc407"), p._fresh_backend("zc407b")
        d = _CompareDialog({"zc407": bl, "zc407b": br})
        d.do_schema()
        d.show_sync()
        assert d.out.toPlainText().strip()
    elif mode == "installer":
        import zcode.mainwindow as MW
        from zcode.toolinstaller import ToolInstallerPanel
        w = MW.MainWindow()
        p = ToolInstallerPanel(w)
        for _ in range(20):
            app.processEvents()
        assert p is not None
    print("%s: ready" % mode)


def seed():
    """The database modes need two databases; the test makes them, so it runs anywhere."""
    pg = ["psql", "-h", "127.0.0.1", "-p", "5433", "-U", "zcshoot", "-d", "postgres", "-tAc"]
    for db in ("zc407", "zc407b"):
        subprocess.run(pg + ["drop database if exists %s with (force)" % db], capture_output=True)
        subprocess.run(pg + ["create database %s" % db], capture_output=True)
    subprocess.run(pg[:1] + pg[1:-1] + ["-d", "zc407", "-c", "create table t(id int)"], capture_output=True)
    subprocess.run(pg[:1] + pg[1:-1] + ["-d", "zc407b", "-c", "create table t2(id int)"], capture_output=True)


def main():
    seed()
    if len(sys.argv) > 1:
        child(sys.argv[1])
        return
    bad = 0
    n = 0
    for mode in MODES:
        n += 1
        env = dict(os.environ)
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, os.path.abspath(__file__), mode],
                               capture_output=True, text=True, timeout=BUDGET, env=env)
            out = (p.stdout or "") + (p.stderr or "")
            ok = p.returncode == 0 and ("%s: ready" % mode) in out
        except subprocess.TimeoutExpired:
            out = "(no output: killed after %ds)" % BUDGET
            ok = False
        took = time.time() - t0
        print(("PASS " if ok else "FAIL ") + "%-10s %5.1fs  %s"
              % (mode, took, "" if ok else out.strip().splitlines()[-1][:150] if out.strip() else "(silent)"))
        if not ok:
            bad += 1
    print("\n%d modes, %d did not reach ready" % (n, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
