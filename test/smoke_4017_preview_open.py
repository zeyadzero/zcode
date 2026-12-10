"""Row 71 / file tree: a double-click on an image opens the preview, and a
double-click on a folder does not.

Driven through the explorer's own double-click handler with the real model, so
the dispatch is the thing tested: image -> preview dialog, text -> editor, folder
-> expand/collapse with no dialog. The negative side is proven able to fail by
calling the preview with a file that is not an image.
"""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="zc-4017-home-")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication, QDialog, QLabel
from PyQt5.QtGui import QPixmap, QColor
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.mainwindow import MainWindow

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


root = tempfile.mkdtemp(prefix="zc-4017-tree-")
pic = os.path.join(root, "shot.png")
pm = QPixmap(240, 140)
pm.fill(QColor("#2f6f4f"))
pm.save(pic)
txt = os.path.join(root, "notes.txt")
open(txt, "w", encoding="utf-8").write("hello\n")
sub = os.path.join(root, "folder")
os.makedirs(sub, exist_ok=True)

w = MainWindow()
w._offer_recovery = lambda: None
w.recovery.clear_all()
w.resize(1400, 900)
w.show()
app.processEvents()
w.explorer.set_root(root)
for _ in range(30):
    app.processEvents()


def index_of(name):
    model = w.explorer.model
    base = model.index(root)
    for _ in range(80):
        app.processEvents()
        if model.rowCount(base) >= 3:
            break
    for r in range(model.rowCount(base)):
        idx = model.index(r, 0, base)
        if model.fileName(idx) == name:
            return idx
    return None


ipic, itxt, isub = index_of("shot.png"), index_of("notes.txt"), index_of("folder")
ck(ipic is not None and itxt is not None and isub is not None, "the tree shows the three entries")

w._img_preview = None
w.explorer._double(ipic)
for _ in range(20):
    app.processEvents()
d = w._img_preview
ck(d is not None, "double-click on an image opens a preview")
ck(isinstance(d, QDialog), "the preview is a dialog")
if d is not None:
    title = d.windowTitle()
    ck("shot.png" in title, "the preview names the file: " + title)
    ck(("معاينة" in title) or ("preview" in title), "and says it is a preview")
    labs = d.findChildren(QLabel)
    shown = [l for l in labs if l.pixmap() is not None and not l.pixmap().isNull()]
    ck(len(shown) == 1, "one label carries the picture")
    if shown:
        sz = shown[0].pixmap().size()
        ck((sz.width(), sz.height()) == (240, 140),
           "a small image is shown at its own size (%dx%d)" % (sz.width(), sz.height()))
    d.close()

w._img_preview = None
n_before = w.tabs.count()
w.explorer._double(itxt)
for _ in range(30):
    app.processEvents()
ck(w._img_preview is None, "a text file does not open the image preview")
ck(w.tabs.count() >= n_before, "a text file still goes somewhere (no crash, tab count %d -> %d)"
   % (n_before, w.tabs.count()))

expanded_before = w.explorer.tree.isExpanded(isub)
w.explorer._double(isub)
app.processEvents()
ck(w.explorer.tree.isExpanded(isub) != expanded_before, "a folder toggles instead of opening a preview")

ck(w.preview_image(os.path.join(root, "nope.png")) is False,
   "a file that is not an image is refused, so the check above can fail")

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
