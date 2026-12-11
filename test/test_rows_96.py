"""Row 96 -- a panel blocked on a missing tool shows an honest line, the vendor's download
link, a "login via terminal" button, and never pretends it can install from here.

`az` and `gcloud` are not installed on this box, so the panels build in exactly the state
the row describes. The test reads what the user sees: the note's text, which buttons are
enabled, and that the login button is there and usable.

Run: xvfb-run -a python3 test/test_rows_96.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QPushButton  # noqa: E402

app = QApplication([])
from zcode import cloudpanel as C  # noqa: E402
from zcode import i18n  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


def have(tool):
    return C._have(tool)


for cls, tool, url in ((C.AzurePage, "az", "aka.ms"), (C.GCloudPage, "gcloud", "cloud.google.com")):
    i18n._CURRENT = "ar"
    p = cls()
    p.show()
    app.processEvents()
    name = cls.__name__
    check("96 %s: the tool is really absent" % name, have(tool), False)
    note = p.note.text()
    print("   note: %s" % note[:120])
    check("96 %s: the note is the honest missing-tool line" % name, note.strip() != "", True)
    check("96 %s: the note names the vendor download place" % name, url in note, True)
    check("96 %s: the note is Arabic in Arabic mode" % name, any("\u0600" <= ch <= "\u06FF" for ch in note), True)
    enabled = [b for b in p._cmd_buttons if b.isEnabled()]
    check("96 %s: no command button is offered" % name, len(enabled), 0)
    logins = [b for b in p.findChildren(QPushButton) if "terminal" in b.text() or "الطرفية" in b.text()]
    check("96 %s: a login-via-terminal button is there" % name, len(logins), 1)
    check("96 %s: and it is enabled" % name, logins[0].isEnabled(), True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
