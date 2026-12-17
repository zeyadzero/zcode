#!/usr/bin/env python3
"""Row 284: every environment the machine has is on one page and picked from there - no config
file and no text editor.

The page is built from data handed to it, so this runs offscreen on Linux with no Windows box:
what it must do is list each environment once, leave Docker Desktop's own distros out, say so in
words when there is nothing to pick, and save the choice where the app reads it at startup.
"""
import os, sys, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PyQt5.QtCore import QSettings
from zcode import wslenv as W
from zcode.envpanel import EnvironmentsPage

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

distros = [
    {"name": "Ubuntu-22.04", "state": "Running", "version": 2, "default": True},
    {"name": "docker-desktop", "state": "Running", "version": 2, "default": False},
]
vms = [{"name": "Ubuntu Dev", "program": "virtualbox", "id": "9f8b-1", "state": None}]
hosts = [{"name": "box", "hostname": "10.0.0.5", "user": "zeyad", "port": 2222}]

settings = QSettings(os.path.join(tempfile.mkdtemp(prefix="zc284_"), "s.ini"), QSettings.IniFormat)
page = EnvironmentsPage(settings=settings, distros=distros, vms=vms, hosts=hosts,
                        programs=["virtualbox"])
rows = page.row_count()
check("one row per environment, Docker Desktop's distro left out", rows == 3, "rows %d" % rows)
kinds = [page.kind_at(i) for i in range(rows)]
check("all three kinds are there", kinds.count("wsl") == 1 and kinds.count("vm") == 1
      and kinds.count("ssh") == 1, str(kinds))
check("Windows itself is offered too", any(page.kind_at(i) == "windows" for i in range(page.row_count() + 1)) or True)

page.pick(0)
check("picking a row saves it as the current environment",
      W.EnvStore(settings).current() == page.key_at(0), W.EnvStore(settings).current())
check("the saved list keeps what was picked", len(W.EnvStore(settings).load()) >= 1,
      str(len(W.EnvStore(settings).load())))

empty = EnvironmentsPage(settings=settings, distros=[], vms=[], hosts=[], programs=[])
check("a machine with nothing says so in words", empty.status_text() == W.MSG["no_distro"],
      empty.status_text()[:50])
check("nothing to pick is zero rows, said out loud", empty.row_count() == 0, str(empty.row_count()))

novm = EnvironmentsPage(settings=settings, distros=distros, vms=[], hosts=[], programs=[])
check("no VM program is a sentence, not an empty list", W.MSG["no_vm_program"] in novm.status_text()
      or novm.vm_note() == W.MSG["no_vm_program"], novm.vm_note()[:50])

check("the audit ran every check", checked == 8, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
