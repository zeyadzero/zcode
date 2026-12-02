"""3.65.1: every registered language, filename and generic file kind gets a
drawn glyph (never a plain letter badge), and icons are non-empty in both themes."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ["HOME"] = tempfile.mkdtemp(); os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import glyphs, langregistry as lr
from zcode.fileicons import file_icon
fails = []
def chk(n, c):
    if not c: print("FAIL", n); fails.append(n)
chk("every motif referenced exists", all(m in glyphs.MOTIFS for m, _ in list(glyphs.LANG.values()) + list(glyphs.KIND.values()) + list(glyphs.NAMES.values())))
for lid, L in lr.LANGS.items():
    if lid == "text": continue
    chk("language %s has an icon source" % lid, bool(L.icon) or lid in glyphs.LANG or any(e.lstrip(".") in glyphs.KIND for e in L.extensions))
for th in ("Z Dark", "Z Light"):
    n = 0
    for L in lr.LANGS.values():
        for e in L.extensions:
            pm = file_icon("x" + e, False, th, 32).pixmap(32, 32).toImage()
            ink = sum(1 for y in range(32) for x in range(32) if (pm.pixel(x, y) >> 24) & 255 > 40)
            chk("%s %s drawn (ink %d)" % (th, e, ink), ink > 120); n += 1
    print(th, "checked", n)
chk("unknown ext gets generic doc glyph", not file_icon("x.zzz", False, "Z Dark", 32).isNull())
print("fails=%d" % len(fails)); sys.exit(1 if fails else 0)
