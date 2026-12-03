"""3.72.0: Vagrant Console button - opens the VM's display in the provider's GUI
(VirtualBox/VirtualBoxVM, virt-viewer/virt-manager, VMware Workstation/vmrun,
Hyper-V vmconnect). Pure command builder + panel wiring with fake .vagrant trees.
No hypervisor in the sandbox: GUI launching itself is untested-here, command
selection is fully tested."""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="z3720home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import vagrantpanel as vp

PROJ = tempfile.mkdtemp(prefix="z3720proj")
def mk(machine, provider, uid):
    d = os.path.join(PROJ, ".vagrant", "machines", machine, provider)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "id"), "w").write(uid + "\n")

ALL = lambda t: "/usr/bin/" + t
NONE = lambda t: None
only = lambda *names: (lambda t: "/usr/bin/" + t if t in names else None)

# virtualbox
mk("web", "virtualbox", "uuid-1234")
a, det, note = vp.machine_console(PROJ, "web", "virtualbox", "poweroff", ALL)
chk("virtualbox off -> VBoxManage startvm --type gui", a == ["VBoxManage", "startvm", "uuid-1234", "--type", "gui"] and not det, str(a))
a, det, note = vp.machine_console(PROJ, "web", "virtualbox", "running", ALL)
chk("virtualbox running -> VirtualBoxVM detached", a == ["VirtualBoxVM", "--startvm", "uuid-1234"] and det, str(a))
a, det, note = vp.machine_console(PROJ, "web", "virtualbox", "running", only("VBoxManage"))
chk("virtualbox running, no VirtualBoxVM -> falls back to VBoxManage", a == ["VBoxManage", "startvm", "uuid-1234", "--type", "gui"], str(a))
a, det, note = vp.machine_console(PROJ, "web", "virtualbox", "poweroff", NONE)
chk("virtualbox no tools -> honest error", a is None and "VirtualBox" in note, note)

# libvirt
mk("db", "libvirt", "dom-uuid-9")
a, det, note = vp.machine_console(PROJ, "db", "libvirt", "running", ALL)
chk("libvirt -> virt-viewer detached", a == ["virt-viewer", "--connect", "qemu:///system", "dom-uuid-9"] and det, str(a))
a, det, note = vp.machine_console(PROJ, "db", "libvirt", "running", only("virt-manager"))
chk("libvirt, no virt-viewer -> virt-manager console", a == ["virt-manager", "--connect", "qemu:///system", "--show-domain-console", "dom-uuid-9"], str(a))
a, det, note = vp.machine_console(PROJ, "db", "libvirt", "running", NONE)
chk("libvirt no tools -> honest error", a is None and "virt-manager" in note, note)

# vmware
mk("win", "vmware_desktop", "/vms/win/win.vmx")
a, det, note = vp.machine_console(PROJ, "win", "vmware_desktop", "running", ALL)
chk("vmware running -> vmware GUI with the vmx", a == ["vmware", "/vms/win/win.vmx"] and det, str(a))
a, det, note = vp.machine_console(PROJ, "win", "vmware_desktop", "poweroff", only("vmrun"))
chk("vmware off -> vmrun start gui", a == ["vmrun", "-T", "ws", "start", "/vms/win/win.vmx", "gui"] and not det, str(a))
a, det, note = vp.machine_console(PROJ, "win", "vmware_desktop", "poweroff", NONE)
chk("vmware no tools -> honest error", a is None and "VMware" in note, note)

# docker / unknown / missing id
a, det, note = vp.machine_console(PROJ, "x", "docker", "running", ALL)
chk("docker -> no display, points at SSH", a is None and "SSH" in note, note)
a, det, note = vp.machine_console(PROJ, "ghost", "virtualbox", "poweroff", ALL)
chk("missing id file -> honest error", a is None and "id" in note, note)
a, det, note = vp.machine_console(PROJ, "x", "esxi", "running", ALL)
chk("unknown provider -> honest error", a is None and "esxi" in note, note)

# panel wiring: button exists, selection drives it, no selection warns
panel = vp.VagrantPanel(lambda: PROJ, lambda *a, **k: None, lambda *a, **k: None)
from PyQt5.QtWidgets import QPushButton, QTreeWidgetItem
btns = [b.text() for b in panel.findChildren(QPushButton)]
chk("Console button exists in Machines tab", any(t.startswith("Console") for t in btns), str(btns))
panel.mtree.clear()
panel.console(); app.processEvents()
chk("console with no selection warns", "Pick a machine" in panel.status.text(), panel.status.text())
it = QTreeWidgetItem(["web", "poweroff", "virtualbox"])
panel.mtree.addTopLevelItem(it)
it.setSelected(True)
vp.shutil.which = ALL  # sandbox has no hypervisor tools; pretend all exist
captured = []
panel._run = lambda job, args, quiet=False: captured.append((job, args))
panel.console(); app.processEvents()
chk("console on off VirtualBox machine runs VBoxManage via the panel",
    captured == [("console", ["VBoxManage", "startvm", "uuid-1234", "--type", "gui"])], str(captured))
it.setText(1, "running")
detached = []
import PyQt5.QtCore as qc
orig = qc.QProcess.startDetached
qc.QProcess.startDetached = staticmethod(lambda *a, **k: detached.append(a) or True)
panel.console(); app.processEvents()
qc.QProcess.startDetached = orig
chk("console on running VirtualBox machine detaches VirtualBoxVM",
    detached == [("VirtualBoxVM", ["--startvm", "uuid-1234"], PROJ)], str(detached))

import shutil as _sh
vp.shutil.which = _sh.which
print("FAILS:", len(fails), fails)
sys.exit(1 if fails else 0)
