#!/usr/bin/env python3
"""Rows 279, 280, 281, 286, 294: the Windows runtime environment, decided from text the machine
produces, not from a Windows box.

The app has to read what `wsl.exe -l -v` and `wsl.exe --status` print, tell a real distro apart
from Docker Desktop's own distros, pick the package kind from the distro's /etc/os-release, and
have the exact sentence for every state (no distro, needs an administrator and a restart, chosen
environment not available). All of that is parsing and text, so it is checked here on Linux.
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

LIST = """  NAME            STATE           VERSION
* Ubuntu-22.04    Running         2
  Debian          Stopped         2
  docker-desktop  Running         2
"""

d = W.parse_distros(LIST)
check("three distros read from wsl -l -v", len(d) == 3, "got %d" % len(d))
check("the star marks the default", [x["name"] for x in d if x["default"]] == ["Ubuntu-22.04"],
      str([x["name"] for x in d if x["default"]]))
check("state is read per distro", d[1]["state"] == "Stopped", d[1]["state"])
check("version is read per distro", all(x["version"] == 2 for x in d), str([x["version"] for x in d]))
check("Docker Desktop is marked, not offered as a distro to install into",
      W.is_docker_desktop(d[2]["name"]) and not W.is_docker_desktop(d[0]["name"]))

empty = W.parse_distros("")
check("no output means no distros, and it is said, not crashed", empty == [], repr(empty))
check("the no-distro sentence exists in both languages",
      " | " in W.MSG["no_distro"] and "WSL" in W.MSG["no_distro"], W.MSG["no_distro"])

STATUS = """Default Distribution: Ubuntu-22.04
Default Version: 2

Windows Subsystem for Linux was last updated on 1/12/2026
WSL automatic updates are on.
"""
st = W.parse_status(STATUS)
check("default version read from wsl --status", st.get("default_version") == 2, str(st))
check("default distro read from wsl --status", st.get("default_distro") == "Ubuntu-22.04", str(st))

UBUNTU = 'NAME="Ubuntu"\nID=ubuntu\nID_LIKE=debian\nVERSION_ID="22.04"\n'
FEDORA = 'NAME="Fedora Linux"\nID=fedora\nVERSION_ID=39\n'
ROCKY = 'NAME="Rocky Linux"\nID="rocky"\nID_LIKE="rhel centos fedora"\n'
ARCH = 'NAME="Arch Linux"\nID=arch\n'
check("ubuntu takes the deb package", W.distro_package_kind(UBUNTU) == "deb", str(W.distro_package_kind(UBUNTU)))
check("fedora takes the rpm package", W.distro_package_kind(FEDORA) == "rpm", str(W.distro_package_kind(FEDORA)))
check("a distro that only says ID_LIKE is still read", W.distro_package_kind(ROCKY) == "rpm",
      str(W.distro_package_kind(ROCKY)))
check("an unknown distro returns nothing instead of guessing", W.distro_package_kind(ARCH) is None,
      str(W.distro_package_kind(ARCH)))

for key in ("needs_admin_restart", "env_unavailable", "docker_desktop_note"):
    check("message %r exists in both languages" % key,
          key in W.MSG and " | " in W.MSG[key], W.MSG.get(key, "<missing>"))

class FakeSettings(dict):
    def setValue(self, k, v): self[k] = v
    def value(self, k, default=None): return self.get(k, default)

s = FakeSettings()
store = W.EnvStore(s)
store.save([{"kind": "wsl", "name": "Ubuntu-22.04", "label": "Ubuntu"},
            {"kind": "windows", "name": "powershell", "label": "PowerShell"}])
store.set_current("wsl:Ubuntu-22.04")
back = W.EnvStore(s).load()
check("the environment list survives a restart", len(back) == 2, str(len(back)))
check("the chosen environment survives a restart",
      W.EnvStore(s).current() == "wsl:Ubuntu-22.04", str(W.EnvStore(s).current()))
check("adding an environment is additive, not a replacement",
      len(W.EnvStore(s).add({"kind": "ssh", "name": "box", "label": "box"}).load()) == 3,
      str(len(W.EnvStore(s).load())))

check("the audit ran every check", checked == 19, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
