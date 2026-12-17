#!/usr/bin/env python3
"""Row 288: the exact wording of every message that says a Windows feature is off.

Ziyad asked to see the sentence before it ships, in Arabic and English. So the sentences are data
in one place, each one is a real pair, and each one is used by code - a sentence nobody shows is
not wording, it is a comment.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from zcode import wslenv as W

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

src = ""
for root, _dirs, files in os.walk(os.path.join(HERE, "..", "src", "zcode")):
    for f in files:
        if f.endswith(".py"):
            try:
                src += open(os.path.join(root, f), encoding="utf-8").read()
            except OSError:
                pass

check("every message is a pair", all(" | " in v for v in W.MSG.values()),
      str([k for k, v in W.MSG.items() if " | " not in v]))
check("both sides are non-empty", all(len(v.split(" | ")[0].strip()) > 3 and
                                     len(v.split(" | ")[1].strip()) > 3 for v in W.MSG.values()))
check("no message is Arabic on both sides", all(not re.search(r"[\u0600-\u06FF]",
      v.split(" | ")[0]) for v in W.MSG.values()),
      str([k for k, v in W.MSG.items() if re.search(r"[\u0600-\u06FF]", v.split(" | ")[0])]))
check("the states the rows name all have a sentence",
      all(k in W.MSG for k in ("no_distro", "needs_admin_restart", "env_unavailable",
                               "docker_desktop_note", "no_vm_program", "no_ssh_hosts")),
      str(sorted(W.MSG)))

used = [k for k in W.MSG if ("MSG[\"%s\"]" % k) in src or ("MSG['%s']" % k) in src
        or ("MSG[%r]" % k) in src]
check("every sentence is used by code, not just defined", len(used) == len(W.MSG),
      "used %d of %d: %s" % (len(used), len(W.MSG),
                             [k for k in W.MSG if k not in used]))

check("the no-distro sentence names WSL so a person knows what is missing",
      "WSL" in W.MSG["no_distro"], W.MSG["no_distro"][:30])
check("the install sentence says an administrator is needed and a restart is possible",
      "administrator" in W.MSG["needs_admin_restart"] and "restart" in W.MSG["needs_admin_restart"],
      W.MSG["needs_admin_restart"][:50])
check("the unavailable sentence says to open it first",
      "open" in W.MSG["env_unavailable"], W.MSG["env_unavailable"][:50])
check("the Docker Desktop sentence says its distros cannot be installed into",
      "install" in W.MSG["docker_desktop_note"], W.MSG["docker_desktop_note"][:60])
check("the messages count is fixed, so a new one has to be added on purpose", len(W.MSG) == 8,
      "count %d" % len(W.MSG))

check("the audit ran every check", checked == 10, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
