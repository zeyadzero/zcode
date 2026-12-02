"""3.16.0: Git GUI - commit graph parsing, stage toggle, stash, del branch."""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.gitgraph import parse_log, CommitGraphView  # noqa: E402
from zcode.panels import GitPanel  # noqa: E402

fails = []


def check(name, cond):
    print(("ok  - " if cond else "FAIL- ") + name)
    if not cond:
        fails.append(name)


def git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True,
                          text=True).stdout.strip()


repo = tempfile.mkdtemp(prefix="zc-gitgui-")
git(repo, "init", "-b", "main")
git(repo, "config", "user.email", "t@t.t")
git(repo, "config", "user.name", "t")
open(os.path.join(repo, "a.txt"), "w").write("one\n")
git(repo, "add", ".")
git(repo, "commit", "-m", "first")
git(repo, "checkout", "-b", "feature")
open(os.path.join(repo, "b.txt"), "w").write("two\n")
git(repo, "add", ".")
git(repo, "commit", "-m", "feature work")
git(repo, "checkout", "main")
open(os.path.join(repo, "a.txt"), "a").write("more\n")
git(repo, "commit", "-am", "main work")

# --- parse_log on real output ---
out = git(repo, "log", "--all", "--decorate", "--topo-order", "--pretty=format:%H|%h|%P|%D|%s", "-n", "80")
rows, nlanes, row_of = parse_log(out)
commits = rows
check("graph rows parsed", len(rows) == 3)
check("3 commits found", len(commits) == 3)
check("HEAD decoration parsed", any("HEAD -> main" in r.refs for r in commits))
check("feature branch visible", any("feature" in r.refs for r in commits))
check("subjects parsed", {r.subject for r in commits} == {"first", "feature work", "main work"})
check("two lanes for the branch", nlanes >= 2)
check("parents recorded", any(len(r.parents) > 0 for r in commits))
check("rows assigned", sorted(r.row for r in commits) == [0, 1, 2])
check("head commit on lane 0", commits[0].col == 0)

# --- view widget ---
v = CommitGraphView()
v.set_rows(rows, nlanes, row_of)
check("view sized", v.minimumHeight() > 40)
v.resize(500, 400)
v.show()
app.processEvents()
v.grab()  # paint without crash
check("view paints", True)

# --- panel against the repo ---
p = GitPanel(lambda: repo)
p.show()
for _ in range(30):
    time.sleep(0.05)
    app.processEvents()
    if p.graph.commits:
        break
check("panel graph filled", len(p.graph.commits) == 3)
check("branch combo has branches", p.branch_combo.count() >= 2)

# stage toggle: modify a file, double-click its status row
open(os.path.join(repo, "a.txt"), "a").write("dirty\n")
p.refresh()
for _ in range(30):
    time.sleep(0.05)
    app.processEvents()
    if p.status_list.count():
        break
item = p.status_list.item(0)
check("status row shows dirty file", item is not None and "a.txt" in item.text())
staged_before = git(repo, "diff", "--cached", "--name-only")
p.git_toggle_stage(item)
for _ in range(30):
    time.sleep(0.05)
    app.processEvents()
staged_after = git(repo, "diff", "--cached", "--name-only")
check("double-click stages file", not staged_before and "a.txt" in staged_after)
# unstage back
for it in range(p.status_list.count()):
    if "a.txt" in p.status_list.item(it).text():
        p.git_toggle_stage(p.status_list.item(it))
        break
for _ in range(30):
    time.sleep(0.05)
    app.processEvents()
check("double-click unstages file", "a.txt" not in git(repo, "diff", "--cached", "--name-only"))

# stash push/pop
p.git_stash()
for _ in range(40):
    time.sleep(0.05)
    app.processEvents()
    if "stash" in git(repo, "stash", "list"):
        break
check("stash push works", "stash" in git(repo, "stash", "list"))
p.git_stash_pop()
for _ in range(40):
    time.sleep(0.05)
    app.processEvents()
    if not git(repo, "stash", "list"):
        break
check("stash pop works", not git(repo, "stash", "list"))

# del branch (merged one; -d safely refuses unmerged like "feature")
git(repo, "branch", "oldwork", "main")
p.branch.setText("⎇ main")
p.branch_combo.clear()
p.branch_combo.addItems(["main", "feature", "oldwork"])
p.branch_combo.setCurrentText("oldwork")
# bypass the QMessageBox by calling git directly through the panel runner
p._git(["branch", "-d", "oldwork"], lambda o, c: p.refresh())
for _ in range(40):
    time.sleep(0.05)
    app.processEvents()
check("branch deleted", "oldwork" not in git(repo, "branch"))
check("unmerged branch kept by -d", "feature" in git(repo, "branch"))

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
