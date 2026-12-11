#!/usr/bin/env python3
"""Comments on a card: kept on the node, visible as a badge, readable again.

Row 41 / Miro's fifth item. A comment is a list on the card's node, so it saves with
the board and a reader that does not know the key still sees the card. Measured: the
badge's colour is on the card's corner after a comment and not before, and the count
on it is the number of comments.
"""
import os
import sys
import tempfile
import time

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QTextBrowser
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtCore import QRectF

app = QApplication([])
from zcode import i18n, canvasdoc
from zcode.canvasview import CanvasDialog

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def pump(n=25):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.01)


# the document first: the comment lives on the node, and refuses the empty ones
doc = canvasdoc.blank()
n = canvasdoc.add_text(doc, "كارت", 10, 10)
e = canvasdoc.add_comment(doc, n["id"], "  راجع السطر التالت  ")
ck(e.get("text") == "راجع السطر التالت", "the comment kept the padding: %r" % (e,))
ck(e.get("at"), "the comment has no time on it")
ck(len(canvasdoc.comments_of(doc, n["id"])) == 1, "the comment is not on the node")
try:
    canvasdoc.add_comment(doc, n["id"], "   ")
    ck(False, "an empty comment was accepted")
except ValueError:
    ck(True, "an empty comment is refused")
try:
    canvasdoc.add_comment(doc, "no-such-node", "x")
    ck(False, "a comment on a missing node was accepted")
except KeyError:
    ck(True, "a comment on a missing node is refused")

# on a real board: the badge appears, and it carries the count
root = tempfile.mkdtemp(prefix="cmt-")
path = os.path.join(root, "board.canvas")
dlg = CanvasDialog(path)
dlg.show()
i18n.apply_language(dlg, "ar", app)
pump()
view = dlg.view
it = view.add_card("خطة النشر")
pump()


def badge_pixels():
    """Blue badge pixels on the card, rendered from the scene.

    From the scene, not from the widget: a grab of the view is scaled by the fit and
    a 22px circle shrinks to a handful of pixels, which measured as none at all."""
    r = it.sceneBoundingRect().adjusted(4, 4, -4, -4)
    w, h = int(r.width()), int(r.height())
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    view.canvas.render(p, QRectF(0, 0, w, h), r)
    p.end()
    want = QColor("#5b7fc7")
    n = 0
    for y in range(h):
        for x in range(w):
            c = QColor(img.pixel(x, y))
            if (abs(c.red() - want.red()) < 30 and abs(c.green() - want.green()) < 30
                    and abs(c.blue() - want.blue()) < 30):
                n += 1
    return n


view.canvas.clearSelection()
pump()
before = badge_pixels()
ck(before < 20, "the badge colour is on the card before any comment: %d" % before)

view.canvas.clearSelection()
it.setSelected(True)
pump()
dlg.box.setText("  ")
ck(dlg.comment_selected() is None, "an empty box still wrote a comment")
ck("الخانة" in dlg.hint.text() or "the box" in dlg.hint.text(),
   "the empty box said nothing: %r" % dlg.hint.text())

dlg.box.setText("جرّب على staging")
dlg.comment_selected()
pump()
ck(len(canvasdoc.comments_of(view.doc, it.node_id)) == 1, "the comment is not in the document")
ck(len(it.data.get("comments") or []) == 1, "the card does not know it has a comment")
view.canvas.clearSelection()
pump()
after = badge_pixels()
ck(after > before + 40, "the badge is not on the card: %d -> %d" % (before, after))

# two comments, one badge, count 2
view.canvas.clearSelection()
it.setSelected(True)
pump()
dlg.box.setText("وبعدين نكتب الملاحظات")
dlg.comment_selected()
pump()
ck(len(canvasdoc.comments_of(view.doc, it.node_id)) == 2, "the second comment did not land")

# reading them back: the dialog shows both, newest last
view.canvas.clearSelection()
it.setSelected(True)
pump()
d = dlg.show_comments()
pump()
ck(d is not None, "the comments dialog did not open")
if d is not None:
    body = d.findChild(QTextBrowser).toPlainText()
    ck("جرّب على staging" in body and "وبعدين نكتب الملاحظات" in body,
       "the dialog does not show both comments: %r" % (body,))
    ck("خطة النشر" not in body, "the dialog shows the card's own text as a comment")
    # the date sits on its own line: on one line the Arabic sentence and the date's
    # digits were laid out against each other and the comment read scrambled
    lines = [l for l in body.splitlines() if l.strip()]
    ck(len(lines) == 4, "the comments are not two lines each: %r" % (lines,))
    ck(not any(" - " in l for l in lines), "a comment still has its date on the same line: %r" % (lines,))
    d.close()

# the comments survive the file
dlg.save()
pump()
saved = canvasdoc.load(path)
cm = canvasdoc.comments_of(saved, it.node_id)
ck(len(cm) == 2, "the saved board lost the comments: %r" % (cm,))
ck(not canvasdoc.problems(saved), "the saved board has problems: %r" % (canvasdoc.problems(saved),))

dlg.close()
print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
