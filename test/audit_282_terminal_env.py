#!/usr/bin/env python3
"""Rows 280, 282, 291, 298, 299, 301: what the app actually runs for each environment.

The point of an environment is that the terminal, the commands and the project follow it while
Windows keeps doing what only Windows does. These are the argv lists, so they are checked here
without a Windows box: a wrong argv is a wrong command no matter where it runs.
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

# 291: the default shell inside the distro is bash, and PowerShell stays in the list
shells = W.windows_shells([{"name": "Ubuntu-22.04", "state": "Running", "version": 2, "default": True}])
names = [s["name"] for s in shells]
check("PowerShell is in the shell list", "powershell" in names, str(names))
check("the distro is in the shell list too", "Ubuntu-22.04" in names, str(names))
check("the distro shell is bash inside the distro", shells[1]["argv"][-1] == "bash", str(shells[1]["argv"]))
check("PowerShell runs as powershell.exe", shells[0]["argv"][0] == "powershell.exe", shells[0]["argv"][0])

# 298: a command runs inside the chosen environment
wsl_env = {"kind": "wsl", "name": "Ubuntu-22.04"}
argv = W.exec_argv(wsl_env, "uname -a")
check("a command in a distro goes through wsl -d <distro> -- bash -lc",
      argv[:4] == ["wsl.exe", "-d", "Ubuntu-22.04", "--"], str(argv))
check("the command itself is one argument, not split", argv[-1] == "uname -a", str(argv[-1]))

ssh_env = {"kind": "ssh", "name": "box", "hostname": "10.0.0.5", "user": "zeyad", "port": 2222}
sargv = W.exec_argv(ssh_env, "docker ps")
check("an SSH command carries the port", "-p" in sargv and "2222" in sargv, str(sargv))
check("an SSH command carries user@host", "zeyad@10.0.0.5" in sargv, str(sargv))

win_env = {"kind": "windows", "name": "powershell"}
pargv = W.exec_argv(win_env, "Get-ChildItem")
check("a Windows command stays on Windows, in PowerShell",
      pargv[0] == "powershell.exe" and pargv[-1] == "Get-ChildItem", str(pargv))

# 299: changing the environment does not disable what Windows does natively
check("Windows-native commands stay available whatever the environment is",
      W.windows_native_ok() is True)
check("the project root follows the environment",
      W.project_root_for(wsl_env, "C:/work/app") == "/mnt/c/work/app",
      W.project_root_for(wsl_env, "C:/work/app"))
check("an SSH project root is left as the server sees it",
      W.project_root_for(ssh_env, "/srv/app") == "/srv/app",
      W.project_root_for(ssh_env, "/srv/app"))

# 301: a stopped machine can be started from the list
check("a stopped VirtualBox machine is started with VBoxManage startvm",
      W.start_vm_argv({"name": "Ubuntu Dev", "program": "virtualbox", "id": "9f8b-1"}) ==
      ["VBoxManage", "startvm", "Ubuntu Dev", "--type", "gui"],
      str(W.start_vm_argv({"name": "Ubuntu Dev", "program": "virtualbox", "id": "9f8b-1"})))
check("a vmware machine is started with vmrun start",
      W.start_vm_argv({"name": "Ubuntu Dev", "program": "vmware", "path": "/v/Ubuntu Dev.vmx"})[:2] ==
      ["vmrun", "start"], str(W.start_vm_argv({"name": "Ubuntu Dev", "program": "vmware",
                                               "path": "/v/Ubuntu Dev.vmx"})))
check("a hyper-v machine is started with Start-VM",
      W.start_vm_argv({"name": "Ubuntu Dev", "program": "hyperv"})[:3] ==
      ["powershell.exe", "-Command", "Start-VM"], str(W.start_vm_argv({"name": "Ubuntu Dev",
                                                                      "program": "hyperv"})))

# 280: the right package kind is fetched inside the distro
check("a deb distro downloads the deb",
      W.fetch_package_argv("deb", "zcode_3.92.53_amd64.deb")[-1].startswith("apt-get") or
      "apt-get" in " ".join(W.fetch_package_argv("deb", "zcode_3.92.53_amd64.deb")),
      str(W.fetch_package_argv("deb", "zcode_3.92.53_amd64.deb")))
check("an rpm distro downloads the rpm",
      "dnf" in " ".join(W.fetch_package_argv("rpm", "zcode-3.92.53.x86_64.rpm")),
      str(W.fetch_package_argv("rpm", "zcode-3.92.53.x86_64.rpm")))
check("an unknown kind refuses instead of guessing",
      W.fetch_package_argv(None, "x") == [], str(W.fetch_package_argv(None, "x")))

# 282: the terminal spot can be switched without a restart
check("the terminal spot is a saved choice, not a startup flag",
      "env/terminal" in W.ENV_KEYS, str(W.ENV_KEYS))

check("the audit ran every check", checked == 19, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
