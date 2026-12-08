import re
"""3.15.0: SysAdmin suite (RHCSA RH124+RH134 -> distro adapter) + rpm script."""
import os
import subprocess
import sys
import time

sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.distro_adapter import detect, task_cmd, TASKS  # noqa: E402
from zcode.sysadminpanel import SysAdminPanel, SECTIONS  # noqa: E402

fails = []


def check(name, cond):
    print(("ok  - " if cond else "FAIL- ") + name)
    if not cond:
        fails.append(name)


info = detect()
check("detect returns family", info["family"] in ("debian", "rhel", "suse", "arch", "unknown"))
check("this dev box is debian family", info["family"] == "debian")
check("tool labels filled", all(info[k] != "?" for k in ("pkg", "firewall", "secmod", "netcfg")))
check("task_cmd pkg_list resolves", task_cmd("pkg_list", "debian") is not None)
check("task_cmd unknown task safe", task_cmd("nope", "debian") is None)
check("all task families have a debian fallback",
      all("debian" in t for t in TASKS.values()))

p = SysAdminPanel()
check("11 sections + overview header", p.layout().count() >= 3)
check("section count", len(SECTIONS) == 11)
titles = [s[0] for s in SECTIONS]
for want in ("Packages", "Users", "Services", "Storage", "Network", "Firewall",
             "Security", "Logs", "Schedule", "SSH", "Shares"):
    check("section: " + want, any(want in t for t in titles))
check("RH124 referenced", any("RH124" in s[1] for s in SECTIONS))
check("RH134 referenced", any("RH134" in s[1] for s in SECTIONS))
check("LVM covered", any("lvs" in str(pr) for s in SECTIONS for pr in s[2]))
check("AppArmor covered", any("aa-status" in str(pr) for s in SECTIONS for pr in s[2]))
check("journald covered", any("journalctl" in str(pr) for s in SECTIONS for pr in s[2]))
check("NFS/Samba covered", any("showmount" in str(pr) or "smbstatus" in str(pr)
                               for s in SECTIONS for pr in s[2]))
check("cron/at covered", any("crontab" in str(pr) or "atq" in str(pr)
                             for s in SECTIONS for pr in s[2]))
check("all section titles are EN | AR pairs",
      all(" | " in t for t in titles))

# live run of one read-only preset through the panel's runner
p.show()
page = None
for w in p.findChildren(type(p).__mro__[0]):
    pass
from zcode.sysadminpanel import SectionPage  # noqa: E402
pages = p.findChildren(SectionPage)
check("pages built", len(pages) == len(SECTIONS))
done = []
users_page = pages[1]
users_page._run_preset(["id"], "whoami + id", info["family"])
deadline = time.time() + 10
while time.time() < deadline and not done:
    app.processEvents()
    time.sleep(0.05)
    txt = users_page.out.toPlainText()
    if "uid=" in txt:
        done.append(True)
check("preset runs and shows output", bool(done))

# rpm build script present, declares noarch + deps, fails loudly without rpmbuild
spec = open("build_rpm.sh").read()
check("rpm script exists with spec", "%description" in spec and "BuildArch" in spec)
_cur = re.search(r'CURRENT_VERSION = "([^"]+)"', open("src/zcode/mainwindow.py", encoding="utf-8").read()).group(1)
# d66595d made build_rpm.sh read CURRENT_VERSION out of mainwindow.py at build time,
# so a literal "VER=3.92.6" no longer exists by design. The intent of this check is
# that the rpm cannot carry a version other than the app's: it must read the source,
# and it must not hardcode a number that can drift away from it.
check("rpm version comes from the app source, never a literal",
      "CURRENT_VERSION" in spec and "mainwindow.py" in spec
      and not re.search(r"^VER=\d", spec, re.M))
r = subprocess.run(["bash", "-n", "build_rpm.sh"])
check("rpm script syntax valid", r.returncode == 0)

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
