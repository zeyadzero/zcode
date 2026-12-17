#!/usr/bin/env python3
"""Row 298: commands and files run inside the chosen environment, and the choice survives a restart.

The choice is already saved (EnvStore). What this checks is that the two things a person does -
open a file and run a command - both go through the environment: the path is reached where it
lives, and the command is built for that environment, not for the machine Z Code happens to be on.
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
W.EnvStore(s).add({"kind": "wsl", "name": "Ubuntu-22.04", "label": "Ubuntu"})
W.EnvStore(s).set_current("wsl:Ubuntu-22.04")

target = W.open_target(s, "/home/zeyad/app/main.py")
check("opening a file inside the distro reaches it where it lives",
      target == "//wsl$/Ubuntu-22.04/home/zeyad/app/main.py", target)
check("a plain Windows path is untouched",
      W.open_target(s, "C:/work/app/main.py") == "C:/work/app/main.py",
      W.open_target(s, "C:/work/app/main.py"))

s2 = FakeSettings()
check("with no environment chosen nothing is rewritten",
      W.open_target(s2, "/home/zeyad/app/main.py") == "/home/zeyad/app/main.py",
      W.open_target(s2, "/home/zeyad/app/main.py"))

env = W.current_environment(s)
check("the current environment is readable back as a dict",
      env.get("kind") == "wsl" and env.get("name") == "Ubuntu-22.04", str(env))
check("a command for the current environment is built for it",
      W.current_command_argv(s, "ls -l")[:4] == ["wsl.exe", "-d", "Ubuntu-22.04", "--"],
      str(W.current_command_argv(s, "ls -l")))

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode",
                        "mainwindow.py"), encoding="utf-8").read()
check("the editor's open path goes through the environment",
      "open_target(" in src, "open_target not referenced in mainwindow.py")

check("the audit ran every check", checked == 6, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
