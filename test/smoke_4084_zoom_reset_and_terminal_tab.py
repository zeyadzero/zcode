"""Row 240 (menu sweep): the two actions the audit could only call "not dead",
asserted by what they are supposed to do.

  View > Display > Zoom Reset  : from 150% it has to come back to 0.
  View > Window and settings > New Terminal Tab : one more terminal tab, focused.

Both need a real screen: the audit's verdict "something changed" is not the same
as "the right thing happened".  Red proof: the run in the message that added this
file was made against a mutation of each action (zoom(0) -> zoom(1), new_tab
returning early), and both cases went red; see test/RED-4084.txt.
"""
import os, sys, tempfile

if not os.environ.get("DISPLAY"):
    print("مفيش شاشة: DISPLAY مش موجود — التست مش متحقق")
    sys.exit(2)

HOME = tempfile.mkdtemp(prefix="zc_4084_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode.mainwindow import MainWindow

fails = []
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); app.processEvents()
os.makedirs(HOME + "/projects/demo", exist_ok=True)
open(HOME + "/projects/demo/a.py", "w").write("print('x')\n")
w.open_path(HOME + "/projects/demo/a.py"); app.processEvents()

ed = w.current_editor()
if ed is None:
    fails.append("مفيش محرر مفتوح")
else:
    ed.SendScintilla(ed.SCI_SETZOOM, 10); app.processEvents()
    before = ed.SendScintilla(ed.SCI_GETZOOM)
    w.act_zreset.trigger(); app.processEvents()
    after = ed.SendScintilla(ed.SCI_GETZOOM)
    print("zoom: before=%s after=%s" % (before, after))
    if before != 10: fails.append("التحضير فشل: التكبير مبقاش ١٠ (%s)" % before)
    if after != 0: fails.append("Zoom Reset مانزلش التكبير لصفر (لسه %s)" % after)

n0 = w.terminal.tabs.count()
w.act_newterm.trigger(); app.processEvents()
n1 = w.terminal.tabs.count()
print("terminal tabs: before=%s after=%s" % (n0, n1))
if n1 != n0 + 1: fails.append("New Terminal Tab مفتحش تاب (من %s لـ%s)" % (n0, n1))

print("RESULT:", "PASS" if not fails else "FAIL")
for f in fails: print("  FAIL:", f)
sys.stdout.flush()
os._exit(0 if not fails else 1)
