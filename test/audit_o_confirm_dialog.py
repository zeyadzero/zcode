"""Row 254: a confirmation is the app's dialog, not Qt's stock box.

Zeyad saw the drop-column question and called it a screen from a different program: grey
chrome, a question-mark icon, buttons from no other window. This checks the surface, not
the intention: the file no longer calls QMessageBox.question, and the dialog the app does
open carries the app's own widgets, Arabic buttons and no icon.

    python3 test/audit_o_confirm_dialog.py
    (red: run it against the commit before this change)
"""
import io
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox, QLabel, QPushButton   # noqa: E402

app = QApplication([])
from zcode import i18n                                                      # noqa: E402
try:
    from zcode import confirm
except ImportError:          # the commit before this row has no such module
    confirm = None

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


SRC = os.path.join(os.path.dirname(HERE), "src", "zcode", "dbtabledesign.py")
src = io.open(SRC, encoding="utf-8").read()
left = src.count("QMessageBox.question(")
ck(left == 0, "the table designer no longer opens Qt's stock question box",
   "%d call(s) left" % left)
ck(src.count("confirm.ask(") >= 7, "its destructive questions go through the app's dialog",
   "%d call(s)" % src.count("confirm.ask("))

ck(confirm is not None, "the app has its own confirmation dialog, not only Qt's")
if confirm is None:
    print("%d checks, %d failed" % (n, bad))
    sys.exit(1)

d = confirm.AskDialog(None, "drop column | مسح عمود", "العمود note هيتشال، ومفيش رجوع.")
i18n.apply_language(d, "ar", app)
d.show()
for _ in range(5):
    app.processEvents()
ck("مسح عمود" in d.windowTitle(), "the title is Arabic", d.windowTitle())
buttons = [b.text() for b in d.findChildren(QPushButton)]
print("buttons:", buttons)
# the app's own word for No is "لا" (confirm.SECONDARY = "no | لا"); "لأ" is a
# different spelling of it, so the check looked for a label the app never draws
ck(any("نعم" in b for b in buttons) and any(("لا" in b) or ("لأ" in b) for b in buttons),
   "the buttons are the app's own words, in Arabic", str(buttons))
ck(not d.findChildren(QMessageBox), "no stock message box inside it")
labels = [l.text() for l in d.findChildren(QLabel)]
ck(any("note" in t for t in labels), "the message is the one that was passed in", str(labels)[:120])
# the parent's order (12 Dec 11:22): Enter must never be the destructive answer. This check
# used to assert the opposite - the affirmative took Enter - which is how a held Enter
# confirmed a delete nobody read.
ck(d.secondary_btn.isDefault() and not d.primary_btn.isDefault(),
   "the button that stops takes Enter, not the affirmative",
   "primary default=%s secondary default=%s" % (d.primary_btn.isDefault(), d.secondary_btn.isDefault()))
d.resize(520, 200); d.show(); d.layout().activate(); d._ensure_primary_side()
ck(d.primary_btn.x() > d.secondary_btn.x(),
   "in Arabic the affirmative is the rightmost button, so the eye meets it first",
   "primary x=%d, secondary x=%d" % (d.primary_btn.x(), d.secondary_btn.x()))
_gap = max(0, max(d.primary_btn.x(), d.secondary_btn.x()) -
           min(d.primary_btn.x() + d.primary_btn.width(), d.secondary_btn.x() + d.secondary_btn.width()))
ck(_gap <= 24, "and the two sit together, not at opposite ends", "gap=%dpx" % _gap)
ck(not d.isSizeGripEnabled(), "no size grip: it is a question, not a window to resize")

# answering: the primary accepts, the secondary refuses
d2 = confirm.AskDialog(None, "t | ت", "b | ب")
d2.primary_btn.click()
ck(d2.result() == d2.Accepted, "the primary button accepts")
d3 = confirm.AskDialog(None, "t | ت", "b | ب")
d3.secondary_btn.click()
ck(d3.result() == d3.Rejected, "the secondary button refuses")

# --- the conversions themselves: a question whose answer is compared to the stock
# box's constants is read as "no" whatever the user pressed, and a destructive
# command then runs anyway. That is what this scan is for.
import glob, os as _os
_src = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "src", "zcode")
_bad, _sites, _importers = [], 0, []
for _f in sorted(glob.glob(_os.path.join(_src, "*.py"))):
    _t = io.open(_f, encoding="utf-8").read()
    for _ln in _t.splitlines():
        if "confirm.ask" in _ln:
            _sites += 1
            if "QMessageBox.Yes" in _ln or "QMessageBox.No" in _ln:
                _bad.append(_os.path.basename(_f) + ": " + _ln.strip()[:70])
    if "confirm.ask" in _t:
        _importers.append(_os.path.basename(_f))
ck(not _bad, "no converted question compares its answer to QMessageBox.Yes/No",
   "; ".join(_bad[:3]))
ck(_sites >= 19, "the converted sites are all still there", "%d call sites in %d files" % (_sites, len(_importers)))
for _name in ("dbadminui.py", "vagrantpanel.py", "dbtabledesign.py"):
    _t = io.open(_os.path.join(_src, _name), encoding="utf-8").read()
    ck("confirm.ask" in _t and re.search(r"^from \. import .*\bconfirm\b", _t, re.M),
       "%s asks through the app's dialog and imports it" % _name)
ck("confirm.ask" in io.open(_os.path.join(_src, "vagrantpanel.py"), encoding="utf-8").read()
   and "not confirm.ask" in io.open(_os.path.join(_src, "vagrantpanel.py"), encoding="utf-8").read(),
   "the snapshot delete reads the answer as a plain yes/no")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
