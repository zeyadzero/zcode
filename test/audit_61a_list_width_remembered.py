"""Row 61a: the template list's width is the width the user left it at.

Row 61a was filed about long template names being cut at the narrow end of the splitter.
Measured here, the cut is the intended elide (ElideRight, whole name in the tooltip) and it
was 38 of 89 names at the old 230px floor, 11 at the default 280px. The real defect next to
it was that the splitter did not remember: a user who widened the list to read the names got
the narrow list back on the next launch. This measures both:

  a  the floor is 264px, not 230 - the default list now shows the common names whole
  b  at 264px fewer names are cut than at 230px (the floor change is measured, not asserted)
  c  a name wider than the list is elided at the right and keeps its whole text in the tooltip
     - the behaviour the row is closed on
  d  widen the list, close, reopen: the list comes back at the width it was left at

    xvfb-run -a python3 test/audit_61a_list_width_remembered.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc_61a_")
os.environ["HOME"] = HOME          # QSettings writes here, so the test cannot touch the real one
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                                        # noqa: E402
from PyQt5.QtWidgets import QApplication, QSplitter, QVBoxLayout, QWidget   # noqa: E402

app = QApplication([])
from zcode.tpllib import TemplateLibrary                           # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


def build():
    host = QWidget()
    host.setLayoutDirection(Qt.RightToLeft)
    lay = QVBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    lib = TemplateLibrary()
    lay.addWidget(lib)
    lib.set_lang("ar")
    host.resize(1000, 800)
    host.show()
    pump()
    return host, lib


def cut_at(lib, width):
    """How many of the list's names are wider than the list at this width."""
    lib.list.setFixedWidth(width)
    pump()
    fm = lib.list.fontMetrics()
    view = lib.list.viewport().width()
    cut = 0
    for i in range(lib.list.count()):
        lines = lib.list.item(i).text().split("\n")
        if max(fm.boundingRect(t).width() for t in lines) > view:
            cut += 1
    return cut, view


host, lib = build()
ck(lib.list.count() > 0, "the list holds the templates, so this sweep is not checking nothing",
   "%d items" % lib.list.count())

# a) the floor
ck(lib.list.minimumWidth() == 264, "the list's floor is 264px, not the old 230px",
   "minimumWidth %d" % lib.list.minimumWidth())

# b) the floor change is measured
cut230, view230 = cut_at(lib, 230)
cut264, view264 = cut_at(lib, 264)
ck(cut230 > 0 and cut264 > 0,
   "there really are names wider than the list at both widths (the elide path is under test)",
   "230px: %d of %d, viewport %d" % (cut230, lib.list.count(), view230))
ck(cut264 < cut230, "the 264px floor cuts fewer names than 230px did",
   "%d at 264px vs %d at 230px" % (cut264, cut230))

# c) the behaviour row 61a is closed on
lib.list.setFixedWidth(264)
pump()
lib.list.setMinimumWidth(264)
lib.list.setMaximumWidth(340)
ck(lib.list.textElideMode() == Qt.ElideRight, "a name wider than the list is elided at the right",
   str(lib.list.textElideMode()))
ck(lib.list.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff,
   "and the list never scrolls sideways", str(lib.list.horizontalScrollBarPolicy()))
no_tip = [lib.list.item(i).text().split("\n")[0] for i in range(lib.list.count())
          if not (lib.list.item(i).toolTip() or "").strip()]
ck(not no_tip, "every item keeps its whole text in the tooltip", str(no_tip[:3]))

# d) widen, close, reopen
WANT = 330
sp = lib.list.parent()             # the splitter the list sits in - found by structure, not by a
                                   # private name, so the test drives the panel the way a user does
ck(isinstance(sp, QSplitter), "the list sits in a splitter", type(sp).__name__)
sp.setSizes([WANT, max(1, sp.width() - WANT)])
pump()
left_at = lib.list.width()
ck(abs(left_at - WANT) <= 3, "the list can be dragged wide", "width %d, asked %d" % (left_at, WANT))
getattr(lib, "_save_tpl_split", lambda: None)()
host.close()
pump()
del host, lib

host2, lib2 = build()
got = lib2.list.width()
ck(abs(got - left_at) <= 3, "after closing and reopening, the list comes back at the width it was left at",
   "reopened at %d, left at %d" % (got, left_at))
host2.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
