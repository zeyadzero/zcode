"""Row 185: a card's host:port stays on ONE line and elides instead of wrapping.

The parent read it off the Arabic frame: a wrapped host looks like two machines. The row was
closed with a frame that is no longer on disk, so this measures the rule on the widget itself:
narrow it and the text is cut with an ellipsis, widen it and the whole text comes back, and
the full text is never lost.

    xvfb-run -a python3 test/audit_185_card_line_rule.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.remotedesktop import _ElidedLabel   # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


MUT = os.environ.get("ZC185_MUTATION", "")
print("mutation: %r" % (MUT or "none",))
if MUT == "plain":
    # the pre-fix behaviour: a plain label with word wrap - it wraps, it does not elide
    from PyQt5.QtWidgets import QLabel as _QL
    _ElidedLabel.setWordWrap = lambda self, on: _QL.setWordWrap(self, True)
    _ElidedLabel._apply = lambda self: _QL.setText(self, self._full)

FULL = "RDP · 192.168.1.20:3389"
lab = _ElidedLabel(FULL)
lab.show()
app.processEvents()

lab.resize(320, 22)
app.processEvents()
wide = lab.text()
ck(wide == FULL, "wide enough: the whole host:port is shown", repr(wide))
ck("\n" not in wide, "and it is one line")

lab.resize(120, 22)
app.processEvents()
narrow = lab.text()
ck(narrow != FULL, "narrow: the text was cut", repr(narrow))
ck(narrow.endswith("\u2026"), "the cut ends with an ellipsis, not a hard chop", repr(narrow))
ck("\n" not in narrow, "and it never wraps onto a second line", repr(narrow))
ck(lab._full == FULL, "the full text is still held, so nothing was lost", repr(lab._full))
ck(lab.height() <= 24, "the label's own height stayed one line", str(lab.height()))

lab.resize(320, 22)
app.processEvents()
ck(lab.text() == FULL, "widening it again brings the whole text back", repr(lab.text()))

# a very narrow card still shows something rather than an empty line
lab.resize(10, 22)
app.processEvents()
ck(len(lab.text()) > 0, "even at 10 px it shows something", repr(lab.text()))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
