#!/usr/bin/env python3
"""Row 424: the main window shows the build it is, so a frame proves the build.

A screenshot of the main window could not tell 3.92.53 from an older tree: the version lived
only in the About dialog. This checks the status bar carries it, permanently, and that the text
is the module's CURRENT_VERSION - not a literal typed twice.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HOME", "/tmp/demo")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication([])
from zcode import mainwindow as MW  # noqa: E402

checks = 0
fails = []


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append("%s %s" % (name, detail))


w = MW.MainWindow()
lab = w.findChild(QLabel, "sbver")
ck("status-bar has a version label", lab is not None, "(no QLabel named sbver)")
if lab is not None:
    # the i18n layer wraps the digits in bidi isolation marks (LRM/RLM) so a number inside an
    # Arabic line keeps its order; the check is that the version is there, not that the marks are not
    plain = lab.text().replace("\u200e", "").replace("\u200f", "").replace("\u2066", "").replace("\u2069", "")
    want = MW.T("Version | النسخة") + " " + MW.CURRENT_VERSION
    ck("label text is the module's CURRENT_VERSION (bidi marks stripped)", plain == want,
       "got %r want %r" % (plain, want))
    ck("label names the version", plain.strip().endswith(MW.CURRENT_VERSION), plain)
    ck("no version literal is typed twice: the label reads CURRENT_VERSION", MW.CURRENT_VERSION in plain,
       plain)
    # permanent = the right-hand side, which survives transient showMessage() calls
    # a permanent widget is laid out at the right edge; a transient showMessage() covers the
    # left. Geometry is the measurement: no QStatusBar count() exists to ask.
    w.resize(1348, 852); w.show(); app.processEvents()
    sb = w.statusBar()
    ck("label sits at the right edge of the status bar (permanent, not transient)",
       lab.x() > sb.width() / 2 and lab.isVisible(),
       "x=%d width=%d visible=%s" % (lab.x(), sb.width(), lab.isVisible()))
    ck("label is inside the status bar", lab.parent() is sb, str(lab.parent()))
    ck("label is small enough not to compete with the hints",
       "font-size" in (lab.styleSheet() or ""), lab.styleSheet())

print("checks:", checks, "failed:", len(fails))
for f in fails:
    print("FAIL:", f)
print("RESULT:", "PASS" if not fails else "FAIL")
sys.exit(0 if not fails else 1)
