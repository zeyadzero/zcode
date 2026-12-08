"""Row 71: a missing debugger offers the installer with its exact line, not just a sentence."""
import io
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QMainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import debugpanel, installdialog  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


class StubMW(QMainWindow):
    def current_editor(self):
        return None


mw = StubMW()
p = debugpanel.DebugPanel(mw)
mw.setCentralWidget(p)
mw.resize(900, 700)
mw.show()
app.processEvents()

check("the install button starts hidden", p.install_btn.isHidden() is True)
p._say("gdb is missing", hint="sudo apt install gdb")
check("a hinted message shows it", p.install_btn.isHidden() is False)
check("and carries the exact line", p.install_btn.toolTip() == "sudo apt install gdb",
      p.install_btn.toolTip())

seen = {}


class FakeDialog:
    def __init__(self, hint, parent=None):
        seen["hint"] = hint

    def exec_(self):
        seen["opened"] = True
        return 0


real = installdialog.InstallDialog
installdialog.InstallDialog = FakeDialog
try:
    p.install_btn.click()
finally:
    installdialog.InstallDialog = real
check("the button opens the installer with that line", seen.get("hint") == "sudo apt install gdb"
      and seen.get("opened") is True, str(seen))

p._say("something else went wrong")
check("a plain message hides it again", p.install_btn.isHidden() is True)
check("and the button is on screen inside the panel",
      p.install_btn.mapTo(p, p.install_btn.rect().topLeft()).y() + p.install_btn.height() <= p.height(),
      "%d > %d" % (p.install_btn.mapTo(p, p.install_btn.rect().topLeft()).y() + p.install_btn.height(), p.height()))

# the debugger messages really pass their hint, not just the widget supporting it
src = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "src", "zcode", "debugpanel.py"), encoding="utf-8").read()
for cmd in ("sudo apt install gdb", "sudo apt install default-jdk",
            "sudo apt install golang", "sudo apt install dotnet-sdk-8.0"):
    check("the message for %r passes its hint" % cmd, ('hint="%s"' % cmd) in src)
mw.close()

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
