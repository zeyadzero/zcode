"""Row 253 frame: the image preview caption in Arabic, with path, size and byte count."""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_imgf_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication                     # noqa: E402
from PyQt5.QtGui import QPixmap, QColor                      # noqa: E402
app = QApplication([])
from zcode import i18n                                        # noqa: E402
from zcode.mainwindow import MainWindow                       # noqa: E402
from framekit import shoot                                    # noqa: E402

def pump(s):
    end = time.time() + s
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)

png = os.path.join(os.environ["HOME"], "screenshot_probe.png")
pm = QPixmap(480, 300); pm.fill(QColor("#2b6cb0")); pm.save(png)
w = MainWindow(); pump(1.2)
i18n.apply_language(w, "ar"); pump(0.6)
w.preview_image(png); pump(0.8)
d = w._img_preview
geo = d.frameGeometry()
info = shoot(lambda: d, "ar", "/downloads/reports/r141-image-caption-ar.png",
             size=(560, 420), title="Z Code - image preview: the caption in Arabic")
from PIL import Image                                          # noqa: E402
im = Image.open(info["path"])
pad = 70
im.crop((max(0, geo.x() - 8), max(0, geo.y() - 8),
         min(im.width, geo.x() + geo.width() + 8),
         min(im.height, geo.y() + geo.height() + pad))).save(info["path"])
print("dialog geometry:", geo.x(), geo.y(), geo.width(), geo.height())
print("caption:", [l.text() for l in d.findChildren(type(d.findChildren.__self__)) if False] or "see frame")
print("frame %s %s" % (info["capture"], info["path"]))
