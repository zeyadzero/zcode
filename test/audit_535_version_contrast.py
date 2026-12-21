"""Row 535: the version label in the status bar must be readable at guide-page width.

The whole guide rests on the build being visible in the pixels. At 827 px (the guide page
width) a label at palette(mid) in 10 px is not: the first check that reads a frame could not
read it, and the frame would be rejected for a reason that is not the frame's fault.

This test computes the contrast ratio between the label's colour and the status bar's
background, and requires 4.5:1 (WCAG AA for normal text). The colour comes from the label's
own stylesheet - palette(role) is resolved through the application palette, so the test reads
what Qt will actually paint, not what the source says.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPalette, QColor
import re

app = QApplication([])
from zcode.mainwindow import MainWindow
import tempfile
home = tempfile.mkdtemp(prefix="zc535_")
proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj)
w = MainWindow(proj)
lbl = w.sb_ver
ss = lbl.styleSheet() or ""


def _luminance(c):
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def _ratio(a, b):
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


m = re.search(r"color:\s*palette\(([a-z-]+)\)", ss)
if not m:
    print("stylesheet:", ss)
    print("RESULT: BLOCKED - the label's colour is not a palette role this test can resolve")
    raise SystemExit(3)
role_name = m.group(1).replace("-", "_")
role = getattr(QPalette, "".join(p.capitalize() for p in role_name.split("_")), None)
if role is None:
    print("RESULT: BLOCKED - unknown palette role %r" % role_name)
    raise SystemExit(3)
fg = app.palette().color(role)
bg = w.statusBar().palette().color(QPalette.Window)
size = re.search(r"font-size:\s*(\d+)px", ss)
px = int(size.group(1)) if size else 0
ratio = _ratio(fg, bg)
print("label colour   :", fg.name(), "from palette(%s)" % m.group(1))
print("bar background :", bg.name())
print("font size      :", px, "px")
print("contrast ratio : %.2f:1" % ratio)
ok = ratio >= 4.5 and px >= 11
print("RESULT:", "PASS" if ok else "FAIL - the version cannot be read at page width")
raise SystemExit(0 if ok else 1)
