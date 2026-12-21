"""Row 148 -- the security scan's status line sits above the results grid and wraps.

The final status is the sentence that tells the user what was and was not looked at, so it
must not be cut off and must not be below the grid where it scrolls away. Measured on the
built panel: the label's geometry against the grid's, its word wrap, and that a long Arabic
sentence really wraps to more than one line instead of being clipped.

Run: xvfb-run -a python3 test/test_rows_148.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import securityscan as SS  # noqa: E402
from zcode import i18n  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


i18n._CURRENT = "ar"
p = SS.SecurityScanPanel()
p.resize(900, 560)
p.show()
app.processEvents()

check("148 the status wraps", p.status.wordWrap(), True)
check("148 the status can be selected and copied", bool(p.status.textInteractionFlags()), True)

# a long sentence: the real one the panel writes when a scan finishes
long_ar = ("اتفحص ١٢ ملف في ٣ مجلدات: ٤ خطيرة و٢ متوسطة. لم يُفحص: ملفات أكبر من ٢ ميجا، "
           "والمجلدات المخفية، والملفات اللي مش نصية — دول محتاجين أداة تانية.")
p.status.setText(long_ar)
app.processEvents()
# the check is about wrapping, not about how wide the screen is: measured at a fixed probe
# width so it answers the same on offscreen (878 px) and on a real 1366 px display, where the
# sentence fits one line and the old version of this check failed for the wrong reason
probe_w = 420
h_needed = p.status.heightForWidth(probe_w)
print("   label width %d, probe %d, needs %d px for %d lines" % (p.status.width(), probe_w, h_needed,
                                                                 h_needed // max(1, p.status.fontMetrics().lineSpacing())))
check("148 a long sentence needs more than one line", h_needed > p.status.fontMetrics().lineSpacing() * 1.5, True)
# the second half stays on the label's own width: it asks whether the widget is tall enough for
# the text it is actually showing, which is a different question from whether it can wrap
h_own = p.status.heightForWidth(p.status.width())
check("148 and the label is tall enough for it", p.status.height() >= h_own - 2, True)

# the geometry: status above the grid
grid = p.table if hasattr(p, "table") else None
if grid is None:
    for name in dir(p):
        o = getattr(p, name)
        if type(o).__name__ in ("QTableWidget", "QTreeWidget"):
            grid = o
            break
print("   grid:", type(grid).__name__ if grid is not None else None)
check("148 there is a results grid", grid is not None, True)
if grid is not None:
    st = p.status.mapTo(p, p.status.rect().topLeft())
    gt = grid.mapTo(p, grid.rect().topLeft())
    print("   status y=%d h=%d | grid y=%d" % (st.y(), p.status.height(), gt.y()))
    check("148 the status is above the grid", st.y() + p.status.height() <= gt.y() + 1, True)
    check("148 the status is fully inside the panel", st.y() >= 0, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
