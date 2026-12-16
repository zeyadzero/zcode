"""3.35.0 Linux tab: SysAdmin (existing) | Overview | systemd services+timers |
process manager | disk analyzer | Perms (existing) | backup (restic/borg) |
SSH config editor.

Real tools only, read-first: inspections run directly; anything that changes
the system shows the exact command and asks first. No credentials stored -
backup commands run in the terminal so restic/borg ask for secrets themselves.
"""
import os
import re
import shutil

from PyQt5.QtCore import Qt
from . import confirm
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTabWidget, QLineEdit, QTableWidget, QTableWidgetItem,
                             QSpinBox, QPlainTextEdit, QMessageBox, QFileDialog,
                             QComboBox)

from .i18n import T, set_textT
from .panels import CmdRunner
from .sysadminpanel import SysAdminPanel
from .permspanel import PermsPanel


# ---------- pure helpers (unit-tested) ----------

def parse_meminfo(text):
    """/proc/meminfo -> (total_mb, used_mb)."""
    vals = {}
    for line in text.splitlines():
        m = re.match(r"(\w+):\s+(\d+) kB", line)
        if m:
            vals[m.group(1)] = int(m.group(2))
    total = vals.get("MemTotal", 0) // 1024
    avail = vals.get("MemAvailable", 0) // 1024
    return total, total - avail


def parse_df(text):
    """df -P output -> [(filesystem, size, used, pct, mount)]."""
    out = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 6:
            out.append((parts[0], parts[1], parts[2], parts[4], parts[5]))
    return out


def parse_systemctl_services(text):
    """systemctl list-units --type=service --no-legend -> [(unit, load, active, sub, desc)]."""
    out = []
    for line in text.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 4 and parts[0].endswith(".service"):
            out.append((parts[0], parts[1], parts[2], parts[3],
                        parts[4] if len(parts) > 4 else ""))
    return out


def parse_timers(text):
    """systemctl list-timers --no-legend -> [(next, left, unit)]."""
    out = []
    for line in text.splitlines():
        m = re.search(r"(\S+\.timer)", line)
        if not m:
            continue
        parts = line.split()
        nxt = " ".join(parts[:3]) if len(parts) >= 3 else line[:24]
        left = parts[4] if len(parts) >= 5 else ""
        out.append((nxt, left, m.group(1)))
    return out


def read_processes(limit=50):
    """Top processes by RSS from /proc: [(pid, user, rss_mb, name)].

    Windows has no /proc at all: os.listdir raises FileNotFoundError (WinError 3)
    and that happened inside MainWindow.__init__, so the window never appeared.
    No /proc is not an error here - the page shows no processes, like it shows "?"
    for the other facts it cannot read.
    """
    out = []
    try:
        pids = os.listdir("/proc")
    except OSError:
        return []
    for pid in pids:
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/status" % pid) as f:
                st = f.read()
            name = re.search(r"^Name:\s*(.+)$", st, re.M).group(1)
            uid = None
            m = re.search(r"^Uid:\s*(\d+)", st, re.M)
            uid = m.group(1) if m else "?"
            rss = re.search(r"^VmRSS:\s*(\d+) kB", st, re.M)
            rss_mb = int(rss.group(1)) // 1024 if rss else 0
            try:
                user = os.pwuid = __import__("pwd").getpwuid(int(uid)).pw_name
            except Exception:
                user = uid
            out.append((int(pid), user, rss_mb, name))
        except (OSError, AttributeError):
            continue
    out.sort(key=lambda r: -r[2])
    return out[:limit]


def overview_facts():
    """uname + /proc facts for the Overview page.

    Windows has no os.uname and no /proc, and this page is opened while the main
    window is being built - so the missing call did not degrade one page, it kept
    the whole window from appearing (row 278, the fourth defect found by running
    the exe). platform.uname() answers the same two fields everywhere, and every
    /proc read below already falls back to "?".
    """
    try:
        u = os.uname()
    except AttributeError:
        import platform as _platform
        _p = _platform.uname()
        # platform.uname() calls the field "node", os.uname() calls it "nodename"
        u = type("_Uname", (), {"nodename": _p.node, "release": _p.release})()
    total, used = 0, 0
    try:
        with open("/proc/meminfo") as f:
            total, used = parse_meminfo(f.read())
    except OSError:
        pass
    uptime = ""
    try:
        with open("/proc/uptime") as f:
            secs = float(f.read().split()[0])
        uptime = "%dd %dh %dm" % (secs // 86400, (secs % 86400) // 3600, (secs % 3600) // 60)
    except OSError:
        pass
    distro = ""
    try:
        with open("/etc/os-release") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    distro = line.split("=", 1)[1].strip().strip('"')
                    break
    except OSError:
        pass
    load = ""
    try:
        load = " ".join("%.2f" % x for x in os.getloadavg())
    except (OSError, AttributeError):
        pass
    return [
        ("host | المضيف", u.nodename),
        ("distro | التوزيعة", distro or "?"),
        ("kernel | النواة", u.release),
        ("uptime | زمن التشغيل", uptime or "?"),
        ("CPU", "%d cores | أنوية" % (os.cpu_count() or 1)),
        ("memory | الذاكرة", "%d / %d MB" % (used, total)),
        ("Load average | الحمل", load or "?"),
    ]


def ssh_config_hosts(text):
    """~/.ssh/config -> [(host_pattern, [kv lines])] rough summary."""
    hosts = []
    cur = None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"(?i)host\s+(.+)", s)
        if m:
            cur = (m.group(1), [])
            hosts.append(cur)
        elif cur is not None:
            cur[1].append(s)
    return hosts


# ---------- pages ----------

class OverviewPage(QWidget):
    def __init__(self, parent=None, facts_fn=None):
        super().__init__(parent)
        self._facts_fn = facts_fn or overview_facts
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["item | العنصر", "value | القيمة"])
        self.table.horizontalHeader().setStretchLastSection(True)
        # no row-number column and the label column sized to its content, so the
        # value column always ends inside the panel instead of running past it
        self.table.verticalHeader().setVisible(False)
        from PyQt5.QtWidgets import QHeaderView
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        ref = QPushButton("Refresh | تحديث")
        ref.setObjectName("accent")
        ref.clicked.connect(self.reload)
        lay.addWidget(ref)
        self.reload()

    def reload(self):
        facts = self._facts_fn()
        self.table.setRowCount(len(facts))
        for i, (k, v) in enumerate(facts):
            self.table.setItem(i, 0, QTableWidgetItem(T(k)))
            self.table.setItem(i, 1, QTableWidgetItem(T(str(v))))


class SystemdPage(CmdRunner):
    """Services + timers. Actions show the exact command and ask first."""

    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        note = QLabel("Inspect services and timers. Start/stop/restart show the exact "
                      "command first; systemctl itself asks for admin rights when needed. | "
                      "اعرض الخدمات والمؤقتات. التشغيل/الإيقاف يعرض الأمر أولًا، و systemctl نفسه يطلب صلاحيات المدير.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("filter services | فلتر الخدمات")
        self.filter.textChanged.connect(self._render)
        row.addWidget(self.filter, 1)
        go = QPushButton("Load services | جلب الخدمات")
        go.setObjectName("accent")
        go.clicked.connect(self.load)
        row.addWidget(go)
        tim = QPushButton("Timers | المؤقتات")
        tim.clicked.connect(self.load_timers)
        row.addWidget(tim)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["unit | الوحدة", "state | الحالة", "sub", "description | الوصف"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        lay.addWidget(self.table, 1)
        row2 = QHBoxLayout()
        for label, action in (("Start | تشغيل", "start"), ("Stop | إيقاف", "stop"),
                              ("Restart | إعادة تشغيل", "restart"), ("Status | الحالة", "status")):
            b = QPushButton(label)
            b.clicked.connect(lambda _c=False, a=action: self._act(a))
            row2.addWidget(b)
        lay.addLayout(row2)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(10000)
        lay.addWidget(self.out, 1)
        self._units = []

    def load(self):
        self.run(["systemctl", "list-units", "--type=service", "--all",
                  "--no-legend", "--no-pager"], on_done=self._got)

    def load_timers(self):
        self.run(["systemctl", "list-timers", "--all", "--no-legend", "--no-pager"],
                 on_done=self._got_timers)

    def _got(self, out, code):
        self._units = parse_systemctl_services(out)
        self._kind = "services"
        self._render()

    def _got_timers(self, out, code):
        rows = parse_timers(out)
        self._units = []
        self._kind = "timers"
        self.table.setRowCount(len(rows))
        for i, (nxt, left, unit) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(unit))
            self.table.setItem(i, 1, QTableWidgetItem(nxt))
            self.table.setItem(i, 2, QTableWidgetItem(left))
            self.table.setItem(i, 3, QTableWidgetItem(""))

    def _render(self):
        if getattr(self, "_kind", "services") != "services":
            return
        f = self.filter.text().strip().lower()
        rows = [u for u in self._units if not f or f in u[0].lower()]
        self.table.setRowCount(len(rows))
        for i, (unit, load, active, sub, desc) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(unit))
            self.table.setItem(i, 1, QTableWidgetItem(active))
            self.table.setItem(i, 2, QTableWidgetItem(sub))
            self.table.setItem(i, 3, QTableWidgetItem(desc))

    def _selected_unit(self):
        r = self.table.currentRow()
        it = self.table.item(r, 0) if r >= 0 else None
        return it.text() if it else None

    def _act(self, action):
        unit = self._selected_unit()
        if not unit:
            self.out.setPlainText(T("select a unit first | اختر خدمة أولًا"))
            return
        args = ["systemctl", action, unit]
        if action != "status":
            r = confirm.ask(
                self, T("Confirm | تأكيد"),
                T("run exactly: | سيُنفَّذ بالضبط:") + "\n" + " ".join(args))
            if not r:
                return
        self.run(args, on_done=lambda o, c: self.out.setPlainText(o))


class ProcessPage(QWidget):
    def __init__(self, parent=None, reader=None, killer=None):
        super().__init__(parent)
        self._reader = reader or read_processes
        self._killer = killer or os.kill
        lay = QVBoxLayout(self)
        # the filter row ends in two buttons; without an inner margin the last
        # one sits flush against the panel edge and reads as clipped
        lay.setContentsMargins(10, 6, 10, 6)
        note = QLabel("Top processes by memory. Kill asks first and shows the PID. | "
                      "أعلى العمليات استهلاكًا للذاكرة. الإنهاء يطلب تأكيدًا ويعرض PID.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("filter | فلتر")
        self.filter.textChanged.connect(self._render)
        row.addWidget(self.filter, 1)
        ref = QPushButton("Refresh | تحديث")
        ref.setObjectName("accent")
        ref.clicked.connect(self.reload)
        row.addWidget(ref)
        kill = QPushButton("Kill | إنهاء")
        kill.clicked.connect(self._kill)
        row.addWidget(kill)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["PID", "user | المستخدم", "RSS MB | الذاكرة (MB)", "name | الاسم"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self.reload()

    def reload(self):
        self._rows = self._reader()
        self._render()

    def _render(self):
        f = self.filter.text().strip().lower()
        rows = [r for r in self._rows if not f or f in r[3].lower()]
        self.table.setRowCount(len(rows))
        for i, (pid, user, rss, name) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(pid)))
            self.table.setItem(i, 1, QTableWidgetItem(user))
            self.table.setItem(i, 2, QTableWidgetItem(str(rss)))
            self.table.setItem(i, 3, QTableWidgetItem(name))

    def _kill(self):
        r = self.table.currentRow()
        it = self.table.item(r, 0) if r >= 0 else None
        if not it:
            self.status.setText(T("select a process first | اختر عملية أولًا"))
            return
        pid = int(it.text())
        name = self.table.item(r, 3).text()
        ans = confirm.ask(
            self, T("Confirm kill | تأكيد الإنهاء"),
            T("send SIGTERM to | إرسال SIGTERM لـ") + " %s (PID %d)?" % (name, pid))
        if not ans:
            return
        try:
            import signal
            self._killer(pid, signal.SIGTERM)
            self.status.setText(T("SIGTERM sent to | أُرسلت SIGTERM إلى") + " %d" % pid)
            self.reload()
        except (OSError, ValueError) as e:
            self.status.setText(T("kill failed | فشل الإنهاء") + ": " + str(e))


class DiskPage(CmdRunner):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        go = QPushButton("Filesystems | أنظمة الملفات")
        go.setObjectName("accent")
        go.clicked.connect(self.load_df)
        row.addWidget(go)
        self.path = QLineEdit(os.path.expanduser("~"))
        row.addWidget(self.path, 1)
        pick = QPushButton("…")
        pick.setFixedWidth(32)
        pick.clicked.connect(self._pick)
        row.addWidget(pick)
        du = QPushButton("Biggest folders | أكبر المجلدات")
        du.clicked.connect(self.load_du)
        row.addWidget(du)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["filesystem/path | القرص", "size | الحجم", "used | المستخدَم", "use% | النسبة"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table, 1)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(10000)
        lay.addWidget(self.out, 1)

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, T("folder | مجلد"), self.path.text())
        if d:
            self.path.setText(d)

    def load_df(self):
        self.run(["df", "-P", "-h", "-x", "tmpfs", "-x", "devtmpfs"],
                 on_done=self._got_df)

    def load_du(self):
        p = self.path.text().strip() or os.path.expanduser("~")
        self.run(["du", "-x", "-h", "--max-depth=1", p], on_done=self._got_du)

    def _got_df(self, out, code):
        rows = parse_df(out)
        self.table.setRowCount(len(rows))
        for i, (fs, size, used, pct, mount) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(fs + " -> " + mount))
            self.table.setItem(i, 1, QTableWidgetItem(size))
            self.table.setItem(i, 2, QTableWidgetItem(used))
            self.table.setItem(i, 3, QTableWidgetItem(pct))

    def _got_du(self, out, code):
        lines = [l for l in out.splitlines() if l.strip()]
        self.table.setRowCount(len(lines))
        for i, l in enumerate(lines):
            parts = l.split(None, 1)
            self.table.setItem(i, 0, QTableWidgetItem(parts[1] if len(parts) > 1 else ""))
            self.table.setItem(i, 1, QTableWidgetItem(parts[0]))


class BackupPage(QWidget):
    """restic/borg helper: detects the tool, builds the command, and runs it in
    the app terminal so the tool itself asks for the repository password -
    Z Code never sees or stores it."""

    def __init__(self, parent=None, run_in_terminal=None, which=None):
        super().__init__(parent)
        self._run_in_terminal = run_in_terminal
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        tool = self._which("restic") or self._which("borg")
        self._tool = "restic" if self._which("restic") else ("borg" if self._which("borg") else None)
        en = ("restic found" if self._tool == "restic"
              else "borg found" if self._tool == "borg"
              else "Neither restic nor borg is installed. Install one and reopen this tab.")
        ar = ("restic موجود" if self._tool == "restic"
              else "borg موجود" if self._tool == "borg"
              else "لا restic ولا borg متثبتين. ثبّت واحد وأعد فتح التاب.")
        note = QLabel()
        set_textT(note,
                  en + " - commands run in the terminal; the tool asks for the password itself, nothing is stored. | "
                  + ar + " - الأوامر تعمل في الطرفية؛ الأداة نفسها تسأل عن كلمة المرور ولا شيء يُحفظ.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        form = QVBoxLayout()
        self.repo = QLineEdit()
        self.repo.setPlaceholderText("repository path e.g. /mnt/backup/repo | مسار المخزن")
        form.addWidget(self.repo)
        self.src = QLineEdit(os.path.expanduser("~"))
        self.src.setPlaceholderText("what to back up | ما الذي تُؤخذ منه نسخة")
        form.addWidget(self.src)
        lay.addLayout(form)
        row = QHBoxLayout()
        for label, kind in (("Init repo | تهيئة المستودع", "init"), ("Backup now | انسخ", "backup"),
                            ("Snapshots | النسخ", "snapshots")):
            b = QPushButton(label)
            b.clicked.connect(lambda _c=False, k=kind: self._go(k))
            row.addWidget(b)
        lay.addLayout(row)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        lay.addWidget(self.preview, 1)
        for kind in ("init", "backup", "snapshots"):
            pass

    def build_cmd(self, kind):
        repo = self.repo.text().strip()
        src = self.src.text().strip()
        if self._tool == "restic":
            base = ["restic", "-r", repo]
            return {"init": base + ["init"],
                    "backup": base + ["backup", src],
                    "snapshots": base + ["snapshots"]}[kind]
        if self._tool == "borg":
            return {"init": ["borg", "init", "--encryption=repokey", repo],
                    "backup": ["borg", "create", repo + "::{hostname}-{now}", src],
                    "snapshots": ["borg", "list", repo]}[kind]
        return None

    def _go(self, kind):
        args = self.build_cmd(kind)
        if not args:
            self.preview.setPlainText(T("no supported backup tool installed | لا توجد أداة نسخ مثبّتة"))
            return
        if not self.repo.text().strip():
            self.preview.setPlainText(T("type the repository path first | اكتب مسار المستودع أولًا"))
            return
        cmdline = " ".join(args)
        r = confirm.ask(
            self, T("Run in terminal | تشغيل في الطرفية"),
            T("run exactly (the tool asks for the password itself): | سيُنفَّذ بالضبط (الأداة تسأل عن كلمة المرور):") + "\n" + cmdline)
        if not r:
            return
        self.preview.setPlainText("$ " + cmdline)
        if self._run_in_terminal:
            self._run_in_terminal(cmdline)


class SSHConfigPage(QWidget):
    def __init__(self, parent=None, path=None, runner=None):
        super().__init__(parent)
        self._path = path or os.path.expanduser("~/.ssh/config")
        lay = QVBoxLayout(self)
        note = QLabel("Edit ~/.ssh/config directly. Save keeps a one-time .bak copy. | "
                      "عدّل ملف ~/.ssh/config مباشرة. الحفظ يُبقي نسخة .bak.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        row = QHBoxLayout()
        load = QPushButton("Reload | إعادة تحميل")
        load.clicked.connect(self.reload)
        row.addWidget(load)
        save = QPushButton("Save | حفظ")
        save.setObjectName("accent")
        save.clicked.connect(self.save)
        row.addWidget(save)
        self.hosts = QLabel("")
        row.addWidget(self.hosts, 1)
        lay.addLayout(row)
        self.edit = QPlainTextEdit()
        lay.addWidget(self.edit, 1)
        self.reload()

    def reload(self):
        try:
            with open(self._path) as f:
                text = f.read()
        except OSError:
            text = ""
        self.edit.setPlainText(text)
        hosts = ssh_config_hosts(text)
        self.hosts.setText(T("%d host block(s) | المضيفون: %d" % (len(hosts), len(hosts))) +
                           (": " + ", ".join(h for h, _ in hosts[:8]) if hosts else ""))

    def save(self):
        text = self.edit.toPlainText()
        from .danger import ask
        if not ask(self, "Save SSH config | حفظ إعدادات SSH",
                   "%s will be overwritten. A copy is kept as %s.bak. | "
                   "سيُكتب فوق %s وتُحفظ نسخة منه باسم %s.bak." % (self._path, self._path, self._path, self._path)):
            return
        try:
            if os.path.isfile(self._path):
                shutil.copy2(self._path, self._path + ".bak")
            with open(self._path, "w") as f:
                f.write(text)
            self.hosts.setText(T("saved | تم الحفظ"))
            from .savefeedback import saved
            saved(self, self._path, note=T("نسخة من القديم: %s.bak | previous copy: %s.bak" % (self._path, self._path)))
        except OSError as e:
            self.hosts.setText(T("save failed | فشل الحفظ") + ": " + str(e))
        self.reload()


class LinuxTabsPanel(QWidget):
    """The Linux tool: everything about the machine in flat sub-tabs."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        from .scrolltabs import ScrollTabs   # pages scroll, so a narrow dock never widens the panel
        self.tabs = ScrollTabs()
        lay.addWidget(self.tabs)
        self.overview = OverviewPage()
        self.sysadmin = SysAdminPanel()
        self.systemd = SystemdPage()
        self.procs = ProcessPage()
        self.disks = DiskPage()
        self.perms = PermsPanel()
        self.backup = BackupPage(run_in_terminal=run_in_terminal)
        self.sshconfig = SSHConfigPage()
        from .firewallpanel import FirewallTabs
        self.firewall = FirewallTabs(run_in_terminal=run_in_terminal)
        self.tabs.addTab(self.overview, T("Overview | نظرة عامة"))
        self.tabs.addTab(self.sysadmin, T("SysAdmin | نظام"))
        self.tabs.addTab(self.systemd, T("systemd | الخدمات"))
        self.tabs.addTab(self.procs, T("Processes | العمليات"))
        self.tabs.addTab(self.disks, T("Disks | الأقراص"))
        self.tabs.addTab(self.perms, T("Perms | الصلاحيات"))
        self.tabs.addTab(self.backup, T("Backup | نسخ احتياطي"))
        self.tabs.addTab(self.sshconfig, T("SSH config | إعداد SSH"))
        self.tabs.addTab(self.firewall, T("Firewall | جدار الحماية"))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self.__dict__.get("sysadmin") or object.__getattribute__(self, "sysadmin"), name)
