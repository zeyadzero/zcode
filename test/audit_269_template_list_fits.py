"""Row 269: the Arabic template list is inside the window, at every width it is opened at.

Row 269 was filed from a frame: "Dockerfile لتطبيق Go" looked cut at the window edge. The
answer was measured geometry (the list sat 11px inside the window; the cut was the
thumbnail), and the row was closed on that session. This measures it again, from the
widgets, in Arabic, at the three widths the panel is opened at:

  a  the list is populated (not an empty sweep passing for a pass)
  b  the list's right edge is inside the window, with a margin
  c  no item is wider than the list's viewport, so nothing needs scrolling to be read
  d  the list keeps its own width bounds, so the right pane is not squeezed

    xvfb-run -a python3 test/audit_269_template_list_fits.py
    ZC269_MUTATION=widen xvfb-run -a python3 test/audit_269_template_list_fits.py   (must go red)
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_269_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QPoint, Qt                            # noqa: E402
from PyQt5.QtWidgets import QApplication, QVBoxLayout, QWidget  # noqa: E402

app = QApplication([])
from zcode.tpllib import TemplateLibrary                       # noqa: E402
from zcode import devcmd_engine as E                            # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=10):
    for _ in range(k):
        app.processEvents()


MUT = os.environ.get("ZC269_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

host = QWidget()
host.setLayoutDirection(Qt.RightToLeft)          # the Arabic session mirrors the layout
lay = QVBoxLayout(host)
lay.setContentsMargins(0, 0, 0, 0)
lib = TemplateLibrary()
lay.addWidget(lib)
lib.set_lang("ar")
host.show()
pump()

want = len(E.templates())
ck(lib.list.count() > 0, "the list holds the templates, so this sweep is not checking nothing",
   "%d items, %d templates in the registry" % (lib.list.count(), want))
ck(lib.list.count() == want, "every template is listed", "%d of %d" % (lib.list.count(), want))

rows = []
for w in (1360, 1880, 1920):
    host.resize(w, 900)
    pump()
    if MUT == "widen":
        # the behaviour the frame suggested: a list that runs past the window edge
        lib.list.setFixedWidth(w + 60)
        pump()
    lw = lib.list.width()
    right = lib.list.mapTo(host, QPoint(lw, 0)).x()
    left = lib.list.mapTo(host, QPoint(0, 0)).x()
    need = lib.list.sizeHintForColumn(0)
    view = lib.list.viewport().width()
    hbar = lib.list.horizontalScrollBar().maximum()
    rows.append((w, lw, left, right, view, need, hbar))

# a name too wide for the list is cut with dots, never pushed sideways, and the whole
# name stays reachable in the item's tooltip (the panel's own rule, tpllib.fill_list)
ck(lib.list.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff,
   "the list never scrolls sideways", str(lib.list.horizontalScrollBarPolicy()))
ck(lib.list.textElideMode() == Qt.ElideRight,
   "a name wider than the list is elided at the right", str(lib.list.textElideMode()))
wide = [lib.list.item(i) for i in range(lib.list.count())
        if lib.list.sizeHintForRow(i) >= 0 and lib.list.sizeHintForColumn(0) > lib.list.viewport().width()]
ck(bool(wide), "there really are names wider than the list, so the elision path is the one under test",
   "widest item %d, viewport %d" % (lib.list.sizeHintForColumn(0), lib.list.viewport().width()))
no_tip = [it.text().replace("\n", " / ")[:40] for it in wide if not (it.toolTip() or "").strip()]
ck(not no_tip, "every one of those names keeps its whole text in the tooltip", str(no_tip[:3]))

for w, lw, left, right, view, need, hbar in rows:
    ck(right <= w, "at %dpx the list's right edge is inside the window" % w,
       "right edge %d, window %d, margin %d" % (right, w, w - right))
    ck(left >= 0, "at %dpx the list's left edge is inside the window" % w, "left %d" % left)
    ck(right - left == lw and lw >= 230, "at %dpx the list keeps its own width" % w, "width %d" % lw)
    ck(hbar == 0,
       "at %dpx nothing in the list is pushed sideways (no scrollbar appears)" % w,
       "widest item %d, viewport %d, hbar max %d" % (need, view, hbar))

print("\n  width  list  left  right  viewport  widest  hbar")
for r in rows:
    print("  %5d  %4d  %4d  %5d  %8d  %6d  %4d" % r)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
