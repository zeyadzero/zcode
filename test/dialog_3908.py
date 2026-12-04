#!/usr/bin/env python3
"""dialog_3908: drive the Data panel's own "new connection" dialog with real
clicks against real servers.

For each engine: open the dialog from the panel, fill the fields the way a
user would, press "test", read the answer the dialog shows, press Save, then
check the connection landed in the tree. Screenshots at each stage.

Run: PYTHONUSERBASE=/home/sandbox/.local python3 test/dialog_3908.py
"""
import os, sys, json, time, tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QDialog, QLineEdit, QComboBox, QLabel, QPushButton,
                             QDialogButtonBox, QInputDialog, QMessageBox, QWidget)
from PyQt5.QtCore import Qt

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

w = MainWindow(); w.show(); w.resize(1366, 768); app.processEvents()


def pump(t=.3):
    e = time.time() + t
    while time.time() < e:
        app.processEvents(); time.sleep(.01)


pump(1.5)

# find the Data tool panel and its DB client
dbp = None
for i in range(w.tools_tabs.count()):
    pg = w.tools_tabs.widget(i)
    if type(pg).__name__ == "DataTabsPanel":
        dbp = getattr(pg, "client", None)
        break
assert dbp is not None, "DB panel not found"

OUT = "/downloads/review/dialog_shots"
os.makedirs(OUT, exist_ok=True)
results = []


def run_case(engine, values):
    """values: dict with type/name/host/port/user/db/path."""
    seen = {}

    real_exec = QDialog.exec_

    def fake_exec(self):
        seen["dlg"] = self
        pump(.2)
        lines = self.findChildren(QLineEdit)
        combos = self.findChildren(QComboBox)
        if combos:
            combos[0].setCurrentText(values["type"])
        order = ["name", "host", "port", "user", "db", "path", "ssh_host", "ssh_user", "ssh_port", "ssh_key"]
        for i, key in enumerate(order):
            if key in values and i < len(lines):
                lines[i].setText(values[key])
        pump(.2)
        self.grab().save(os.path.join(OUT, "%s_1_filled.png" % engine))
        tb = [b for b in self.findChildren(QPushButton) if "test" in b.text().lower() or "اختبر" in b.text()]
        if tb:
            tb[0].click(); pump(2.5)
        res = ""
        for lab in self.findChildren(QLabel):
            if "✓" in lab.text() or "✗" in lab.text():
                res = lab.text()
        seen["test"] = res
        self.grab().save(os.path.join(OUT, "%s_2_tested.png" % engine))
        return 1  # as if the user pressed Save

    QInputDialog.getText = staticmethod(lambda *a, **k: ("", True))
    QDialog.exec_ = fake_exec
    try:
        dbp._add()
        pump(.5)
    finally:
        QDialog.exec_ = real_exec
    pump(1.0)
    # the new row should now be in the connection tree
    names = []
    try:
        for i in range(dbp.tree.topLevelItemCount()):
            it = dbp.tree.topLevelItem(i)
            data = it.data(0, Qt.UserRole) or {}
            names.append(data.get("name") or it.text(0))
    except Exception as e:
        names.append("tree error: %r" % e)
    w.grab().save(os.path.join(OUT, "%s_3_saved.png" % engine))
    ok = values["name"] in names and "✓" in seen.get("test", "")
    results.append({"engine": engine, "test_said": seen.get("test", ""), "tree_has": values["name"] in names,
                    "ok": ok, "names": names[:6]})
    print(("PASS " if ok else "FAIL ") + engine + ": test=" + seen.get("test", "")[:60] +
          " tree=" + str(values["name"] in names), flush=True)


# SQLite through the dialog
p = "/tmp/zz_dlg.db"
if os.path.exists(p):
    os.remove(p)
run_case("sqlite", {"type": "SQLite", "name": "probe_sqlite", "path": p})

# MariaDB through the dialog (password prompt answered empty by the patch)
run_case("mariadb", {"type": "MySQL", "name": "probe_maria", "host": "127.0.0.1",
                     "port": "3307", "user": "root", "db": "zc_probe"})

# PostgreSQL through the dialog (pgserver listens on a unix socket dir)
try:
    import pgserver
    srv = pgserver.get_server("/tmp/pg3908/data")
    info = srv.get_postmaster_info()
    sock = str(getattr(info, "socket_dir", "/tmp/pg3908/data"))
    run_case("postgres", {"type": "PostgreSQL", "name": "probe_pg", "host": sock,
                          "port": str(getattr(info, "port", 5432) or 5432),
                          "user": "postgres", "db": "postgres"})
except Exception as e:
    print("SKIP postgres:", e, flush=True)
    results.append({"engine": "postgres", "ok": False, "test_said": "skipped: %r" % e, "tree_has": False})

# MariaDB reached through the dialog's own SSH tunnel fields (real sshd on 2222)
if os.environ.get("WITH_SSH"):
    run_case("maria_ssh", {"type": "MySQL", "name": "probe_ssh", "host": "127.0.0.1",
                           "port": "3307", "user": "root", "db": "zc_probe",
                           "ssh_host": "127.0.0.1", "ssh_user": "sandbox",
                           "ssh_port": "2222", "ssh_key": "/tmp/sshd/clientkey"})

# MongoDB and Redis through the same dialog
run_case("mongodb", {"type": "MongoDB", "name": "probe_mongo", "host": "127.0.0.1", "port": "27018", "db": "test"})
run_case("redis", {"type": "Redis", "name": "probe_redis", "host": "127.0.0.1", "port": "6380", "db": "0"})

json.dump(results, open("/downloads/review/dialog3908.json", "w"), indent=1)
print("SUMMARY", sum(1 for r in results if r["ok"]), "of", len(results))
os._exit(0)
