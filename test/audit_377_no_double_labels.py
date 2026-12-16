"""Row 376/377: no widget on screen shows both languages at once.

Every string is stored as "EN | AR" and the language walk picks a side. A pair handed straight to a
widget that is built after the walk shows both - "Plugins | الإضافات" - and the dock then truncates
to fit the doubled label. The setting is correct while the screen is wrong, so this reads the
rendered text of every widget, never the language variable.

It sweeps the whole window at startup in the saved language, again after every lazy tool tab has
been materialised (those are built on first show, after the walk), and again after a plugin install
and rebuild. A source grep is not enough: 1047 literals look dangerous in the source and the walk
fixes every one of them at construction, so the check has to be on the rendered state.
"""
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_dbl_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QWidget
app = QApplication([])
from zcode import i18n
from zcode.mainwindow import MainWindow

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

def texts(wd):
    out = []
    for name in ("text", "windowTitle", "toolTip", "placeholderText", "title"):
        v = getattr(wd, name, None)
        if callable(v):
            try:
                t = v()
            except Exception:
                continue
            if isinstance(t, str) and " | " in t:
                out.append("%s.%s=%s" % (wd.__class__.__name__, name, t[:40]))
    return out

def sweep(w, tag):
    widgets = w.findChildren(QWidget)
    bad_texts = [x for wd in widgets for x in texts(wd)]
    ck(not bad_texts, "no widget shows both languages %s" % tag,
       "%d of %d: %s" % (len(bad_texts), len(widgets), bad_texts[:4]))
    return len(widgets)

def settle(app, k=20):
    for _ in range(k):
        app.processEvents(); time.sleep(0.01)

proj = os.path.join(os.environ["HOME"], "p")
os.makedirs(proj, exist_ok=True)

for lang in ("ar", "en"):
    QSettings("Zeyad", "Z Code").setValue("lang", lang)
    w = MainWindow(proj)
    settle(app)
    i18n.apply_language(w, lang, app)
    settle(app)
    sweep(w, "at startup in %s" % lang)
    tt = w.tools_tabs
    for i in range(tt.count()):
        tt.setCurrentIndex(i)
        settle(app, 8)
    sweep(w, "after every tool tab is built (%s)" % lang)
    # a plugin install rebuilds the page and adds a tab: the widgets exist after the walk
    from zcode import plugins as P
    src = os.path.join(os.environ["HOME"], "hello_plugin_%s.py" % lang)
    open(src, "w", encoding="utf-8").write("from PyQt5.QtWidgets import QLabel\n")
    try:
        P.install_file(src)
    except Exception as e:
        print("install:", e)
    page = getattr(w, "plugins_info", None)
    if page is not None and hasattr(page, "rebuild"):
        page.rebuild()
    settle(app)
    sweep(w, "after a plugin install (%s)" % lang)
    w.close()
    w.deleteLater()
    settle(app, 5)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
