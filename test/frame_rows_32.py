"""Frame for row 32: the runbook panel, session list and timeline, in Arabic, real screen.

scrot on Xvfb, not w.grab(): the pixels are what is on the screen. The session is crafted
(five steps, one failed command retried) so the header and the timeline can be read together.

Run: xvfb-run -a -s "-screen 0 1400x900x24" python3 test/frame_rows_32.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

home = "/tmp/zeyad"
os.makedirs(os.path.join(home, "projects"), exist_ok=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
with open(os.path.join(home, ".bashrc"), "w") as f:
    f.write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")

sess = tempfile.mkdtemp(prefix="rb-")
log = os.path.join(sess, "20261211-2100.jsonl")
steps = [
    {"type": "cmd", "t": 1, "cmd": "cd ~/projects/shop-api", "cwd": "/tmp/zeyad", "exit": 0},
    {"type": "cmd", "t": 2, "cmd": "docker build -t shop-api .", "cwd": "/tmp/zeyad", "exit": 1},
    {"type": "cmd", "t": 3, "cmd": "docker build -t shop-api .", "cwd": "/tmp/zeyad", "exit": 0},
    {"type": "edit", "t": 4, "path": "app.py", "added": 3, "removed": 1},
    {"type": "cmd", "t": 5, "cmd": "docker run -p 8080:8080 shop-api", "cwd": "/tmp/zeyad", "exit": 0},
]
with open(log, "w", encoding="utf-8") as f:
    for s in steps:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
with open(os.path.join(sess, "20261211-2100.meta.json"), "w", encoding="utf-8") as f:
    json.dump({"title": "shop-api build"}, f)

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402
from PyQt5.QtCore import QSettings  # noqa: E402

app = QApplication([])
s = QSettings("Zeyad", "Z Code")
s.setValue("lang", "ar")
s.sync()

from zcode import dbmigrate, zrunbook  # noqa: E402
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
zrunbook.SESSIONS = sess

from zcode.mainwindow import MainWindow  # noqa: E402

proj = os.path.join(home, "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
for n, c in (("app.py", "print('hi')\n"), ("Dockerfile", "FROM python:3.12\n")):
    open(os.path.join(proj, n), "w").write(c)

w = MainWindow(proj)
w.recents = []
w._recent_roots = lambda: []
W = int(os.environ.get("ZC_W", "1360"))
H = int(os.environ.get("ZC_H", "840"))
w.resize(W, H)
w.show()


def pump(n=40, dt=0.03):
    for _ in range(n):
        app.processEvents()
        time.sleep(dt)


pump()
try:
    idx = w.tools_tabs.indexOf(w.runbook_panel)
    if idx >= 0:
        w.tools_tabs.setCurrentIndex(idx)
    w.runbook_panel.refresh()
    pump()
    if w.runbook_panel.list.count():
        w.runbook_panel.list.setCurrentRow(-1)   # force the selection signal to fire again
        pump(10)
        w.runbook_panel.list.setCurrentRow(0)
        try:
            w.runbook_panel.show_timeline()      # the handler the list calls
        except Exception as e:
            print("show_session:", e)
    pump()
except Exception as e:
    print("runbook tab:", e)

w.statusBar().clearMessage()
app.processEvents()
time.sleep(0.4)
out = os.environ.get("ZC_OUT", "/downloads/reports/r171-runbook-session-ar.png")
rc = os.system("scrot -o -q 95 '%s'" % out)
print("frame" if rc == 0 else "scrot failed", out)
print("label:", w.runbook_panel.list.item(0).text() if w.runbook_panel.list.count() else "none")
print("timeline rows:", w.runbook_panel.timeline.topLevelItemCount())
