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
    # a method whose parameter is called `confirm` shadows the module, so that file asks
    # through an alias (`_confirm_mod.ask`). Both spellings are the app's own dialog; the
    # count is about the sites, not the spelling.
    seen[name] = t.count("confirm.ask(") + t.count("_confirm_mod.ask(")
    ck(seen[name] == want, "%s asks through the app's dialog at every site" % name,
       "%d sites" % seen[name])
ck(not left, "no stock question box is left in the git and Linux panels", ",".join(left))

# --- second batch: the panels that asked with the stock box's button constants as extra
# arguments. Those arguments are gone, so a call that kept them would be a signature error
# at the worst moment: when a destructive action is confirmed.
BATCH2 = "certpanel cloudpanel cronpanel cryptopanel datapanel dbclient devcmd dotnetpanel firewallpanel aipanel".split()
import ast
left2, sites2 = [], 0
for name in BATCH2:
    t = io.open(os.path.join(SRC, "zcode", name + ".py"), encoding="utf-8").read()
    if "QMessageBox.question" in t:
        left2.append(name)
    tree = ast.parse(t)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "ask" \
                and getattr(getattr(node.func, "value", None), "id", None) == "confirm":
            sites2 += 1
            ck(len(node.args) == 3 and not node.keywords,
               "%s line %d: confirm.ask takes parent, title, body and nothing else" % (name, node.lineno),
               "%d args" % len(node.args))
ck(not left2, "no stock question box is left in the second batch", ",".join(left2))
ck(sites2 >= 11, "the second batch's converted sites are all still there", "%d sites" % sites2)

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
from zcode import i18n
shown = i18n.T(questions[0]) if questions else ""
ck("feature" in shown, "the question names the branch in the language on screen", shown)
ck(len(f.calls) == 1, "and the dialog is the only gate: one answer, one action")

# the module-level confirmation in the firewall panel: a real caller, answer false then true
from zcode import firewallpanel
confirm.ask = lambda *a, **k: False
ck(firewallpanel._confirm(None, ["ufw", "allow", "22"]) is False,
   "the firewall panel's confirmation returns no when the user says no")
confirm.ask = lambda *a, **k: True
ck(firewallpanel._confirm(None, ["ufw", "allow", "22"]) is True,
   "and yes when the user says yes")
asked = []
confirm.ask = lambda parent, title, body, **k: (asked.append(body), True)[1]
firewallpanel._confirm(None, ["ufw", "allow", "22"])
ck(asked and "ufw allow 22" in asked[0], "the question shows the exact command it will run",
   asked[0][-40:] if asked else "nothing asked")

# --- the whole tree, not one batch: a file that asks through the app's dialog must not
# compare the answer to the stock box's constants anywhere. Two files did exactly that after
# their call was converted - helmpanel's cluster confirmation and webservers' privileged
# command - and both then read every answer as "no", so the action never ran at all.
import glob as _glob
mixing = []
asking = 0
for f in sorted(_glob.glob(os.path.join(SRC, "zcode", "*.py"))):
    t = io.open(f, encoding="utf-8").read()
    if "confirm.ask(" not in t:
        continue
    asking += 1
    if "QMessageBox.Yes" in t or "QMessageBox.No" in t:
        mixing.append(os.path.basename(f))
ck(not mixing, "no file asks through the app's dialog and still compares to QMessageBox.Yes/No",
   ",".join(mixing))
ck(asking >= 24, "every panel that asks goes through the app's dialog", "%d files" % asking)
ck("QMessageBox.question(" not in "".join(
    io.open(f, encoding="utf-8").read() for f in _glob.glob(os.path.join(SRC, "zcode", "*.py"))
    if not f.endswith("msgbox.py")),
   "no stock question box is called anywhere in the tree except the legacy helper")
# and the two that read every answer as "no" before this slice: named, so a revert shows up
for _f in ("helmpanel.py", "webservers.py"):
    _t = io.open(os.path.join(SRC, "zcode", _f), encoding="utf-8").read()
    ck("confirm.ask(" in _t and "QMessageBox.Yes" not in _t,
       "%s reads the answer as a plain yes/no" % _f)

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
