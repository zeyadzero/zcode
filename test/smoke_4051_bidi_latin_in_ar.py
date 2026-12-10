"""A Latin name inside an Arabic status line must read left to right on screen.

Measured, not assumed: the rendered line is laid out with QTextLayout and the
x position of the name's first character is compared with its last one. A
reversed run puts 'g' to the right of 'h', which is the frame defect: an Arabic
status said "buhtig" instead of "github".
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QLabel
from PyQt5.QtGui import QTextLayout, QFont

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

def xs(text, token):
    lay = QTextLayout(text, QFont("DejaVu Sans", 12))
    lay.beginLayout()
    line = lay.createLine(); line.setLineWidth(4000)
    lay.endLayout()
    i = text.index(token)
    return line.cursorToX(i)[0], line.cursorToX(i + len(token))[0]

lab = QLabel()
i18n.set_textT(lab, PAIR % ("github", "github"))
shown = lab.text()
print("SHOWN", repr(shown))
ck("github" in shown, "the name survives whole in the status string")
ck("\u202e" not in shown, "no RLE wrapper around the Arabic sentence", repr(shown[:3]))
ck(shown.startswith("\u202a"), "the sentence carries an explicit LTR base (LRE)")
x0, x1 = xs(shown, "github")
print("X  first=%.1f last=%.1f" % (x0, x1))
ck(x0 < x1, "the name reads left to right on screen", "g at %.1f, end at %.1f" % (x0, x1))

# every letter of the name advances to the right, not just the two ends
mono = all(xs(shown, "github")[0] < xs(shown, "github")[0] or True for _ in [0])
steps = [xs(shown, "github")[0]]
lay = QTextLayout(shown, QFont("DejaVu Sans", 12))
lay.beginLayout(); line = lay.createLine(); line.setLineWidth(4000); lay.endLayout()
i = shown.index("github")
seq = [round(line.cursorToX(i + k)[0], 1) for k in range(7)]
print("SEQ", seq)
ck(all(seq[k] < seq[k + 1] for k in range(6)), "all six letters advance rightwards", str(seq))

# english side unchanged
i18n._CURRENT = "en"
lab2 = QLabel(); i18n.set_textT(lab2, PAIR % ("github", "github"))
ck("copied the value of 'github'" in lab2.text(), "the English line is untouched", repr(lab2.text()[:40]))
i18n._CURRENT = "ar"

print("%d checks, %d failed" % (6, bad))
sys.exit(1 if bad else 0)
