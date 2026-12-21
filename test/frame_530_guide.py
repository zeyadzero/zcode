"""Row 530 frame: the app opens the guide that shipped inside the package.

The frame answers one question: is the bundled guide actually shown in the app, and which
version does it say it is? The pages here are the ones extracted from z-code_3.92.43_all.deb.
"""
import os, sys, tempfile, subprocess, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_530_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
os.environ["USER"] = "zeyad"
os.environ["HOSTNAME"] = "zeyad-pc"
_rc = os.path.join(os.environ["HOME"], ".bashrc")
open(_rc, "w").write("PS1='zeyad@zeyad-pc:\\w$ '\n")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n
from zcode.mainwindow import MainWindow

proj = os.path.join(os.environ["HOME"], "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
open(os.path.join(proj, "app.yaml"), "w").write("name: demo\n")

w = MainWindow(proj)
w.set_language("ar")
i18n.apply_language(w, "ar", app)
w.resize(1400, 900)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)
w.open_guide("ar")
for _ in range(250):
    app.processEvents(); time.sleep(0.03)

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/frame-530-guide.png"


def shot(path):
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    th = threading.Thread(target=lambda: subprocess.run(["scrot", "-o", path]))
    th.start(); th.join()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)


# a nudge: the viewer fills its pages when the viewport has a real width
for _ in range(20):
    app.processEvents(); time.sleep(0.02)
try:
    gv = w.findChild(type(w._guide_tab) if hasattr(w, "_guide_tab") else object)
except Exception:
    gv = None
if hasattr(w, "_guide_tab"):
    try:
        gv = w._guide_tab
        gv._heights(); gv._fill()
        gv.scroll.viewport().repaint()
        if gv.labels:
            gv.labels[0].repaint()
        # scroll to where the cover carries its text, so the frame shows a page and not its margin
        gv.scroll.verticalScrollBar().setValue(int(gv.labels[0].height() * 0.42))
        for _ in range(30):
            app.processEvents(); time.sleep(0.02)
        gv._fill()
        pm = gv.labels[0].pixmap()
        print("page pixmap:", "null" if (pm is None or pm.isNull()) else "%dx%d" % (pm.width(), pm.height()),
              "| pos:", gv.pos_lbl.text(), "| viewport:", gv.scroll.viewport().width())
    except Exception as e:
        print("nudge failed:", e)
for _ in range(40):
    app.processEvents(); time.sleep(0.02)
shot(out)
print("frame:", out, os.path.getsize(out), "bytes")
