"""Row 426: a repository without an upstream is not reported as "not a Git repository".

Measured 17 Dec 13:09 and 13:13 on a fresh `git init` + commit: the Git page was working
(branch, log, every button) and the status bar said "this folder is not a Git repository"
once and "the update check failed" another time. Cause: `busy._failed_pair` maps every git
exit 128 to "not a repository", and `git rev-parse @{u}` exits 128 when the branch has no
upstream.

  a  in a real repository with no upstream, the bar does not say "not a Git repository"
  b  it says the branch has no upstream
  c  in a plain folder, git exit 128 still says "not a Git repository" (both directions)

    xvfb-run -a python3 test/smoke_426_upstream.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_426_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QMainWindow                # noqa: E402

app = QApplication([])
from zcode import busy                                               # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


win = QMainWindow()
win.show()
busy.install_subprocess_feedback(win)
bar = win.statusBar()

repo = tempfile.mkdtemp(prefix="zc426repo_")
subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
open(os.path.join(repo, "a.txt"), "w").write("a\n")
subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "one"],
               cwd=repo, check=True)

# the app's own update probe: 128 with no upstream
r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "@{u}"], cwd=repo,
                   capture_output=True, text=True)
app.processEvents()
msg = bar.currentMessage()
ck(r.returncode == 128, "the probe exits 128 the way the app saw it", "exit %d" % r.returncode)
ck("not a Git repository" not in msg and "ليس مستودع" not in msg,
   "a  in a real repository the bar does not say it is not one", msg[:90])
ck("upstream" in msg or "متتبَّع" in msg, "b  it says the branch has no upstream", msg[:90])

plain = tempfile.mkdtemp(prefix="zc426plain_")
r2 = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=plain,
                    capture_output=True, text=True)
app.processEvents()
msg2 = bar.currentMessage()
ck(r2.returncode == 128, "the plain folder also exits 128", "exit %d" % r2.returncode)
ck("not a Git repository" in msg2 or "ليس مستودع" in msg2,
   "c  a plain folder still says it is not a repository", msg2[:90])

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
