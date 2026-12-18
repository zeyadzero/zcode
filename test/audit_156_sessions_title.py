#!/usr/bin/env python3
"""Row 156: the Sessions dialog's title carries the engine name in Arabic too.

The title was built as one 'EN | AR' string and then had the engine name formatted into it,
so the Arabic side was only "الجلسات" and the engine landed on the English side. The title is
now a pair with the placeholder in both halves, and it is stored on the dialog so a language
change re-splits it.

    xvfb-run -a python3 test/audit_156_sessions_title.py
    ZC_MUTATE_156=1 xvfb-run -a python3 test/audit_156_sessions_title.py    # must go red

The mutation puts back the old one-sided title, which is the code before the fix.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_156")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                        # noqa: E402

app = QApplication([])

from zcode import i18n                                          # noqa: E402
from zcode import dbadminui                                     # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_156", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


class FakeBackend:
    kind = "PostgreSQL"


i18n._CURRENT = "en"
dlg = dbadminui.SessionsDialog(FakeBackend())
app.processEvents()

if MUT:
    # before the fix: the engine name was formatted into one side only
    dlg._i18n_title = "sessions - %s | الجلسات" % FakeBackend.kind
    dlg.setWindowTitle(i18n.pick(dlg._i18n_title, "en"))

t_en = dlg.windowTitle()
ck("sessions" in t_en and "PostgreSQL" in t_en, "1 the English title names the engine", "title=%r" % t_en)

i18n.apply_language(dlg, "ar", app, walk_tops=True)
app.processEvents()
t_ar = dlg.windowTitle()
ck(bool(AR.search(t_ar)), "2 the Arabic title is Arabic", "title=%r" % t_ar)
ck("PostgreSQL" in t_ar, "3 and it still names the engine (the row's defect)", "title=%r" % t_ar)
ck("الجلسات" in t_ar, "3b and it still says الجلسات", "title=%r" % t_ar)

btns = [b.text() for b in dlg.findChildren(type(dlg.table).__mro__[0])] if False else []
from PyQt5.QtWidgets import QPushButton                          # noqa: E402
btns = [b.text() for b in dlg.findChildren(QPushButton)]
ck(all(bool(AR.search(t)) for t in btns if t.strip()), "4 the dialog's buttons are Arabic too", "; ".join(btns))

i18n.apply_language(dlg, "en", app, walk_tops=True)
app.processEvents()
t_en2 = dlg.windowTitle()
ck("sessions" in t_en2 and "PostgreSQL" in t_en2, "5 and it returns to English", "title=%r" % t_en2)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
