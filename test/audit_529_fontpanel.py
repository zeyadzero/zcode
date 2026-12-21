"""Row 529: the settings page offers the machine's fonts, offers only Arabic-capable fonts
for Arabic, previews a real code line and a real Arabic line before the choice is made, and
keeps the two sizes apart across a restart."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import fonts
from zcode.fontpanel import FontPanel

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

p = FontPanel()
check("the page lists the machine's fonts", p.latin.count() > 100, str(p.latin.count()))
check("the Arabic list only has fonts that draw Arabic",
      all(fonts.has_arabic(p.arabic.itemData(i)) for i in range(1, p.arabic.count())),
      str(p.arabic.count() - 1) + " fonts")
check("the Arabic list has a real choice in it", p.arabic.count() > 2, str(p.arabic.count()))

txt = p.preview_text()
check("the preview shows a real code line", "def read" in txt)
check("the preview shows a real Arabic line", "الملف اتقرا" in txt)
check("the preview is not a font name in a dropdown", txt.count("\n") >= 1 and len(txt) > 60, str(len(txt)))

p.latin.setCurrentIndex(p.latin.findData("Liberation Mono"))
p.arabic.setCurrentIndex(p.arabic.findData("Noto Naskh Arabic"))
s = p.settings()
check("the chosen Latin font is the one on the page", s.latin == "Liberation Mono", repr(s.latin))
check("the Arabic font is a choice of its own", s.arabic == "Noto Naskh Arabic", repr(s.arabic))
check("Arabic text takes the Arabic font", fonts.resolve(s, "نص عربي")[0] == "Noto Naskh Arabic")
check("code text takes the code font", fonts.resolve(s, "print(1)")[0] == "Liberation Mono")

p.editor_size.setValue(14)
p.terminal_size.setValue(10)
path = os.path.join(tempfile.mkdtemp(prefix="z529p-"), "fonts.json")
p.path = path
p.save()
back = fonts.FontSettings.load(path)
check("the two sizes are separate and survive a restart", (back.editor_size, back.terminal_size) == (14, 10), repr(back))

p2 = FontPanel(path)
check("the page comes back with the saved choice", (p2.settings().latin, p2.settings().arabic) == ("Liberation Mono", "Noto Naskh Arabic"), repr(p2.settings()))
check("and with the saved sizes", (p2.settings().editor_size, p2.settings().terminal_size) == (14, 10), repr(p2.settings()))

plain = FontPanel()
check("a page with no saved choice changes nothing", plain.settings().arabic is None, repr(plain.settings().arabic))

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
