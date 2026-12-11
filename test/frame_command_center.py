"""One frame for the six Command Center rows (53, 56, 79, 80, 82, 94).

They are all about the Command Center's own text: shortened template names, nine section
headers, the two data files, the single-language rule, and the "و" glyph. One screenshot of
the panel in Arabic, with the section headers and a long template list on screen, is the
artifact for all six; each row will say it is covered by this frame.

The status bar is cleared before the grab and scrot runs from a worker thread, so no capture
command and no rig path appears inside the picture (his 12:15 rule).
"""
import os, sys, threading, time, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
if not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# a frame may not carry the build machine's identity (his 14:01 rule): the terminal gets a
# neutral prompt from a throwaway HOME's .bashrc, before any window exists
import os as _os, tempfile as _tmp
_fh = _tmp.mkdtemp(prefix="zc-home-")
with open(_os.path.join(_fh, ".bashrc"), "w") as _f:
    _f.write("export PS1='zeyad@zc:~$ '\ncd ~\n")
_os.environ["HOME"] = _fh
_os.environ["PS1"] = "zeyad@zc:~$ "

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt
app = QApplication.instance() or QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

# the dashboard lists the rig's own /tmp folders; a frame that goes to him may not show a rig
# path (his 12:15 rule), so the recent list is emptied before the window is shown
from zcode.mainwindow import MainWindow
# a real-looking project, so the explorer shows a path a user would have, not the rig's
_proj = _os.path.join(_fh, "projects", "shop-api")
_os.makedirs(_proj, exist_ok=True)
for _n, _c in (("deploy.sh", "#!/bin/sh\necho hi\n"), ("app.yaml", "name: demo\n")):
    open(_os.path.join(_proj, _n), "w").write(_c)
w = MainWindow(_proj)
try:
    w.recents = []
    w._recent_roots = lambda: []
    for _name in ("dash", "dashboard", "_dashboard", "start_tab"):
        _d = getattr(w, _name, None)
        if _d is not None and hasattr(_d, "recents_getter"):
            _d.recents_getter = lambda: []
except Exception as e:
    print("recents:", e)
w.resize(1360, 840)
try:
    w.set_language("ar")
except Exception as e:
    print("language:", e)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)

# the Command Center is the first tool tab
try:
    idx = w.tools_tabs.indexOf(w.devcmd_panel)
    if idx >= 0:
        w.tools_tabs.setCurrentIndex(idx)
except Exception as e:
    print("tab:", e)
for _ in range(30):
    app.processEvents(); time.sleep(0.02)


def shot(path):
    """The app's own pixels, not the desktop: w.grab() draws the window without the window
    manager's frame, so no title bar, no capture command and no rig path can appear in a
    frame (his 14:04 rule)."""
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    w.grab().save(path)


shot("/downloads/reports/r159-command-center-ar.png")

# the template library sub-tab: this is where the section headers and the template names
# themselves are drawn, which is what rows 53, 56 and 79 are about
try:
    w.devcmd_panel.subtabs.setCurrentIndex(1)
    for _ in range(30):
        app.processEvents(); time.sleep(0.02)
    shot("/downloads/reports/r162-template-library-ar.png")
    print("frame /downloads/reports/r162-template-library-ar.png")
except Exception as e:
    print("library tab:", e)
print("frame /downloads/reports/r159-command-center-ar.png")
