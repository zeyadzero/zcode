"""3.60.0: Guide menu in the top bar opens the bundled guide inside Z Code."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from zcode.mainwindow import MainWindow
from zcode.i18n import apply_language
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
    gdir = os.path.join(os.path.dirname(p), lang)
    pages = os.listdir(gdir) if os.path.isdir(gdir) else []
    chk("bundled %s pages present" % lang, len(pages) > 40)

apply_language(w, "en")
w.act_guide_en.trigger()
app.processEvents()
chk("guide opens inside the app", getattr(w, "_guide_tab", None) is not None)
chk("guide is the current bottom tab", w.bottom_tabs.currentWidget() is w._guide_tab)
chk("english guide has every bundled page", len(w._guide_tab.pages) == len(os.listdir(os.path.join(os.path.dirname(w.guide_pdf_path("en")), "en"))))
first = w._guide_tab.labels[0]
chk("first page drawn", first.pixmap() is not None and not first.pixmap().isNull())

w.act_guide_ar.trigger()
app.processEvents()
chk("arabic guide has every bundled page", len(w._guide_tab.pages) == len(os.listdir(os.path.join(os.path.dirname(w.guide_pdf_path("ar")), "ar"))))
chk("only one guide tab", sum(1 for i in range(w.bottom_tabs.count())
                              if w.bottom_tabs.widget(i) is w._guide_tab) == 1)

before = w.bottom_tabs.count()
w.open_guide("xx")
app.processEvents()
chk("missing guide is reported, not a crash", w.bottom_tabs.count() == before)

print("FAILS", len(fails))
sys.exit(1 if fails else 0)
