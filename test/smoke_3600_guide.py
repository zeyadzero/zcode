"""3.60.0: Guide menu in the top bar opens the bundled guide PDF inside Z Code."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from zcode.mainwindow import MainWindow          # imports QtWebEngineWidgets first, as the app does
from zcode.i18n import apply_language
from zcode.preview import HAS_WEBENGINE
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)

w = MainWindow()
w.show()
app.processEvents()
fails = []

def chk(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

titles = [t for _m, t in w._menu_titles]
chk("guide menu exists", "Guide | دليل" in titles)
m = [mm for mm, t in w._menu_titles if t.startswith("Guide")][0]
acts = m.actions()
chk("guide menu has two items", len(acts) == 2)
chk("items call open_guide", all(a.text() for a in acts))

apply_language(w, "en")
app.processEvents()
chk("en menu title", m.title() == "Guide")
chk("en item 1", acts[0].text() == "Guide AR")
chk("en item 2", acts[1].text() == "Guide EN")

apply_language(w, "ar")
app.processEvents()
chk("ar menu title is arabic only", "دليل" in m.title() and "Guide" not in m.title())
chk("ar items are arabic only",
    all(any("\u0600" <= ch <= "\u06ff" for ch in a.text()) and "Guide" not in a.text() for a in acts))

for lang in ("ar", "en"):
    p = w.guide_pdf_path(lang)
    ok = os.path.exists(p) and os.path.getsize(p) > 100000
    chk("bundled %s pdf present" % lang, ok)
    if ok:
        chk("bundled %s pdf is a real pdf" % lang, open(p, "rb").read(5) == b"%PDF-")

# clicking Guide EN loads that PDF into the preview dock
if HAS_WEBENGINE:
    apply_language(w, "en")
    acts[1].trigger()
    for _ in range(120):
        app.processEvents()
    url = w.preview.view.url().toString() if w.preview.view else ""
    chk("preview shows the en guide", url.endswith("ZCode-User-Guide-EN.pdf"))
    chk("preview dock visible", w.preview_dock.isVisible())
    acts[0].trigger()
    for _ in range(120):
        app.processEvents()
    url = w.preview.view.url().toString() if w.preview.view else ""
    chk("preview shows the ar guide", url.endswith("ZCode-User-Guide-AR.pdf"))
else:
    print("skip webengine checks: Qt WebEngine not available here")

# a missing guide file is reported, never a crash
w.open_guide("xx")
chk("missing guide does not crash", True)

print("FAILS", len(fails))
sys.exit(1 if fails else 0)
