"""Row 32 -- the runbook session header counted one row short.

The session list used a plain clean_steps() while the timeline keeps the failed attempts and
the navigation commands, so a five-step session read "3 خطوات" in the list and showed five
rows in the timeline under it. Measured here through the panel itself (RunbookPanel.refresh),
not through the helper: a crafted session with five real steps, two of them a failed command
that was retried.

Run: xvfb-run -a python3 test/test_rows_32.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

from zcode import zrunbook  # noqa: E402
from zcode import runbookpanel as RP  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-52s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


tmp = tempfile.mkdtemp(prefix="row32-")
zrunbook.SESSIONS = tmp

stamp = "20261211-2100"
log = os.path.join(tmp, stamp + ".jsonl")
steps = [
    {"type": "cmd", "t": 1, "cmd": "cd ~/projects/shop-api", "cwd": "/home/zeyad", "exit": 0},   # navigation
    {"type": "cmd", "t": 2, "cmd": "docker build -t shop-api .", "cwd": "/home/zeyad", "exit": 1},  # failed
    {"type": "cmd", "t": 3, "cmd": "docker build -t shop-api .", "cwd": "/home/zeyad", "exit": 0},  # retried
    {"type": "edit", "t": 4, "path": "app.py", "added": 3, "removed": 1},
    {"type": "cmd", "t": 5, "cmd": "docker run -p 8080:8080 shop-api", "cwd": "/home/zeyad", "exit": 0},
]
with open(log, "w", encoding="utf-8") as f:
    for s in steps:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
with open(os.path.join(tmp, stamp + ".meta.json"), "w", encoding="utf-8") as f:
    json.dump({"title": "shop-api build"}, f)

rows = zrunbook.load(log)
check("32 events read from the session", len(rows), 5)
check("32 what the timeline shows", len(zrunbook.clean_steps(rows, keep_failed=True)), 5)
check("32 the old count (the defect: one row short)", len(zrunbook.clean_steps(rows)), 4)

from zcode import i18n  # noqa: E402
i18n._CURRENT = "ar"
p = RP.RunbookPanel(lambda *a: None, lambda *a: None)
p.resize(900, 600)
p.show()
app.processEvents()
p.refresh()
app.processEvents()

check("32 sessions listed", p.list.count(), 1)
label = p.list.item(0).text() if p.list.count() else ""
print("   list label: %s" % label)
check("32 header says five", ("5" in label), True)
check("32 header is not the old short count", ("4 " in label), False)

tl = p.timeline
check("32 timeline rows under the header", tl.topLevelItemCount(), 5)

# ---- row 32, second half: a recorded session can be deleted from the list ----
from zcode import confirm  # noqa: E402
confirm.ask = lambda *a, **k: True          # the question is answered "yes" for the test
p.list.setCurrentRow(0)
app.processEvents()
before = sorted(os.listdir(tmp))
p.delete_session()
app.processEvents()
after = sorted(os.listdir(tmp))
check("32 files before the delete", len(before), 2)
check("32 files after the delete", len(after), 0)
check("32 list after the delete", p.list.count(), 0)
# and a "no" answer keeps the recording
with open(log, "w", encoding="utf-8") as f:
    f.write(json.dumps(steps[0], ensure_ascii=False) + "\n")
with open(os.path.join(tmp, stamp + ".meta.json"), "w", encoding="utf-8") as f:
    json.dump({"title": "shop-api build"}, f)
p.refresh()
app.processEvents()
confirm.ask = lambda *a, **k: False
p.list.setCurrentRow(0)
p.delete_session()
app.processEvents()
check("32 a refused delete keeps the file", len(os.listdir(tmp)), 2)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
