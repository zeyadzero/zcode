"""The app's own message boxes carry the app's language on their buttons.

This was already true (msgbox.install replaces Qt's four statics at start-up and sets the labels
from PAIRS), but nothing pinned it, and a frame drawn with a raw QMessageBox showed English
Yes/No under Arabic text -- exactly what a reader would call a defect. This keeps the real path
honest: build a box through the app's helper in both languages and read the button labels back.

Run: xvfb-run -a python3 test/test_msgbox_arabic_buttons.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
from zcode import msgbox, i18n  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")
fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def labels(lang):
    i18n._CURRENT = lang          # the module keeps the active language in _CURRENT
    box = msgbox.build(None, QMessageBox.Warning, "t", "b", QMessageBox.Yes | QMessageBox.No)
    out = []
    for which in (QMessageBox.Yes, QMessageBox.No):
        b = box.button(which)
        out.append(b.text() if b is not None else None)
    return out


ar = labels("ar")
print("   arabic buttons: %s" % ar)
check("a yes/no box in Arabic says نعم and لا", ar, ["نعم", "لا"])
check("and nothing English is left on them", [bool(AR.search(x or "")) for x in ar], [True, True])

en = labels("en")
print("   english buttons: %s" % en)
check("the same box in English says Yes and No", en, ["Yes", "No"])

check("every standard button the app can show has a pair", len(msgbox.PAIRS) >= 17, True)
check("the app installs the replacement at start-up",
      "msgbox.install()" in open(os.path.join(os.path.dirname(HERE), "src", "zcode", "main.py"),
                                 encoding="utf-8").read(), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
