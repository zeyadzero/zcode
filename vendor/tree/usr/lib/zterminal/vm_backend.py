#!/usr/bin/env python3
"""vm_backend - list and drive local VMs from three sources:

  vmware  : .vmx files found on disk + `vmrun` for state/control
  libvirt : `virsh` (virt-manager / Virtual Machine Manager boxes)
  vagrant : `vagrant global-status`

Every action shells out through VMRunner (injectable for tests); the GUI
only ever talks to this module.
"""
import glob
import os
import re
import shlex
import subprocess

VMWARE_DIRS = ("~/Virtual Machines", "~/vmware", "~/VMs",
               "~/Documents/Virtual Machines",
               # 0.9.85: VirtualBox's own defaults, and the folder VMware
               # Workstation names in ~/.vmware/preferences (see below)
               "~/VirtualBox VMs", "~/Documents/VirtualBox VMs")


def vmware_pref_dirs(home):
    """Folders VMware Workstation itself points at.

    ~/.vmware/preferences carries prefvmx.defaultVMPath = "<folder>". Reading
    it means a box in a folder the user picked shows up without them having to
    add the folder by hand. Never raises: an unreadable file just adds
    nothing."""
    out = []
    try:
        with open(os.path.join(home, ".vmware", "preferences"),
                  encoding="utf-8", errors="replace") as f:
            for ln in f:
                if "prefvmx.defaultVMPath" not in ln:
                    continue
                v = ln.split("=", 1)[-1].strip().strip('"').strip()
                v = os.path.expanduser(v)
                if v and os.path.isdir(v) and v not in out:
                    out.append(v)
    except OSError:
        pass
    return out


def _default_run(cmd, cwd=None):
    # 0.9.14: a missing tool must not kill the whole scan. subprocess raises
    # FileNotFoundError for an uninstalled binary, which used to bubble out
    # of list_vms() and leave the VMs panel completely empty even when the
    # user had VMware boxes on disk.
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=30, cwd=cwd)
    except FileNotFoundError:
        return 127, "%s: not installed" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "%s: timed out" % cmd[0]
    except OSError as e:
        return 126, "%s: %s" % (cmd[0], e)
    return p.returncode, (p.stdout.decode("utf-8", "replace")
                          + p.stderr.decode("utf-8", "replace"))


class VM(dict):
    """name, source (vmware|libvirt|vagrant), ident (vmx path / domain
    name / vagrant id), state, path (vmx or vagrant project dir),
    provider (vagrant only)."""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)


def _default_spawn(cmd, cwd=None):
    subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    return 0, "launched"


class VMBackend:
    def __init__(self, run=None, scan_dirs=None, home=None, spawn=None):
        self.last_errors = {}
        self.last_scan_dirs = []
        self.run = run or _default_run
        self.spawn = spawn or _default_spawn
        self.home = home or os.path.expanduser("~")
        self.scan_dirs = list(scan_dirs or VMWARE_DIRS)

    def report(self):
        """One line per source: what was found and what was missing, so an
        empty panel can say why instead of just being empty."""
        lines = []
        for label, tool in (("vmware", "vmrun"), ("libvirt", "virsh"),
                            ("virtualbox", "VBoxManage"),
                            ("vagrant", "vagrant")):
            rc, out = self.run([tool, "--version"])
            lines.append("%s: %s" % (label, "installed" if rc == 0
                                     else "not installed"))
        lines.append("scan dirs: " + ", ".join(self.last_scan_dirs or []))
        for k, v in (self.last_errors or {}).items():
            lines.append("%s error: %s" % (k, v))
        return lines

    # ---------- discovery ----------
    def list_vms(self):
        vms = []
        # every source is independent: one broken or missing tool must not
        # hide the VMs the others can see
        if not isinstance(self.scan_dirs, list):
            self.scan_dirs = list(self.scan_dirs)
        for d in vmware_pref_dirs(self.home):
            if d not in self.scan_dirs:
                self.scan_dirs.append(d)
        for fn in (self._vmware_vms, self._vbox_files, self._libvirt_vms,
                   self._vagrant_vms, self._vbox_vms):
            try:
                vms += fn()
            except Exception as e:
                self.last_errors[fn.__name__] = str(e)
        self.last_scan_dirs = list(self.scan_dirs)
        # a vagrant machine's provider dir already shows it; drop a plain
        # VirtualBox entry with the same name to avoid doubles
        vagrant_names = {v.name for v in vms if v.source == "vagrant"}
        # 0.9.85: a .vbox read from disk and the same box listed by
        # VBoxManage are one machine; keep the first (the tool's own entry,
        # which carries the real state)
        seen = set()
        out = []
        for v in vms:
            if v.source == "virtualbox" and v.name in vagrant_names:
                continue
            key = (v.source, v.name)
            if key in seen:
                continue
            seen.add(key)
            out.append(v)
        return out

    def _vmware_vms(self):
        running = set()
        rc, out = self.run(["vmrun", "list"])
        if rc == 0:
            for ln in out.splitlines()[1:]:
                ln = ln.strip()
                if ln.lower().endswith(".vmx"):
                    running.add(ln)
        vms = []
        for d in self.scan_dirs:
            base = self.home + d[1:] if d.startswith("~") else d
            for vmx in sorted(glob.glob(os.path.join(base, "**", "*.vmx"),
                                        recursive=True)):
                name = os.path.splitext(os.path.basename(vmx))[0]
                vms.append(VM(name=name, source="vmware", ident=vmx,
                              state="running" if vmx in running else "stopped",
                              path=vmx))
        return vms

    VIRSH_URIS = ("qemu:///session", "qemu:///system")

    def _libvirt_vms(self):
        vms = []
        for uri in self.VIRSH_URIS:
            rc, out = self.run(["virsh", "-c", uri, "list", "--all"])
            if rc != 0:
                continue
            for ln in out.splitlines():
                ln = ln.strip()
                if not ln or ln.startswith("Id") or set(ln) <= set("-"):
                    continue
                parts = ln.split(None, 2)
                if len(parts) < 3:
                    continue
                _, name, state = parts
                if any(v.ident == name and v.source == "libvirt"
                       for v in vms):
                    continue
                vms.append(VM(name=name, source="libvirt", ident=name,
                              state=state.strip(), path="", conn=uri))
        return vms

    def _vbox_vms(self):
        rc, out = self.run(["VBoxManage", "list", "vms"])
        if rc != 0:
            return []
        rc2, rout = self.run(["VBoxManage", "list", "runningvms"])
        running = set()
        if rc2 == 0:
            for ln in rout.splitlines():
                p = ln.rsplit('"', 2)
                if len(p) >= 3:
                    running.add(p[-1].strip("{} "))
        vms = []
        for ln in out.splitlines():
            p = ln.rsplit('"', 2)
            if len(p) < 3 or not p[-2].strip():
                continue
            name = p[-2].strip()
            uuid = p[-1].strip("{} ")
            vms.append(VM(name=name, source="virtualbox", ident=uuid,
                          state="running" if uuid in running else "poweroff",
                          path=""))
        return vms

    def _vbox_files(self):
        """VirtualBox machines found on disk (.vbox), with the box UUID read
        from the file so VBoxManage actions work without the tool listing it
        first."""
        vms = []
        for d in self.scan_dirs:
            base = self.home + d[1:] if d.startswith("~") else d
            for vb in sorted(glob.glob(os.path.join(base, "**", "*.vbox"),
                                       recursive=True)):
                name = os.path.splitext(os.path.basename(vb))[0]
                uuid = ""
                try:
                    with open(vb, encoding="utf-8", errors="replace") as f:
                        head = f.read(4096)
                    m = re.search(r'uuid="\{([0-9a-fA-F-]{36})\}"', head)
                    if m:
                        uuid = "{%s}" % m.group(1)
                except OSError:
                    pass
                vms.append(VM(name=name, source="virtualbox",
                              ident=uuid or vb, state="poweroff", path=vb))
        return vms

    def _vagrant_vms(self):
        rc, out = self.run(["vagrant", "global-status"])
        vms = []
        if rc != 0:
            return vms
        for ln in out.splitlines():
            if not ln.strip():
                break  # table ends at the first blank line
            parts = ln.split()
            if len(parts) < 5 or parts[0] == "id":
                continue
            vid, name, provider, state = parts[0], parts[1], parts[2], parts[3]
            directory = " ".join(parts[4:])
            vms.append(VM(name=name, source="vagrant", ident=vid,
                          state=state, path=directory, provider=provider))
        return vms

    # ---------- power ----------
    def start(self, vm):
        if vm.source == "vmware":
            return self.run(["vmrun", "start", vm.ident, "nogui"])
        if vm.source == "libvirt":
            return self.run(["virsh", "-c", vm.get("conn", "qemu:///session"),
                             "start", vm.ident])
        if vm.source == "virtualbox":
            return self.run(["VBoxManage", "startvm", vm.ident,
                             "--type", "headless"])
        return self.run(["vagrant", "up", vm.ident], cwd=vm.path or None)

    VAGRANT_VERBS = {"start": ["up"], "stop": ["halt"], "force": ["halt", "-f"],
                     "suspend": ["suspend"], "restart": ["reload"],
                     "destroy": ["destroy", "-f"]}

    def kind(self, vm):
        """"vagrant" only when a Vagrantfile is really in the machine's
        folder; "vagrant-nofile" when it is listed by vagrant but the folder
        has none; otherwise the provider name."""
        if vm.source == "vagrant":
            d = os.path.expanduser(vm.path or "")
            if d and os.path.isfile(os.path.join(d, "Vagrantfile")):
                return "vagrant"
            return "vagrant-nofile"
        return vm.source

    def plain_argv(self, vm, action):
        c = vm.get("conn", "qemu:///session")
        t = {"vmware": {"start": ["vmrun", "start", vm.ident, "nogui"],
                        "stop": ["vmrun", "stop", vm.ident, "soft"],
                        "force": ["vmrun", "stop", vm.ident, "hard"],
                        "suspend": ["vmrun", "suspend", vm.ident],
                        "restart": ["vmrun", "reset", vm.ident, "soft"],
                        "destroy": ["vmrun", "deleteVM", vm.ident]},
             "libvirt": {"start": ["virsh", "-c", c, "start", vm.ident],
                         "stop": ["virsh", "-c", c, "shutdown", vm.ident],
                         "force": ["virsh", "-c", c, "destroy", vm.ident],
                         "suspend": ["virsh", "-c", c, "managedsave", vm.ident],
                         "restart": ["virsh", "-c", c, "reboot", vm.ident],
                         "destroy": ["virsh", "-c", c, "undefine", vm.ident,
                                     "--nvram"]},
             "virtualbox": {"start": ["VBoxManage", "startvm", vm.ident,
                                      "--type", "headless"],
                            "stop": ["VBoxManage", "controlvm", vm.ident,
                                     "acpipowerbutton"],
                            "force": ["VBoxManage", "controlvm", vm.ident,
                                      "poweroff"],
                            "suspend": ["VBoxManage", "controlvm", vm.ident,
                                        "savestate"],
                            "restart": ["VBoxManage", "controlvm", vm.ident,
                                        "reset"],
                            "destroy": ["VBoxManage", "unregistervm",
                                        vm.ident, "--delete"]}}
        return (t.get(vm.source) or {}).get(action)

    def perform(self, vm, action, on_line=None):
        """Run one power action for the machine's real kind. Returns
        (rc, full_output, kind, command_text). Vagrant runs `vagrant <verb>
        <name>` in the Vagrantfile folder, streamed, never killed on a
        timer; other kinds use their provider command."""
        on_line = on_line or (lambda _l: None)
        kind = self.kind(vm)
        if kind == "vagrant-nofile":
            return (2, "no Vagrantfile in %s" % (vm.path or "(unknown folder)"),
                    kind, "(nothing run)")
        if kind != "vagrant":
            argv = self.plain_argv(vm, action)
            if not argv:
                return 2, "%s: no %r action" % (kind, action), kind, "(nothing run)"
            rc, out = self.run(argv)
            for ln in (out or "").splitlines():
                on_line(ln)
            return rc, out, kind, " ".join(argv)
        argv = ["vagrant"] + self.VAGRANT_VERBS[action] + [vm.name]
        d = os.path.expanduser(vm.path)
        text = "%s  (in %s)" % (" ".join(argv), d)
        try:
            p = subprocess.Popen(argv, cwd=d, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT)
        except FileNotFoundError:
            return 127, "vagrant: not installed", kind, text
        except OSError as e:
            return 126, "vagrant: %s" % e, kind, text
        out = []
        for raw in iter(p.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            out.append(line)
            if line.strip():
                on_line(line)
        p.wait()
        return p.returncode, "\n".join(out), kind, text

    def start_stream(self, vm, on_line):
        rc, out, _k, _c = self.perform(vm, "start", on_line)
        return rc, out

    def stop(self, vm):
        """Graceful stop. Needs guest cooperation (ACPI / VMware Tools /
        guest agent); when the user reports it doing nothing, force_stop
        is the honest fallback."""
        if vm.source == "vmware":
            return self.run(["vmrun", "stop", vm.ident, "soft"])
        if vm.source == "libvirt":
            return self.run(["virsh", "-c", vm.get("conn", "qemu:///session"),
                             "shutdown", vm.ident])
        if vm.source == "virtualbox":
            return self.run(["VBoxManage", "controlvm", vm.ident,
                             "acpipowerbutton"])
        return self.run(["vagrant", "halt", vm.ident], cwd=vm.path or None)

    def force_stop(self, vm):
        """Immediate power off - no guest cooperation needed."""
        if vm.source == "vmware":
            return self.run(["vmrun", "stop", vm.ident, "hard"])
        if vm.source == "libvirt":
            return self.run(["virsh", "-c", vm.get("conn", "qemu:///session"),
                             "destroy", vm.ident])
        if vm.source == "virtualbox":
            return self.run(["VBoxManage", "controlvm", vm.ident,
                             "poweroff"])
        return self.run(["vagrant", "halt", "-f", vm.ident],
                        cwd=vm.path or None)

    def suspend(self, vm):
        if vm.source == "vmware":
            return self.run(["vmrun", "suspend", vm.ident])
        if vm.source == "libvirt":
            return self.run(["virsh", "-c", vm.get("conn", "qemu:///session"),
                             "managedsave", vm.ident])
        if vm.source == "virtualbox":
            return self.run(["VBoxManage", "controlvm", vm.ident,
                             "savestate"])
        return self.run(["vagrant", "suspend", vm.ident],
                        cwd=vm.path or None)

    def destroy(self, vm):
        """Delete the VM (and its vagrant/vbox disks) - the panel confirms
        first; libvirt keeps the disk image (undefine only)."""
        if vm.source == "vmware":
            return self.run(["vmrun", "deleteVM", vm.ident])
        if vm.source == "libvirt":
            return self.run(["virsh", "-c", vm.get("conn", "qemu:///session"),
                             "undefine", vm.ident, "--nvram"])
        if vm.source == "virtualbox":
            return self.run(["VBoxManage", "unregistervm", vm.ident,
                             "--delete"])
        return self.run(["vagrant", "destroy", "-f", vm.ident],
                        cwd=vm.path or None)

    # ---------- console (real GUI window, not just power) ----------
    def console(self, vm):
        """Open the VM's own display window and return (rc, output)."""
        if vm.source == "vmware":
            return self.spawn(["vmware", vm.ident])
        if vm.source == "libvirt":
            return self.spawn(["virt-manager", "--connect",
                               "qemu:///system", "--show-domain-console",
                               vm.ident])
        # vagrant: open the provider's own GUI for the machine
        prov = (vm.provider or "").lower()
        if prov.startswith("vmware"):
            vmx = self._vagrant_vmx(vm)
            if vmx:
                return self.spawn(["vmware", vmx])
            return 1, "no .vmx found under " + (vm.path or "?")
        if prov == "virtualbox":
            return self.spawn(["VBoxManage", "startvm", vm.ident,
                               "--type", "gui"])
        if prov == "libvirt":
            return self.spawn(["virt-viewer", vm.name])
        return 1, "console unsupported for provider " + (vm.provider or "?")

    # ---------- IP autodetect ----------
    def vm_ip(self, vm):
        """(ip, note) - note explains failures/NAT honestly."""
        if vm.source == "vagrant":
            rc, out = self.run(["vagrant", "ssh-config", vm.ident],
                               cwd=vm.path or None)
            info = self._parse_ssh_config(out) if rc == 0 else {}
            if not info.get("ip"):
                return None, "no IP (is the VM up? try Start first)"
            return info["ip"], "via vagrant ssh-config"
        if vm.source == "vmware":
            rc, out = self.run(["vmrun", "getGuestIPAddress", vm.ident,
                                "-wait"])
            ip = out.strip().splitlines()[-1].strip() if out.strip() else ""
            if rc != 0 or not ip:
                return None, "no IP (is the VM running with VMware Tools?)"
            return ip, "via VMware Tools"
        if vm.source == "libvirt":
            uri = vm.get("conn", "qemu:///session")
            for src_ in ("agent", "arp"):
                rc, out = self.run(["virsh", "-c", uri, "domifaddr",
                                    vm.ident, "--source", src_])
                ip = self._parse_domifaddr(out)
                if rc == 0 and ip:
                    return ip, "via qemu-%s" % src_
            return None, "no IP (needs the qemu guest agent running)"
        if vm.source == "virtualbox":
            for net in (0, 1, 2, 3):
                rc, out = self.run([
                    "VBoxManage", "guestproperty", "get", vm.ident,
                    "/VirtualBox/GuestInfo/Net/%d/V4/IP" % net])
                ip = ""
                if rc == 0 and ":" in out:
                    ip = out.split(":", 1)[1].strip()
                if ip and ip != "No value set!":
                    if ip.startswith("10.0.2."):
                        return None, ("guest IP %s is behind VirtualBox NAT "
                                      "and unreachable - use bridged "
                                      "networking or add a host-only "
                                      "adapter" % ip)
                    return ip, "via VirtualBox Guest Additions"
            return None, "no IP (needs VirtualBox Guest Additions)"
        return None, "unknown VM source"

    @staticmethod
    def _parse_ssh_config(out):
        info = {}
        for ln in out.splitlines():
            parts = ln.split(None, 1)
            if len(parts) != 2:
                continue
            k, v = parts[0].lower(), parts[1].strip().strip('"')
            if k == "hostname":
                info["ip"] = v
            elif k == "port":
                info["port"] = v
            elif k == "user":
                info["user"] = v
            elif k == "identityfile":
                info["key"] = v
        return info

    def ssh_info(self, vm):
        """Everything the SSH button needs: {user, ip, port, key, note}.
        user may be None when it cannot be detected (panel keeps its
        remembered entry)."""
        if vm.source == "vagrant":
            rc, out = self.run(["vagrant", "ssh-config", vm.ident],
                               cwd=vm.path or None)
            info = self._parse_ssh_config(out) if rc == 0 else {}
            if info.get("ip"):
                return {"user": info.get("user") or "vagrant",
                        "ip": info["ip"], "port": info.get("port", "22"),
                        "key": info.get("key"),
                        "note": "from vagrant ssh-config"}
            return {"user": "vagrant", "ip": None, "port": "22",
                    "key": None, "note": "VM not up?"}
        ip, note = self.vm_ip(vm)
        return {"user": None, "ip": ip, "port": "22", "key": None,
                "note": note}

    def _vagrant_vmx(self, vm):
        hits = glob.glob(os.path.join(vm.path or "/", ".vagrant", "**",
                                      "*.vmx"), recursive=True)
        return hits[0] if hits else None

    # ---------- ssh ----------
    def ssh_command(self, vm, user=None, ssh_bin="ssh"):
        """(cmdline, cwd) to feed into a terminal tab, or (None, why).
        Vagrant needs nothing at all (its own key); other sources only
        need the password once user+IP are filled in."""
        if vm.source == "vagrant":
            if self.kind(vm) != "vagrant":
                return None, "no Vagrantfile in %s" % (vm.path or "(unknown folder)")
            return "vagrant ssh %s" % shlex.quote(vm.name), (vm.path or None)
        info = self.ssh_info(vm)
        ip = info.get("ip")
        if not ip:
            return None, info.get("note", "no IP")
        if not user:
            return None, "username required (type it once - it is remembered)"
        dest = "%s@%s" % (shlex.quote(user), shlex.quote(ip))
        port = info.get("port") or "22"
        cmd = shlex.quote(ssh_bin)
        if port != "22":
            cmd += " -p " + shlex.quote(port)
        cmd += " " + dest
        if info.get("key"):
            cmd += " -i %s -o IdentitiesOnly=yes" % shlex.quote(info["key"])
        return cmd, None

    @staticmethod
    def _parse_domifaddr(out):
        for ln in out.splitlines():
            parts = ln.split()
            for tok in parts:
                if "/" in tok and tok.count(".") == 3:
                    return tok.split("/")[0]
        return ""
