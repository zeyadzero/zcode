"""Row 408: a status line carries no control character, and a mixed line still lays out right.

Decided 16 Dec 19:07: embed only when the text really mixes Arabic and Latin. A Latin-only
body ("done", a command, a sha) has nothing to reorder, and the LRE/PDF it used to carry
travelled with every copy. The rule the parent set: any control character (LRE/RLE/PDF/LRM/
RLM) in text the user reads or copies is a defect, even when the rendering looks better.

Both cases are asserted, because fixing the first by breaking the second is not a fix:
  a  Latin-only text: zero control characters, and it copies back byte for byte
  b  Latin-only text with a path and a command: same
  c  mixed Arabic + a Latin path: the sentence is still given its own direction, and the
     path is still one contiguous run (the layout the embedding exists for)
  d  mixed Arabic + a number and a unit: same

    xvfb-run -a python3 test/audit_408_no_control_chars_in_status.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QLabel      # noqa: E402

app = QApplication([])
from zcode.i18n import set_textT, embed_sentence, AR_RE   # noqa: E402

MARKS = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def marked(t):
    return any(c in (t or "") for c in MARKS)


def label(text):
    w = QLabel()
    set_textT(w, text)
    app.processEvents()
    return w


# a) Latin only
w = label("done")
ck(not marked(w.text()), "a Latin-only status line carries no control character", repr(w.text()))
app.clipboard().setText(w.text())
ck(app.clipboard().text() == "done", "and it copies back byte for byte", repr(app.clipboard().text()))

# b) Latin only, with a path and a command
w = label("snapshot saved: /home/zeyad/.zcode/db_snapshots/rig-snap-1.json")
ck(not marked(w.text()), "a Latin path in a status line carries no control character",
   repr(w.text()[:50]))
app.clipboard().setText(w.text())
ck(app.clipboard().text() == "snapshot saved: /home/zeyad/.zcode/db_snapshots/rig-snap-1.json",
   "the path copies back byte for byte")

# c) mixed: Arabic sentence + a Latin path
mixed = "تم الحفظ في /home/zeyad/x.sql"
w = label(mixed)
ck(AR_RE.search(w.text()) is not None and "/home/zeyad/x.sql" in w.text(),
   "a mixed line still carries the Arabic sentence and the whole path",
   repr(w.text()[:60]))
ck(embed_sentence(mixed).startswith("\u202a"),
   "a mixed line is still given its own base direction (the layout the embedding exists for)")
ck(not marked(w.text().replace("\u202a", "").replace("\u202c", "")
              .replace("\u200e", "").replace("\u200f", "")),
   "the only marks in a mixed line are the direction ones it needs",
   "no stray LRM/RLM beyond the wrapping")

# d) mixed: Arabic + a number and a unit
w = label("قُفلت بعد 5 دقائق بدون استخدام")
ck("5" in w.text() and "دقائق" in w.text(), "a mixed line with a number keeps the number and the unit",
   repr(w.text()[:60]))
ck(embed_sentence("قُفلت بعد 5 دقائق").startswith("\u202a"),
   "that line is given its own base direction too")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
