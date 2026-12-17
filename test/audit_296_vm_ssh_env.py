#!/usr/bin/env python3
"""Rows 296, 297, 301, 302, 303: the other two environments - a virtual machine and an SSH box.

Ziyad's design (13 Dec 15:26-15:29): the third environment is a virtual machine next to Windows
and the WSL distro, the VM list shows each machine with its state and a stopped one can be
started, SSH servers from ~/.ssh/config are environments too, and when the chosen environment is
not available the app says what is missing. All of it is reading text three programs print, so
it is checked here on Linux.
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

VBOX = '''"Ubuntu Dev" {9f8b1c2d-1111-4a4a-9c9c-000000000001}
"Windows 11" {9f8b1c2d-2222-4a4a-9c9c-000000000002}
'''
vms = W.parse_vbox_vms(VBOX)
check("two machines read from VBoxManage", len(vms) == 2, str(len(vms)))
check("the machine name keeps its space", vms[0]["name"] == "Ubuntu Dev", vms[0]["name"])
check("the machine id is read", vms[0]["id"].startswith("9f8b1c2d-1111"), vms[0]["id"][:12])
check("a VM from VirtualBox says which program it came from", vms[0]["program"] == "virtualbox",
      vms[0]["program"])

VMRUN = """/home/z/Virtual Machines/Ubuntu Dev.vmx
/home/z/Virtual Machines/Windows 11.vmx
"""
vm2 = W.parse_vmrun_list(VMRUN)
check("two machines read from vmrun list", len(vm2) == 2, str(len(vm2)))
check("a .vmx path becomes a machine name", vm2[0]["name"] == "Ubuntu Dev", vm2[0]["name"])
check("the vmware machine says which program it came from", vm2[0]["program"] == "vmware",
      vm2[0]["program"])

HYPERV = '''[{"Name":"Ubuntu Dev","State":2},{"Name":"Windows 11","State":3}]'''
hv = W.parse_hyperv_vms(HYPERV)
check("hyper-v machines are read from the JSON the app asks for", len(hv) == 2, str(len(hv)))
check("hyper-v state is kept as the number Windows gives", hv[0]["state"] == 2, str(hv[0]["state"]))
check("a machine's state has a readable name", W.vm_state_name(2) == "Running", W.vm_state_name(2))
check("a stopped machine is known as stopped", W.vm_state_name(3) == "Stopped", W.vm_state_name(3))

check("no program at all is said, not guessed", W.vm_program_note([]) == W.MSG["no_vm_program"],
      str(W.vm_program_note([])))
check("finding one program is enough to say so",
      "VirtualBox" in W.vm_program_note(["virtualbox"]), W.vm_program_note(["virtualbox"]))

SSH = """Host box
    HostName 10.0.0.5
    User zeyad
    Port 2222

Host *.internal
    User nobody

Host github
    HostName github.com
    User git
"""
hosts = W.parse_ssh_config(SSH)
check("two concrete hosts read, the wildcard skipped", len(hosts) == 2, str([h["name"] for h in hosts]))
check("host name, address, user and port are read",
      hosts[0] == {"name": "box", "hostname": "10.0.0.5", "user": "zeyad", "port": 2222},
      str(hosts[0]))
check("a host with no port takes 22", hosts[1]["port"] == 22, str(hosts[1]["port"]))

distros = [{"name": "Ubuntu-22.04", "state": "Running", "version": 2, "default": True}]
ok, why = W.env_available({"kind": "wsl", "name": "Ubuntu-22.04"}, distros, [], [])
check("a running distro is available", ok is True, str(why))
ok2, why2 = W.env_available({"kind": "wsl", "name": "Debian"}, distros, [], [])
check("a distro that is gone is not available", ok2 is False, str(why2))
check("the reason is the sentence Ziyad asked for", why2 == W.MSG["env_unavailable"], why2[:40])
ok3, why3 = W.env_available({"kind": "vm", "name": "Ubuntu Dev"}, distros, [{"name": "Ubuntu Dev", "state": 3}], [])
check("a stopped machine is not available and the reason says to open it", ok3 is False and
      "open" in why3.lower(), why3[:40])
ok4, _ = W.env_available({"kind": "ssh", "name": "box"}, distros, [], hosts)
check("an SSH host from the config is available", ok4 is True, "ssh box")

check("the audit ran every check", checked == 21, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
