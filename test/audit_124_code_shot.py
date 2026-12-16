"""Row 124: a long file goes through the code-shot renderer whole, and the image is usable.

The row was driven on the rig with a 502-line file. This drives the renderer with the same shape
of file and measures what the image has to be: a real pixmap wider and taller than a single
screenful, the card's own padding, and every line accounted for rather than cut at the page.
"""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_124_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import codeshot

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

text = "\n".join("def f%d(x):\n    return x * %d  # line %d" % (i, i, i) for i in range(1, 252))
lines = len(text.splitlines())
ck(lines >= 500, "the sample is a long file (%d lines)" % lines, lines)

from zcode.editor import CodeEditor
ed = CodeEditor(None)
ed.setText("x")
pm = codeshot.render_code_pixmap(ed, text, "python")
ck(not pm.isNull(), "the renderer returns a pixmap", pm.size())
ck(pm.width() >= 420, "at least the card's minimum width", pm.width())
ck(pm.height() > 1000, "and taller than a screenful, because the file is long", pm.height())

# the whole file is in it: the height grows with the line count, it is not cut at a page
short = codeshot.render_code_pixmap(ed, "print(1)\n" * 10, "python")
ck(pm.height() > short.height() * 4, "a long file's card is much taller than a short one's",
   (pm.height(), short.height()))

# a single very long line does not run off the card: the width is capped
wide = codeshot.render_code_pixmap(ed, "x = '" + "a" * 5000 + "'\n", "python")
# the card adds its own padding around the text column, so the cap is the column plus that
ck(wide.width() <= codeshot.MAX_W + 80, "one huge line is capped at the card's max width",
   (wide.width(), codeshot.MAX_W))

# and it writes a real image file where it is told to
out = os.path.join(tempfile.mkdtemp(), "shot.png")
ok = pm.save(out, "PNG")
ck(ok and os.path.getsize(out) > 5000, "the pixmap saves as a real PNG", (ok, os.path.getsize(out) if os.path.exists(out) else 0))
head = open(out, "rb").read(8)
ck(head == b"\x89PNG\r\n\x1a\n", "with a PNG signature", head)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
