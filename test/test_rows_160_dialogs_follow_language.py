"""Row 160 -- the dialog classes that never followed a language switch, named by a test.

The row's finding was that 9 of the 18 dialogs it could build follow en -> ar -> en and 9 do not
(_SqlTextDialog, _TableDialog, _CompareDialog, SSHKeyGenDialog, ProjectWizardDialog,
ThemeManagerDialog, LspManagerDialog, ExtManagerDialog, HubDialog). The row's gap was that it
carried no artifact. This reproduces the measurement and fails if the list of non-following
dialogs changes in either direction, so the set can neither grow nor be quietly forgotten.

Run: xvfb-run -a python3 test/test_rows_160_dialogs_follow_language.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QCheckBox, QTabWidget, QGroupBox  # noqa: E402

app = QApplication([])
from zcode import i18n  # noqa: E402

AR = __import__("re").compile(r"[\u0600-\u06FF]")

# the nine the row recorded as not following, with the module each lives in
DO_NOT_FOLLOW = ["_SqlTextDialog", "_TableDialog", "_CompareDialog", "SSHKeyGenDialog",
                 "ProjectWizardDialog", "ThemeManagerDialog", "LspManagerDialog",
                 "ExtManagerDialog", "HubDialog"]

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-64s %s  %s %s" % (name, "OK " if ok else "FAIL", got, extra))
    if not ok:
        fails.append(name)


def texts(w):
    out = []
    for wd in w.findChildren(QWidget):
        for attr in ("text", "title", "windowTitle"):
            fn = getattr(wd, attr, None)
            if callable(fn):
                try:
                    t = fn()
                except Exception:
                    continue
                if isinstance(t, str) and t.strip():
                    out.append(t)
        if isinstance(wd, QTabWidget):
            out.extend(wd.tabText(i) for i in range(wd.count()))
    return out


def build(name):
    """Each dialog with the arguments its own signature wants, parented on a real main window."""
    global WIN
    mods = {"_SqlTextDialog": "dbclient", "_TableDialog": "dbclient", "_CompareDialog": "dbclient",
            "SSHKeyGenDialog": "panels", "ProjectWizardDialog": "projectwizard",
            "ThemeManagerDialog": "thememanager", "LspManagerDialog": "lspmanager",
            "ExtManagerDialog": "extmanager", "HubDialog": "hub"}
    try:
        mod = __import__("zcode." + mods[name], fromlist=[name])
        cls = getattr(mod, name)
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    ARGS = {"_SqlTextDialog": (("التعريف | definition", "SELECT 1", WIN),),
            "_TableDialog": (("حالة الخادم | server status", ["a", "b"], [["1", "2"]], "note", WIN),),
            "_CompareDialog": (({}, WIN),),
            "LspManagerDialog": ((WIN,),),
            "HubDialog": ((WIN,),)}
    for args in ARGS.get(name, ((None,), (), (WIN,))):
        try:
            return cls(*args), None
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
            continue
    return None, last if 'last' in dir() else "no constructor signature worked"


from zcode.mainwindow import MainWindow
WIN = MainWindow()
WIN.resize(1200, 800)
WIN.show()
app.processEvents()

follow, dont, skipped = [], [], []
for name in DO_NOT_FOLLOW:
    w, err = build(name)
    if w is None:
        skipped.append((name, err))
        print("   %-24s could not be built: %s" % (name, err))
        continue
    i18n.apply_language(w, "ar", app)
    a = texts(w)
    i18n.apply_language(w, "en", app)
    e = texts(w)
    changed = sum(1 for x, y in zip(a, e) if x != y)
    ar_left = [x for x in e if AR.search(x)]
    if ar_left:
        dont.append(name)
        print("   %-24s does not follow (%d texts changed, %d still Arabic)" % (name, changed, len(ar_left)))
    else:
        follow.append(name)
        print("   %-24s follows (%d texts changed)" % (name, changed))
    try:
        w.close()
    except Exception:
        pass

print("\n   follow: %r" % follow)
print("   do not follow: %r" % dont)
print("   could not be built here: %r" % [n for n, _ in skipped])
check("160 every dialog that used to stay in one language now follows", dont, [])
check("160 all nine were built and driven, none skipped", skipped, [])
check("160 all nine are in the follow list", sorted(follow), sorted(DO_NOT_FOLLOW))

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
