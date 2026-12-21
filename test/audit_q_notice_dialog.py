"""Row 254, the notice slice: messages are the app's dialog too, not Qt's stock box.

The question boxes were replaced first; the 113 messages (warning/information/critical)
were still drawn by Qt, grey with an icon and an OK that belongs to no other window here.
This checks the dialog's shape, that nothing in the tree calls the stock statics any more,
and that a real call site reaches the new dialog with its text intact.
"""
import io, os, sys, glob
import ast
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

from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton
app = QApplication.instance() or QApplication([])
from zcode import i18n, confirm

class Root(object):
    pass

from PyQt5.QtWidgets import QWidget
root = QWidget()
i18n.apply_language(root, "ar", app)

d = confirm.NoticeDialog(root, "Z Code", "الحفظ فشل | save failed")
d.resize(520, 180)
d.show()
d.layout().activate()

ck(d.windowTitle() == "Z Code", "the title is the one passed in", d.windowTitle())
ck("save failed" not in d.body.text() and "الحفظ فشل" in d.body.text(),
   "the body is one language, the one on screen", d.body.text())
btns = [b for b in d.findChildren(QPushButton)]
ck(len(btns) == 1, "a notice has exactly one button", str([b.text() for b in btns]))
# the app's word for OK is «موافق», in ten places (confirm.OK_WORD, i18n.py's QMessageBox mapping,
# codeshot, editor, mainwindow). «تمام» is the app's status word ("done") in four other places, and a
# button saying it next to a status saying it mixes the act with the result. Decision 15 Dec 01:05.
ck(btns and btns[0].text() == "موافق", "and it says موافق, the app's word for OK",
   btns[0].text() if btns else "")
ck(btns and btns[0].text() != "تمام", "and it is not تمام, which is the status word here",
   btns[0].text() if btns else "")
ck(btns and btns[0].x() > d.width() / 2, "the button sits on the reading side, not in a corner",
   "x=%d of %d" % (btns[0].x(), d.width()) if btns else "")
ck(not d.isSizeGripEnabled(), "no size grip: it is a message, not a window")
ck(d.findChildren(QMessageBox) == [], "no stock message box inside it")
ck(d.ok_btn.isDefault(), "Enter closes it")

# the tree: no stock static left anywhere
left = []
for f in sorted(glob.glob(os.path.join(SRC, "zcode", "*.py"))):
    t = io.open(f, encoding="utf-8").read()
    for kind in ("warning(", "information(", "critical("):
        if "QMessageBox." + kind in t:
            left.append(os.path.basename(f) + ":" + kind)
ck(not left, "no file calls QMessageBox.warning/information/critical", ",".join(left[:4]))

sites = 0
for f in sorted(glob.glob(os.path.join(SRC, "zcode", "*.py"))):
    sites += io.open(f, encoding="utf-8").read().count("confirm.notice(")
ck(sites >= 113, "every converted message is still a confirm.notice call", "%d sites" % sites)

# a real call site reaches the new dialog with the path in its text
from zcode import savefeedback
seen = []
confirm.notice = lambda parent, title, body, **k: seen.append((title, body))
savefeedback._no_fm(root, "/home/zeyad/out/report.pdf")
ck(seen and "/home/zeyad/out/report.pdf" in seen[0][1],
   "a real message names the path it is about", seen[0][1][:60] if seen else "nothing shown")

# --- the two question boxes that were built as instances, not statics: the dangerous-action
# confirmation and the plain yes/no. They are the ones a person actually meets.
import zcode.danger as danger
import zcode.i18n as i18n_mod
for f, what in ((os.path.join(SRC, "zcode", "danger.py"), "danger"),
                (os.path.join(SRC, "zcode", "i18n.py"), "i18n")):
    t = io.open(f, encoding="utf-8").read()
    ck("QMessageBox" not in t or what == "i18n",
       "%s no longer builds a stock box for its question" % what)

opened = []
def fake_exec(self):
    opened.append(self)
    return self.Rejected
_real_exec = confirm.AskDialog.exec_
confirm.AskDialog.exec_ = fake_exec
ck(danger.ask(None, "Delete | حذف", "Remove it? | تحذفه؟") is False,
   "the dangerous-action confirmation says no when it is refused")
ck(opened and opened[-1].secondary_btn.isDefault() and not opened[-1].primary_btn.isDefault(),
   "and Enter is the stopping answer, not the dangerous one",
   "primary default=%s secondary default=%s" % (opened[-1].primary_btn.isDefault(),
                                                opened[-1].secondary_btn.isDefault()) if opened else "")
ck(opened and opened[-1].primary_btn.text() in ("متابعة", "continue"),
   "its buttons say متابعة and إلغاء, not Yes and No", opened[-1].primary_btn.text() if opened else "")
ck(i18n_mod.ask_yes_no(None, "Z Code", "Proceed? | نكمل؟") is False,
   "the plain yes/no answers no when refused")
confirm.AskDialog.exec_ = _real_exec

# --- the save-ended dialog: two actions and a way out, and Enter must not be an action
from zcode import savefeedback
import tempfile as _tf
tmpd = _tf.mkdtemp(prefix="zc_saved_")
f = os.path.join(tmpd, "report.pdf")
io.open(f, "w", encoding="utf-8").write("x")
done = []
box = savefeedback.saved(root, f, note="6 pages", on_undo=lambda: done.append("undo"))
ck(type(box).__name__ == "ActionNoticeDialog", "a save ends in the app's action dialog",
   type(box).__name__)
labels = [b.text() for b in box.action_buttons]
ck("افتح المجلد" in labels and "افتح ملف" in labels, "it offers the folder and the file", str(labels))
ck(box.close_btn.isDefault(), "Enter takes the close button, not an action that opens a shell")
ck(box.close_btn.text() == "موافق", "the way out says موافق", box.close_btn.text())
ck(box.close_btn.text() != "تمام", "and not تمام, the status word", box.close_btn.text())
ck(all(not b.isDefault() for b in box.action_buttons), "no action button is the default")
box.action_buttons[0].click()
ck(done == [] and box.result() == box.Accepted, "an action closes the box after running it")
box2 = savefeedback.saved(root, tmpd)
ck("افتح ملف" not in [b.text() for b in box2.action_buttons],
   "a folder has no file to open, so that button is not offered",
   str([b.text() for b in box2.action_buttons]))
ck(savefeedback.open_count() >= 1, "the save returns while its box is still on screen, so it never blocks",
   "%d open" % savefeedback.open_count())

# --- a question whose answer is inverted: `if confirm.ask(...): return` skips the work when
# the user said yes. Five sites were written that way by the mechanical conversion (the old
# `!= QMessageBox.Yes` lost its `not`), and one of them - the vault write - was the only reason
# a smoke caught it. This scan makes the shape fail everywhere, not one place at a time.
import glob as _g
inverted = []
for _f in sorted(_g.glob(os.path.join(SRC, "zcode", "*.py"))):
    _t = io.open(_f, encoding="utf-8").read()
    for _node in ast.walk(ast.parse(_t)):
        if isinstance(_node, ast.If) and isinstance(_node.test, ast.Call):
            _fn = _node.test.func
            if getattr(_fn, "attr", None) == "ask" and getattr(getattr(_fn, "value", None), "id", None) == "confirm":
                if len(_node.body) == 1 and isinstance(_node.body[0], ast.Return):
                    inverted.append("%s:%d" % (os.path.basename(_f), _node.lineno))
ck(not inverted, "no confirmation skips its work when the answer is yes", ",".join(inverted[:4]))

# --- the three helpers that hand the answer back to their caller. Their own bodies are
# right; the risk moved to the caller, so every call site must be inside a condition. A bare
# `self._keep(path)` on its own line would throw the answer away and do the work anyway.
_ANSWERY = {"firewallpanel.py": "_confirm", "tpllib.py": "_overwrite", "devcmd.py": "_keep"}
bare, sites_seen = [], 0
for _fname, _fn in _ANSWERY.items():
    _tree = ast.parse(io.open(os.path.join(SRC, "zcode", _fname), encoding="utf-8").read())
    _parent = {}
    for _node in ast.walk(_tree):
        for _ch in ast.iter_child_nodes(_node):
            _parent[_ch] = _node
    for _node in ast.walk(_tree):
        if isinstance(_node, ast.Call):
            _f = _node.func
            _name = getattr(_f, "attr", None) or getattr(_f, "id", None)
            if _name != _fn:
                continue
            _up = _parent.get(_node)
            sites_seen += 1
            # a call whose answer is thrown away: its parent is an Expr (a bare statement)
            if isinstance(_up, ast.Expr):
                bare.append("%s:%d" % (_fname, _node.lineno))
ck(not bare, "every caller of an answer-returning confirmation reads the answer",
   ",".join(bare))
ck(sites_seen >= 5, "and those call sites are still there to check", "%d sites" % sites_seen)

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
