"""The whole app in Arabic, with the Fonts tab open and its preview rows filled.

Row 529 asks for a frame of the full application, not only the settings page: the frame has to
show the window in Arabic with the font choices the owner picks between, and the preview rows
that print real code and a real Arabic line in the font being chosen.
"""
import os, sys, tempfile, subprocess, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_529_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n
from zcode.mainwindow import MainWindow
from zcode.settingspanel import SettingsDialog

proj = os.path.join(os.environ["HOME"], "projects", "shop-api")
os.makedirs(proj, exist_ok=True)
open(os.path.join(proj, "deploy.sh"), "w").write("#!/bin/sh\necho hi\n")
open(os.path.join(proj, "app.yaml"), "w").write("name: demo\n")

w = MainWindow(proj)
w.set_language("ar")
i18n.apply_language(w, "ar", app)
w.resize(1500, 880)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)

dlg = SettingsDialog(w)
# the Fonts tab is the one that carries the FontPanel
for i in range(dlg.tabs.count()):
    if dlg.tabs.widget(i) is dlg.fonts:
        dlg.tabs.setCurrentIndex(i)
        break
dlg.resize(980, 720)
# the point of the row is a chosen Arabic face, so the frame shows one chosen rather than "auto"
dlg.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/frame-529-fonts-ar.png"


def shot(path):
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    th = threading.Thread(target=lambda: subprocess.run(["scrot", "-o", path]))
    th.start()
    th.join()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)


# three Arabic faces in the same Arabic UI, because the row asks for three read by eye
faces = [f for f in ("Noto Kufi Arabic", "Noto Naskh Arabic", "Noto Sans Arabic")
         if dlg.fonts.arabic.findData(f) >= 0]
base, ext = os.path.splitext(out)
for n, fam in enumerate(faces, 1):
    dlg.fonts.arabic.setCurrentIndex(dlg.fonts.arabic.findData(fam))
    for _ in range(30):
        app.processEvents(); time.sleep(0.02)
    p = "%s-%d%s" % (base, n, ext)
    shot(p)
    print("frame:", p, os.path.getsize(p), "bytes", "| face:", fam,
          "| arabic preview:", dlg.fonts.arabic_preview.text()[:40])
shot(out)
print("frame:", out, os.path.getsize(out), "bytes")
print("tab:", dlg.tabs.tabText(dlg.tabs.currentIndex()))
print("latin:", dlg.fonts.latin.currentData(), "| arabic:", dlg.fonts.arabic.currentData())
print("preview rows:", dlg.fonts.preview_text()[:2] if hasattr(dlg.fonts, "preview_text") else "n/a")
