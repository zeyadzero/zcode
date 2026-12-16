"""Row 376: a label built after a language change shows one language, not two.

The app stores every string as "EN | AR" and picks a side. A raw pair handed straight to a widget
shows both, and the dock tab then truncates to fit the doubled label. The setting was correct and
the screen was wrong, so this asserts on the rendered label, never on the language variable.
"""
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_lang_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QLabel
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

proj = os.path.join(os.environ["HOME"], "p")
os.makedirs(proj, exist_ok=True)
# the app starts in the SAVED language: __init__ reads it from QSettings and walks the widgets it
# has built so far, then builds the tool tabs afterwards. That is the case the frame shows - a
# language set after startup gets a second walk and hides the bug.
from PyQt5.QtCore import QSettings
QSettings("Zeyad", "Z Code").setValue("lang", "ar")
w = MainWindow(proj)
for _ in range(20):
    app.processEvents(); time.sleep(0.01)

def doubled(text):
    return " | " in (text or "")

tabs = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
bad_tabs = [t for t in tabs if doubled(t)]
ck(not bad_tabs, "no tool tab shows both languages in Arabic", bad_tabs)
ck(any("الإضافات" in t for t in tabs), "the plugins tab is there, in Arabic", [t for t in tabs if "الإضافات" in t][:2])
ck(not any("Plugins" in t for t in tabs), "and it does not also say Plugins", [t for t in tabs if "Plugins" in t][:2])

# the plugin page's own labels
page = getattr(w, "plugins_info", None)
ck(page is not None, "the plugins page exists", "")
if page is not None:
    labels = [l.text() for l in page.findChildren(QLabel) if doubled(l.text())]
    ck(not labels, "no label inside the plugins page shows both languages", labels[:3])

# after an install, the new tab and the page's message must still be one language
from zcode import plugins as P
src = os.path.join(os.environ["HOME"], "hello_plugin.py")
open(src, "w", encoding="utf-8").write("from PyQt5.QtWidgets import QLabel\n")
try:
    P.install_file(src)
except Exception as e:
    print("install:", e)
if page is not None and hasattr(page, "rebuild"):
    page.rebuild()
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    tabs2 = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
    ck(not [t for t in tabs2 if doubled(t)], "after an install no tab shows both languages",
       [t for t in tabs2 if doubled(t)])
    msg = getattr(page, "_msg", None)
    ck(msg is None or not doubled(msg.text()), "and the page's message is one language",
       (msg.text()[:60] if msg is not None else ""))

# the other direction
w.set_language("en")
i18n.apply_language(w, "en", app)
for _ in range(20):
    app.processEvents(); time.sleep(0.01)
tabs3 = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
ck(not [t for t in tabs3 if doubled(t)], "no tool tab shows both languages in English",
   [t for t in tabs3 if doubled(t)])
ck(any("Plugins" in t for t in tabs3), "and the plugins tab says Plugins", [t for t in tabs3 if "Plugins" in t][:2])


# the exact path the guide's frame caught: the install rebuilds the page, and the frame was taken
# before the deferred language walk ran. Assert on the page the moment it is rebuilt, with no event
# loop turn in between - that window is the defect, and a test that waits for the walk cannot see it.
page2 = getattr(w, "plugins_info", None)
if page2 is not None and hasattr(page2, "rebuild"):
    from PyQt5.QtWidgets import QPushButton
    page2.rebuild()
    btns = [b.text() for b in page2.findChildren(QPushButton)]
    doubled_now = [t for t in btns if " | " in t]
    ck(not doubled_now, "the rebuilt page is translated before it is on screen", doubled_now[:4])
    labels_now = [l.text() for l in page2.findChildren(QLabel) if " | " in l.text()]
    ck(not labels_now, "and so are its labels", labels_now[:3])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
