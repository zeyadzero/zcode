"""Row 71: the list of places that print an install line can only shrink.

A panel that says "gdb is not installed, run: sudo apt install gdb" leaves the
person to copy a sentence. The offer is cliwidgets.tool_missing_widget (label
plus an Install button) and cliwidgets.install_button (the button alone, for a
panel that already has the sentence). This test counts the places that still
print a line with no offer, so adopting the widget lowers a number that cannot
go back up, and names every one of them when it runs.
"""
import glob
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))

from PyQt5.QtWidgets import QApplication, QPushButton  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import cliwidgets  # noqa: E402

# the count measured on 8 Dec, in the command that printed it
BASELINE = 56

# code the app WRITES for the person (a Dockerfile, a CI file, a project
# template, a snippet) is not a hint about this machine, and the installer's own
# three files are where the lines are meant to live
SKIP = {"toolinstaller.py", "depinstall.py", "installdialog.py", "projecttemplates.py",
        "generators.py", "snippetpanel.py", "projectwizard.py", "cliwidgets.py"}

PATTERN = re.compile(r"(sudo apt-get install|sudo apt install|pip install|npm install)")

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


sites = []
for path in sorted(glob.glob(os.path.join(HERE, "src", "zcode", "*.py"))):
    base = os.path.basename(path)
    if base in SKIP:
        continue
    for i, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        if PATTERN.search(line):
            sites.append("%s:%d" % (base, i))

check("the number of places that print an install line did not grow",
      len(sites) <= BASELINE, "%d > %d :: %s" % (len(sites), BASELINE, ", ".join(sites)))

# the offer itself has to work, or the ratchet is counting nothing
w = cliwidgets.tool_missing_widget("gdb", "sudo apt install gdb")
buttons = w.findChildren(QPushButton)
check("the missing-tool widget carries an Install button",
      any("ثبّت" in b.text() or "Install" in b.text() for b in buttons),
      str([b.text() for b in buttons]))

b = cliwidgets.install_button("sudo apt install gdb")
check("a real one-line hint gets a working button", b.isEnabled(), b.toolTip())
b2 = cliwidgets.install_button("just install it somehow\nand restart")
check("a hint that is not one apt line is refused rather than offered",
      not b2.isEnabled(), b2.toolTip())

print("\n%d checks, %d failed | %d places still print a line (baseline %d)"
      % (len(ran), len(fails), len(sites), BASELINE))
sys.exit(1 if fails else 0)
