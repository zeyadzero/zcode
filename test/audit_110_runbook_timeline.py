#!/usr/bin/env python3
"""Row 110: after Stop + Build the newest session is current, and the two counts agree.

Two defects were found by driving. (1) the rebuilt session list had no current row, so the
step table under it stayed empty while the page promised "the timeline shows every recorded
step". (2) the status line counted with clean_steps() while the list counted with
keep_failed=True, so a session with a failed command and its retry said "(2 steps)" in one
place and "3 steps" in the other.

    xvfb-run -a python3 test/audit_110_runbook_timeline.py
    ZC_MUTATE_110=1 xvfb-run -a python3 test/audit_110_runbook_timeline.py    # must go red
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc_110_")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                       # noqa: E402

app = QApplication([])

from zcode import zrunbook, runbookpanel                        # noqa: E402

MUT = os.environ.get("ZC_MUTATE_110", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


# a session with a failed command and its retry: 2 steps for the runbook, 3 for the timeline
S = os.path.join(HOME, "sessions")
os.makedirs(S, exist_ok=True)
zrunbook.SESSIONS = S
stamp = "2026-12-19_0100"
rows = [
    {"t": 1, "type": "cmd", "cmd": "ls -l", "ok": True},
    {"t": 2, "type": "cmd", "cmd": "false", "ok": False},
    {"t": 3, "type": "cmd", "cmd": "false", "ok": True},
]
with open(os.path.join(S, stamp + ".jsonl"), "w", encoding="utf-8") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
with open(os.path.join(S, stamp + ".meta.json"), "w", encoding="utf-8") as fh:
    json.dump({"title": "sessions demo", "started": 1}, fh)

if MUT:
    def _refresh_old(self):
        self.list.clear()
        for s in zrunbook.list_sessions():
            lg = os.path.join(zrunbook.SESSIONS, s + ".jsonl")
            try:
                raw = zrunbook.load(lg)
                nsteps = len(zrunbook.clean_steps(raw))       # one short: the old count
            except Exception:
                raw, nsteps = [], 0
            from PyQt5.QtWidgets import QListWidgetItem
            self.list.addItem(QListWidgetItem("%s  -  %d steps" % (s, nsteps)))
        # and no row is selected: the old behaviour
    runbookpanel.RunbookPanel.refresh = _refresh_old

panel = runbookpanel.RunbookPanel(lambda: None, lambda p: None)
app.processEvents()

ck(panel.list.count() == 1, "1 the session is listed", "%d rows" % panel.list.count())
ck(panel.list.currentRow() >= 0, "2 a row is current without a click (defect 1)",
   "currentRow=%s" % panel.list.currentRow())

panel._show_timeline_body()
app.processEvents()
tl = panel.timeline.topLevelItemCount()
ck(tl == 3, "3 the timeline shows every recorded step, retries included", "rows=%d" % tl)

label = panel.list.currentItem().text() if panel.list.currentItem() else ""
num_in_label = next((int(t) for t in label.replace("-", " ").split() if t.isdigit() and int(t) in (2, 3)), None)
ck(num_in_label == tl, "4 the list's number and the timeline's rows are the same count (defect 2)",
   "label=%r timeline=%d" % (label, tl))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
