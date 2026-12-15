"""Row 71: the install dialog shows the line and runs nothing until asked.

Offscreen, no network: the pip case is only checked for what the dialog offers,
because the real install path is proved in smoke_3916.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QPushButton  # noqa: E402

app = QApplication.instance() or QApplication([])

from zcode import depinstall as D  # noqa: E402
from zcode.installdialog import InstallDialog  # noqa: E402
from zcode.cliwidgets import tool_missing_widget  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


started = []
real = D.subprocess.Popen
D.subprocess.Popen = lambda *a, **k: started.append(a) or real(*a, **k)

# 1. a pip hint: install offered, exact line shown, nothing started on construction
d = InstallDialog("ModuleNotFoundError: No module named 'requests'")
check("pip: install enabled", d.can_install() and d.run_btn.isEnabled())
check("pip: line shown", d.cmd.text().endswith("requests") and "-m pip install" in d.cmd.text(), d.cmd.text())
check("pip: nothing started by construction", not started)

# 2. an apt hint: install refused, copy offered, headline says why
d2 = InstallDialog("gdb is not installed (sudo apt install gdb)")
check("apt: install disabled", (not d2.can_install()) and (not d2.run_btn.isEnabled()))
check("apt: copy still offered", d2.copy_btn.isEnabled())
check("apt: headline names root", "root" in d2.headline.text(), d2.headline.text())
d2._copy()
check("apt: copy puts the line on the clipboard", QApplication.clipboard().text() == d2.cmd.text(), QApplication.clipboard().text())
check("apt: pressing install anyway starts nothing", (d2._install(), not started)[1])

# 3. no command at all
d3 = InstallDialog("something went wrong")
check("no plan: install disabled", not d3.can_install())

# 4. the widget panels can drop in
w = tool_missing_widget("gdb", "sudo apt install gdb")
btns = [b for b in w.findChildren(QPushButton)]
# the label is bilingual now ("Install | تثبيت"), so the check accepts either Arabic form of
# "install" instead of one exact stem - the intent is the button speaks Arabic, not the spelling
check("widget has one install button", len(btns) == 1 and ("ثبّت" in btns[0].text() or "تثبيت" in btns[0].text()), str([b.text() for b in btns]))
check("widget button carries the hint", btns[0].toolTip() == "sudo apt install gdb", btns[0].toolTip())

D.subprocess.Popen = real
print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
