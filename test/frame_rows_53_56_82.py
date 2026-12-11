"""Real screen frames for rows 51, 53, 56, 82 -- captured with scrot on the Xvfb display.

`w.grab()` is not a frame (it draws the window into a pixmap and never touches the screen),
so this script shows a real window on the X server and shoots the screen with scrot.

One startup produces all three:
  * the window comes up from a saved "ar" setting (row 51: the language is the saved one
    before any panel is built), shot as the first screen after show();
  * then the Command Center tab (row 82: one language on screen);
  * then the template library sub-tab (rows 53/56: names, section headers, form labels).

Run: xvfb-run -a -s "-screen 0 1400x900x24" python3 test/frame_rows_53_56_82.py
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

# a fixed, user-looking home: a mkdtemp name ("zc-frame-xxxx") ends up inside the
# explorer's path bar in the picture, and a rig path may not appear in a frame
home = "/tmp/zeyad"   # elides to a name the user recognises, not the rig user
if os.path.isdir(home):
    import shutil
    shutil.rmtree(home, ignore_errors=True)
os.makedirs(os.path.join(home, "projects"), exist_ok=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.environ["HOME"] = home
os.environ["PS1"] = "zeyad@zc:~$ "   # the terminal must not show the build machine's user@host
# interactive bash ignores an exported PS1 and reads its rc file, so the throwaway HOME
# gets one: the prompt inside the frame is the user's, not the rig's
with open(os.path.join(home, ".bashrc"), "w") as _f:
    _f.write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])

# saved language: this is what the app must start in (row 51)
from PyQt5.QtCore import QSettings  # noqa: E402
s = QSettings("Zeyad", "Z Code")
s.setValue("lang", "ar")
s.sync()

from zcode import dbmigrate  # noqa: E402
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

from zcode.mainwindow import MainWindow  # noqa: E402

proj = os.path.join(home, "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
for n, c in (("deploy.sh", "#!/bin/sh\necho hi\n"), ("app.yaml", "name: demo\n")):
    open(os.path.join(proj, n), "w").write(c)

w = MainWindow(proj)
try:
    w.recents = []
    w._recent_roots = lambda: []
except Exception as e:
    print("recents:", e)
W = int(os.environ.get("ZC_W", "1360"))
H = int(os.environ.get("ZC_H", "840"))
w.resize(W, H)
w.show()


def pump(n=40, dt=0.03):
    for _ in range(n):
        app.processEvents()
        time.sleep(dt)


pump()


def shot(path, title):
    """scrot reads the X server: the pixels are what is on screen, including the WM frame."""
    w.statusBar().clearMessage()
    app.processEvents()
    time.sleep(0.4)
    # os.system, not subprocess: the app shows every subprocess in the status bar, and
    # "running: scrot -o -q ..." must never be inside a frame (his 12:15 rule)
    rc = os.system("scrot -o -q 95 '%s'" % path)
    if rc != 0:
        print("scrot failed for %s (rc %d)" % (path, rc))
        return False
    print("%-34s %s" % (title, path))
    return True


# row 51: the window right after startup, before anything was clicked
shot(os.environ.get("ZC_OUT", "/downloads/reports/r51-startup-ar.png"), "row 51 startup")

# row 82: the Command Center tab
try:
    idx = w.tools_tabs.indexOf(w.devcmd_panel)
    print("tools_tabs index of the Command Center:", idx, "of", w.tools_tabs.count())
    if idx < 0:   # the dock page may hold it instead of a tab
        for i in range(w.tools_tabs.count()):
            print("   tab", i, w.tools_tabs.tabText(i))
    if idx >= 0:
        w.tools_tabs.setCurrentIndex(idx)
        w.tools_tabs.setCurrentWidget(w.devcmd_panel)
    pump()
    shot("/downloads/reports/r163-command-center-ar-scrot.png", "row 82 command center")
except Exception as e:
    print("command center tab:", e)

# rows 53/56: the template library sub-tab
try:
    w.devcmd_panel.subtabs.setCurrentIndex(1)
    pump()
    shot(os.environ.get("ZC_LIB", "/downloads/reports/r164-template-library-ar-scrot.png"), "rows 53/56 template library")
except Exception as e:
    print("library tab:", e)

print("lang in the window:", w.lang)
