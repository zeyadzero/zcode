#!/usr/bin/env python3
"""Rows 292, 293, 294: where a project comes from, how its files are reached, and what the app
says at startup when there is no environment to run in.

Row 292: Open and Save have to say whether the path is in WSL or in Windows.
Row 293: a file inside the distro is read and written where it is - through \\\\wsl$\\<distro>\\...
Row 294: no distro installed is discovered at startup and said in words, not at the first command.
"""
import os, sys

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

check("a Windows path is reached from Windows as it is",
      W.reach_path({"kind": "windows"}, "C:/work/app") == "C:/work/app",
      W.reach_path({"kind": "windows"}, "C:/work/app"))
check("a distro path is reached through the wsl share",
      W.reach_path({"kind": "wsl", "name": "Ubuntu-22.04"}, "/home/zeyad/app") ==
      "//wsl$/Ubuntu-22.04/home/zeyad/app",
      W.reach_path({"kind": "wsl", "name": "Ubuntu-22.04"}, "/home/zeyad/app"))
check("the same folder, named both ways, is one project",
      W.same_project({"kind": "wsl", "name": "Ubuntu-22.04"}, "/home/zeyad/app",
                     "//wsl$/Ubuntu-22.04/home/zeyad/app") is True)

check("Open asks which side the path is on",
      [o["kind"] for o in W.open_choices({"kind": "wsl", "name": "Ubuntu-22.04"})] == ["windows", "wsl"],
      str([o["kind"] for o in W.open_choices({"kind": "wsl", "name": "Ubuntu-22.04"})]))
check("each choice says where it starts", all(o.get("start") for o in
      W.open_choices({"kind": "wsl", "name": "Ubuntu-22.04"})),
      str(W.open_choices({"kind": "wsl", "name": "Ubuntu-22.04"})))
check("with no distro there is only the Windows side",
      [o["kind"] for o in W.open_choices({"kind": "windows"})] == ["windows"],
      str([o["kind"] for o in W.open_choices({"kind": "windows"})]))

state, msg = W.startup_check({"distros": [], "vms": [], "hosts": [], "programs": []})
check("no distro at startup is a state, not a crash", state == "no_distro", state)
check("and it says the sentence", msg == W.MSG["no_distro"], msg[:40])
state2, msg2 = W.startup_check({"distros": [{"name": "Ubuntu-22.04", "state": "Running",
                                             "version": 2, "default": True}],
                                "vms": [], "hosts": [], "programs": []})
check("a machine with a distro starts ready", state2 == "ready" and msg2 == "", state2)
state3, msg3 = W.startup_check({"distros": [{"name": "docker-desktop", "state": "Running",
                                             "version": 2, "default": False}],
                                "vms": [], "hosts": [], "programs": []})
check("Docker Desktop alone is not a distro to run in", state3 == "no_distro", state3)

check("the audit ran every check", checked == 10, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
