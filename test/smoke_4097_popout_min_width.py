"""Row 337: a popped-out tool window can be dragged narrower than the page inside it needs.

Measured in the popped Data panel on a real display (xcb): at a 430 px window the tree kept
its 230 px minimum, the splitter gave the query pane what was left, and the empty-state
message «مفيش تاب استعلام مفتوح» collapsed into a 104 px column with one letter per line,
603 px tall. The window reported a 151 px minimum, so nothing stopped the drag.

The fix is in the layout, not in the text: the query pane has a 240 px floor of its own, and
a popped window carries the page's own minimum width, so the window stops at 482 px instead
of squeezing the message.

Red on the code before this: the window takes 430 px and the label is 104 px wide.
"""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc-4097-")
os.environ["HOME"] = HOME
os.environ["XDG_CONFIG_HOME"] = os.path.join(HOME, ".config")
PROJ = os.path.join(HOME, "demo")
os.makedirs(PROJ, exist_ok=True)
with open(os.path.join(PROJ, "app.py"), "w", encoding="utf-8") as _fh:
    _fh.write("def main():\n    print('hello from demo')\n")

from PyQt5.QtWidgets import QApplication, QLabel
app = QApplication.instance() or QApplication([])
from zcode import i18n, hub
from zcode.mainwindow import MainWindow
from zcode.dbclient import DBPanel



fails, checks = [], []


def ck(ok, what, detail=""):
    checks.append(what)
    print(("ok   " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        fails.append(what)


def pump(sec=0.6):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


i18n._CURRENT = "ar"
mw = MainWindow(PROJ)
mw.show()
pump(1.2)
mw.tool_groups.bar.setCurrentIndex(mw.tool_groups.keys.index("data"))
pump(0.6)
p = mw.findChildren(DBPanel)[0]
win = hub.pop_out_page(mw, p, maximize=False)
ck(win is not None, "the Data panel pops out into its own window")
pump(0.8)

need = p.minimumSizeHint().width()
print("   panel minimumSizeHint %d · window minimum %d" % (need, win.minimumWidth()))
win.resize(430, 700)
pump(0.6)
lab = p.findChild(QLabel, "query_empty_state")
print("   asked for 430 -> window %d · panel %d · empty label %dx%d" % (
    win.width(), p.width(), lab.width(), lab.height()))
ck(win.width() >= need, "the popped window cannot go below what the page needs",
   "%d >= %d" % (win.width(), need))
ck(lab.width() >= 200, "the empty-state message keeps a readable width",
   "%d px (was 104)" % lab.width())
wrapped = lab.heightForWidth(lab.width())
ck(wrapped < 300, "and the text wraps as a paragraph, not a column of single letters",
   "%d px of text (was 603)" % wrapped)
win.close()
pump(0.3)
print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
