#!/usr/bin/env python3
"""Rows 290 and 296: WSL is the runtime environment - tools are installed into the distro once -
and a virtual machine is reachable as an environment, not just listed.

Row 290: one distro, the tools installed once and reused, no extra machines.
Row 296: the VM is an environment you run in, which means a route into it (SSH) or an honest
"no route" instead of a dead entry.
"""
import os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from zcode import wslenv as W

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

class FakeSettings(dict):
    def setValue(self, k, v): self[k] = v
    def value(self, k, default=None): return self.get(k, default)

s = FakeSettings()
plan = W.install_once(s, "Ubuntu-22.04", ["git", "python3", "docker"])
check("a fresh distro installs every tool asked for", plan == ["git", "python3", "docker"], str(plan))
again = W.install_once(s, "Ubuntu-22.04", ["git", "python3", "docker"])
check("the second run installs nothing - installed once", again == [], str(again))
partial = W.install_once(s, "Ubuntu-22.04", ["git", "node"])
check("only what is missing is installed again", partial == ["node"], str(partial))
other = W.install_once(s, "Debian", ["git"])
check("another distro has its own record", other == ["git"], str(other))
check("what was installed is readable per distro",
      W.installed_tools(s, "Ubuntu-22.04") == ["docker", "git", "node", "python3"],
      str(W.installed_tools(s, "Ubuntu-22.04")))

runtime, why = W.runtime_environment({"distros": [
    {"name": "Ubuntu-22.04", "state": "Running", "version": 2, "default": False},
    {"name": "Debian", "state": "Stopped", "version": 2, "default": True}],
    "vms": [], "hosts": [], "programs": []})
check("the default distro is the runtime one", runtime and runtime["name"] == "Debian", str(runtime))
runtime2, why2 = W.runtime_environment({"distros": [
    {"name": "docker-desktop", "state": "Running", "version": 2, "default": True}],
    "vms": [], "hosts": [], "programs": []})
check("Docker Desktop is never the runtime", runtime2 is None, str(runtime2))

vm = {"kind": "vm", "name": "Ubuntu Dev", "program": "virtualbox", "id": "9f8b-1",
      "hostname": "10.0.0.7", "user": "zeyad", "port": 22}
route = W.vm_route(vm)
check("a VM with an address has an SSH route", route[:1] == ["ssh"] and "zeyad@10.0.0.7" in route,
      str(route))
check("the VM's route runs a command through exec_argv",
      W.exec_argv(vm, "uname -a")[:1] == ["ssh"], str(W.exec_argv(vm, "uname -a")[:2]))
ok, why3 = W.env_available(vm, [], [{"name": "Ubuntu Dev", "state": 2}], [])
check("a running VM with a route is available", ok is True and why3 == "", str(why3))
vm2 = dict(vm); vm2.pop("hostname")
check("a VM with no address says there is no route", W.vm_route(vm2) == [], str(W.vm_route(vm2)))
ok2, why4 = W.env_available(vm2, [], [{"name": "Ubuntu Dev", "state": 2}], [])
check("and it is not offered as available", ok2 is False and why4 == W.MSG["vm_no_route"],
      why4[:40])

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
_app = QApplication.instance() or QApplication([])
from zcode.envpanel import EnvironmentsPage
import tempfile as _tf
from PyQt5.QtCore import QSettings as _QS
_st = _QS(os.path.join(_tf.mkdtemp(prefix="zc290_"), "s.ini"), _QS.IniFormat)
page = EnvironmentsPage(settings=_st,
                        distros=[{"name": "Ubuntu-22.04", "state": "Running", "version": 2,
                                  "default": True}],
                        vms=[{"name": "Ubuntu Dev", "program": "virtualbox", "id": "9f8b-1",
                              "state": 3},
                             {"name": "Win 11", "program": "virtualbox", "id": "9f8b-2",
                              "state": 2}],
                        hosts=[], programs=["virtualbox"])
check("a stopped machine's start command is the program's own",
      page.start_command(1) == ["VBoxManage", "startvm", "Ubuntu Dev", "--type", "gui"],
      str(page.start_command(1)))
check("a running machine has nothing to start", page.start_command(2) == [],
      str(page.start_command(2)))
check("a distro row has no start command", page.start_command(0) == [], str(page.start_command(0)))

check("the audit ran every check", checked == 15, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
