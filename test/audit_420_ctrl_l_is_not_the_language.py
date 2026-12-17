"""Row 420: Ctrl+L must clear the terminal pane, not switch the whole UI language.

Ctrl+L is the clear-screen key in bash, zsh and every Linux terminal. Z Code bound it to the
language toggle (`mainwindow.py:1245`), so anyone clearing the pane flipped the language - and
the choice was saved. The guide's harness found it by sending `xdotool key ctrl+l` to tidy the
pane; the A/B on f468ee59 showed the language moving with Ctrl+L and staying put without it.

The language shortcut is now Ctrl+Alt+Shift+L, which collided with nothing (Ctrl+Shift+L is
"select all occurrences", Ctrl+Alt+L is "format document").

  a  Ctrl+L in the terminal leaves the language alone (and nothing in the app claims it)
  b  Ctrl+Alt+Shift+L switches the language
  c  and switches it back
  d  the menu action and the command palette agree on the new key

    xvfb-run -a python3 test/audit_420_ctrl_l_is_not_the_language.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_420_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QEventLoop, QTimer, Qt                 # noqa: E402
from PyQt5.QtGui import QKeySequence                            # noqa: E402
from PyQt5.QtWidgets import QApplication, QAction               # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                           # noqa: E402
from zcode import i18n                                          # noqa: E402
from zcode import mainwindow as MW                              # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=12):
    for _ in range(k):
        app.processEvents()


def settle(ms=200):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()
    pump()


w = MW.MainWindow(tempfile.mkdtemp(prefix="zc420p_"))
w.show()
pump()
settle(300)

lang0 = getattr(w, "lang", None)
cur0 = i18n._CURRENT

# every QAction in the window: nothing may claim Ctrl+L any more
claimed = []
for a in w.findChildren(QAction):
    try:
        seq = a.shortcut().toString()
    except Exception:
        seq = ""
    if seq.replace(" ", "") == "Ctrl+L":
        claimed.append(a.text())
ck(not claimed, "no action in the window claims Ctrl+L", str(claimed[:3]))

# the terminal pane is where Ctrl+L means "clear": press it there
term = w.terminal
term.setFocus()
pump()
from PyQt5.QtCore import QEvent
from PyQt5.QtGui import QKeyEvent
for _ in range(2):
    ev = QKeyEvent(QEvent.KeyPress, Qt.Key_L, Qt.ControlModifier, "l")
    app.sendEvent(term, ev)
    pump()
settle(150)
ck(getattr(w, "lang", None) == lang0, "Ctrl+L in the terminal leaves the language alone",
   "%r -> %r" % (lang0, getattr(w, "lang", None)))
ck(i18n._CURRENT == cur0, "and i18n's current language", "%r -> %r" % (cur0, i18n._CURRENT))

# the new key does switch it
act = getattr(w, "act_lang_menu", None)
ck(act is not None and act.shortcut().toString() == "Ctrl+Alt+Shift+L",
   "the language action carries Ctrl+Alt+Shift+L",
   act.shortcut().toString() if act is not None else "no action")
act.trigger()
pump()
settle(250)
ck(getattr(w, "lang", None) != lang0, "Ctrl+Alt+Shift+L switches the language",
   "%r -> %r" % (lang0, getattr(w, "lang", None)))
act.trigger()
pump()
settle(250)
ck(getattr(w, "lang", None) == lang0, "and switches it back", repr(getattr(w, "lang", None)))

# the palette and the cheat sheet name the same key (they are literals in the source)
src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "mainwindow.py"), encoding="utf-8").read()
ck('("Language AR/EN | اللغة", "Ctrl+Alt+Shift+L"' in src,
   "the command palette names the same key")
ck('("Ctrl+Alt+Shift+L", "عربي/إنجليزي · language' in src,
   "and the cheat sheet does too, saying it used to be Ctrl+L")
w.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
