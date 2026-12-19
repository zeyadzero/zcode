"""One page for the runtime environments (row 284): WSL distros, virtual machines and SSH boxes.

Ziyad's design: the environment is a choice in the UI, saved with the app's own settings - there
is no config file to edit and nothing that needs a text editor. The page takes the discovery
result as data so it can be checked without a Windows box; `discover()` is the only part that
touches the machine.
"""
import os
import shutil
import subprocess

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
from PyQt5.QtCore import QSettings

from . import wslenv as W
from .i18n import T

TIMEOUT = 8


def _run(argv):
    """A probe that answers or says nothing - it never raises into the UI."""
    try:
        p = subprocess.run(argv, capture_output=True, timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return ""
    raw = p.stdout or b""
    for enc in ("utf-16-le", "utf-8"):
        try:
            text = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        if text.count("\x00") == 0 and text.strip():
            return text
    return raw.decode("utf-8", "replace")


def discover():
    """What this machine actually has. Every probe that finds nothing returns nothing."""
    out = {"distros": [], "status": {}, "vms": [], "hosts": [], "programs": []}
    if shutil.which("wsl.exe") or shutil.which("wsl"):
        exe = "wsl.exe" if shutil.which("wsl.exe") else "wsl"
        out["distros"] = W.parse_distros(_run([exe, "-l", "-v"]))
        out["status"] = W.parse_status(_run([exe, "--status"]))
    if shutil.which("VBoxManage"):
        out["programs"].append("virtualbox")
        out["vms"] += W.parse_vbox_vms(_run(["VBoxManage", "list", "vms"]))
    if shutil.which("vmrun"):
        out["programs"].append("vmware")
        out["vms"] += W.parse_vmrun_list(_run(["vmrun", "list"]))
    cfg = os.path.join(os.path.expanduser("~"), ".ssh", "config")
    if os.path.isfile(cfg):
        try:
            out["hosts"] = W.parse_ssh_config(open(cfg, encoding="utf-8", errors="replace").read())
        except OSError:
            out["hosts"] = []
    return out


class EnvironmentsPage(QWidget):
    def __init__(self, settings=None, distros=None, vms=None, hosts=None, programs=None,
                 parent=None):
        super().__init__(parent)
        self.settings = settings or QSettings("Zeyad", "Z Code")
        self.store = W.EnvStore(self.settings)
        self.docker_seen = any(W.is_docker_desktop(d.get("name", "")) for d in (distros or []))
        self.distros = [d for d in (distros or []) if not W.is_docker_desktop(d.get("name", ""))]
        self.vms = list(vms or [])
        self.hosts = list(hosts or [])
        self.programs = list(programs or [])

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.hint = QLabel(T("Where Z Code runs: a WSL distro, a virtual machine, an SSH server, "
                             "or Windows itself. | فين Z Code بيشتغل: توزيعة WSL، أو جهاز وهمي، "
                             "أو خادم SSH، أو ويندوز نفسه."))
        self.hint.setWordWrap(True)
        row.addWidget(self.hint, 1)
        self.refresh = QPushButton(T("Scan again | افحص تاني"))
        # row 281/288: before anything is installed the app says an administrator is needed and
        # a restart may follow - the sentence is the same one the install flow shows.
        self.refresh.setToolTip(T(W.MSG["needs_admin_restart"]))
        row.addWidget(self.refresh)
        lay.addLayout(row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([T("Environment | البيئة"), T("Kind | النوع"),
                                              T("State | الحالة")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        lay.addWidget(self.table, 1)

        row2 = QHBoxLayout()
        # row 301: a stopped machine can be started from the list, with the command its own
        # program takes - never a made-up one
        self.start_btn = QPushButton(T("Start this machine | شغّل هذا الجهاز"))
        self.start_btn.setEnabled(False)
        row2.addWidget(self.start_btn)
        self.use = QPushButton(T("Use this environment | استخدم هذه البيئة"))
        self.use.setObjectName("accent")
        row2.addWidget(self.use)
        row2.addStretch(1)
        lay.addLayout(row2)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        self._rows = []
        self._vm_rows = []
        self._fill()
        self.refresh.clicked.connect(self.rescan)
        self.start_btn.clicked.connect(self.start_selected)
        self.table.itemSelectionChanged.connect(self._update_start)
        self.use.clicked.connect(lambda: self.pick(self.table.currentRow()))

    # ---- data -------------------------------------------------------------------------
    def _rows_from(self, distros, vms, hosts):
        rows = []
        for d in distros or []:
            if W.is_docker_desktop(d.get("name", "")):
                continue
            rows.append({"kind": "wsl", "name": d.get("name", ""),
                         "label": d.get("name", ""), "state": d.get("state", "")})
        for v in vms or []:
            state = W.vm_state_name(v.get("state")) if v.get("state") is not None else ""
            rows.append({"kind": "vm", "name": v.get("name", ""),
                         "label": v.get("name", ""), "state": state, "vm": v})
        for h in hosts or []:
            rows.append({"kind": "ssh", "name": h.get("name", ""), "label": h.get("name", ""),
                         "state": h.get("hostname", "")})
        return rows

    def _fill(self):
        self._rows = self._rows_from(self.distros, self.vms, self.hosts)
        self.table.setRowCount(len(self._rows))
        current = self.store.current()
        for i, r in enumerate(self._rows):
            self.table.setItem(i, 0, QTableWidgetItem(r["label"]))
            self.table.setItem(i, 1, QTableWidgetItem(r["kind"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["state"]))
            if self.store.key_of(r) == current:
                self.table.selectRow(i)
        self.status.setText(self.status_text())

    def status_text(self):
        if not self.distros:
            return W.MSG["no_distro"]
        parts = []
        if getattr(self, "docker_seen", False):
            parts.append(W.MSG["docker_desktop_note"])
        if not self.vms:
            parts.append(self.vm_note())
        if not self.hosts:
            parts.append(W.MSG["no_ssh_hosts"])
        return " · ".join(p for p in parts if p)

    def vm_note(self):
        return W.vm_program_note(self.programs)

    def row_count(self):
        return len(self._rows)

    def kind_at(self, i):
        return self._rows[i]["kind"] if 0 <= i < len(self._rows) else ""

    def key_at(self, i):
        return self.store.key_of(self._rows[i]) if 0 <= i < len(self._rows) else ""

    # ---- actions ----------------------------------------------------------------------
    def pick(self, i):
        if not (0 <= i < len(self._rows)):
            self.status.setText(W.MSG["env_unavailable"])
            return False
        env = self._rows[i]
        self.store.add({"kind": env["kind"], "name": env["name"], "label": env["label"]})
        self.store.set_current(self.store.key_of(env))
        self.settings.setValue("env/terminal", self.store.key_of(env))
        self.status.setText(T("This environment is the one Z Code runs in. | "
                              "هذه هي البيئة التي يعمل فيها Z Code."))
        return True

    def rescan(self):
        got = discover()
        self.docker_seen = any(W.is_docker_desktop(d.get("name", "")) for d in got["distros"])
        self.distros = [d for d in got["distros"] if not W.is_docker_desktop(d.get("name", ""))]
        self.vms = got["vms"]
        self.hosts = got["hosts"]
        self.programs = got["programs"]
        self._fill()

    # ---- row 301 ----------------------------------------------------------------------
    def start_command(self, i):
        """The command that starts this machine, or nothing when it is not a stopped machine."""
        if not (0 <= i < len(self._rows)):
            return []
        row = self._rows[i]
        vm = row.get("vm") or {}
        if row.get("kind") != "vm":
            return []
        if vm.get("state") in (2, None):
            return []
        return W.start_vm_argv(vm)

    def _update_start(self):
        self.start_btn.setEnabled(bool(self.start_command(self.table.currentRow())))

    def start_selected(self):
        argv = self.start_command(self.table.currentRow())
        if not argv:
            return False
        self.status.setText(T("Starting: %s | جاري التشغيل: %s") % " ".join(argv))
        if os.name == "nt":
            subprocess.Popen(argv)
        return True
