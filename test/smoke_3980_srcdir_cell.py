"""Row 227: the painted box of one character equals its cell on screen.

Everything here is read off the rendered image. The cell itself is computed by
the test from the layout's caret positions (not from the widget's own box code),
the painted box is found by diffing a plain grab against one with the selection,
and the caret column is found by diffing two grabs that differ only in where the
caret sits.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode import srcdir

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

TEXT = "- نقطة first\n- second first\n"
# Measured inside the real dialog, not a bare widget: the app theme gives the
# dialog a different font (Segoe UI, 18px row) from a bare widget (Sans Serif 9pt,
# 17px row), and the cell widths follow the font.
from zcode.srcdir import SourceViewDialog
from zcode.theme import qss, set_root_qss
dlg = SourceViewDialog(TEXT)
set_root_qss(dlg, qss())
dlg.resize(760, 420); dlg.show()
QTest.qWaitForWindowActive(dlg, 1500)
v = dlg.view
v.activateWindow(); v.setFocus(); QTest.qWait(200)
fm = v.fontMetrics()
raw, lay, d, start = v._lines[0]
ln = lay.lineAt(0)
x0 = v._origin(0)[0]
y0 = srcdir.MARGIN
band = range(y0 + 1, y0 + fm.height() - 1)

def cell_of(k):
    a = x0 + srcdir._x_of(ln.cursorToX(k))
    b = x0 + srcdir._x_of(ln.cursorToX(k + 1))
    return (min(a, b), max(a, b))

def plain_grab():
    v.set_caret(0); v.clearFocus(); QTest.qWait(100)
    img = v.grab().toImage()
    v.setFocus(); QTest.qWait(60)
    return img

def box_columns(s0, s1, plain):
    """Columns painted by the selection alone (no caret: focus is off)."""
    v.set_caret(s0); v.set_caret(s1, keep_anchor=True)
    v.clearFocus(); QTest.qWait(120)
    img = v.grab().toImage()
    v.setFocus(); QTest.qWait(60)
    return sorted({x for y in band for x in range(1, v.width() - 1)
                   if plain.pixel(x, y) != img.pixel(x, y)})

def caret_column(pos):
    """The column the caret is drawn in when it sits at pos.

    The caret is a full-height vertical line, so a column that differs from its
    row's background in almost every row of the band is the caret; the candidate
    nearest the caret's own x is the one to keep.
    """
    v.activateWindow(); v.setFocus(); QTest.qWait(120)
    v.set_caret(pos); QTest.qWait(120)
    img = v.grab().toImage()
    rows = list(band)
    from collections import Counter
    bg = Counter(img.pixel(x, y) for y in rows for x in range(1, v.width() - 1)).most_common(1)[0][0]
    cands = [x for x in range(1, v.width() - 1)
             if sum(1 for y in rows if img.pixel(x, y) != bg) >= 0.8 * len(rows)]
    if not cands:
        return None
    want = v.pos_to_point(pos).x()
    return min(cands, key=lambda x: abs(x - want))

plain = plain_grab()

# ---- one Arabic letter ------------------------------------------------
for k, label in ((5, "the Arabic letter \u0629"), (2, "the Arabic letter \u0646")):
    lo, hi = cell_of(k)
    cols = box_columns(k, k + 1, plain)
    print("  %-24s cell=(%.2f..%.2f) painted=(%s..%s)" %
          (label, lo, hi, cols[0] if cols else None, cols[-1] if cols else None))
    check("%s has a painted box" % label, bool(cols))
    if not cols:
        continue
    check("%s: the box starts at the cell's edge" % label,
          abs(cols[0] - round(lo)) <= 1, "box %d vs cell %.2f" % (cols[0], lo))
    check("%s: the box ends at the cell's other edge" % label,
          abs(cols[-1] + 1 - round(hi)) <= 1, "box ends %d vs cell %.2f" % (cols[-1] + 1, hi))
    for pos in (k, k + 1):
        cc = caret_column(pos)
        if cc is None:
            check("%s: the caret at %d was drawn at all" % (label, pos), False, "no caret column found")
            continue
        edge = round(lo) if abs(cc - round(lo)) < abs(cc - round(hi)) else round(hi)
        check("%s: the caret at %d sits on the box edge" % (label, pos),
              cc is not None and abs(cc - edge) <= 1, "caret %s edge %d" % (cc, edge))

# ---- one Latin letter -------------------------------------------------
k = 7                                   # the "f" of "first"
lo, hi = cell_of(k)
cols = box_columns(k, k + 1, plain)
print("  %-24s cell=(%.2f..%.2f) painted=(%s..%s)" %
      ("the Latin letter f", lo, hi, cols[0] if cols else None, cols[-1] if cols else None))
check("the Latin letter has a painted box", bool(cols))
check("the Latin letter: the box starts at the cell's edge",
      bool(cols) and abs(cols[0] - round(lo)) <= 1, str(cols[:1]))
check("the Latin letter: the box ends at the cell's other edge",
      bool(cols) and abs(cols[-1] + 1 - round(hi)) <= 1, str(cols[-1:] if cols else None))

# ---- the space at the seam is painted, not left as a hole -------------
cols = box_columns(5, 8, plain)
s_lo, s_hi = cell_of(6)                 # the space's own caret-to-caret distance
adv = fm.horizontalAdvance(" ")
seam = (round(cell_of(6)[1] - adv), round(cell_of(6)[1]))
print("  seam space: caret-to-caret %.2f, its advance %.2f, seam cell %s, painted groups %s" %
      (s_hi - s_lo, adv, seam,
       [(c, c) for c in cols if seam[0] <= c < seam[1]][:1] or "none"))
check("the selected space at the seam is painted",
      any(seam[0] <= c < seam[1] for c in cols), "painted %s..%s" % (cols[0] if cols else None, cols[-1] if cols else None))
check("the seam is painted across its whole advance",
      sum(1 for c in cols if seam[0] <= c < seam[1]) >= adv - 1,
      "%d of %d columns" % (sum(1 for c in cols if seam[0] <= c < seam[1]), adv))

print("smoke_3980_srcdir_cell: 14 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
