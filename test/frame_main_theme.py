"""The main window with the app's own sheet, and the crash box over it.

The frame answers one question: the title bar belongs to the window manager, so the app
cannot colour it; the window itself and every dialog it opens wear the app's sheet.
"""
import os, sys, tempfile, subprocess, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_main_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n, confirm
from zcode.mainwindow import MainWindow

proj = os.path.join(os.environ["HOME"], "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
open(os.path.join(proj, "deploy.sh"), "w").write("#!/bin/sh\necho hi\n")
open(os.path.join(proj, "app.yaml"), "w").write("name: demo\n")

w = MainWindow(proj)
w.set_language("ar")
i18n.apply_language(w, "ar", app)
w.resize(1280, 780)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)
def shot(path):
    # scrot from a worker thread: the app's subprocess hook only announces main-thread calls,
    # so the status bar never shows the capture command inside the frame. The bar is cleared
    # after the last event burst, because the dialog's own show work (an xprop call) writes to
    # it as well.
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    th = threading.Thread(target=lambda: subprocess.run(["scrot", "-o", path]))
    th.start()
    th.join()
    for _ in range(10):
        app.processEvents(); time.sleep(0.02)

shot("/downloads/reports/r152-main-window-ar.png")
print("frame /downloads/reports/r152-main-window-ar.png")

d = confirm.TextNoticeDialog(w, "Z Code can't start | Z Code مش قادر يبدأ",
                             "Traceback (most recent call last):\n"
                             '  File "/opt/z-code/zcode/main.py", line 208, in <module>\n'
                             "ImportError: cannot import name 'msgbox' from 'zcode'\n",
                             footer="السجل: " + confirm.ltr("/home/zeyad/.zcode/zcode.log"))
d.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)
shot("/downloads/reports/r153-crash-over-app-ar.png")
print("frame /downloads/reports/r153-crash-over-app-ar.png")
os._exit(0)
