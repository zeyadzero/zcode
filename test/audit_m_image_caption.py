"""Row 253: the image preview caption reads in one language, with its numbers intact.

The caption used " | " as a visual separator, which is also the language-pair separator,
so in Arabic it printed «بايت: %d» alone: no path, no dimensions, and the byte count with
no context. This opens the real preview from MainWindow and reads the caption it drew.

    python3 test/audit_m_image_caption.py
    BIPAIR_MUTATION=old python3 test/audit_m_image_caption.py   # must go red
"""
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_imgcap_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QLabel      # noqa: E402

app = QApplication([])
from zcode import i18n                                 # noqa: E402
from zcode.mainwindow import MainWindow                # noqa: E402

bad = 0
n = 0
AR = re.compile(r"[\u0600-\u06ff]")


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


# a real png on disk, made here so the caption's numbers are known
from PyQt5.QtGui import QPixmap, QPainter, QColor       # noqa: E402
png = os.path.join(os.environ["HOME"], "caption_probe.png")
pm = QPixmap(320, 200)
pm.fill(QColor("#2b6cb0"))
pm.save(png)
size = os.path.getsize(png)

w = MainWindow()
pump(1.2)
i18n.apply_language(w, "ar")
pump(0.6)


def caption_of(window):
    d = getattr(window, "_img_preview", None)
    if d is None:
        return None
    for lab in d.findChildren(QLabel):
        if lab.objectName() == "imagePreviewCaption":
            return lab.text()
    return None


print("mutation: %r" % (os.environ.get("BIPAIR_MUTATION", "none"),))
ck(w.preview_image(png), "the preview opens for a real png")
pump(0.6)
ar = caption_of(w)
print("arabic caption: %r" % (ar,))
ck(ar is not None, "the caption exists on the preview")
if ar:
    ck(AR.search(ar) is not None, "it is Arabic in Arabic mode")
    ck("bytes" not in ar, "it carries no English word for the size")
    ck(png in ar, "the path is still there")
    ck(("320 x 200" in ar) or ("320" in ar and "200" in ar),
       "the dimensions are still there")
    ck(str(size) in ar, "the byte count is still there", "size=%d" % size)

i18n.apply_language(w, "en")
pump(0.6)
en = caption_of(w)
print("english caption: %r" % (en,))
ck(en is not None and AR.search(en) is None, "the English caption holds no Arabic")
if en:
    ck("bytes" in en and png in en, "the English caption keeps the path and the size word")
w.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
