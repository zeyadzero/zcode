"""Row 380: the save box paints its own surface, in the app's colours.

The box is opened non-modally and relied on the stylesheet alone. A window still has to paint its
own surface: the frame showed the editor's text reading through the labels, and the box's own grab
showed the platform's light grey where the app is dark. This measures the grab.
"""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_380_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QWidget
app = QApplication([])
from zcode import savefeedback
from zcode.theme import app_palette, DEFAULT_THEME

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

host = QWidget(); host.resize(900, 600); host.show()
path = os.path.join(os.environ["HOME"], "report.pdf")
open(path, "wb").write(b"%PDF-1.4\n%%EOF\n")
box = savefeedback.saved(host, path, note="1 page")
for _ in range(20):
    app.processEvents()
box.adjustSize()
img = box.grab().toImage()
w, h = img.width(), img.height()

corner = img.pixelColor(4, 4)
top = img.pixelColor(w // 2, 10)
body = img.pixelColor(w // 2, h // 2)

ck(corner.alpha() == 255, "the box's surface is opaque", corner.alpha())
ck(abs(corner.red() - top.red()) < 12 and abs(corner.green() - top.green()) < 12
   and abs(corner.blue() - top.blue()) < 12,
   "and it is one colour across the header", (corner.getRgb(), top.getRgb()))
want = app_palette(DEFAULT_THEME).color(app_palette(DEFAULT_THEME).Window)
ck(abs(corner.red() - want.red()) < 26 and abs(corner.green() - want.green()) < 26
   and abs(corner.blue() - want.blue()) < 26,
   "the surface is the theme's window colour, not the platform's", (corner.getRgb(), want.getRgb()))
ck(body.alpha() == 255, "the body is opaque too, so nothing behind reads through it", body.alpha())

# the box still says where the file went and still offers the folder
ck(any("open folder" in b.text().lower() or "افتح المجلد" in b.text() for b in box.action_buttons),
   "and it still offers the folder", [b.text() for b in box.action_buttons])
ck(w > 300 and h > 60, "and it is big enough to hold the sentence and the buttons", (w, h))
box.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
