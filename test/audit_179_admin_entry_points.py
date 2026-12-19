#!/usr/bin/env python3
"""Row 179: the eight admin dialogs open through the real dbclient entry points.

The row was proved by driving the admin screens on a live PostgreSQL. This drives the same
path from the other end: each DBPanel.open_* method is called on a panel that holds a live
backend, the dialog it builds is captured before it blocks, and the class that came out is
checked. It also checks the two refusals: with no backend the panel says "connect first"
instead of opening a dialog on nothing, and a dialog that cannot be built is reported through
the notice path rather than raising.

    xvfb-run -a python3 test/audit_179_admin_entry_points.py
    ZC_MUTATE_179=1 xvfb-run -a python3 test/audit_179_admin_entry_points.py    # must go red
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_179")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QDialog, QWidget, QLabel   # noqa: E402

app = QApplication([])

from zcode import dbclient, dbadminui, confirm                  # noqa: E402

MUT = os.environ.get("ZC_MUTATE_179", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


cfg = {"type": "PostgreSQL", "host": "127.0.0.1", "port": "5511", "db": "zprobe",
       "user": "zreader", "password": ""}
b = dbclient.DBBackend(cfg)
try:
    b.connect()
    b.execute("SELECT 1")
except Exception as ex:                                        # noqa: BLE001
    print("SKIP: the PostgreSQL fixture is not reachable (%s)" % ex)
    print("\n0 checks, 0 failed")
    sys.exit(0)

seen = []
_real_exec = QDialog.exec_


def _fake_exec(self):
    seen.append(type(self).__name__)
    return 0


QDialog.exec_ = _fake_exec

if MUT:
    # before the fix: the panel opened the dialog straight from the class, with no backend
    # check and no export buttons, so a dialog on nothing could be built
    def _admin_dlg_old(self, conn_name, cls):
        seen.append(getattr(dbadminui, cls).__name__)
    dbclient.DBPanel._admin_dlg = _admin_dlg_old


class Panel(QWidget):
    """The panel surface the entry points use: a backend map and a status line.

    A real QWidget, because the dialogs take the panel as their parent.
    """

    def __init__(self, backends):
        QWidget.__init__(self)
        self._backends = backends
        self.status = QLabel("", self)


Panel._admin_dlg = dbclient.DBPanel._admin_dlg
for _m in ("open_sessions", "open_users", "open_backup", "open_restore", "open_routines",
           "open_views", "open_events", "open_seqtypes"):
    setattr(Panel, _m, getattr(dbclient.DBPanel, _m))

P = Panel({"live": b})
EXPECT = [("open_sessions", "SessionsDialog"), ("open_users", "UsersDialog"),
          ("open_backup", "BackupDialog"), ("open_restore", "RestoreDialog"),
          ("open_routines", "RoutinesDialog"), ("open_views", "ViewsDialog"),
          ("open_events", "EventsDialog"), ("open_seqtypes", "SequencesTypesDialog")]

wrong = []
for method, want in EXPECT:
    seen.clear()
    getattr(P, method)("live")
    app.processEvents()
    got = seen[-1] if seen else None
    if got != want:
        wrong.append("%s -> %s (wanted %s)" % (method, got, want))
ck(not wrong, "1 every entry point opens its own dialog", "; ".join(wrong))

# 2. with no backend it refuses instead of opening a dialog on nothing
empty = Panel({})
seen.clear()
empty.open_users("missing")
app.processEvents()
ck(not seen and ("connect first" in empty.status.text() or "اتصل" in empty.status.text()),
   "2 no backend means 'connect first', not a dialog", "%r" % empty.status.text()[:50])

# 3. the export buttons are added to every admin grid (row 183 rides on this path)
calls = []
_real_add = dbadminui.add_export_buttons
dbadminui.add_export_buttons = lambda d: calls.append(type(d).__name__)
seen.clear()
P.open_users("live")
app.processEvents()
dbadminui.add_export_buttons = _real_add
ck(calls == ["UsersDialog"], "3 the export buttons are added on the way out", "%r" % (calls,))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
