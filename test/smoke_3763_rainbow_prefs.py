"""R05: rainbow brackets / rainbow indent guides toggled from Settings > Editor act on a real editor."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
from zcode import editor as E
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show(); app.processEvents(); w._lazy_extras(); app.processEvents()
ed = E.CodeEditor() if hasattr(E, "CodeEditor") else None
if ed is None:
    cls = [v for k, v in vars(E).items() if isinstance(v, type) and hasattr(v, "_rainbow_refresh")][0]
    ed = cls()
ed.setText("def f(a):\n    if (a[0] + {1: 2}[1]):\n        return 1\n")
def marked(inds):
    n = int(ed.SendScintilla(ed.SCI_GETLENGTH)); c = 0
    for i in range(n):
        for ind in inds:
            if ed.SendScintilla(2507, ind, i):   # SCI_INDICATORVALUEAT
                c += 1; break
    return c
sp = w.settings_panel if hasattr(w, "settings_panel") else None
def setpref(k, v):
    w.set_editor_pref(k, v); ed.apply_prefs(); app.processEvents()
setpref("rainbow_brackets", True); setpref("rainbow_indent", False)
chk(marked(E.RAINBOW_INDICS) == 10, "brackets on: all 10 bracket characters coloured (%d)" % marked(E.RAINBOW_INDICS))
chk(marked(E.INDENT_INDICS) == 0, "indent guides off: none drawn")
setpref("rainbow_indent", True)
chk(marked(E.INDENT_INDICS) == 12, "indent on: 3 levels of 4 spaces = 12 columns drawn (%d)" % marked(E.INDENT_INDICS))
setpref("rainbow_brackets", False)
chk(marked(E.RAINBOW_INDICS) == 0, "brackets off: cleared live")
setpref("rainbow_indent", False)
chk(marked(E.INDENT_INDICS) == 0, "indent off: cleared live")
setpref("rainbow_brackets", True)
from PyQt5.QtCore import QSettings
chk(str(QSettings("Zeyad", "Z Code").value("editor/rainbow_brackets")).lower() in ("true", "1"), "choice persisted in settings")
setpref("rainbow_indent", False)
print("FAILS:", bad); sys.exit(1 if bad else 0)
