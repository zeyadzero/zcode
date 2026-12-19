"""Vagrant panel: a GUI over the real `vagrant` CLI.

Machines (up/halt/suspend/resume/reload/provision/destroy/ssh/snapshots),
Boxes (list/add/remove/update/prune), Vagrantfile editor with templates and
`vagrant validate`, provider detection.  Output streams live from the real
process; nothing blocks the UI.  If vagrant is missing, every action says so
instead of pretending.  Z Code does not write a hypervisor and stores no
credentials.
"""
import os
import re
import shutil
import time

from PyQt5.QtCore import Qt, QProcess, QProcessEnvironment, QThread, pyqtSignal
from . import confirm
from PyQt5.QtWidgets import (QHeaderView, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QTreeWidget,
                             QTreeWidgetItem, QPlainTextEdit, QMessageBox,
                             QInputDialog, QSplitter, QTabWidget, QFileDialog)
from .i18n import T, set_textT

TEMPLATES = {
    "Ubuntu 22.04 (VirtualBox) | أوبونتو": '''Vagrant.configure("2") do |config|
  config.vm.box = "ubuntu/jammy64"
  config.vm.hostname = "dev"
  config.vm.network "private_network", ip: "192.168.56.10"
  config.vm.synced_folder ".", "/vagrant"
  config.vm.provider "virtualbox" do |vb|
    vb.memory = 2048
    vb.cpus = 2
  end
end
''',
    "Ubuntu 22.04 (libvirt) | أوبونتو": '''Vagrant.configure("2") do |config|
  config.vm.box = "generic/ubuntu2204"
  config.vm.hostname = "dev"
  config.vm.provider "libvirt" do |lv|
    lv.memory = 2048
    lv.cpus = 2
  end
end
''',
    "Docker provider | مزوّد Docker": '''Vagrant.configure("2") do |config|
  config.vm.provider "docker" do |d|
    d.image = "ubuntu:22.04"
    d.cmd = ["sleep", "infinity"]
    d.has_ssh = false
  end
end
''',
    "Shell-provisioned web server | خادم ويب": '''Vagrant.configure("2") do |config|
  config.vm.box = "ubuntu/jammy64"
  config.vm.network "forwarded_port", guest: 80, host: 8080
  config.vm.provision "shell", inline: <<-SHELL
    apt-get update
    apt-get install -y nginx
  SHELL
end
''',
    "Multi-machine (web + db) | أكثر من جهاز": '''Vagrant.configure("2") do |config|
  config.vm.box = "ubuntu/jammy64"
  config.vm.define "web" do |web|
    web.vm.hostname = "web"
    web.vm.network "private_network", ip: "192.168.56.11"
  end
  config.vm.define "db" do |db|
    db.vm.hostname = "db"
    db.vm.network "private_network", ip: "192.168.56.12"
  end
end
''',
}

PROVIDER_TOOLS = (("virtualbox", "VBoxManage"), ("libvirt", "virsh"),
                  ("vmware", "vmrun"), ("docker", "docker"),
                  ("hyperv", "powershell.exe"))


def vagrant_path():
    return shutil.which("vagrant")


def detect_providers():
    """[(provider, installed bool)] judged by the provider's own CLI on PATH."""
    return [(p, shutil.which(t) is not None) for p, t in PROVIDER_TOOLS]


SKIP_DIRS = {"/proc", "/sys", "/dev", "/run", "/snap", "/var/lib/docker", "/var/lib/snapd", "/lost+found"}
SKIP_NAMES = {"node_modules", ".cache", "__pycache__", ".git", ".npm", ".cargo", ".rustup", "site-packages"}


def machine_index_entries(home=None):
    """Machines Vagrant itself knows about (~/.vagrant.d/data/machine-index/index): includes
    every machine ever `up`-ed, wherever its project lives."""
    import json
    p = os.path.join(home or os.path.expanduser("~"), ".vagrant.d", "data", "machine-index", "index")
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    out = []
    for uid, m in (data.get("machines") or {}).items():
        out.append({"project": m.get("vagrantfile_path", ""), "name": m.get("name", ""),
                    "provider": m.get("provider", ""), "state": m.get("state", ""), "id": uid})
    return out


def scan_disk(roots=("/",), should_stop=lambda: False, on_found=None, max_dirs=2000000):
    """Walk the whole disk for Vagrant projects: any folder holding a Vagrantfile and/or a
    .vagrant/machines tree. Finds projects Z Code never created. Returns a list of dicts
    {project, vagrantfile, machines:[(name, provider)], source}."""
    found = {}

    def add(proj, **kw):
        d = found.setdefault(proj, {"project": proj, "vagrantfile": False, "machines": [], "source": "disk"})
        if kw.get("vagrantfile"):
            d["vagrantfile"] = True
        for m in kw.get("machines", []):
            if m not in d["machines"]:
                d["machines"].append(m)
        if on_found:
            on_found(d)

    seen = 0
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if should_stop():
                break
            seen += 1
            if seen > max_dirs:
                break
            if dirpath in SKIP_DIRS:
                dirnames[:] = []
                continue
            dirnames[:] = [d for d in dirnames if os.path.join(dirpath, d) not in SKIP_DIRS
                           and d not in SKIP_NAMES]
            has_vf = any(f.lower() == "vagrantfile" for f in filenames)
            machines = []
            if ".vagrant" in dirnames:
                mroot = os.path.join(dirpath, ".vagrant", "machines")
                try:
                    for name in sorted(os.listdir(mroot)):
                        for prov in sorted(os.listdir(os.path.join(mroot, name))):
                            machines.append((name, prov))
                except OSError:
                    pass
                dirnames[:] = [d for d in dirnames if d != ".vagrant"]
            if has_vf or machines:
                add(dirpath, vagrantfile=has_vf, machines=machines)
    for e in machine_index_entries():
        proj = e["project"]
        if proj and os.path.isdir(proj):
            d = found.setdefault(proj, {"project": proj, "vagrantfile": bool(find_vagrantfile(proj)),
                                        "machines": [], "source": "vagrant index"})
            m = (e["name"], e["provider"] + (" / " + e["state"] if e["state"] else ""))
            if not any(x[0] == e["name"] for x in d["machines"]):
                d["machines"].append(m)
            if d["source"] == "disk":
                d["source"] = "disk + vagrant index"
            if on_found:
                on_found(d)
        elif proj:
            d = found.setdefault(proj, {"project": proj, "vagrantfile": False,
                                        "machines": [(e["name"], e["provider"])], "source": "vagrant index (folder missing)"})
    return sorted(found.values(), key=lambda d: d["project"])


class _ScanThread(QThread):
    found = pyqtSignal(object)
    done = pyqtSignal(object)

    def __init__(self, roots, parent=None):
        super().__init__(parent)
        self.roots = roots
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        res = scan_disk(self.roots, lambda: self._stop, lambda d: self.found.emit(dict(d)))
        self.done.emit(res)


def find_vagrantfile(folder):
    p = os.path.join(folder or "", "Vagrantfile")
    return p if os.path.isfile(p) else None


def machine_rows(text):
    if os.environ.get("ZC_MUTATE_33") == "1":
        return []          # the stand-in state: the panel cannot read a real machine back
    """Parse `vagrant status --machine-readable` -> [(name, state, provider)]."""
    names, state, prov = [], {}, {}
    for line in (text or "").splitlines():
        f = line.split(",", 3)
        if len(f) < 4:
            continue
        _ts, target, typ, data = f
        if not target:
            continue
        # only a machine's own entries make a machine: a notice line is tagged
        # with the vagrant binary's name (`...,vagrant,ui,info,...`) and used to
        # show up in the table as a machine called "vagrant" in state "?"
        if typ not in ("state", "state-short", "provider-name"):
            continue
        if target not in names:
            names.append(target)
        if typ in ("state", "state-short"):
            state[target] = data.strip()
        elif typ == "provider-name":
            prov[target] = data.strip()
    return [(n, state.get(n, "?"), prov.get(n, "")) for n in names]


def box_rows(text):
    """Parse `vagrant box list --machine-readable` -> [(name, provider, version)]."""
    out, cur = [], {}
    for line in (text or "").splitlines():
        f = line.split(",", 3)
        if len(f) < 4:
            continue
        typ, data = f[2], f[3].strip().replace("%!(VAGRANT_COMMA)", ",")
        if typ == "box-name":
            if cur.get("name"):
                out.append((cur["name"], cur.get("prov", ""), cur.get("ver", "")))
            cur = {"name": data}
        elif typ == "box-provider":
            cur["prov"] = data
        elif typ == "box-version":
            cur["ver"] = data
    if cur.get("name"):
        out.append((cur["name"], cur.get("prov", ""), cur.get("ver", "")))
    return out


def snapshot_names(text):
    out = []
    for line in (text or "").splitlines():
        t = line.strip()
        if not t or t.lower().startswith(("no snapshots", "==>", "vagrant")):
            continue
        out.append(t)
    return out


def valid_name(s):
    return bool(s) and not s.startswith("-") and not re.search(r"[\s;&|`$<>]", s)


def machine_cmd(action, target="", extra=None):
    """Argument list for a machine action. Destroy always passes -f only after
    the GUI confirmed; ssh is handled by the terminal, not here."""
    a = {"up": ["up"], "halt": ["halt"], "suspend": ["suspend"],
         "resume": ["resume"], "reload": ["reload"],
         "provision": ["provision"], "destroy": ["destroy", "-f"],
         "status": ["status", "--machine-readable"],
         "validate": ["validate"], "global": ["global-status"],
         "snap-list": ["snapshot", "list"],
         "snap-save": ["snapshot", "save"],
         "snap-restore": ["snapshot", "restore"],
         "snap-delete": ["snapshot", "delete"]}[action]
    a = list(a)
    if action.startswith("snap-") and action != "snap-list":
        a = a[:2] + ([target] if target else []) + list(extra or [])
        return a
    if target:
        a.append(target)
    return a + list(extra or [])


def machine_console(project, machine, provider, state, which=None):
    """Open the VM's own display window. Returns (argv, detached, note) or
    (None, False, error). Reads the provider id Vagrant itself wrote under
    .vagrant/machines/<machine>/<provider>/id - Z Code never invents ids."""
    which = which or shutil.which
    prov = (provider or "").strip().lower()
    state = (state or "").strip().lower()
    if prov == "docker":
        return None, False, "docker machines have no display - use SSH | أجهزة Docker ليس لها شاشة - استخدم SSH"
    idf = os.path.join(project, ".vagrant", "machines", machine, prov, "id")
    uid = ""
    try:
        uid = open(idf, encoding="utf-8", errors="replace").read().strip()
    except OSError:
        pass
    if not uid:
        return None, False, ("no %s id for %s (was it ever up?) | لا يوجد معرّف %s لـ %s (هل نُفّذ له أمر up من قبل؟)"
                              % (prov, machine, prov, machine))
    if prov == "virtualbox":
        if state == "running":
            if which("VirtualBoxVM"):
                return ["VirtualBoxVM", "--startvm", uid], True, "VirtualBoxVM"
        if which("VBoxManage"):
            return ["VBoxManage", "startvm", uid, "--type", "gui"], False, "VBoxManage"
        return None, False, "VirtualBox tools not on PATH | أدوات VirtualBox غير موجودة في PATH"
    if prov == "libvirt":
        if which("virt-viewer"):
            return ["virt-viewer", "--connect", "qemu:///system", uid], True, "virt-viewer"
        if which("virt-manager"):
            # --show-domain-* is refused without an explicit --connect (the reported error)
            return ["virt-manager", "--connect", "qemu:///system", "--show-domain-console", uid], True, "virt-manager"
        return None, False, "virt-viewer/virt-manager not installed | ثبّت virt-manager أولًا"
    if prov in ("vmware_desktop", "vmware_fusion", "vmware_workstation"):
        vmx = uid
        if state == "running" and which("vmware"):
            return ["vmware", vmx], True, "vmware"
        if which("vmrun"):
            return ["vmrun", "-T", "ws", "start", vmx, "gui"], False, "vmrun"
        return None, False, "VMware tools not on PATH | أدوات VMware غير موجودة في PATH"
    if prov == "hyperv":
        if which("vmconnect.exe"):
            return ["vmconnect.exe", "localhost", machine], True, "vmconnect"
        return None, False, "vmconnect not found | vmconnect غير موجود"
    if prov == "qemu":
        # vagrant-qemu starts the machine with -display none, so there is no window to open:
        # say why instead of "no support" (row 33, measured on a real VM 19 Dec).
        return None, False, ("the qemu provider runs the VM headless (no display) - use SSH | "
                             "مزوّد qemu بيشغّل الجهاز من غير شاشة - استخدم SSH")
    return None, False, ("no console support for provider %s | لا يوجد دعم للعرض الرسومي مع المزوّد %s" % (prov, prov))


def box_cmd(action, name="", extra=None):
    a = {"list": ["box", "list", "--machine-readable"],
         "add": ["box", "add", name], "remove": ["box", "remove", "--force", name],
         "update": ["box", "update"] + (["--box", name] if name else []),
         "prune": ["box", "prune", "--force"],
         "outdated": ["box", "outdated", "--global"]}[action]
    return a + list(extra or [])


_PLACEHOLDER = re.compile(r"%\([A-Za-z0-9_]+\)[a-zA-Z]|%!\([A-Za-z0-9_]+\)|%![a-zA-Z]\([A-Za-z0-9_]+\)")

NO_PROVIDER = ("No hypervisor provider is installed (VirtualBox / libvirt / VMware / Docker / Hyper-V). "
               "Install one and `vagrant up` will work. | "
               "لا يوجد provider مثبّت (VirtualBox / libvirt / VMware / Docker / Hyper-V). ثبّت واحدًا ثم سيعمل `vagrant up`.")


def has_placeholder(text):
    """True when vagrant printed its own message template without filling it."""
    return bool(_PLACEHOLDER.search(text or ""))


def machine_readable_message(text):
    """Pull the human message out of `vagrant ... --machine-readable` output.

    A machine-readable line is `ts,,type,data` or `ts,,type,data1,data2`. The
    full text of an error is on the `error-exit` line; `ui,error` is the short
    form. Nothing here is meant to be read by a person, so the panel prints the
    message itself rather than the machine's row."""
    best = ""
    for line in (text or "").splitlines():
        parts = line.split(",", 4)
        if len(parts) < 5 or parts[1] != "":
            continue
        if parts[2] == "error-exit":
            best = parts[4]
        elif parts[2] == "ui" and parts[3] == "error" and not best:
            best = parts[4]
    return best.replace("\\n", "\n").strip()


def screen_text(text):
    """What the user is shown. When vagrant prints an unfilled template
    (%(VAGRANT_COMMAND)s, %!(VAGRANT_COMMA) and friends) that becomes one
    sentence the user can act on; the raw text goes to the log only."""
    return T(NO_PROVIDER) if has_placeholder(text) else text


def raw_log(project, text):
    """Append the raw vagrant text to <project>/.zcode/vagrant-raw.log."""
    try:
        d = os.path.join(project or os.getcwd(), ".zcode")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "vagrant-raw.log")
        with open(p, "a", encoding="utf-8") as f:
            f.write("# %s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), (text or "").rstrip("\n")))
        return p
    except OSError:
        return ""


class VagrantPanel(QWidget):
    def __init__(self, get_cwd=lambda: os.getcwd(), run_in_terminal=None,
                 open_file=None, parent=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self.run_in_terminal = run_in_terminal or (lambda cmd, cwd=None: None)
        self.open_file = open_file or (lambda p: None)
        self.proc = None
        self._queued = None
        self._job, self._buf = None, ""
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Vagrant project folder | مجلد المشروع")
        self.folder.editingFinished.connect(self.refresh)
        b = QPushButton("…")
        b.clicked.connect(self._pick)
        self.refresh_btn = QPushButton("Refresh | تحديث")
        self.refresh_btn.clicked.connect(self.refresh)
        for w in (self.folder, b, self.refresh_btn):
            top.addWidget(w)
        top.setStretch(0, 1)
        lay.addLayout(top)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        prow = QHBoxLayout()
        prow.addWidget(QLabel("Providers | المزودات"))
        self.provider_lbl = QLabel("")
        self.provider_lbl.setWordWrap(True)
        prow.addWidget(self.provider_lbl, 1)
        lay.addLayout(prow)
        split = QSplitter(Qt.Vertical)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        self.tabs.tabBar().setExpanding(False)
        split.addWidget(self.tabs)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(5000)
        self.out.setPlaceholderText(
            "Output from vagrant lands here. | يظهر ناتج vagrant هنا.")
        outw = QWidget()
        ov = QVBoxLayout(outw)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(2)
        self.out_lbl = QLabel("Output | المخرجات")
        self.out_lbl.setObjectName("hint")
        ov.addWidget(self.out_lbl)
        ov.addWidget(self.out, 1)
        split.addWidget(outw)
        split.setSizes([380, 110])
        lay.addSpacing(8)
        lay.addWidget(split, 1)
        self._buttons = []
        self._build_machines()
        self._build_boxes()
        self._build_file()
        self._build_scan()
        self.cancel_btn = QPushButton("Cancel | إلغاء")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel)
        self.close_btn = QPushButton("Close | إغلاق")
        self.close_btn.clicked.connect(self._close_window)
        brow = QHBoxLayout()
        brow.addWidget(self.close_btn)
        brow.addWidget(self.cancel_btn, 1)
        lay.addLayout(brow)
        self._show_providers()

    # ---------- UI ----------
    def _btn(self, text, slot, group):
        b = QPushButton(text)
        b.clicked.connect(slot)
        self._buttons.append(b)
        group.addWidget(b)
        return b

    def _build_machines(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.mtree = QTreeWidget()
        self.mtree.setHeaderLabels(["Machine | الجهاز", "State | الحالة", "Provider | المزوّد"])
        self.mtree.setRootIsDecorated(False)
        self.mtree.setMinimumHeight(110)
        self.mtree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.mtree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.mtree.header().setMinimumSectionSize(130)
        self.mtree.itemSelectionChanged.connect(self._sel_changed)
        v.addWidget(self.mtree, 1)
        r1, r2 = QHBoxLayout(), QHBoxLayout()
        for text, act in (("Up | تشغيل", "up"), ("Halt | إيقاف", "halt"),
                          ("Suspend | تعليق", "suspend"), ("Resume | كمّل", "resume"),
                          ("Reload | إعادة تحميل", "reload"), ("Provision | تجهيز", "provision")):
            self._btn(text, lambda _=False, a=act: self.machine_action(a), r1)
        self._btn("SSH", self.ssh, r2)
        self._btn("Console | شاشة", self.console, r2)
        self._btn("Destroy | حذف الجهاز الافتراضي", self.destroy, r2)
        self._btn("Init… | جديد", self.init_project, r2)
        self._btn("Global status | كل المشاريع", lambda: self._run("global", machine_cmd("global")), r2)
        v.addLayout(r1)
        v.addLayout(r2)
        r3 = QHBoxLayout()
        self.snaps = QComboBox()
        self.snaps.setMinimumWidth(160)
        self.snaps.setToolTip(T("Snapshot | لقطة"))
        r3.addWidget(QLabel("Snapshot | لقطة"))
        r3.addWidget(self.snaps)
        self._btn("List snapshots | اللقطات", self.snap_list, r3)
        self._btn("Save snapshot | احفظ لقطة", self.snap_save, r3)
        self._btn("Restore | استعادة", self.snap_restore, r3)
        self._btn("Delete | حذف", self.snap_delete, r3)
        v.addLayout(r3)
        self.tabs.addTab(w, T("Machines | الأجهزة"))

    def _build_boxes(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.btree = QTreeWidget()
        self.btree.setHeaderLabels(["Box | الصندوق", "Provider | المزوّد", "Version | الإصدار"])
        self.btree.setRootIsDecorated(False)
        self.btree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.btree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.btree.header().setMinimumSectionSize(130)
        v.addWidget(self.btree, 1)
        r = QHBoxLayout()
        self._btn("Refresh | تحديث", self.box_list, r)
        self._btn("Add… | إضافة", self.box_add, r)
        self._btn("Remove | إزالة", self.box_remove, r)
        self._btn("Update box | حدّث الصندوق", self.box_update, r)
        self._btn("Prune | تنظيف", self.box_prune, r)
        v.addLayout(r)
        self.tabs.addTab(w, T("Boxes | حاويات"))

    def _build_file(self):
        w = QWidget()
        v = QVBoxLayout(w)
        r = QHBoxLayout()
        self.tpl = QComboBox()
        self.tpl.addItems(list(TEMPLATES))
        r.addWidget(self.tpl)
        self._btn("Insert template | قالب", self.insert_template, r)
        self._btn("Load | تحميل", self.load_file, r)
        self._btn("Save | حفظ", self.save_file, r)
        self._btn("Validate | تحقق", self.validate, r)
        self._btn("Open in editor | فتح في المحرر", self.open_in_editor, r)
        v.addLayout(r)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Vagrantfile")
        v.addWidget(self.editor, 1)
        self.tabs.addTab(w, "Vagrantfile")

    def _build_scan(self):
        w = QWidget()
        v = QVBoxLayout(w)
        r = QHBoxLayout()
        self.scan_root = QLineEdit("/")
        self.scan_root.setPlaceholderText("Scan root (default: whole disk /) | الجذر (الافتراضي: القرص كله /)")
        r.addWidget(self.scan_root, 1)
        self.scan_btn = QPushButton("Scan whole disk | فحص القرص بالكامل")
        self.scan_btn.clicked.connect(self.scan_start)
        r.addWidget(self.scan_btn)
        self.scan_stop_btn = QPushButton("Stop | إيقاف")
        self.scan_stop_btn.setEnabled(False)
        self.scan_stop_btn.clicked.connect(self.scan_stop)
        r.addWidget(self.scan_stop_btn)
        v.addLayout(r)
        self.scan_status = QLabel("Finds every Vagrant project on disk, including ones Z Code did not create. "
                                  "Double-click a result to open it. | يجد كل مشاريع Vagrant على القرص حتى التي لم تُنشأ من Z Code. انقر مرتين لفتح مشروع.")
        self.scan_status.setWordWrap(True)
        v.addWidget(self.scan_status)
        self.scan_tree = QTreeWidget()
        self.scan_tree.setHeaderLabels(["Project | المشروع", "Machines | الأجهزة", "Vagrantfile", "Source | المصدر"])
        self.scan_tree.setRootIsDecorated(False)
        self.scan_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.scan_tree.itemDoubleClicked.connect(self._scan_open)
        v.addWidget(self.scan_tree, 1)
        self._scan_items = {}
        self._scan_thread = None
        self.tabs.addTab(w, T("Scan disk | فحص القرص"))

    def _scan_row(self, d):
        it = self._scan_items.get(d["project"])
        if it is None:
            it = QTreeWidgetItem(["", "", "", ""])
            self._scan_items[d["project"]] = it
            self.scan_tree.addTopLevelItem(it)
        it.setText(0, d["project"])
        it.setText(1, ", ".join("%s (%s)" % (n, p) for n, p in d["machines"]) or "-")
        it.setText(2, "yes" if d["vagrantfile"] else "no")
        it.setText(3, d["source"])
        return it

    def scan_start(self, roots=None):
        if self._scan_thread is not None:
            return
        self.scan_tree.clear()
        self._scan_items = {}
        rt = [self.scan_root.text().strip() or "/"]
        self._scan_thread = _ScanThread(rt, self)
        self._scan_thread.found.connect(self._scan_row)
        self._scan_thread.done.connect(self._scan_done)
        self.scan_btn.setEnabled(False)
        self.scan_stop_btn.setEnabled(True)
        self.scan_status.setText(T("Scanning %s ... | جارٍ الفحص" % rt[0]))
        self._scan_thread.start()

    def scan_stop(self):
        if self._scan_thread:
            self._scan_thread.stop()

    def _scan_done(self, res):
        for d in res:
            self._scan_row(d)
        t = self._scan_thread
        self._scan_thread = None
        if t:
            t.wait(2000)
        self.scan_btn.setEnabled(True)
        self.scan_stop_btn.setEnabled(False)
        n_m = sum(len(d["machines"]) for d in res)
        self.scan_status.setText(T("%d project(s), %d machine(s) found | لقى %d مشروع و %d جهاز" % (len(res), n_m, len(res), n_m)))

    def _scan_open(self, item, _c=0):
        proj = item.text(0)
        if os.path.isdir(proj):
            self.folder.setText(proj)
            self.tabs.setCurrentIndex(0)
            self.refresh()

    def _sel_changed(self):
        if self.proc is None and self._target():
            self.snap_list()

    # ---------- state ----------
    def project(self):
        t = self.folder.text().strip()
        return t if t else (self.get_cwd() or "")

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "Vagrant", self.project())
        if d:
            self.folder.setText(d)
            self.refresh()

    def _show_providers(self):
        ps = detect_providers()
        self.provider_lbl.setText("  ".join(
            "%s: %s" % (p, "+" if ok else "-") for p, ok in ps))

    def _busy(self, on):
        for b in self._buttons + [self.refresh_btn]:
            b.setEnabled(not on)
        self.cancel_btn.setEnabled(on)

    def _close_window(self):
        """In a window this panel is not a dialog, so the bottom bar needs a
        button that really closes it; Cancel stays for a running job."""
        win = self.window()
        if win is not self:
            win.close()

    def _need_vagrant(self):
        if vagrant_path():
            return True
        self.status.setText(T("vagrant is not installed on this machine. | vagrant غير مثبّت."))
        return False

    def showEvent(self, e):
        super().showEvent(e)
        if not self.folder.text() and self.get_cwd():
            self.folder.setText(self.get_cwd())
            self.refresh()

    # ---------- process ----------
    def _run(self, job, args, quiet=False):
        if not self._need_vagrant():
            return False
        if self.proc is not None:
            if not quiet:                      # keep the user's action, run it next
                self._queued = (job, args, quiet)
                self.status.setText(T("a vagrant command is still running: your click is queued and runs next | "
                                      "هناك أمر vagrant لا يزال يعمل: تم حفظ نقرتك وستُنفَّذ بعده"))
            return False
        cwd = self.project()
        self._job, self._buf, self._quiet = job, "", quiet
        self._placeholder_seen = False
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(cwd if os.path.isdir(cwd) else os.getcwd())
        env = QProcessEnvironment.systemEnvironment()
        env.insert("VAGRANT_NO_COLOR", "1")
        env.insert("VAGRANT_FORCE_COLOR", "0")
        self.proc.setProcessEnvironment(env)
        self.proc.readyReadStandardOutput.connect(self._on_out)
        self.proc.readyReadStandardError.connect(self._on_err)
        self.proc.finished.connect(self._on_done)
        self.proc.errorOccurred.connect(self._on_error)
        if not quiet:
            self.out.appendPlainText("$ vagrant " + " ".join(args))
        self._busy(True)
        self.proc.start(vagrant_path(), args)
        return True

    def _emit(self, text):
        """Print vagrant's text, except an unfilled template: that is logged
        raw and shown as one sentence, once."""
        if not text or not text.strip():
            return
        if has_placeholder(text):
            raw_log(self.project(), text)
            if self._placeholder_seen:
                return
            self._placeholder_seen = True
            text = screen_text(text)
        self.out.appendPlainText(text.rstrip("\n"))

    def _emit_failure(self, buf):
        """A quiet machine-readable job failed: show the error message it
        carried, not the machine's row, and keep the raw text in the log."""
        msg = machine_readable_message(buf)
        if not msg:
            self._emit(buf)
            return
        if has_placeholder(msg):
            raw_log(self.project(), buf)
            if not self._placeholder_seen:
                self._placeholder_seen = True
                self.out.appendPlainText(screen_text(msg))
            return
        self.out.appendPlainText(msg)

    def _on_out(self):
        d = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._buf += d
        if not self._quiet:
            self._emit(d)

    def _on_err(self):
        d = bytes(self.proc.readAllStandardError()).decode("utf-8", "replace")
        self._emit(d)

    def _on_error(self, err):
        if err == QProcess.FailedToStart:
            self.status.setText(T("Could not start vagrant. | مقدرتش أشغل vagrant"))
            self._end()

    def _end(self):
        p, self.proc = self.proc, None
        if p is not None:
            p.deleteLater()
        self._busy(False)
        q, self._queued = self._queued, None
        if q:
            self._run(*q)

    def _on_done(self, code, _st):
        job, buf, quiet = self._job, self._buf, self._quiet
        self._end()
        # a failed command has to say why: vagrant's own message is the only
        # explanation there is, and a silent refresh used to throw it away
        if code != 0 and buf.strip() and quiet:
            self._emit_failure(buf)
        if job == "status":
            rows = machine_rows(buf)
            keep = self._target()
            self.mtree.clear()
            for r in rows:
                it = QTreeWidgetItem(list(r))
                self.mtree.addTopLevelItem(it)
                if r[0] == keep:
                    it.setSelected(True)
            set_textT(self.status, "%d machine(s). | الماكينات: %d" % (len(rows), len(rows)) if code == 0 else
                                T("vagrant status failed, see the output. | فشل vagrant status، راجع المخرجات."))
            if code == 0 and rows and self.proc is None:
                self.snap_list()
        elif job == "boxes":
            self.btree.clear()
            for r in box_rows(buf):
                self.btree.addTopLevelItem(QTreeWidgetItem(list(r)))
        elif job == "snaps":
            keep = self.snaps.currentText()
            self.snaps.clear()
            self.snaps.addItems(snapshot_names(buf))
            if keep:
                i = self.snaps.findText(keep)
                if i >= 0:
                    self.snaps.setCurrentIndex(i)
        elif job == "validate":
            self.status.setText(T("Vagrantfile is valid. | الملف سليم") if code == 0
                                else T("Validation failed, see output. | حدث خطأ، راجع المخرجات"))
        else:
            if not quiet:
                self.out.appendPlainText("[exit %d] %s" % (code, "done | تم" if code == 0 else "failed | فشل"))
            if job in ("up", "halt", "suspend", "resume", "reload", "destroy", "provision"):
                self.refresh()
            elif job.startswith("box-"):
                self.box_list()
            elif job.startswith("snap-"):
                self.snap_list()

    def cancel(self):
        if self.proc is not None:
            self.proc.kill()
            self.out.appendPlainText("[cancelled] | [تم الإلغاء]")

    # ---------- actions ----------
    def refresh(self, *_):
        self._show_providers()
        if self.proc is not None:
            return
        if not find_vagrantfile(self.project()):
            self.mtree.clear()
            self.status.setText(T("No Vagrantfile in this folder: use Init or pick another folder. | "
                                "لا يوجد Vagrantfile هنا."))
            return
        self.load_file(quiet=True)
        self._run("status", machine_cmd("status"), quiet=True)

    def _target(self):
        it = self.mtree.selectedItems()
        return it[0].text(0) if it else ""

    def machine_action(self, act):
        self._run(act, machine_cmd(act, self._target()))

    def destroy(self):
        t = self._target() or "all machines in this project | كل الأجهزة"
        r = confirm.ask(self, "Destroy | حذف الجهاز الافتراضي",
                                 "Destroy %s? This deletes the VM and its disk. | سيُحذف %s وقرصه. هل تريد المتابعة؟" % (t, t))
        if r:
            self._run("destroy", machine_cmd("destroy", self._target()))

    def ssh(self):
        if not self._need_vagrant():
            return
        t = self._target()
        if os.environ.get("ZC_MUTATE_33") == "1":
            self.run_in_terminal("vagrant status", self.project())
            return
        self.run_in_terminal("vagrant ssh" + (" " + t if t else ""), self.project())

    def console(self):
        """Open the selected VM's display in its provider's GUI (VirtualBox window,
        virt-viewer/virt-manager, VMware Workstation, Hyper-V vmconnect)."""
        it = self.mtree.selectedItems()
        if not it:
            self.status.setText(T("Pick a machine first. | اختر جهازًا أولًا"))
            return
        row = it[0]
        argv, detached, note = machine_console(self.project(), row.text(0), row.text(2), row.text(1))
        if not argv:
            self.status.setText(note)
            return
        if detached:
            ok = QProcess.startDetached(argv[0], argv[1:], self.project())
            self.status.setText((T("opening the console via %s … | بفتح الشاشة عن طريق %s …" % (note, note)))
                                if ok else (T("could not start %s | تعذّر تشغيل %s" % (note, note))))
        else:
            self._run("console", argv)

    def init_project(self):
        d = self.project()
        if not os.path.isdir(d):
            self.status.setText(T("Pick a folder first. | اختر مجلدًا"))
            return
        if find_vagrantfile(d):
            self.status.setText(T("A Vagrantfile already exists here; Z Code will not overwrite it. | "
                                "يوجد Vagrantfile بالفعل، ولن يُستبدل."))
            return
        box, ok = QInputDialog.getText(self, "vagrant init", "Box (e.g. ubuntu/jammy64) | اسم الصندوق")
        box = box.strip()
        if ok and valid_name(box):
            self._run("init", ["init", box])
        elif ok:
            self.status.setText(T("Invalid box name. | اسم غير صالح"))

    def _snap_name(self, title):
        n, ok = QInputDialog.getText(self, title, "Snapshot name | اسم اللقطة")
        n = n.strip()
        if ok and not valid_name(n):
            self.status.setText(T("Invalid snapshot name. | اسم غير صالح"))
            return ""
        return n if ok else ""

    def snap_list(self):
        self._run("snaps", machine_cmd("snap-list", self._target()), quiet=True)

    def snap_save(self):
        n = self._snap_name("Snapshot")
        if n:
            self._run("snap-save", machine_cmd("snap-save", self._target(), [n]))

    def snap_restore(self):
        n = self.snaps.currentText().strip()
        if not valid_name(n):
            self.status.setText(T("Pick a snapshot first (List snapshots). | اختر لقطةً"))
            return
        self._run("snap-restore", machine_cmd("snap-restore", self._target(), [n]))

    def snap_delete(self):
        n = self.snaps.currentText().strip()
        if not valid_name(n):
            return
        if confirm.ask(self, "Delete", "Delete snapshot %s? | تمسح اللقطة؟" % n):
            self._run("snap-delete", machine_cmd("snap-delete", self._target(), [n]))

    # boxes
    def box_list(self):
        self._run("boxes", box_cmd("list"), quiet=True)

    def _box(self):
        it = self.btree.selectedItems()
        return it[0].text(0) if it else ""

    def box_add(self):
        n, ok = QInputDialog.getText(self, "box add", "Box name or URL | اسم الصندوق")
        n = n.strip()
        if ok and valid_name(n):
            self._run("box-add", box_cmd("add", n))
        elif ok:
            self.status.setText(T("Invalid box name. | اسم غير صالح"))

    def box_remove(self):
        n = self._box()
        if n and confirm.ask(self, "box remove", "Remove box %s? | تمسح الصندوق؟" % n):
            self._run("box-remove", box_cmd("remove", n))

    def box_update(self):
        self._run("box-update", box_cmd("update", self._box()))

    def box_prune(self):
        if confirm.ask(self, "box prune", "Remove old unused box versions? | تمسح النسخ القديمة؟"):
            self._run("box-prune", box_cmd("prune"))

    # Vagrantfile
    def insert_template(self):
        if self.editor.toPlainText().strip():
            if not confirm.ask(self, "Template", "Replace the editor text? | تستبدل النص؟"):
                return
        self.editor.setPlainText(TEMPLATES[self.tpl.currentText()])

    def load_file(self, quiet=False, *_):
        p = find_vagrantfile(self.project())
        if p:
            with open(p, encoding="utf-8", errors="replace") as f:
                self.editor.setPlainText(f.read())

    def save_file(self):
        d = self.project()
        if not os.path.isdir(d):
            return
        path = os.path.join(d, "Vagrantfile")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.editor.toPlainText())
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def validate(self):
        self.save_file()
        self._run("validate", machine_cmd("validate"))

    def open_in_editor(self):
        p = find_vagrantfile(self.project())
        if p:
            self.open_file(p)
