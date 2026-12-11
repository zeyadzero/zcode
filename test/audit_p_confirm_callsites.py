"""Row 254, second slice: the git and Linux panels ask through the app's dialog.

Two things are checked. Static: no stock question box is left in the three files, and the
converted sites are counted so a silent revert shows up. Behaviour: one converted site is
called for real with a fake `self`, once refusing and once accepting, and what it runs
must follow the answer. A confirmation that ignores the answer is the failure this row
exists for, and it is invisible in a static scan.
"""
import io, os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

n = bad = 0
def ck(ok, what, detail=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
    print(("PASS " if ok else "FAIL ") + what + (("  " + detail) if detail else ""))

FILES = {"panels.py": 5, "linuxpanel.py": 3, "gittabs.py": 3}
left, seen = [], {}
for name, want in FILES.items():
    t = io.open(os.path.join(SRC, "zcode", name), encoding="utf-8").read()
    if "QMessageBox.question" in t:
        left.append(name)
    seen[name] = t.count("confirm.ask(")
    ck(seen[name] == want, "%s asks through the app's dialog at every site" % name,
       "%d sites" % seen[name])
ck(not left, "no stock question box is left in the git and Linux panels", ",".join(left))

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import panels, confirm

class _Out:
    def setPlainText(self, t):
        pass

class _Combo:
    def currentText(self):
        return "feature"

class _Line:
    def text(self):
        return "⎇ main"

class Fake:
    def __init__(self):
        self.calls = []
        self.out = _Out()
        self.branch_combo = _Combo()
        self.branch = _Line()
    def _git(self, args, cb=None):
        self.calls.append(list(args))

answers = []
confirm.ask = lambda *a, **k: answers.pop(0)

answers[:] = [False]
f = Fake()
panels.GitPanel.git_del_branch(f)
ck(f.calls == [], "saying no deletes nothing", "calls=%r" % (f.calls,))

answers[:] = [True]
f = Fake()
panels.GitPanel.git_del_branch(f)
ck(f.calls == [["branch", "-d", "feature"]], "saying yes runs the delete it named",
   "calls=%r" % (f.calls,))

questions = []
confirm.ask = lambda parent, title, body, **k: (questions.append(body), True)[1]
f = Fake()
panels.GitPanel.git_del_branch(f)
ck(questions and "feature" in questions[0], "the question names the branch it will delete",
   questions[0] if questions else "no question asked")
ck(len(f.calls) == 1, "and the dialog is the only gate: one answer, one action")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
