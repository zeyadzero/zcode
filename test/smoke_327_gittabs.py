#!/usr/bin/env python3
"""3.27.0 Git tabs: pure parsers + UI wiring with a real temp git repo."""
import os
import sys
import tempfile
import subprocess

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.i18n import install_guards
install_guards()

from zcode.gittabs import (parse_conflicts, count_markers, parse_stash_list,
                           parse_worktrees, group_commits, semver_bump,
                           render_changelog, parse_blame, GitTabsPanel)

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


check("parse_conflicts", parse_conflicts("a.py\nb/c.py\n") == ["a.py", "b/c.py"])
check("count_markers", count_markers("x\n<<<<<<< HEAD\na\n=======\nb\n>>>>>>> br\n") == 1)
check("parse_stash_list", parse_stash_list("stash@{0}: WIP on main: abc msg\n") ==
      [{"ref": "stash@{0}", "msg": "WIP on main: abc msg"}])
wt = parse_worktrees("worktree /tmp/p\nHEAD 0123456789abcdef\nbranch refs/heads/main\n\n"
                     "worktree /tmp/q\nHEAD fedcba9876543210\ndetached\n\n")
check("parse_worktrees", len(wt) == 2 and wt[0]["branch"] == "main" and "detached" in wt[1]["branch"])
g = group_commits("feat: add login\nfix: crash on save\nchore: bump\nrandom mess\n")
check("group_commits", g["feat"] == ["add login"] and g["fix"] == ["crash on save"]
      and g["chore"] == ["bump"] and g["other"] == ["random mess"])
check("semver feat", semver_bump(g, "feat: add login") == "minor")
check("semver fix", semver_bump({"feat": [], "fix": ["x"]}, "fix: x") == "patch")
check("semver breaking", semver_bump(g, "feat!: drop api") == "major")
md = render_changelog(g, "v1.2.0", "2026-12-02")
check("render_changelog", "## v1.2.0 - 2026-12-02" in md and "- add login" in md)

blame = ("0123456789012345678901234567890123456789 1 1 1\n"
         "author Zeyad\n"
         "\tprint('hi')\n")
check("parse_blame", parse_blame(blame) == [("1", "Zeyad", "01234567", "print('hi')")])

# UI with a REAL temp git repo
proj = tempfile.mkdtemp()
env = dict(os.environ)
def git(*a):
    return subprocess.run(["git"] + list(a), cwd=proj, env=env,
                          capture_output=True, text=True)
git("init", "-q")
git("-c", "user.email=t@t.t", "-c", "user.name=T", "commit", "-q", "--allow-empty", "-m", "init")
with open(os.path.join(proj, "f.py"), "w") as f:
    f.write("print('hi')\n")
git("add", ".")
git("-c", "user.email=t@t.t", "-c", "user.name=T", "commit", "-q", "-m", "feat: first file")
git("stash", "push", "-m", "test stash")  # nothing to stash, harmless

panel = GitTabsPanel(lambda: proj)
check("eight sub-tabs", panel.tabs.count() == 8)
check("repo inner panel", panel.repo is not None and hasattr(panel.repo, "git_commit"))

# stash page reads real repo
panel.stash.refresh()
app.processEvents()
import time
t = time.time()
while time.time() - t < 2:
    app.processEvents()
check("stash page no crash", panel.stash.status.text() in ("no stashes | مفيش ستاش", "") or panel.stash.list.count() >= 0)

# worktrees page lists the main worktree
panel.worktrees.refresh()
t = time.time()
while time.time() - t < 2:
    app.processEvents()
check("worktree lists main", panel.worktrees.table.rowCount() >= 1
      and panel.worktrees.table.item(0, 1).text() is not None)

# blame page on the real file
panel.blame.path.setText("f.py")
panel.blame.load()
t = time.time()
while time.time() - t < 2:
    app.processEvents()
check("blame real file", panel.blame.table.rowCount() == 1
      and panel.blame.table.item(0, 1).text() == "T")

# hooks page sees the hooks dir, install sample, toggle
panel.hooks.refresh()
before = panel.hooks.table.rowCount()
panel.hooks._install()
app.processEvents()
check("hook installed", panel.hooks.table.rowCount() == before + 1)
check("hook executable listed", any(panel.hooks.table.item(i, 0).text() == "pre-commit"
      and "yes" in panel.hooks.table.item(i, 1).text() for i in range(panel.hooks.table.rowCount())))
panel.hooks._run()
t = time.time()
while time.time() - t < 3:
    app.processEvents()
check("hook ran", "pre-commit" in panel.hooks.out.toPlainText() or "exit" in panel.hooks.out.toPlainText())

# changelog from the real log
panel.changelog.generate()
t = time.time()
while time.time() - t < 2:
    app.processEvents()
txt = panel.changelog.out.toPlainText()
check("changelog generated", "first file" in txt and "### Features" in txt)

# regression: table cells must be single-language in EN mode (3.27.0 hooks "yes | أيوه" bug)
import re as _re
AR = _re.compile(r"[؀-ۿ]")
leaks = []
for r in range(panel.hooks.table.rowCount()):
    for c in range(panel.hooks.table.columnCount()):
        it = panel.hooks.table.item(r, c)
        if it and AR.search(it.text()):
            leaks.append(it.text())
check("no Arabic cell text in EN mode", not leaks)

if fails:
    print("FAILS:", fails)
    sys.exit(1)
print("TOTAL PASS")
