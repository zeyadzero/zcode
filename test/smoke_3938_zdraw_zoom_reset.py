# -*- coding: utf-8 -*-
"""Row 217: «zoom reset 100%» on the canvas context menu, in the canvas's language.

The menu is the one contextMenuEvent shows (DrawCanvas._build_context_menu), built for an
empty canvas; the action is then pressed and the transform must go back to identity.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.zdraw import DrawPanel
from zcode.i18n import apply_language


def clean(t):
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c"):
        t = t.replace(m, "")
    return t


for lang in ("ar", "en"):
    panel = DrawPanel()
    canvas = panel.canvas if hasattr(panel, "canvas") else panel.view
    apply_language(canvas, lang, app)
    canvas.resize(900, 600)
    canvas.show()
    app.processEvents()
    menu = canvas._build_context_menu(None)     # empty canvas: the view branch
    labels = [clean(a.text()) for a in menu.actions()]
    print("   %s actions -> %r" % (lang, labels))
    reset = [a for a in menu.actions() if "reset" in a.text() or "إعادة التكبير" in a.text()]
    canvas.scale(2.0, 2.0)                      # zoom away from 100%
    before = canvas.transform().m11()
    if reset:
        reset[0].trigger()
    app.processEvents()
    after = canvas.transform().m11()
    canvas.close()
    if lang == "ar":
        check("ar: the reset action reads Arabic only",
              any(l == "إعادة التكبير ١٠٠٪" for l in labels), labels)
        check("ar: no English half on the Arabic menu",
              all("zoom reset" not in l for l in labels), labels)
    else:
        check("en: the reset action reads English only",
              any(l == "zoom reset 100%" for l in labels), labels)
        check("en: no Arabic half on the English menu",
              all("إعادة التكبير" not in l for l in labels), labels)
    check("%s: pressing it returns the zoom to 100%%" % lang,
          abs(before - 2.0) < 0.01 and abs(after - 1.0) < 0.01, (before, after))

print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
