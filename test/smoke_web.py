"""Web features smoke: HTML preview, Perms tab, find bar, generators."""
import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

root = tempfile.mkdtemp(prefix="zcode-web-")
html = os.path.join(root, "index.html")
open(html, "w").write("""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
body{background:#0e1626;color:#e8edf5;font-family:sans-serif;padding:2rem}
h1{color:#d4af37}
</style></head><body><h1>Z Code preview</h1><p>live preview works</p></body></html>""")

from PyQt5.QtCore import QCoreApplication, Qt, QTimer
QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
import PyQt5.QtWebEngineWidgets  # noqa: F401
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode.preview import HAS_WEBENGINE
from zcode.generators import GENERATORS

print("webengine:", HAS_WEBENGINE, "| generators:", len(GENERATORS))
assert all(set(g) == {"name", "filename", "body"} for g in GENERATORS)

w = MainWindow(root)
w.resize(1440, 900)
w.show()
out = os.path.join(os.path.dirname(__file__), "shots")
os.makedirs(out, exist_ok=True)

def shot(name):
    app.processEvents(); time.sleep(0.6); app.processEvents()
    screen = app.primaryScreen()
    screen.grabWindow(w.winId()).save(os.path.join(out, name + ".png"))
    print("shot:", name)

def s1():
    w.open_path(html)
    w.show_web_preview(html)
    app.processEvents(); time.sleep(1.2); app.processEvents()
    shot("10-web-preview")

def s2():
    # Perms tab
    for i in range(w.tools_tabs.count()):
        if "Perms" in w.tools_tabs.tabText(i):
            w.tools_tabs.setCurrentIndex(i)
            break
    w.tools_dock.show(); w.tools_dock.raise_()
    app.processEvents(); time.sleep(1.2); app.processEvents()
    shot("11-perms-tab")

def s3():
    # find bar
    ed = w.current_editor()
    ed.setFocus()
    w.show_find_bar()
    w.find_edit.setText("preview")
    w.find_next()
    line, idx = ed.getCursorPosition()
    print("find result line:", line, "index:", idx)
    shot("12-find-bar")
    w.find_bar.hide()

def s4():
    # generator: write the HTML5 page generator into a file and open
    g = [g for g in GENERATORS if g["name"] == "HTML5 page"][0]
    p = os.path.join(root, "gen.html")
    open(p, "w").write(g["body"])
    w.open_path(p)
    ed = w.current_editor()
    print("gen editor lang:", ed.lang)
    type_done[0] = True
    shot("13-gen-html")

type_done = [False]

def done():
    print("ROOT:", root)
    app.exit(0)

for i, fn in enumerate([s1, s2, s3, s4, done]):
    QTimer.singleShot(900 * (i + 1), fn)
sys.exit(app.exec_())
