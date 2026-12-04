"""hub_icons_lang: every Hub entry must get the same icon in EN and AR."""
import os, sys, tempfile, time, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow
from zcode import hub as H
w = MainWindow(); w.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
def snap(lang):
    w.set_language(lang); pump(.5)
    out = []
    for t, tabs, wd, dk in w.hub_collect():
        out.append((t, H._tool_icon(t, "#E8B33C").pixmap(32, 32).toImage()))
    return out
en, ar = snap("en"), snap("ar")
bad = [(a[0], b[0]) for a, b in zip(en, ar) if a[1] != b[1]]
print(json.dumps({"n": len(en), "n_ar": len(ar), "mismatch(en,ar)": bad}, ensure_ascii=False), flush=True)
os._exit(0)
