# -*- coding: utf-8 -*-
"""Fail when a file shows an install command to the user but offers no way to run it.

Row 71 / R08: the panels used to print "sudo apt install X" and stop. The shared
path is cliwidgets.install_button(hint) -> installdialog.InstallDialog ->
depinstall.run(). This check reads the source: a file that puts an install
command into a UI string must also use that path, or be listed in PARSERS (files
that only read commands out of tool output and never show them as a hint).

Self-test first: a file that shows a command and offers no button must be
reported, and the same file with the button must pass. If the self-test does not
go red the checker is broken and this exits 1.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")

CMD = re.compile(r"(?:apt(?:-get)?\s+install|pip[0-9.]*\s+install|npm\s+install|"
                 r"cargo\s+install|composer\s+(?:global\s+)?require|dnf\s+install|"
                 r"brew\s+install)")
UI = re.compile(r"T\(|setText|setToolTip|QLabel\(|QPushButton\(|_disp\(|setPlaceholderText")
HAS_RUN = re.compile(r"install_button\(|InstallDialog\(|depinstall|_install_missing")

# files that parse commands out of a tool's output or build a shell script; they
# never put the line on screen as a hint for the user to install something
PARSERS = {
    "completion.py", "dap.py", "errors.py", "depinstall.py", "installdialog.py",
    "cliwidgets.py", "generators.py", "dockerbuilders.py", "manflags.py",
    "toolinstaller.py", "aihelper.py", "snippets.py", "lspregistry.py",
}


def scan_text(text, label):
    bad = []
    for i, line in enumerate(text.split("\n"), 1):
        if not CMD.search(line):
            continue
        if line.strip().startswith("#"):
            continue
        if not UI.search(line) and "hint" not in line.lower():
            continue
        bad.append((label, i, line.strip()[:100]))
    return bad


def scan_tree(src=SRC):
    bad, shown = [], 0
    for fn in sorted(os.listdir(src)):
        if not fn.endswith(".py"):
            continue
        path = os.path.join(src, fn)
        text = open(path, encoding="utf-8").read()
        hits = scan_text(text, fn)
        if not hits:
            continue
        shown += len(hits)
        if fn in PARSERS or HAS_RUN.search(text):
            continue
        bad.extend(hits)
    return bad, shown


SELF_BAD = '''
from PyQt5.QtWidgets import QLabel
def build(self):
    self.msg = QLabel("tar is not installed. run: sudo apt install tar")
'''
SELF_GOOD = '''
from .cliwidgets import install_button
def build(self):
    self.msg = QLabel("tar is not installed.")
    self.btn = install_button("sudo apt install tar", self)
'''


def self_test():
    a = scan_text(SELF_BAD, "<bad>")
    b = scan_text(SELF_GOOD, "<good>")
    if len(a) != 1:
        print("SELF-TEST FAILED: the shown command was not caught (%d)" % len(a))
        return False
    if b:
        print("SELF-TEST FAILED: a command handed to install_button must not count as a shown hint (%d)" % len(b))
        return False
    if not HAS_RUN.search(SELF_GOOD) or HAS_RUN.search(SELF_BAD):
        print("SELF-TEST FAILED: the run-path detector does not separate the two")
        return False
    print("self-test ok: the file that only prints is caught, the file with the button is not")
    return True


def main():
    ok = self_test()
    bad, shown = scan_tree()
    for b in bad:
        print("NO RUN PATH  %s:%d  %s" % b)
    print("install hints: %d site(s) in the tree, %d without a run path" % (shown, len(bad)))
    return 0 if (ok and not bad) else 1


if __name__ == "__main__":
    sys.exit(main())
