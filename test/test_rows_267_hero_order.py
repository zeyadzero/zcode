"""Row 267: the Command Center hero title must DRAW «مركز أوامر DevOps» in that order,
and the «و Linux» pair must not be split across two lines.

The measurement is on the drawn line, not on the stored string: QTextLayout lays the real
label's text out with the real label's font and direction, and cursorToX gives where each
segment actually lands. Under a left-to-right paragraph the Arabic run is pushed to the left
and «DevOps» ends up first (measured: centre=113.9 devops=121.8), which is exactly the
reversal he reported. If anyone sets that label back to LTR, check 3 goes red even though
the string is still perfect.

Check 5 catches the other half of what the frame showed: the line broke after «و» and left
«Linux» alone on the second line (and «RedHat» alone under the subtitle), because a plain
space after «و» is a legal break point.
"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-267-")

from PyQt5.QtWidgets import QApplication, QLabel
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QTextLayout, QTextOption

app = QApplication.instance() or QApplication([])
from zcode import i18n, devcmd
i18n._CURRENT = "ar"

FAIL = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s   got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        FAIL.append(name)


def lines_of(lab, width=None):
    lay = QTextLayout(lab.text(), lab.font())
    opt = QTextOption()
    opt.setTextDirection(lab.layoutDirection())
    opt.setWrapMode(QTextOption.WordWrap)
    lay.setTextOption(opt)
    lay.setCacheEnabled(False)
    lay.beginLayout()
    out = []
    while True:
        ln = lay.createLine()
        if not ln.isValid():
            break
        ln.setLineWidth(width if width else lab.width())
        out.append((ln.textStart(), ln.textLength(), ln))
    lay.endLayout()
    return lay, out


def drawn_x(lab, lay, ln, sub):
    """x where `sub` is DRAWN on this line, or None when it is not on this line."""
    start, length, line = ln
    text = lab.text()
    i = text.find(sub)
    if i < 0 or i < start or i + len(sub) > start + length:
        return None
    x, _ = line.cursorToX(i - start)
    return x


panel = devcmd.CommandPanel()
panel.resize(420, 700)
# HERO_LTR=1 is the red proof for check 4: the same label with a left-to-right paragraph.
i18n.apply_direction(panel, "en" if os.environ.get("HERO_LTR") == "1" else "ar")
panel.show()
for _ in range(20):
    app.processEvents()

lab = panel.findChild(QLabel, "dcHeroT")
sub = panel.findChild(QLabel, "dcHeroS")
check("267 the hero title exists", lab is not None, True)

text = lab.text()
check("267 the stored title is the logical order", text.startswith("مركز أوامر") and "DevOps" in text, True)
check("267 the title label follows the Arabic direction", lab.layoutDirection() == Qt.RightToLeft, True)

# The order question only exists on a line that actually carries both words. On the real
# display the app font is 9 pt and the label comes out 197 px wide, so the title wraps after
# «أوامر» and DevOps is not on line 1 at all - the old check compared a number against None
# and went red on a label whose direction was already right (check 3 above). Measured at the
# width that holds the whole title instead, which is the only width where the two words can
# be ordered at all. It still goes red under a left-to-right paragraph: HERO_LTR=1 below.
one_line = max(lab.width(), int(lab.fontMetrics().horizontalAdvance(text)) + 8)
lay, lns = lines_of(lab, one_line)
first = lns[0]
xc = drawn_x(lab, lay, first, "مركز")
xd = drawn_x(lab, lay, first, "DevOps")
print("   drawn at %d px: centre=%s devops=%s  (%r)" % (one_line, xc, xd, text[first[0]:first[0] + first[1]]))
check("267 the title draws مركز to the RIGHT of DevOps", xc is not None and xd is not None and xc > xd, True)

# 5. «و Linux» is one unbreakable pair. Two ways to catch the break: the stored string may
#    not carry a plain space between the conjunction and a Latin word, and at the widths the
#    panel really takes (the frame that opened this row was 268 px) no line may be left with
#    the bare Latin word or with a lone «و».
import re
for name, w in (("title", lab), ("subtitle", sub)):
    plain = re.findall("و [A-Za-z]", w.text())
    check("267 the %s joins «و» to the Latin word with no break space" % name, plain, [])
    seen = {}
    for width in (200, 232, 268, 300, 340):
        _, ls = lines_of(w, width)
        t = w.text()
        seen[width] = [t[s:s + n] for s, n, _ in ls]
        bad = []
        for i, x in enumerate(seen[width]):
            st = x.strip()
            if re.match(r"^[A-Za-z]+$", st):          # a bare Latin word alone on a line
                bad.append(st)
            if re.search(r"(^|\s)و$", st) and i + 1 < len(seen[width]) and \
                    re.match(r"[A-Za-z]", seen[width][i + 1].strip()):
                bad.append(st + " / " + seen[width][i + 1].strip())   # break between «و» and the word
        check("267 the %s has no orphan line at %d px" % (name, width), bad, [])
    print("   %s at 268 px: %r" % (name, seen[268]))

# 6. nothing is clipped: every drawn line fits inside the label
for name, w in (("title", lab), ("subtitle", sub)):
    _, ls = lines_of(w)
    wide = [(s, round(ln.naturalTextWidth(), 1)) for s, n, ln in ls if ln.naturalTextWidth() > w.width() + 1]
    check("267 the %s fits its label width (%d px)" % (name, w.width()), wide, [])

print()
if FAIL:
    print("FAILED (%d): %s" % (len(FAIL), "; ".join(FAIL)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
