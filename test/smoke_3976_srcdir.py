"""Row 227, first slice: the source drawn line by line puts an Arabic line at the
right edge and an English line at the left. Measured in pixels off the screen."""
import os, sys
# This one measures pixels off a real screen: `grabWindow` returns nothing under the
# offscreen platform, which reads as "only 1 line drawn" (a harness lie, proved 12 Dec
# 21:47 by running the same file under xvfb-run - 10 checks, 0 failed).
if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    print("smoke_3976_srcdir: run me under `xvfb-run -a python3 %s` - the offscreen "
          "platform does not composite grabWindow, so every pixel check would lie" % __file__)
    sys.exit(2)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
from zcode import srcdir

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

check("an Arabic line is right to left", srcdir.line_direction("- نقطة أولى") == Qt.RightToLeft)
check("an English line is left to right", srcdir.line_direction("- item one") == Qt.LeftToRight)
check("digits only stay left to right", srcdir.line_direction("- 123") == Qt.LeftToRight)

W, H = 600, 120
v = srcdir.SourceDirView("- نقطة أولى\n- item one\n- 123\n")
v.resize(W, H); v.move(0, 0); v.show()
app.processEvents()
img = QApplication.primaryScreen().grabWindow(0, 0, 0, W, H).toImage()
fm = v.fontMetrics()

def clusters():
    """Group the rows that carry ink into one cluster per drawn line."""
    rows = []
    for y in range(H):
        if any(img.pixelColor(x, y).lightness() < 120 for x in range(1, W - 1)):
            rows.append(y)
    groups, cur = [], [rows[0]] if rows else []
    for y in rows[1:]:
        if y - cur[-1] <= 2:
            cur.append(y)
        else:
            groups.append((cur[0], cur[-1]))
            cur = [y]
    if cur:
        groups.append((cur[0], cur[-1]))
    return groups


def runs(band):
    y0, y1 = band
    out, inside, start = [], False, 0
    for x in range(1, W - 1):
        ink = any(img.pixelColor(x, y).lightness() < 120 for y in range(y0, y1 + 1))
        if ink and not inside:
            inside, start = True, x
        elif not ink and inside:
            inside, start = False, out.append((start, x - 1))
    if inside:
        out.append((start, W - 2))
    return out


bands = clusters()
check("three drawn lines were found", len(bands) == 3, str(bands))
if len(bands) < 3:
    print("smoke_3976_srcdir: stopped, only %d lines drawn" % len(bands))
    sys.exit(1)
r_ar, r_en, r_num = runs(bands[0]), runs(bands[1]), runs(bands[2])
print("arabic row:", r_ar)
print("english row:", r_en)
print("numbers row:", r_num)
check("the Arabic line has ink", bool(r_ar))
check("the Arabic line ends at the right margin",
      bool(r_ar) and r_ar[-1][1] >= W - srcdir.MARGIN - 4, str(r_ar[-1] if r_ar else None))
check("the Arabic line starts in the right half",
      bool(r_ar) and r_ar[0][0] > W // 2, str(r_ar[0] if r_ar else None))
check("the English line starts at the left margin",
      bool(r_en) and r_en[0][0] <= srcdir.MARGIN + 6, str(r_en[0] if r_en else None))
check("the English line stays in the left half",
      bool(r_en) and r_en[-1][1] < W // 2, str(r_en[-1] if r_en else None))
check("the numbers line stays at the left",
      bool(r_num) and r_num[0][0] <= srcdir.MARGIN + 6, str(r_num[0] if r_num else None))

print("smoke_3976_srcdir: 10 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
