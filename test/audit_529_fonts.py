"""Row 529: the font list is discovered from the machine, every font says whether it can
draw Arabic, the Arabic font is a choice of its own, and editor and terminal sizes are
separate and survive a restart."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import fonts

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

fams = fonts.system_families()
check("the machine's fonts are discovered", len(fams) > 10, str(len(fams)))
check("the discovery is a real list, not a stub", "DejaVu Sans" in fams or "Noto Sans" in fams, repr(fams[:4]))

ar = fonts.arabic_families()
check("the Arabic fonts are found on their own", len(ar) > 5, str(len(ar)))
check("a known Arabic font is in that list", any("Naskh Arabic" in f for f in ar), repr(ar[:4]))
check("a font that draws Arabic says so", fonts.has_arabic("Noto Naskh Arabic") is True)
check("a font that cannot draw Arabic says so", fonts.has_arabic("Liberation Mono") is False, repr(fonts.has_arabic("Liberation Mono")))

bundled = fonts.bundled_files()
check("the fonts shipped inside the package are found", any("NotoNaskhArabic" in p for p in bundled), repr(bundled[:3]))
check("the seven programming fonts are named", len(fonts.PROGRAMMING) == 7, repr(fonts.PROGRAMMING))
check("the Arabic fonts are named", "Noto Naskh Arabic" in fonts.ARABIC and "Amiri" in fonts.ARABIC)

ch = fonts.choices()
check("every choice carries whether it can draw Arabic", all("arabic" in c and "family" in c for c in ch), repr(ch[:1]))
check("every system choice is a family the machine really has",
      all(c["family"] in fams for c in ch if c["source"] == "system"), "")
check("the extra choices are only the shipped programming fonts",
      all(c["family"] in fonts.PROGRAMMING for c in ch if c["source"] == "bundled"), "")

s = fonts.FontSettings(latin="Liberation Mono", arabic="Noto Naskh Arabic", editor_size=13, terminal_size=11)
check("Arabic text takes the Arabic font", fonts.resolve(s, "سطر عربي")[0] == "Noto Naskh Arabic")
check("Latin text takes the Latin font", fonts.resolve(s, "print(1)")[0] == "Liberation Mono")
check("the editor size is the editor's", fonts.resolve(s, "print(1)")[1] == 13)

bare = fonts.FontSettings(latin="Liberation Mono", arabic="", editor_size=13, terminal_size=11)
check("a Latin font with no Arabic never draws Arabic itself",
      fonts.resolve(bare, "نص عربي")[0] != "Liberation Mono", repr(fonts.resolve(bare, "نص عربي")))
check("and the fallback can actually draw it", fonts.has_arabic(fonts.resolve(bare, "نص عربي")[0]) is True)

d = fonts.FontSettings()
check("the default changes nothing", d.latin is None and d.arabic is None)
check("the default sizes are the app's own", d.editor_size is None and d.terminal_size is None)

path = os.path.join(tempfile.mkdtemp(prefix="z529-"), "fonts.json")
s.save(path)
back = fonts.FontSettings.load(path)
check("the choice survives a restart", (back.latin, back.arabic) == ("Liberation Mono", "Noto Naskh Arabic"), repr(back))
check("the two sizes survive apart", (back.editor_size, back.terminal_size) == (13, 11), repr(back))
check("a missing file leaves the defaults", fonts.FontSettings.load(path + ".nope").latin is None)

pv = fonts.preview_rows(["Noto Naskh Arabic", "Liberation Mono"], limit=2)
check("every preview row carries real code and a real Arabic line",
      all(r["code"].startswith("def read") and "الملف" in r["arabic_line"] for r in pv), repr(pv[:1]))
check("a Latin font that cannot draw Arabic is previewed with an Arabic font beside it",
      pv[1]["arabic"] is False and pv[1]["arabic_family"] and fonts.has_arabic(pv[1]["arabic_family"]), repr(pv[1]["arabic_family"]))
check("a font that draws Arabic previews with itself",
      pv[0]["arabic"] is True and pv[0]["arabic_family"] == "Noto Naskh Arabic", repr(pv[0]["arabic_family"]))
check("the preview is capped when a limit is given", len(pv) == 2, str(len(pv)))

# the choice has to reach the pixels. Three Arabic faces are chosen in the page, the preview row
# is grabbed under the app's own window sheet, and the three grabs must differ inside the
# preview area: the same md5 on all three is what the owner found on 21 Dec 09:18, and it means
# the choice never arrived (owner, 21 Dec 09:18)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import hashlib
from PyQt5.QtWidgets import QApplication, QDialog, QVBoxLayout
_app = QApplication.instance() or QApplication([])
from zcode.theme import qss
from zcode.fontpanel import FontPanel
_dlg = QDialog()
_dlg.setStyleSheet(qss("z-dark"))
_lay = QVBoxLayout(_dlg)
_panel = FontPanel()
_lay.addWidget(_panel)
_dlg.resize(900, 600)
_dlg.show()
for _ in range(10):
    _app.processEvents()


def _grab(fam):
    _panel.arabic.setCurrentIndex(_panel.arabic.findData(fam))
    for _ in range(10):
        _app.processEvents()
    _img = _panel.arabic_preview.grab().toImage()
    return hashlib.md5(_img.bits().asstring(_img.byteCount())).hexdigest(), _img


_faces = [f for f in ("Noto Kufi Arabic", "Noto Naskh Arabic", "Noto Sans Arabic")
          if _panel.arabic.findData(f) >= 0]
_grabs = [_grab(f) for f in _faces]
check("three Arabic faces are offered to measure with", len(_faces) >= 2, str(_faces))


def _changed(a, b):
    n = 0
    for y in range(min(a.height(), b.height())):
        for x in range(min(a.width(), b.width())):
            if a.pixel(x, y) != b.pixel(x, y):
                n += 1
    return n


for _i in range(len(_grabs) - 1):
    _same = _grabs[_i][0] == _grabs[_i + 1][0]
    _px = _changed(_grabs[_i][1], _grabs[_i + 1][1])
    check("changing the Arabic face repaints the Arabic preview: %s vs %s"
          % (_faces[_i], _faces[_i + 1]), (not _same) and _px > 500,
          "md5 %s vs %s, changed_px %d" % (_grabs[_i][0][:12], _grabs[_i + 1][0][:12], _px))

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
