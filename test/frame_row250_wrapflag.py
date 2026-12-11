"""Row 250 frame: a line exactly as wide as the tab, then a real newline, then a line.

After the window gets narrower the two lines must still be two lines.

    python3 test/frame_row250_wrapflag.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_250_home_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from framekit import _app, shoot               # noqa: E402

APP = _app()
from zcode.mainwindow import MainWindow        # noqa: E402


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        APP.processEvents()
        time.sleep(0.01)


mw = MainWindow()
mw._offer_recovery = lambda: None
mw.recovery.clear_all()
mw.resize(1400, 900)
mw.show()
mw.terminal_dock.setMinimumHeight(470)
pump(1.5)
mw.terminal_dock.setVisible(True)
tab = mw.terminal.new_tab()
pump(1.5)
wide = tab.view.cols
tab.run_command("python3 -c \"print('x'*%d)\"; echo SECOND_LINE" % wide)
pump(3.0)


def rows():
    return [l.rstrip() for l in tab.view.screen.display]


GLUED = "x" * 6 + "SECOND_LINE"
print("wide cols=%d  glued rows before=%d" % (wide, len([r for r in rows() if GLUED in r])))
mw.resize(1040, 860)
pump(2.5)
narrow = tab.view.cols
glued = [r for r in rows() if GLUED in r]
print("narrow cols=%d  glued rows after=%d" % (narrow, len(glued)))
for r in rows():
    if r.strip():
        print("   len=%3d |%s|" % (len(r), r[:44] + ("..." if len(r) > 44 else "")))

geo = mw.frameGeometry()
info = shoot(lambda: mw, "ar", "/downloads/reports/r136-terminal-wrapflag-ar.png",
             size=(1040, 860), title="Z Code - an exact-width line keeps its line break")
from PIL import Image                          # noqa: E402
im = Image.open(info["path"])
im.crop((max(0, geo.x()), max(0, geo.y()),
         min(im.width, geo.x() + geo.width()), min(im.height, geo.y() + geo.height()))).save(info["path"])
print("frame %s %s" % (info["capture"], info["path"]))
sys.exit(0 if (not glued and narrow < wide and info["capture"] == "scrot") else 1)
