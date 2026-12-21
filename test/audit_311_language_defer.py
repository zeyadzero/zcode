"""Row 311: the language extras are deferred past the first paint, and nothing is left
untitled while they wait. Measures the window build on this machine and prints it; the
Windows number comes from the CI runner, not from here."""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

times = []
w = None
for _ in range(3):
    t0 = time.time()
    w = MainWindow()
    times.append(time.time() - t0)
    app.processEvents()
    w.close(); w.deleteLater(); app.processEvents()
med = sorted(times)[1]
print("build times: " + " ".join("%.2f" % t for t in times) + "  median %.2f" % med)

# after the event loop turns, every menu title the window owns is in the active language
w2 = MainWindow()
check("the extras are deferred past the constructor", getattr(w2, "_lang_extras_pending", None) is True,
      "flag=%r" % getattr(w2, "_lang_extras_pending", None))
app.processEvents()
check("and applied once the event loop turns", getattr(w2, "_lang_extras_pending", None) is False,
      "flag=%r" % getattr(w2, "_lang_extras_pending", None))
titles = [m.menuAction().text() for m, _t in getattr(w2, "_menu_titles", [])]
check("the window owns menu titles", len(titles) > 0, "%d titles" % len(titles))
empty = [t for t in titles if not t.strip()]
check("no menu title is empty after the deferred pass", not empty, ",".join(empty[:3]))
from zcode.i18n import current_lang
lang = current_lang()
def in_lang(t):
    has_ar = any("\u0600" <= ch <= "\u06ff" for ch in t)
    return has_ar if lang == "ar" else not has_ar
wrong = [t for t in titles if not in_lang(t)]
check("titles are in the active language (%s)" % lang, not wrong, ",".join(wrong[:3]))
w2.close(); w2.deleteLater(); app.processEvents()

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
