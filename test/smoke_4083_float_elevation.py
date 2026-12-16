#!/usr/bin/env python3
"""smoke_4083 (row 383): a floating surface must stand off the pane behind it.

The sessions frame showed the completion dropdown filled with exactly the pane colour, so it
had no edge and read as "the background did not paint". The pixels were right; the elevation
was missing. This test measures the two things that make an edge: the fill differs from the
pane behind it, and the outermost pixel of the surface is a border colour.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication, QWidget, QLineEdit, QVBoxLayout, QLabel

app = QApplication([])
import zcode.theme as theme

theme.set_current("Z Dark")
app.setStyleSheet(theme.qss("Z Dark"))
PANE = (17, 26, 46)                      # the pane colour from the frame


class Sug(object):
    kind = "path"
    is_dir = True

    def __init__(self, n):
        self.label = n


def pane():
    w = QWidget()
    w.setObjectName("pane")
    w.setStyleSheet("QWidget#pane { background: #111A2E; }")
    lay = QVBoxLayout(w)
    lay.addWidget(QLabel("pane"))
    ed = QLineEdit()
    lay.addWidget(ed)
    w.resize(520, 320)
    w.show()
    app.processEvents()
    return w, ed


def check(tag, widget):
    g = widget.grab().toImage()
    fill = tuple(g.pixelColor(g.width() // 2, 1).getRgb()[:3])
    border = tuple(g.pixelColor(0, g.height() // 2).getRgb()[:3])
    standoff = max(abs(a - b) for a, b in zip(fill, PANE))
    print("%-14s fill=%s border=%s pane=%s standoff=%d" % (tag, fill, border, PANE, standoff))
    ok = True
    if standoff < 3:
        print("FAIL %s: the fill is the pane colour (standoff %d), so the surface has no edge" % (tag, standoff))
        ok = False
    if border == fill:
        print("FAIL %s: the outermost pixel equals the fill, so there is no border" % tag)
        ok = False
    return ok


w, ed = pane()
pane_grab = w.grab().toImage()
from zcode.popup import CompletionPopup

pop = CompletionPopup(ed)
pop.set_suggestions([Sug("nour@example.com"), Sug("hassan@example.com")])
pop.setGeometry(60, 60, 320, 110)
pop.show()
app.processEvents()
app.processEvents()
ok1 = check("dropdown", pop)

from zcode.palette import _PaletteBase


class _P(_PaletteBase):
    def refill(self, _t):
        pass


pal = _P(w, "type a command")
pal.setGeometry(300, 120, 300, 150)
pal.show()
app.processEvents()
app.processEvents()
ok2 = check("palette", pal)


# the save confirmation: the guide measured it at (11,16,32) against panes at (13,20,38) - two
# levels apart, painted and still invisible. Same treatment, same measurement.
from zcode.confirm import NoticeDialog

box = NoticeDialog(w, "saved | اتحفظ", "the file was written | الملف اتكتب")
box.setGeometry(80, 80, 420, 190)
box.show()
app.processEvents()
app.processEvents()
g = box.grab().toImage()
fill = tuple(g.pixelColor(g.width() // 2, 8).getRgb()[:3])
border = tuple(g.pixelColor(0, g.height() // 2).getRgb()[:3])
page = tuple(pane_grab.pixelColor(20, 300).getRgb()[:3])
print("%-14s fill=%s border=%s page=%s standoff=%d"
      % ("save box", fill, border, page, max(abs(a - b) for a, b in zip(fill, page))))
ok3 = True
if max(abs(a - b) for a, b in zip(fill, page)) < 3:
    print("FAIL save box: the fill is within %d levels of the page behind it"
          % max(abs(a - b) for a, b in zip(fill, page)))
    ok3 = False
if border == fill:
    print("FAIL save box: the outermost pixel equals the fill, so there is no border")
    ok3 = False

print("FAILS: none" if (ok1 and ok2 and ok3) else "FAILS: elevation missing")
sys.exit(0 if (ok1 and ok2 and ok3) else 1)
