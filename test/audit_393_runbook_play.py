"""Row 393: the runbook can be walked step by step, and walking it runs nothing.

The row was open because the panel showed the sessions and the timeline read-only and the test
list said "press play". What is built is a walk over the recorded steps:

  a  Play starts at step 1 of N and shows what that step recorded
  b  Next goes to the next step, and at the end it stays on the last one and says so
  c  From the top goes back to step 1
  d  the edit step shows its recorded diff, and a command step shows its folder and exit code
  e  nothing is executed: no subprocess, no QProcess, during the whole walk

    xvfb-run -a python3 test/audit_393_runbook_play.py
    ZC393_MUTATION=offbyone / norestart   (each must go red)
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_393_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QProcess                          # noqa: E402
from PyQt5.QtWidgets import QApplication                    # noqa: E402

app = QApplication([])
from zcode import runbookpanel, zrunbook                    # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


MUT = os.environ.get("ZC393_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

# nothing may run: a walk that executes a recorded command on the user's machine is a different
# feature with a different risk, and row 393's closing condition says it replays, it does not run
_ran = []


def _no_run(*a, **k):
    _ran.append(a[:1])
    raise AssertionError("a step tried to run something: %r" % (a[:1],))


subprocess.run = _no_run
subprocess.Popen = _no_run
subprocess.call = _no_run
QProcess.start = _no_run

stamp = "20261217-0104"
os.makedirs(zrunbook.SESSIONS, exist_ok=True)
log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
now = time.time()
rows = [
    {"t": now, "exit": 0, "cwd": "/srv/shop", "cmd": "docker ps --format '{{.Names}}'"},
    {"t": now + 1, "exit": 2, "cwd": "/srv/shop", "cmd": "df -h"},
    {"t": now + 2, "type": "edit", "path": "/srv/shop/app.py", "added": 1, "removed": 1,
     "diff": "--- a/app.py\n+++ b/app.py\n-print(1)\n+print(2)\n",
     "explain": {"new_file": False, "en": "changes the greeting", "ar": "بيغيّر التحية",
                 "points": []}},
]
with open(log, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

panel = runbookpanel.RunbookPanel(get_terminal=lambda: None, open_file=lambda p: None)
pump()
panel.refresh()
pump()
for i in range(panel.list.count()):
    if stamp in panel.list.item(i).text():
        panel.list.setCurrentRow(i)
pump()

if MUT == "offbyone":
    _orig_next = panel.next_step

    def _skip():
        if getattr(panel, "_walk", None) and panel._walk_i + 1 < len(panel._walk):
            panel._walk_i += 1
        _orig_next()
    panel.next_step = _skip
if MUT == "norestart":
    panel.restart_play = lambda: None

panel.play_selected()
pump()
ck("1 of 3" in panel.play_lbl.text(), "Play starts at step 1 of 3", panel.play_lbl.text())
ck("docker ps" in panel.play_view.toPlainText(), "and shows the step's own command",
   panel.play_view.toPlainText()[:60].replace("\n", " / "))
ck("/srv/shop" in panel.play_view.toPlainText(), "with the folder it ran in")
ck(panel.play_view.isVisibleTo(panel), "the step view is on screen, not hidden")

panel.next_step()
pump()
ck("2 of 3" in panel.play_lbl.text(), "Next moves to step 2", panel.play_lbl.text())
ck("df -h" in panel.play_view.toPlainText(), "and shows step 2's command")
ck("2" in panel.play_view.toPlainText(), "including its recorded exit code")

panel.next_step()
pump()
ck("3 of 3" in panel.play_lbl.text(), "Next moves to step 3", panel.play_lbl.text())
ck("app.py" in panel.play_view.toPlainText() and "+print(2)" in panel.play_view.toPlainText(),
   "the edit step shows its recorded diff", panel.play_view.toPlainText()[:70].replace("\n", " / "))

panel.next_step()
pump()
ck("3 of 3" in panel.play_lbl.text(), "at the end it stays on the last step", panel.play_lbl.text())
ck("last" in panel.state.text().lower() or "آخر" in panel.state.text(),
   "and says that was the last one", panel.state.text()[:60])

panel.restart_play()
pump()
ck("1 of 3" in panel.play_lbl.text(), "From the top goes back to step 1", panel.play_lbl.text())

ck(not _ran, "nothing was executed during the whole walk", str(_ran)[:80])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
