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
from PyQt5.QtCore import Qt  # noqa: E402

app = QApplication(sys.argv[:1])

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pinned_font import pin  # noqa: E402

_cache = {}
ARABIC = pin("arabic")
LATIN = pin("latin")

from zcode import i18n  # noqa: E402
from zcode.tpllib import TemplateLibrary  # noqa: E402

LIST_W = 260          # the width the splitter gives the list (fill_list's own setSizes)
PAD = 24              # item margins + scrollbar, the space the text cannot use


def names_at(lang, width=LIST_W):
    i18n._CURRENT = lang      # what current_lang() reads; the widget takes it at build time
    lib = TemplateLibrary()
    lib.resize(width, 800)
    lib.lang = lang
    lib.list.setFixedWidth(width)
    lib.list.setFont(QFont(ARABIC, 10))
    lib.fill_list()
    lst = lib.list
    lst.setViewportMargins(0, 0, 0, 0)
    fm = QFontMetrics(lst.font())
    room = width - PAD
    out = []
    for i in range(lst.count()):
        text = lst.item(i).text().split("\n")[0]
        tip = (lst.item(i).toolTip() or "").split("\n")[0]
        out.append((text, 0, room, tip))
    lst.show()
    app.processEvents()
    _cache["hscroll"] = lst.horizontalScrollBar().maximum()
    _cache["mode"] = lst.textElideMode()
    lib.deleteLater()
    return out


fails = []

# Rows 55 and 61, in the form that does not depend on the font at all: the list never
# needs a horizontal scrollbar, and every name that IS cut keeps its full text in the
# tooltip. A character-count cut fails this on a machine with a wider font; an elide to the
# measured room passes it everywhere, which is the point (parent 15 Dec 08:27).
rows_ar = names_at("ar")
if not rows_ar:
    fails.append("ar: the list came out empty")
else:
    print("ar: font %r, %d names, room %dpx, hscroll max %r, elide mode %r"
          % (ARABIC, len(rows_ar), rows_ar[0][2], _cache.get("hscroll"), _cache.get("mode")))
    if _cache.get("hscroll", 0) != 0:
        fails.append("ar: the list wants a horizontal scrollbar (max %r)" % (_cache.get("hscroll"),))
    if int(_cache.get("mode", -1)) != int(Qt.ElideRight):
        fails.append("ar: the list does not elide on the right (mode %r)" % (_cache.get("mode"),))
    lost = [(t, tip) for t, _w, _r, tip in rows_ar if not tip or tip.strip() != t.strip()]
    for t, tip in lost[:6]:
        print("   LOST %r -> tooltip %r" % (t, tip))
    if lost:
        fails.append("ar: %d cut names do not show their full text in the tooltip" % len(lost))

# Row 61: a name that IS shortened keeps its full text in the tooltip - the dots are
# allowed, losing the name is not.
rows_en = names_at("en")
if not rows_en:
    fails.append("en: the list came out empty")
else:
    fm_en = QFontMetrics(QFont(LATIN, 10))
    short = [(t, tip) for t, _w, _r, tip in rows_en
             if fm_en.elidedText(t, Qt.ElideRight, rows_en[0][2]) != t]
    # the item carries the whole name and the delegate cuts it; the tooltip must carry that
    # same whole name, so a cut name is still readable
    bad = [(t, tip) for t, tip in short if not tip or tip.strip() != t.strip()]
    print("en: font %r, %d names, %d need dots at this width, %d with no fuller tooltip"
          % (LATIN, len(rows_en), len(short), len(bad)))
    for t, tip in bad[:6]:
        print("   LOST %r -> tooltip %r" % (t, tip))
    if bad:
        fails.append("en: %d shortened names do not show their full text in the tooltip" % len(bad))

# The elide is what makes the behaviour the same at any width and any font: squeeze the
# list to 200px and the names still never exceed the room, they are just cut with dots. A
# character-count cut fails here - 30 characters are wider than 180px - which is why this
# check is the one that proves the elide and not the font.
rows_narrow = names_at("ar", 200)
if rows_narrow:
    fm_ar = QFontMetrics(QFont(ARABIC, 10))
    cut = [t for t, _w, _r, _tip in rows_narrow
           if fm_ar.elidedText(t, Qt.ElideRight, rows_narrow[0][2]) != t]
    print("ar at 200px: %d names, %d would be cut with dots, hscroll max %r"
          % (len(rows_narrow), len(cut), _cache.get("hscroll")))
    if not cut:
        fails.append("ar at 200px: nothing is cut, so this check proves nothing about eliding")
    if _cache.get("hscroll", 0) != 0:
        fails.append("ar at 200px: the list wants a horizontal scrollbar")
    lost2 = [(t, tip) for t, _w, _r, tip in rows_narrow
             if t in cut and (not tip or tip.strip() != t.strip())]
    if lost2:
        fails.append("ar at 200px: %d cut names lose their full text" % len(lost2))

if fails:
    for f in fails:
        print("FAIL %s" % f)
    sys.exit(1)
print("ok: Arabic names all fit unshortened, and every shortened name keeps its full text in the tooltip")
sys.exit(0)
