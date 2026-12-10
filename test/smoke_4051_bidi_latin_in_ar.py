"""A Latin name inside an Arabic status line must read left to right, and the
Arabic words around it must keep their order.

Measured with QTextLayout on the label's own text in a right-to-left widget.
Three variants were measured before the fix: plain (both correct), LRE+isolate
(word order scrambled), RLO (Latin run reversed - the frame said "buhtig").
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QLabel
from PyQt5.QtGui import QTextLayout, QFont
from PyQt5.QtCore import Qt

app = QApplication(sys.argv[:1])
from zcode import i18n
i18n._CURRENT = "ar"

PAIR = "copied the value of '%s' to the clipboard | نُسخت قيمة '%s' إلى الحافظة"
bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1

_KEEP = []
def line(text):
    """The layout must outlive the line: a QTextLine is a view into its layout."""
    lay = QTextLayout(text, QFont("DejaVu Sans", 12))
    lay.beginLayout(); ln = lay.createLine(); ln.setLineWidth(4000); lay.endLayout()
    _KEEP.append(lay)
    return ln

def reading_order(text, words):
    ln = line(text); pos, out = 0, []
    for w in words:
        i = text.find(w, pos)
        if i < 0:
            continue
        out.append((w, ln.cursorToX(i)[0])); pos = i + len(w)
    return [w for w, _ in sorted(out, key=lambda t: -t[1])]

lab = QLabel(); lab.setLayoutDirection(Qt.RightToLeft)
i18n.set_textT(lab, PAIR % ("github", "github"))
shown = lab.text()
print("SHOWN", repr(shown))
ck("github" in shown, "the name survives whole in the status string")
ck("\u202e" not in shown and "\u202a" not in shown, "no direction override is wrapped around the sentence", repr(shown[:4]))
words = ["نُسخت", "قيمة", "إلى", "الحافظة"]
got = reading_order(shown, words)
print("ORDER", got)
ck(got == words, "the Arabic words keep their order", str(got))
lnx = line(shown)
xg = lnx.cursorToX(shown.index("github"))[0]
xq = lnx.cursorToX(shown.index("قيمة"))[0]
xi = lnx.cursorToX(shown.index("إلى"))[0]
print("X github=%.1f قيمة=%.1f إلى=%.1f" % (xg, xq, xi))
ck(xi < xg < xq, "the name sits between قيمة and إلى, where the sentence puts it",
   "github %.1f, قيمة %.1f, إلى %.1f" % (xg, xq, xi))
ln = line(shown)
i = shown.index("github")
seq = [round(ln.cursorToX(i + k)[0], 1) for k in range(6)]
print("SEQ", seq)
ck(all(seq[k] < seq[k + 1] for k in range(5)), "all six letters advance rightwards", str(seq))

i18n._CURRENT = "en"
lab2 = QLabel(); i18n.set_textT(lab2, PAIR % ("github", "github"))
ck("copied the value of 'github'" in lab2.text(), "the English line is untouched", repr(lab2.text()[:40]))
i18n._CURRENT = "ar"
print("%d checks, %d failed" % (7, bad))
sys.exit(1 if bad else 0)
