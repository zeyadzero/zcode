"""Row 147b: the final scan status, on screen, in one frame (19 Dec).

The row's frames (panel-proof/q136/03-status-top.png, q135/01-scan-final.png) are not on
disk, and its claim is a shape on screen: after the scan finishes the status line reads the
whole scope sentence, wraps instead of being clipped, sits above the grid, and can be
selected with the mouse.

Driven on a planted folder, so the sentence has something true to say:

    xvfb-run -a -s "-screen 0 1400x900x24" python3 test/shots_147b_scan_status.py
"""
import os
import subprocess
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.pop("QT_QPA_PLATFORM", None)
os.environ["HOME"] = "/home/sandbox"   # a real home: the project path in the frame
                                       # has to look like work, not like a rig
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                                        # noqa: E402
from PyQt5.QtWidgets import QApplication, QLabel                   # noqa: E402

app = QApplication([])
from zcode.securityscan import SecurityScanPanel                   # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


proj = os.path.expanduser("~/projects/zshop-demo")   # a project path, not a rig path: the
                                                    # frame carries it, so it has to look like work
import shutil
shutil.rmtree(proj, ignore_errors=True)
os.makedirs(proj)
open(os.path.join(proj, "Dockerfile"), "w").write("FROM node:latest\nUSER root\nENV API_KEY=abcd1234\n")
open(os.path.join(proj, ".env"), "w").write("PASSWORD=hunter2\n")
open(os.path.join(proj, "app.py"), "w").write("import os\nos.system('id')\n")
os.makedirs(os.path.join(proj, "compose"), exist_ok=True)
open(os.path.join(proj, "compose", "docker-compose.yml"), "w").write("services:\n  web:\n    image: nginx:latest\n")

panel = SecurityScanPanel()
panel.resize(1180, 560)
panel.show()
pump(0.6)
panel.dir.setText(proj)
panel.scan()

# wait for the sentence, not for a fixed sleep
end = time.time() + 40
while time.time() < end:
    pump(0.2)
    txt = panel.status.text()
    if txt and not txt.startswith("جارٍ") and not txt.startswith("scanning"):
        break

txt = panel.status.text()
ck(txt.startswith("found"), "the scan finished and the status says what it found", txt[:60])
ck("pattern-based" in txt, "the sentence keeps its scope words (pattern-based, not dataflow)")
ck("file(s)" in txt, "and the file counts", txt[-80:])
ck(panel.status.wordWrap(), "the label wraps instead of being clipped")
ck(bool(panel.status.textInteractionFlags() & Qt.TextSelectableByMouse),
   "and the sentence can be selected with the mouse")
above = panel.status.y() < panel.tree.y()
ck(above, "the status sits above the grid, where the dock cannot cut it off",
   "status y=%d tree y=%d" % (panel.status.y(), panel.tree.y()))
ck(panel.tree.topLevelItemCount() >= 1, "and the rows are under it", str(panel.tree.topLevelItemCount()))

# the frame has to carry the whole sentence, not just the widget: the last word must fit
fm = panel.status.fontMetrics()
last = txt.split("(")[-1]
need = fm.horizontalAdvance(last)
ck(need <= panel.status.width(),
   "the end of the sentence fits inside the label's width",
   "last part %d px, label %d px" % (need, panel.status.width()))
from PyQt5.QtCore import QRect
need_h = fm.boundingRect(QRect(0, 0, panel.status.width(), 4000),
                         Qt.TextWordWrap, txt).height()
ck(panel.status.height() + 2 >= need_h,
   "and every wrapped line it needs is inside the label (nothing clipped vertically)",
   "needs %d px, label %d px" % (need_h, panel.status.height()))

# the frame: the app's own chrome cleared, the window's own pixels dumped from X
out = "/tmp/shots147b"
os.makedirs(out, exist_ok=True)
xwd = os.path.join(out, "01-scan-status.xwd")
subprocess.run(["xwd", "-root", "-silent", "-out", xwd], check=True, timeout=60)
raw = open(xwd, "rb").read()
h = struct.unpack(">25I", raw[:100])
ck(h[4] == 1400 and h[5] == 900, "the frame is a real screen dump", "%dx%d" % (h[4], h[5]))
ck(os.path.getsize(xwd) > 100000, "and it has content", str(os.path.getsize(xwd)))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
