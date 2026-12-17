"""Row 403: starting, running and stopping a runbook recording must not touch the UI language.

Measured by the guide on 16 Dec 16:00 in one process: at Start everything read `en`
(settings='en', attribute='en', the first menu 'File'); after two recorded commands and
before Stop all four read `ar`, and the change was written to QSettings, so the next cold
start came up Arabic. A feature must not change the user's language setting on its own, and
anything that reads the attribute (screen reader, text direction) is then wrong.

This test is the net, not the proof: on f468ee59 the symptom does not reproduce with a
scripted start -> two commands -> stop (all four unchanged, including a fresh HOME), so it
cannot be run red here. It locks the behaviour so a regression cannot pass silently, and it
says so in the row rather than closing it.

    xvfb-run -a python3 test/audit_403_recording_keeps_language.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc_403_")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings, QEventLoop, QTimer            # noqa: E402
from PyQt5.QtWidgets import QApplication                           # noqa: E402

app = QApplication([])
from zcode import i18n                                             # noqa: E402
from zcode.i18n import install_guards                              # noqa: E402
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


# a language toggle in the same process is the thing being watched for: name the writer
TOGGLES = []
_orig_toggle = MW.MainWindow.toggle_language


def _spy(self, *a, **k):
    import traceback
    TOGGLES.append("".join(traceback.format_stack()[-8:-1]))
    return _orig_toggle(self, *a, **k)


MW.MainWindow.toggle_language = _spy


def snap(w, tag):
    st = QSettings("Zeyad", "Z Code")
    acts = w.menuBar().actions()
    return {"settings": st.value("lang", None), "attr": getattr(w, "lang", None),
            "current": i18n._CURRENT, "first_menu": acts[0].text() if acts else None, "tag": tag}


w = MW.MainWindow(tempfile.mkdtemp(prefix="zc403proj_"))
w.show()
pump()
settle(400)
before = snap(w, "before")
ck(before["attr"] in ("en", "ar"), "the app starts with a language", str(before))

pan = w.runbook_panel
term = pan.get_terminal()
ck(term is not None and getattr(term, "tabs", None) is not None,
   "the runbook panel has a terminal to record", type(term).__name__ if term else "None")

pan._start_impl()
pump()
settle(300)
after_start = snap(w, "after-start")
ck(after_start["attr"] == before["attr"], "starting a recording leaves the attribute alone",
   "%r -> %r" % (before["attr"], after_start["attr"]))
ck(after_start["current"] == before["current"], "and i18n's current language",
   "%r -> %r" % (before["current"], after_start["current"]))
ck(after_start["settings"] == before["settings"], "and the saved setting",
   "%r -> %r" % (before["settings"], after_start["settings"]))
ck(after_start["first_menu"] == before["first_menu"], "and the first menu reads the same",
   "%r -> %r" % (before["first_menu"], after_start["first_menu"]))

for cmd in (b"uname -a\n", b"df -h /\n"):
    tw = term.tabs.currentWidget()
    tw.write(cmd)
    settle(900)
after_cmds = snap(w, "after-cmds")
for key, what in (("attr", "the attribute"), ("current", "i18n's current language"),
                  ("settings", "the saved setting"), ("first_menu", "the first menu")):
    ck(after_cmds[key] == before[key], "two recorded commands leave %s alone" % what,
       "%r -> %r" % (before[key], after_cmds[key]))


def _closer():
    aw = QApplication.activeModalWidget()
    if aw is not None:
        aw.reject()
    QTimer.singleShot(300, _closer)


QTimer.singleShot(300, _closer)
pan.stop()
pump()
settle(400)
after_stop = snap(w, "after-stop")
for key, what in (("attr", "the attribute"), ("current", "i18n's current language"),
                  ("settings", "the saved setting"), ("first_menu", "the first menu")):
    ck(after_stop[key] == before[key], "stopping the recording leaves %s alone" % what,
       "%r -> %r" % (before[key], after_stop[key]))
ck(not TOGGLES, "nothing called toggle_language during the recording",
   str(TOGGLES[:1]))
w.close()

# a cold start on the same HOME reads whatever the recording left behind
w2 = MW.MainWindow(tempfile.mkdtemp(prefix="zc403proj2_"))
w2.show()
pump()
settle(300)
cold = snap(w2, "cold-start")
ck(cold["attr"] == before["attr"], "a cold start after the recording comes up in the same language",
   "%r -> %r" % (before["attr"], cold["attr"]))
ck(cold["settings"] == before["settings"], "and reads the same saved setting",
   "%r -> %r" % (before["settings"], cold["settings"]))
w2.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
