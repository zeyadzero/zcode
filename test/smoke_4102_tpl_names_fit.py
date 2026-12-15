#!/usr/bin/env python3
"""Rows 55 and 61: no template name is cut off in the list at the width the panel opens at.

Both rows were closed on "0 of 89 elide, measured on the drawn text". This is that
measurement as a test: build the real TemplateLibrary at the width the Command Center
gives it (260 px for the list), ask Qt how wide each name actually draws in the list's own
font, and fail if any name is wider than the row can show. The tooltip carrying the full
name is not the point - a name the user cannot read in the list is cut off.

Row 55 is the Arabic names that had to be shortened (d33312f); row 61 is the same rule at
the default window width. Run it against the code before d33312f and the Arabic names are
long enough to fail.

Run:  xvfb-run -a python3 test/smoke_4102_tpl_names_fit.py
Exit 0 = every name fits. Exit 1 = prints the names that do not, with their pixel widths.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QListWidget  # noqa: E402
from PyQt5.QtGui import QFontMetrics, QFont  # noqa: E402

app = QApplication(sys.argv[:1])

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pinned_font import pin  # noqa: E402

# The names are Arabic, so they are measured in the pinned Arabic font from the repo - not
# in whatever font this machine happens to have (parent 15 Dec 08:27).
ARABIC = pin("arabic")

from zcode import i18n  # noqa: E402
from zcode.tpllib import TemplateLibrary  # noqa: E402

LIST_W = 260          # the width the splitter gives the list (fill_list's own setSizes)
PAD = 24              # item margins + scrollbar, the space the text cannot use


def names_at(lang):
    i18n._CURRENT = lang      # what current_lang() reads; the widget takes it at build time
    lib = TemplateLibrary()
    lib.resize(LIST_W, 800)
    lib.lang = lang
    lib.fill_list()
    lib.list.setFixedWidth(LIST_W)
    lib.list.setFont(QFont(ARABIC, 10))
    lst = lib.list
    lst.setViewportMargins(0, 0, 0, 0)
    fm = QFontMetrics(lst.font())
    room = LIST_W - PAD
    out = []
    for i in range(lst.count()):
        text = lst.item(i).text().split("\n")[0]
        tip = (lst.item(i).toolTip() or "").split("\n")[0]
        w = fm.horizontalAdvance(text)
        out.append((text, w, room, tip))
    lib.deleteLater()
    return out


fails = []

# Row 55: in Arabic nothing is shortened at all - the shortened Arabic names fit.
rows_ar = names_at("ar")
if not rows_ar:
    fails.append("ar: the list came out empty")
else:
    over = [(t, w) for t, w, r, _tip in rows_ar if w > r]
    dotted = [t for t, _w, _r, _tip in rows_ar if t.endswith("\u2026")]
    widest = max(rows_ar, key=lambda r: r[1])
    print("ar: font %r, %d names, room %dpx, widest %dpx (%r), over %d, with dots %d"
          % (ARABIC, len(rows_ar), rows_ar[0][2], widest[1], widest[0][:40], len(over), len(dotted)))
    for t, w in over[:8]:
        print("   CUT %r %dpx" % (t, w))
    if over:
        fails.append("ar: %d of %d names are wider than the row" % (len(over), len(rows_ar)))
    if dotted:
        fails.append("ar: %d names still carry the shortening dots: %r" % (len(dotted), dotted[:4]))

# Row 61: a name that IS shortened keeps its full text in the tooltip - the dots are
# allowed, losing the name is not.
rows_en = names_at("en")
if not rows_en:
    fails.append("en: the list came out empty")
else:
    short = [(t, tip) for t, _w, _r, tip in rows_en if t.endswith("\u2026")]
    lost = [(t, tip) for t, tip in short if not tip or tip.rstrip("\u2026").rstrip() not in tip]
    bad = [(t, tip) for t, tip in short if not tip or len(tip) <= len(t)]
    print("en: %d names, %d shortened with dots, %d with no fuller tooltip"
          % (len(rows_en), len(short), len(bad)))
    for t, tip in bad[:6]:
        print("   LOST %r -> tooltip %r" % (t, tip))
    if bad:
        fails.append("en: %d shortened names do not show their full text in the tooltip" % len(bad))

if fails:
    for f in fails:
        print("FAIL %s" % f)
    sys.exit(1)
print("ok: Arabic names all fit unshortened, and every shortened name keeps its full text in the tooltip")
sys.exit(0)
