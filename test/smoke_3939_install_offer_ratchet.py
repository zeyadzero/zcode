"""Row 71: the list of places that print an install line can only shrink.

A panel that says "gdb is not installed, run: sudo apt install gdb" leaves the
person to copy a sentence. The offer is cliwidgets.tool_missing_widget (label
plus an Install button) and cliwidgets.install_button (the button alone, for a
panel that already has the sentence).

This counts BARE hint lines: a line naming an install command, in a file that has
no way to offer the install at all (no reference to the widget, the button, the
dialog, or a hint handed to a message). A file that can offer it is not counted,
because printing the line beside a button is the behaviour the row asks for.

The rule is per file, and that is its limit: a file that wires one message and
still prints a bare line somewhere else would not be counted here. It was
measured against the truth first: debugpanel.py carries 15 hint lines and every
one of them already passes hint= to a message that shows the install button, so
counting literals alone would have called wired code broken.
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
BASELINE = 29

# a file that can offer the install is not a place that leaves the person copying
OFFER = re.compile(r"(install_button|tool_missing_widget|InstallDialog|installdialog|"
                   r"_install_hint|install_btn)")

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
    text = open(path, encoding="utf-8").read()
    if OFFER.search(text):
        continue  # this file can offer the install, so its line is not bare
    for i, line in enumerate(text.splitlines(), 1):
        if PATTERN.search(line):
            sites.append("%s:%d" % (base, i))

check("the number of bare install lines did not grow",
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

print("\n%d checks, %d failed | %d bare install lines (baseline %d)"
      % (len(ran), len(fails), len(sites), BASELINE))
sys.exit(1 if fails else 0)
