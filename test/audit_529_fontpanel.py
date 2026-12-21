"""Row 529: the settings page offers the machine's fonts, offers only Arabic-capable fonts
for Arabic, previews a real code line and a real Arabic line before the choice is made, and
keeps the two sizes apart across a restart."""
import io, os, sys, tempfile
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

# the list is 1652 fonts: without a filter it is a wall, not a list
p3 = FontPanel()
p3.mono_only.setChecked(True)
mono_items = p3.latin.count()
check("the monospace switch leaves only fonts whose glyphs line up", mono_items < 50 and mono_items > 0, str(mono_items))
check("and every one of them really is monospace",
      all(fonts.is_monospace(p3.latin.itemData(i)) for i in range(mono_items)), "")
p3.filter.setText("dejavu")
check("typing narrows the list to what was typed", p3.latin.count() > 0 and p3.latin.count() < mono_items, str(p3.latin.count()))
check("every remaining name matches what was typed",
      all("dejavu" in (p3.latin.itemData(i) or "").lower() for i in range(p3.latin.count())), "")
check("the terminal size is shown as a terminal line, not just a number",
      "zcode --version" in p3.preview_text(), repr(p3.preview_text()[-40:]))

# the page has to reach the editors, not just hold a value
class _MW(object):
    def __init__(self):
        self.calls = []
    def set_editor_pref(self, k, v):
        self.calls.append((k, v))

from zcode.fontpanel import apply_font_settings
mw = _MW()
p4 = FontPanel()
p4.latin.setCurrentIndex(p4.latin.findData("DejaVu Sans Mono"))
p4.editor_size.setValue(15)
apply_font_settings(mw, p4.settings())
check("choosing a font reaches the editor", ("family", "DejaVu Sans Mono") in mw.calls, repr(mw.calls))
check("choosing a size reaches the editor", ("size", 15) in mw.calls, repr(mw.calls))
mw2 = _MW()
apply_font_settings(mw2, fonts.FontSettings())
check("a page nobody touched changes nothing in the editor", mw2.calls == [], repr(mw2.calls))

# nothing that belongs to the build machine may show up on a page shipped to him
_texts = [p.preview_text(), fonts.SAMPLE_CODE, fonts.SAMPLE_ARABIC, fonts.sample_term()]
_banned = ("sandbox", "modal", "/root", "/tmp", "zcode@")
for _b in _banned:
    check("the previews carry no build-machine path (" + _b + ")",
          all(_b not in t for t in _texts), repr([t for t in _texts if _b in t]))
check("the preview prompt is a person's machine", "zeyad@zeyad-pc" in fonts.sample_term(), repr(fonts.sample_term()))
check("the version in the preview is read at run time, not typed",
      "3.92.57" not in io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "zcode", "fonts.py"), encoding="utf-8").read(), "")

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
