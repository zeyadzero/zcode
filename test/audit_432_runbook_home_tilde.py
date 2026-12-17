#!/usr/bin/env python3
"""Row 432: the runbook timeline showed the full home path; it must show the home as `~`.

Measured 17 Dec 19:07 in the Runbook frame: the step row said
`في /home/sandbox/projects/demo/MyApp | in /home/sandbox/projects/demo/MyApp` and the save
folder field said `/home/sandbox/projects/demo/.local/share/zeyad-runbook/runbooks`. Row 429
settled the rule for the status bar (`short_home`), and a runbook is the one thing a user hands
to a colleague: the author's absolute home path is noise there and names their account.
"""
import json
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

home = tempfile.mkdtemp(prefix="zc432_home_")
os.environ["HOME"] = home                     # expanduser reads HOME per call; zrunbook reads it at import
proj = os.path.join(home, "projects", "demo")
os.makedirs(proj)
sess = os.path.join(home, ".local", "share", "zeyad-runbook", "sessions")
os.makedirs(sess)
stamp = "20260101-120000"
log = os.path.join(sess, stamp + ".jsonl")
t0 = time.time()
with open(log, "w", encoding="utf-8") as fh:
    for i, cmd in enumerate(("ls -la", "dotnet build")):
        fh.write(json.dumps({"t": t0 + i, "exit": 0, "cwd": os.path.join(proj, "MyApp"),
                             "cmd": cmd}, ensure_ascii=False) + "\n")
with open(os.path.join(sess, stamp + ".meta.json"), "w", encoding="utf-8") as fh:
    json.dump({"title": "runbook 432", "started": t0}, fh, ensure_ascii=False)

from PyQt5.QtWidgets import QApplication, QTreeWidget
app = QApplication.instance() or QApplication([])
from zcode import zrunbook, runbookpanel

fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

# the fixture is real: the engine lists it
sessions = zrunbook.list_sessions()
check("the engine lists the recorded session", stamp in sessions, "sessions=%r" % (sessions,))

p = runbookpanel.RunbookPanel(lambda: None, lambda path: None,
                              focus_terminal=lambda: None, show_preview=lambda path: None)
p.refresh()
for _ in range(10):
    app.processEvents()
check("the panel lists one session", p.list.count() == 1, "count=%d" % p.list.count())
p.list.setCurrentRow(0)
for _ in range(10):
    app.processEvents()
p.show_timeline()
for _ in range(10):
    app.processEvents()

tree = p.timeline
rows = tree.topLevelItemCount()
check("the timeline has the recorded steps", rows == 2, "rows=%d" % rows)

cwd_texts = []
for i in range(rows):
    top = tree.topLevelItem(i)
    for j in range(top.childCount()):
        txt = top.child(j).text(2)
        if txt.startswith("في ") or txt.startswith("in ") or "~/MyApp" in txt:
            cwd_texts.append(txt)
checked = len(cwd_texts)
check("every step showed its working directory", checked == 2, "checked=%d texts=%r" % (checked, cwd_texts))
check("the home directory shows as ~", all("~/projects/demo/MyApp" in t for t in cwd_texts),
      "texts=%r" % (cwd_texts,))
check("the path is isolated so RTL cannot flip it", all("\u200e" in t and t.endswith("\u200e")
      for t in cwd_texts), "texts=%r" % (cwd_texts,))
check("the shooting account name is gone from the step rows",
      not any(home in t for t in cwd_texts), "texts=%r" % (cwd_texts,))

shown_dir = p.out_edit.text()
check("the save folder shows the home as ~", shown_dir.startswith("~"), "shown=%r" % shown_dir)
check("the shooting account name is gone from the save folder", home not in shown_dir,
      "shown=%r" % shown_dir)

# a path outside the home directory keeps its own shape (row 429's second half)
from zcode.explorer import short_home
outside = os.path.join(tempfile.gettempdir(), "zc432_out", "MyApp")
check("a path outside the home is left alone", short_home(outside) == outside,
      "got=%r" % (short_home(outside),))
check("the runbook panel uses the same short_home as the rest of the window",
      getattr(runbookpanel, "short_home", None) is short_home,
      "panel has %r" % (getattr(runbookpanel, "short_home", None),))

print()
print("%d checks, %d failed" % (10, len(fails)))
print("RESULT: " + ("PASS" if not fails else "FAIL (%d)" % len(fails)))
sys.exit(0 if not fails else 1)
