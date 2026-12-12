"""Row 221's neighbour: a tool's pin key is the tool, not an attribute of it.

`PinManager.key_of` unwrapped `_page` and `_zc_inner` three times without asking what they
were. On the Command panel `_page` is a bound method (its own page builder), so the key came
out as "method": the strip's first key read "method", `_find_index("CommandPanel")` was -1, and
a pin under that key opened nothing. Measured 12 Dec 10:05 on the running window.

Red on the old code: the first key on the strip reads "method".
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-221k-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


w = MainWindow(None)
w.show()
for _ in range(40):
    app.processEvents()

pm = w.pin_mgr
keys = [pm.key_of(w.tools_tabs.widget(i)) for i in range(w.tools_tabs.count())]
print("   %d keys, first eight: %r" % (len(keys), keys[:8]))

check("221 no key is a bare attribute name", [k for k in keys if k in ("method", "bool", "str", "int", "None")], [])
check("221 the Command panel's key is the panel", pm.key_of(w.devcmd_panel), "CommandPanel")
check("221 and the pin manager can find it", pm._find_index("CommandPanel") >= 0, True)
check("221 every key is a widget class name", [k for k in keys if not k[:1].isupper()], [])
check("221 the keys are distinct", len(set(keys)), len(keys))

# pinning it and opening its own window really works now
pm.pin("CommandPanel", "Command")
win = pm.open_window("CommandPanel")
for _ in range(30):
    app.processEvents()
check("221 the tool opens in its own window", type(win).__name__ if win else None, "ToolWindow")
if win is not None:
    check("221 and the window holds that page", win.centralWidget().widget() is w.devcmd_panel, True)
    win.close()
    for _ in range(20):
        app.processEvents()
    check("221 closing it puts the page back on the strip",
          w.tools_tabs.indexOf(w.devcmd_panel) >= 0, True)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
