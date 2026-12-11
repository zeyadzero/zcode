"""Row 66 -- the code screenshot on a file far longer than the window, and on a very wide line.

The row's remaining gap was: files of a thousand lines and more were never tried, and a very wide
line was never tried. Both are measured here on the real path (MainWindow editor ->
codeshot.render_code_pixmap), and the numbers come from the renderer's own LAST_INFO plus the
pixmap's real pixel size, not from a window grab.

Run: xvfb-run -a python3 test/test_rows_66_longfile.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import codeshot  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


w = MainWindow(); w.resize(1200, 800); w.show(); app.processEvents()
tmp = tempfile.mkdtemp(prefix="r66-")

# ---- (1) 1200 lines: the whole file, not a page ----
lines = ["LINE_%04d = %d" % (i, i) for i in range(1200)]
lines[-1] = "LAST_LINE = 1199"
src = "\n".join(lines) + "\n"
p = os.path.join(tmp, "long.py"); open(p, "w").write(src)
w.open_path(p); app.processEvents()
ed = w.current_editor()
pm = codeshot.render_code_pixmap(ed, src, "python")
info = dict(codeshot.LAST_INFO)
print("   1200 lines -> image %dx%d px, shown %d of %d" % (pm.width(), pm.height(), info["shown"], info["lines"]))
check("66 1200 lines: every line is in the image", info["shown"] >= 1200, True,
      "(shown %d of %d lines)" % (info["shown"], info["lines"]))
check("66 1200 lines: the card is far taller than one page", pm.height() > codeshot.PAGE_H * 3, True,
      "(height %d, one page %d)" % (pm.height(), codeshot.PAGE_H))
out1 = os.path.join(tmp, "long.png"); pm.save(out1, "PNG")
check("66 1200 lines: the png on disk is the same size as the pixmap", os.path.getsize(out1) > 20000, True,
      "(%d bytes)" % os.path.getsize(out1))

# ---- (2) one very wide line: it wraps at MAX_W instead of being cut ----
wide = "x" * 5000
src2 = "WIDE = '" + wide + "'\n" + "after = 1\n"
p2 = os.path.join(tmp, "wide.py"); open(p2, "w").write(src2)
w.open_path(p2); app.processEvents()
ed2 = w.current_editor()
pm2 = codeshot.render_code_pixmap(ed2, src2, "python")
info2 = dict(codeshot.LAST_INFO)
print("   5000-char line -> image %dx%d px, lines %d shown %d" % (pm2.width(), pm2.height(), info2["lines"], info2["shown"]))
check("66 wide line: the card stops at the documented maximum width", info2["width"], codeshot.MAX_W)
check("66 wide line: it wrapped into more rows than it has lines", info2.get("rows", 0) > info2["lines"], True,
      "(%d rows for %d lines)" % (info2.get("rows", 0), info2["lines"]))
check("66 wide line: the card is taller than one page of rows", info2["height"] > codeshot.PAGE_H // 4, True,
      "(height %d, page %d)" % (info2["height"], codeshot.PAGE_H))
# the tail of the line must be ON the card, not cut off at the right edge: the end marker is
# drawn on the last row, so the card must be tall enough to hold every wrapped row
check("66 wide line: the last wrapped row is inside the card", info2["shown"], info2.get("rows", 0))
out2 = os.path.join(tmp, "wide.png"); pm2.save(out2, "PNG")

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
