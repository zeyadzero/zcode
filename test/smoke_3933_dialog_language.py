"""Row 40: a dialog's own buttons speak the app's language, not Qt's default."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication([])
from zcode import i18n, vaultui  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


w = QWidget()
i18n.apply_language(w, "ar", app)
ok_text, cancel_text = vaultui._dialog_buttons()
check("Arabic session names the buttons in Arabic", (ok_text, cancel_text) == ("موافق", "إلغاء"),
      repr((ok_text, cancel_text)))
check("no Latin left in the Arabic buttons",
      not any(c.isascii() and c.isalpha() for c in ok_text + cancel_text), ok_text + cancel_text)

i18n.apply_language(w, "en", app)
ok_text, cancel_text = vaultui._dialog_buttons()
check("English session names them in English", (ok_text, cancel_text) == ("OK", "Cancel"),
      repr((ok_text, cancel_text)))

i18n.apply_language(w, "ar", app)
check("switching back gives Arabic again", vaultui._dialog_buttons()[0] == "موافق",
      vaultui._dialog_buttons()[0])

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
