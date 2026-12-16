"""SysAdmin suite: RHCSA (RH124 + RH134) topics mapped to the host distro
through distro_adapter. Ubuntu tools are the primary mapping (apt/dpkg,
ufw/nftables, netplan/NetworkManager, AppArmor, systemd, LVM, cron/at, ssh,
journald, NFS/Samba); Fedora/RHEL equivalents come from the adapter.
Preset buttons are read-only inspections; anything that changes the system
is typed explicitly in the custom command box."""
import shlex
import shutil
from .i18n import T

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QLineEdit, QTabWidget, QScrollArea,
                             QGridLayout)
from .panels import CmdRunner, OutputBox
from .distro_adapter import detect, task_cmd

# (button label, argv) or (button label, ("task", task_name, extra))
SECTIONS = [
    ("Packages | الحزم", "RHCSA RH124/RH134: install and manage software | تثبيت وإدارة البرامج",
     [("List installed | المثبت", ("task", "pkg_list", ())),
      ("Upgradable | تحديثات", ["apt", "list", "--upgradable"]),
      ("apt policy", ["apt-cache", "policy"]),
      ("Hold list | المثبتة يدويا", ["apt-mark", "showmanual"]),
      ("Search… | بحث", ("prompt", "pkg_search", "package name | اسم الحزمة:")),
      ("File owner… | مالك ملف", ("prompt", "pkg_files_owner", "full path | المسار:")),
      ("dpkg audit", ["dpkg", "--audit"])]),
    ("Users | المستخدمون", "RHCSA RH124: users, groups, sudo | المستخدمون والمجموعات و sudo",
     [("whoami + id | المستخدم والمجموعات", ["id"]),
      ("Logged in | المتصلون", ["who", "-a"]),
      ("Last logins | الدخول", ["last", "-n", "10"]),
      ("Accounts | الحسابات", ["getent", "passwd"]),
      ("Groups | المجموعات", ["getent", "group"]),
      ("sudo rights | صلاحيات sudo", ["sudo", "-n", "-l"]),
      ("Password aging | كلمات السر", ["chage", "-l", "root"])]),
    ("Services | الخدمات", "RHCSA RH134: systemd services, targets, timers | خدمات systemd والأهداف والمؤقتات",
     [("Failed units | الفاشلة", ["systemctl", "--failed", "--no-pager"]),
      ("Running | يعمل", ["systemctl", "list-units", "--type=service",
                             "--state=running", "--no-pager"]),
      ("Enabled units | المفعلة", ["systemctl", "list-unit-files", "--state=enabled",
                             "--no-pager"]),
      ("ssh status | حالة ssh", ["systemctl", "status", "ssh", "--no-pager"]),
      ("Timers | المؤقتات", ["systemctl", "list-timers", "--all", "--no-pager"]),
      ("Default target | الهدف الافتراضي", ["systemctl", "get-default"]),
      ("Boot time | زمن الإقلاع", ["systemd-analyze"])]),
    ("Storage | التخزين", "RHCSA RH134: partitions, LVM, fstab, mounting | الأقسام ووحدات التخزين المنطقية والتركيب",
     [("lsblk", ["lsblk", "-f"]),
      ("Disk usage | المساحة", ["df", "-hT"]),
      ("Mounts | التركيب", ["findmnt"]),
      ("/etc/fstab", ["cat", "/etc/fstab"]),
      ("LVM pvs", ["pvs"]),
      ("LVM vgs", ["vgs"]),
      ("LVM lvs", ["lvs"]),
      ("Block IDs | معرفات الأقراص", ["blkid"])]),
    ("Network | الشبكة", "RHCSA RH124: addresses, routes, DNS, hostname | العناوين والمسارات و DNS واسم الجهاز",
     [("Addresses | العناوين", ["ip", "-brief", "addr"]),
      ("Routes | المسارات", ["ip", "route", "show"]),
      ("Links | الواجهات", ["ip", "-brief", "link"]),
      ("DNS | DNS", ["resolvectl", "status"]),
      ("Hostname | اسم الجهاز", ["hostnamectl"]),
      ("Net config | إعداد الشبكة", ("task", "net_config", ())),
      ("Listening ports | المنافذ", ["ss", "-tulpn"])]),
    ("Firewall | جدار الحماية", "RHCSA RH134: firewall rules (ufw/firewalld/nftables) | قواعد الجدار الناري",
     [("Status | الحالة", ("task", "fw_status", ())),
      ("nftables rules | قواعد nftables", ["nft", "list", "ruleset"]),
      ("ufw numbered | قواعد ufw بالأرقام", ["ufw", "status", "numbered"]),
      ("Open sockets | المقابس المفتوحة", ["ss", "-tulpn"])]),
    ("Security | الأمان", "RHCSA RH124/RH134: permissions, special bits, AppArmor/SELinux | الصلاحيات والبتات الخاصة و AppArmor/SELinux",
     [("Module status | الوحدة", ("task", "secmod_status", ())),
      ("AppArmor profiles | ملفات AppArmor", ["aa-status", "--verbose"]),
      ("SUID files (/) | ملفات SUID (/)", ["find", "/", "-xdev", "-perm", "-4000", "-type", "f"]),
      ("World-writable dirs | مجلدات مفتوحة للكتابة للكل", ["find", "/", "-xdev", "-perm", "-0002", "-type", "d"]),
      ("Failed logins | الدخول الفاشل", ["lastb", "-n", "10"])]),
    ("Logs | السجلات", "RHCSA RH134: journald, syslog, boot logs | سجلات journald والإقلاع",
     [("Errors this boot | أخطاء", ["journalctl", "-b", "-p", "err", "--no-pager"]),
      ("ssh log | سجل ssh", ["journalctl", "-u", "ssh", "-n", "50", "--no-pager"]),
      ("Last boot log | الإقلاع", ["journalctl", "-b", "-n", "50", "--no-pager"]),
      ("Kernel | النواة", ["dmesg", "--level=err,warn"]),
      ("Log disk usage | حجم السجلات", ["journalctl", "--disk-usage"])]),
    ("Schedule | الجدولة", "RHCSA RH124/RH134: cron, at, systemd timers | جدولة المهام والمؤقتات",
     [("My crontab | الكرون تاب الخاص بي", ["crontab", "-l"]),
      ("All crontabs | كل الجداول", ["sh", "-c",
       "for u in $(cut -d: -f1 /etc/passwd); do crontab -u $u -l 2>/dev/null | "
       "sed \"s/^/$u: /\"; done"]),
      ("cron.d | مجلدات cron", ["sh", "-c",
       "ls -la /etc/cron.d /etc/cron.daily /etc/cron.hourly 2>/dev/null"]),
      ("at queue | طابور المهام", ["atq"]),
      ("Timers | المؤقتات", ["systemctl", "list-timers", "--all", "--no-pager"])]),
    ("SSH | شل آمن", "RHCSA RH124: key-based access, sshd config | الدخول بالمفاتيح وإعداد خادم الشل الآمن",
     [("sshd status | حالة sshd", ["systemctl", "status", "ssh", "--no-pager"]),
      ("Effective config | الإعداد", ["sshd", "-T"]),
      ("My keys | مفاتيحي", ["sh", "-c", "ls -la ~/.ssh 2>/dev/null"]),
      ("Listen check | الاستماع", ["ss", "-tlnp"])]),
    ("Shares | المشاركة", "RHCSA RH134: NFS server/client, Samba | مشاركة الملفات NFS و Samba",
     [("NFS exports | مشاركات NFS", ["cat", "/etc/exports"]),
      ("showmount | العرض", ["showmount", "-e", "localhost"]),
      ("NFS mounts | التركيب", ["findmnt", "-t", "nfs,nfs4"]),
      ("Samba status | حالة Samba", ["smbstatus"]),
      ("Samba testparm | فحص إعداد Samba", ["testparm", "-s"])]),
]


class SectionPage(CmdRunner):
    def __init__(self, rhcsa, presets, family):
        super().__init__()
        lay = QVBoxLayout(self)
        lab = QLabel(rhcsa)
        lab.setStyleSheet("font-weight:700;")
        lay.addWidget(lab)
        grid = QGridLayout()
        lay.addLayout(grid)
        for i, (label, spec) in enumerate(presets):
            b = QPushButton(T(label))
            b.clicked.connect(lambda _c=False, s=spec, l=label: self._run_preset(s, l, family))
            grid.addWidget(b, i // 2, i % 2)
        row = QHBoxLayout()
        self.cmd = QLineEdit()
        self.cmd.setPlaceholderText(
            "custom command (runs as your user, no sudo) | أمر مخصص (بلا sudo)")
        self.cmd.returnPressed.connect(self._run_custom)
        runb = QPushButton("Run | تشغيل")
        runb.clicked.connect(self._run_custom)
        row.addWidget(self.cmd, 1)
        row.addWidget(runb)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)

    def _resolve(self, spec, family):
        if isinstance(spec, tuple) and spec and spec[0] == "task":
            return task_cmd(spec[1], family, spec[2])
        return list(spec)

    def _run_preset(self, spec, label, family):
        if isinstance(spec, tuple) and spec and spec[0] == "prompt":
            from PyQt5.QtWidgets import QInputDialog
            text, ok = QInputDialog.getText(self, label, spec[2])
            if not ok or not text.strip():
                return
            argv = task_cmd(spec[1], family, (text.strip(),))
        else:
            argv = self._resolve(spec, family)
        if not argv or shutil.which(argv[0]) is None:
            self.out.appendPlainText(
                "# غير متاح على هذا الجهاز | not available on this machine: " + label)
            return
        self.out.appendPlainText("$ " + " ".join(argv))
        self.run(argv, on_done=lambda o, c: self.out.appendPlainText(
            o.strip() or ("(exit %d, no output)" % c)))

    def _run_custom(self):
        try:
            argv = shlex.split(self.cmd.text())
        except ValueError:
            argv = []
        if not argv:
            return
        self.out.appendPlainText("$ " + " ".join(argv))
        self.run(argv, on_done=lambda o, c: self.out.appendPlainText(
            o.strip() or ("(exit %d, no output)" % c)))
        self.cmd.clear()


class SysAdminPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.info = detect()
        lay = QVBoxLayout(self)
        fam = self.info["family"]
        en = "%s (%s) — pkg: %s · firewall: %s · security: %s · net: %s · systemd: %s" % (
            self.info["name"], fam, self.info["pkg"], self.info["firewall"],
            self.info["secmod"], self.info["netcfg"],
            "yes" if self.info["systemd"] else "no")
        ar = ("التوزيعة مكتشفة تلقائيا: الحزم والجدار الناري والحماية والشبكة "
              "وخدمات النظام مكيّفة حسب التوزيعة · مدير الخدمات: %s") % (
            "متاح" if self.info["systemd"] else "غير متاح")
        head = QLabel(en + " | " + ar)
        head.setWordWrap(True)
        head.setStyleSheet("font-weight:700;")
        lay.addWidget(head)
        note = QLabel(
            "inspection presets only - changing commands are typed by hand | "
            "أوامر فحص فقط - الأوامر المغيّرة تُكتب يدويا")
        note.setWordWrap(True)
        lay.addWidget(note)
        tabs = QTabWidget()
        from .fitbar import fit_tabs
        fit_tabs(tabs)
        for title, rhcsa, presets in SECTIONS:
            page = SectionPage(rhcsa, presets, fam)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            tabs.addTab(scroll, title)
        lay.addWidget(tabs, 1)
