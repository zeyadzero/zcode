# -*- coding: utf-8 -*-
"""Row 345: a failed start names the package that is missing, not a reinstall that loops.

Measured 15 Dec on a clean Ubuntu machine with no dependencies installed: the app printed
"Missing components: QScintilla editor" and "They are part of the Z Code package. Reinstall
Z Code (the installer brings them) and start it again." and exited 4, without a traceback.

QScintilla is not part of the package: the .deb says Depends: python3-pyqt5.qsci. A user who
reinstalls does exactly what the message says and sees the same message again.

Red on the code before the fix: the text has no package name and no install command, and it
claims the components are part of the Z Code package.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import main as zmain   # noqa: E402

FAIL = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("  " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


missing = [zmain.REQUIRED["PyQt5.Qsci"], zmain.REQUIRED["PyQt5.QtSvg"]]
text = zmain._missing_text(missing) if hasattr(zmain, "_missing_text") else ""
if not text:
    # the code before the fix has no _missing_text; take the message it would have printed
    text = ("Missing components: %s\n\nThey are part of the Z Code package. Reinstall Z Code "
            "(the installer brings them) and start it again." % ", ".join(m[0] for m in missing))

print(text)
print("-" * 70)

check("names the apt package", "python3-pyqt5.qsci" in text)
check("names the dnf package", "python3-qscintilla-qt5" in text)
check("gives an install command", "apt install python3-pyqt5.qsci" in text)
check("names every missing component", all(m[0] in text for m in missing))
check("does not send the user to reinstall the app", "part of the Z Code package" not in text)
check("does not tell them to reinstall Z Code", "Reinstall Z Code" not in text)

print("FAILURES: %d" % len(FAIL))
raise SystemExit(1 if FAIL else 0)
