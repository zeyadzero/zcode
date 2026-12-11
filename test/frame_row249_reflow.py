"""Row 249 frame: a long line in the app's terminal, then the window narrowed.

The picture has to show the solved thing itself: the same line, still complete,
now on two rows after the window got narrower.

    python3 test/frame_row249_reflow.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_249_home_")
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


def rows_of(term):
    return [l.rstrip() for l in term.view.screen.display]


def everything(term):
    hist = ["".join(line[x].data for x in sorted(line)) for line in term.view.screen.history.top]
    return "".join(hist) + "".join(rows_of(term))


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
MARK = "".join(chr(ord("a") + i % 26) for i in range(wide + 45))
tab.run_command("# " + MARK)
pump(2.0)
print("wide cols=%d  text=%d  copies=%d" % (wide, len(MARK), everything(tab).count(MARK)))

mw.resize(1040, 860)                            # the user drags the window narrower
pump(2.5)
narrow = tab.view.cols
after = everything(tab)
shown = [l for l in rows_of(tab) if l.strip() and set(l.strip()) & set(MARK) and len(l) >= 20]
print("narrow cols=%d  copies=%d  rows=%d  chars=%d"
      % (narrow, after.count(MARK), len(shown), sum(len(r) for r in shown)))
for l in rows_of(tab):
    if l.strip():
        print("   len=%3d |%s|" % (len(l), l[:50] + ("..." if len(l) > 50 else "")))

geo = mw.frameGeometry()
info = shoot(lambda: mw, "ar", "/downloads/reports/r135-terminal-reflow-ar.png",
             size=(1040, 860), title="Z Code - terminal after the window got narrower")
print("frame %s %s" % (info["capture"], info["path"]))

# the capture is the whole screen; cut it to the window so the picture is the app
from PIL import Image                             # noqa: E402
im = Image.open(info["path"])
box = (max(0, geo.x()), max(0, geo.y()), min(im.width, geo.x() + geo.width()),
       min(im.height, geo.y() + geo.height()))
im.crop(box).save(info["path"])
print("cropped to the window: %s -> %s" % (im.size, Image.open(info["path"]).size))
ok = (after.count(MARK) == 1 and narrow < len(MARK) and len(shown) >= 2
      and max(len(l) for l in rows_of(tab)) == narrow and info["capture"] == "scrot")
sys.exit(0 if ok else 1)
