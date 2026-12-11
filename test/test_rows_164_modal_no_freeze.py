"""Row 164 -- a modal from the Database Studio menu waits; it does not freeze Z Code.

The row's finding was that the 2.4 s the driver spent in show_server_status / show_slow_queries /
show_definition / open_compare was the modal waiting for a click, not the app freezing. That is a
property of the event loop, so this measures it directly: a 50 ms QTimer runs on the main window
while each modal is up, and a second timer closes the modal after 1.2 s. If the loop were blocked
the tick count would be 0.

Red is proved by injection, because there is no defect to revert: the same run with the dialog's
exec_ replaced by a blocking sleep reports 0 ticks and fails the same check.

Run: xvfb-run -a python3 test/test_rows_164_modal_no_freeze.py
"""
import os
import sys
import time
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QTimer  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbclient  # noqa: E402
from zcode import i18n  # noqa: E402

i18n._CURRENT = "ar"

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def ticks_during(call, close_after_ms=1200, inject_freeze=False):
    """Run call() on the main thread while a timer counts event-loop turns."""
    ticks = {"n": 0}
    tick = QTimer()
    tick.setInterval(50)
    tick.timeout.connect(lambda: ticks.__setitem__("n", ticks["n"] + 1))
    tick.start()

    def close_modal():
        w = QApplication.activeModalWidget() or QApplication.activeWindow()
        if w is not None:
            try:
                w.reject()
            except Exception:
                w.close()

    QTimer.singleShot(close_after_ms, close_modal)
    real_exec = {}

    def freeze_exec(self):
        time.sleep(close_after_ms / 1000.0)   # the injected freeze: no event loop at all
        return 0

    if inject_freeze:
        for cls in (dbclient._TableDialog, dbclient._SqlTextDialog, dbclient._CompareDialog):
            real_exec[cls] = cls.exec_
            cls.exec_ = freeze_exec
    t0 = time.time()
    call()
    took = time.time() - t0
    tick.stop()
    for cls, fn in real_exec.items():
        cls.exec_ = fn
    return ticks["n"], took


d = tempfile.mkdtemp(prefix="r164-")
db = os.path.join(d, "crash_test.db")
import sqlite3  # noqa: E402
con = sqlite3.connect(db)
con.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)")
con.execute("INSERT INTO t (name) VALUES ('a')")
con.commit()
con.close()

panel = dbclient.DBPanel(None)
panel.resize(1200, 760)
panel.show()
app.processEvents()
conn_name = "crash_test.db"
b1 = dbclient.DBBackend({"type": "SQLite", "path": db}, "").connect()
panel._backends[conn_name] = b1
b2 = dbclient.DBBackend({"type": "SQLite", "path": db}, "").connect()
panel._backends["second.db"] = b2
print("   backends:", list(panel._backends.keys()))

for label, fn in (("server status", lambda: panel.show_server_status(conn_name)),
                  ("slow queries", lambda: panel.show_slow_queries(conn_name)),
                  ("definition", lambda: panel.show_definition(conn_name, "table", "t", {"table": "t"})),
                  ("compare", lambda: panel.open_compare())):
    n, took = ticks_during(fn)
    check("164 %s: the event loop kept running while the modal was up" % label, n >= 10, True,
          "(ticks=%d, %.1fs)" % (n, took))
    app.processEvents()

n_frozen, _ = ticks_during(lambda: panel.show_server_status(conn_name), inject_freeze=True)
print("   injected freeze: ticks=%d" % n_frozen)
check("164 and the same measurement reports a freeze when there is one", n_frozen, 0)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
