"""Row 222: Qt's own dialogs speak the app's language, not Qt's default English."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import (QApplication, QDialogButtonBox,  # noqa: E402
                             QMessageBox, QWidget)

app = QApplication([])
from zcode import i18n  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def arabic(text):
    return bool(i18n.AR_RE.search(text))


def latin_letters(text):
    return [c for c in text if c.isascii() and c.isalpha()]


def box_buttons():
    mb = QMessageBox()
    mb.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    return [b.text() for b in mb.buttons()]


def std_buttons():
    # what every dialog, input dialog included, draws its buttons from
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    return [b.text() for b in bb.buttons()]


w = QWidget()
check("English first: the buttons are Qt's English",
      sorted(box_buttons()) == sorted(["&Yes", "&No"]), str(box_buttons()))

i18n.apply_language(w, "ar", app)
texts = box_buttons()
check("Arabic session: a message box answers in Arabic", all(arabic(t) for t in texts), str(texts))
check("Arabic session: no Latin letters left in them", not any(latin_letters(t) for t in texts), str(texts))
inp = std_buttons()
check("Arabic session: a plain button box answers in Arabic too",
      bool(inp) and all(arabic(t) for t in inp), str(inp))
check("the app reports the translation as loaded", i18n._QT_TR is not None)

i18n.apply_language(w, "en", app)
check("switching to English puts them back", sorted(box_buttons()) == sorted(["&Yes", "&No"]),
      str(box_buttons()))
check("the translator is removed, not stacked", i18n._QT_TR is None)

i18n.apply_language(w, "ar", app)
check("and Arabic comes back", all(arabic(t) for t in box_buttons()), str(box_buttons()))

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
