"""Row 404: changing the language must not wipe the panel's result line.

Measured 16 Dec 16:00: after Stop, a language switch put the status line back to "idle" and
the save line disappeared - a language change erasing the result of an operation.

The cause was in i18n: the status line is set with a single-language runtime string
(`_set_state(T("saved: ... | تم الحفظ: ..."))`), and `QLabel.setText`'s pair seeder only
remembered the text when it was a pair. A plain string left the ORIGINAL from construction
("idle | خامل") in place, so the next switch put that stale line back. A runtime string now
replaces the remembered original; a widget that must follow the switch still passes the pair.

  a  a runtime result line keeps its text across a language switch
  b  and the panel's own state is untouched
  c  a pair set at runtime still follows the switch (the convention is not broken)
  d  the same holds for a second switch back

    xvfb-run -a python3 test/audit_404_state_survives_language.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_404_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QEventLoop, QTimer                        # noqa: E402
from PyQt5.QtWidgets import QApplication, QLabel                   # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards, T                           # noqa: E402
from zcode import mainwindow as MW                                 # noqa: E402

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


def settle(ms=250):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()
    pump()


w = MW.MainWindow(tempfile.mkdtemp(prefix="zc404proj_"))
w.show()
pump()
settle(400)
pan = w.runbook_panel
idle = pan.state.text()

# the real path: the panel sets its result line with a single-language string
pan._set_state(T("saved: demo.md  (3 steps) | تم الحفظ: demo.md  (3 خطوة)"))
pump()
before = pan.state.text()
state_before = (pan._log, getattr(pan, "stop_btn", None) is not None and pan.stop_btn.isEnabled())
ck("demo.md" in before, "the result line is set before the switch", repr(before))

w.toggle_language()
pump()
settle(300)
after = pan.state.text()
ck("demo.md" in after, "a runtime result line keeps its text across a language switch",
   "%r -> %r" % (before, after))
ck(after != idle, "and does not fall back to the idle line", "%r (idle was %r)" % (after, idle))
ck((pan._log, getattr(pan, "stop_btn", None) is not None and pan.stop_btn.isEnabled()) == state_before,
   "and the panel's own state is untouched")

# the convention still holds: a pair set at runtime follows the switch
lbl = QLabel(pan)          # parented: apply_language walks from the root
lbl.setText("header | العنوان")
pump()
ck(lbl.text() in ("header", "العنوان"), "a pair is shown as one side", repr(lbl.text()))
first = lbl.text()
w.toggle_language()
pump()
settle(200)
ck(lbl.text() != first, "a pair set at runtime still follows the switch",
   "%r -> %r" % (first, lbl.text()))

# and back again: the result line still does not move
w.toggle_language()
pump()
settle(200)
back = pan.state.text()
ck("demo.md" in back, "a second switch leaves the result line alone too", repr(back))

# the row's own sequence: record, Stop, then change the language
pan._start_impl()
pump()
settle(300)


def _closer():
    aw = QApplication.activeModalWidget()
    if aw is not None:
        aw.reject()
    QTimer.singleShot(300, _closer)


QTimer.singleShot(300, _closer)
pan.stop()
pump()
settle(400)
after_stop = pan.state.text()
ck(after_stop.strip() not in ("", idle), "Stop leaves a result line of its own", repr(after_stop))
w.toggle_language()
pump()
settle(300)
ck(pan.state.text() == after_stop, "after Stop, a language switch keeps that line word for word",
   "%r -> %r" % (after_stop, pan.state.text()))
w.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
