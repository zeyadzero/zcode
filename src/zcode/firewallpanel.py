"""Firewall tabs (ufw / iptables / nftables) for the Linux panel.

Same honesty pattern as the certbot tab: real tools only, dry-run or
command-preview by default, every real apply goes through a confirm that
shows the exact command and then through the app terminal (the tools need
root and ask for it themselves). When a tool is missing the page says so
plainly and still composes commands so the user can copy them.
"""
import shutil
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QMessageBox, QTabWidget, QCheckBox, QFileDialog,
)
from .i18n import T
from .panels import CmdRunner, OutputBox


def _have(tool):
    return shutil.which(tool) is not None


def _confirm(parent, args):
    """Confirm a real apply, showing the exact command. Yes=True."""
    r = QMessageBox.question(
        parent, T("confirm | تأكيد"),
        T("Run this for real? | تشغيل حقيقي؟") + "\n\n$ " + " ".join(args))
    return r == QMessageBox.Yes


class _FwPage(CmdRunner):
    """Shared bits: output box, terminal routing, absent-tool hint."""

    TOOL = ""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        self.lay = QVBoxLayout(self)
        self.out = OutputBox()

    def _finish(self):
        self.lay.addWidget(self.out, 1)
        self._hint = ""
        if not _have(self.TOOL):
            self._hint = T(
                "%s is not installed here. Commands below still compose so you can copy them. | "
                "%s غير مثبّت هنا. الأوامر أدناه تُولَّد بشكل عادي لتنسخها."
                % (self.TOOL, self.TOOL))
            self.out.setPlainText(self._hint)

    def _show(self, args):
        # keep the not-installed hint visible above the composed command
        pre = (self._hint + "\n\n") if getattr(self, "_hint", "") else ""
        self.out.setPlainText(pre + "$ " + " ".join(args))

    def _apply(self, args):
        """Real privileged apply: confirm, then the app terminal runs it."""
        if not _confirm(self, args):
            return
        if self._term:
            self._term("sudo " + " ".join(args))
        else:
            self._show(args)


class UfwPage(_FwPage):
    """Real ufw: status, enable/disable, allow/deny rules, delete by number."""

    TOOL = "ufw"

    def __init__(self, run_in_terminal=None):
        super().__init__(run_in_terminal)
        self.lay.addWidget(QLabel(
            "Real ufw (Uncomplicated Firewall). Status/list read directly; every change asks first and runs in the terminal with sudo. | "
            "ufw الحقيقي. الحالة والقواعد تُقرأ دائمًا؛ أي تغيير يُطلب تأكيده أولًا ويعمل في الطرفية بـ sudo."))
        row = QHBoxLayout()
        for label, fn in (
            ("status verbose | الحالة", self._status),
            ("status numbered | القواعد مرقّمة", self._numbered),
            ("enable | تشغيل", lambda: self._apply(["ufw", "enable"])),
            ("disable | بطّل", lambda: self._apply(["ufw", "disable"])),
        ):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("action | الإجراء:"))
        self.action = QComboBox()
        self.action.addItems(["allow", "deny", "reject", "limit"])
        row.addWidget(self.action)
        row.addWidget(QLabel("port/service | المنفذ:"))
        self.port = QLineEdit("22")
        row.addWidget(self.port)
        row.addWidget(QLabel("proto | البروتوكول:"))
        self.proto = QComboBox()
        self.proto.addItems(["any", "tcp", "udp"])
        row.addWidget(self.proto)
        self.dry = QCheckBox("dry-run | تجربة")
        self.dry.setChecked(True)
        row.addWidget(self.dry)
        add = QPushButton("add rule | إضافة قاعدة")
        add.setObjectName("accent")
        add.clicked.connect(self._add)
        row.addWidget(add)
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("delete rule # | امسح قاعدة رقم:"))
        self.delnum = QLineEdit()
        self.delnum.setFixedWidth(70)
        row.addWidget(self.delnum)
        dele = QPushButton("delete | حذف")
        dele.clicked.connect(self._delete)
        row.addWidget(dele)
        row.addStretch(1)
        self.lay.addLayout(row)
        self._finish()

    def _status(self):
        args = ["ufw", "status", "verbose"]
        if _have("ufw"):
            self.run(args, on_done=lambda o, c: self.out.setPlainText(
                "$ " + " ".join(args) + "\n" + o))
        else:
            self._show(args)

    def _numbered(self):
        args = ["ufw", "status", "numbered"]
        if _have("ufw"):
            self.run(args, on_done=lambda o, c: self.out.setPlainText(
                "$ " + " ".join(args) + "\n" + o))
        else:
            self._show(args)

    def rule_args(self):
        """Compose the ufw rule args from the form (testable without a GUI run)."""
        args = ["ufw"]
        if self.dry.isChecked():
            args.append("--dry-run")
        args += [self.action.currentText()]
        p = self.port.text().strip()
        if p:
            args.append(p)
        proto = self.proto.currentText()
        if proto != "any":
            args += ["proto", proto]
        return args

    def _add(self):
        args = self.rule_args()
        if self.dry.isChecked():
            if _have("ufw"):
                self.run(args, on_done=lambda o, c: self.out.setPlainText(
                    "$ " + " ".join(args) + "\n" + o))
            else:
                self._show(args)
            return
        args = [a for a in args if a != "--dry-run"]
        self._apply(args)

    def _delete(self):
        n = self.delnum.text().strip()
        if not n.isdigit():
            self.out.setPlainText(T("enter a rule number from 'status numbered' | اكتب رقم قاعدة من 'status numbered'"))
            return
        # ufw delete asks its own yes/no, so the terminal is the right place
        self._apply(["ufw", "delete", n])


class IptablesPage(_FwPage):
    """Real iptables: list, add a rule, save/restore, flush (all gated)."""

    TOOL = "iptables"

    def __init__(self, run_in_terminal=None):
        super().__init__(run_in_terminal)
        self.lay.addWidget(QLabel(
            "Real iptables. Lists read directly (need root on most machines); every change asks first and runs in the terminal with sudo. | "
            "iptables الحقيقي. القواعد تُقرأ دائمًا (تتطلب root على أغلب الأجهزة)؛ أي تغيير يُطلب تأكيده أولًا ويعمل في الطرفية بـ sudo."))
        row = QHBoxLayout()
        for label, fn in (
            ("list rules | اعرض القواعد", self._list),
            ("save… | حفظ…", self._save),
            ("restore… | استرجع…", self._restore),
            ("flush ALL | امسح الكل", self._flush),
        ):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("chain | السلسلة:"))
        self.chain = QComboBox()
        self.chain.addItems(["INPUT", "OUTPUT", "FORWARD"])
        row.addWidget(self.chain)
        row.addWidget(QLabel("proto | البروتوكول:"))
        self.proto = QComboBox()
        self.proto.addItems(["tcp", "udp"])
        row.addWidget(self.proto)
        row.addWidget(QLabel("port | المنفذ:"))
        self.port = QLineEdit("22")
        self.port.setFixedWidth(80)
        row.addWidget(self.port)
        row.addWidget(QLabel("target | الهدف:"))
        self.target = QComboBox()
        self.target.addItems(["ACCEPT", "DROP", "REJECT"])
        row.addWidget(self.target)
        add = QPushButton("add rule | إضافة قاعدة")
        add.setObjectName("accent")
        add.clicked.connect(self._add)
        row.addWidget(add)
        row.addStretch(1)
        self.lay.addLayout(row)
        self._finish()

    def _list(self):
        args = ["iptables", "-L", "-n", "-v", "--line-numbers"]
        if _have("iptables"):
            self.run(args, on_done=lambda o, c: self.out.setPlainText(
                "$ " + " ".join(args) + "\n" + (o or T("(no output - needs root?) | (لا يوجد ناتج - يتطلب root؟)"))))
        else:
            self._show(args)

    def rule_args(self):
        return ["iptables", "-A", self.chain.currentText(),
                "-p", self.proto.currentText(),
                "--dport", self.port.text().strip() or "22",
                "-j", self.target.currentText()]

    def _add(self):
        args = self.rule_args()
        self._show(args)
        self._apply(args)

    def _save(self):
        f, _ = QFileDialog.getSaveFileName(self, T("save rules | احفظ القواعد"),
                                           "iptables.rules")
        if not f:
            return
        self._apply(["sh", "-c", "iptables-save > " + f])
        from .savefeedback import saved
        saved(self, f, note=T("written by iptables-save | كُتب بواسطة iptables-save"))

    def _restore(self):
        f, _ = QFileDialog.getOpenFileName(self, T("restore rules | استرجع القواعد"))
        if not f:
            return
        self._apply(["sh", "-c", "iptables-restore < " + f])

    def _flush(self):
        self._apply(["iptables", "-F"])


class NftablesPage(_FwPage):
    """Real nftables: list ruleset, check a config, add a rule, flush (gated)."""

    TOOL = "nft"

    def __init__(self, run_in_terminal=None):
        super().__init__(run_in_terminal)
        self.lay.addWidget(QLabel(
            "Real nftables (nft). 'check file' validates a config without applying it (nft -c). Changes ask first and run in the terminal with sudo. | "
            "nftables الحقيقي (nft). زر 'check file' يفحص الإعداد دون تطبيقه (nft -c). أي تغيير يُطلب تأكيده أولًا ويعمل في الطرفية بـ sudo."))
        row = QHBoxLayout()
        for label, fn in (
            ("list ruleset | اعرض القواعد", self._list),
            ("check file… | افحص ملف…", self._check),
            ("flush ruleset | امسح الكل", lambda: self._apply(["nft", "flush", "ruleset"])),
        ):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        self.lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("port | المنفذ:"))
        self.port = QLineEdit("22")
        self.port.setFixedWidth(80)
        row.addWidget(self.port)
        row.addWidget(QLabel("proto | البروتوكول:"))
        self.proto = QComboBox()
        self.proto.addItems(["tcp", "udp"])
        row.addWidget(self.proto)
        row.addWidget(QLabel("verdict | الحكم:"))
        self.verdict = QComboBox()
        self.verdict.addItems(["accept", "drop", "reject"])
        row.addWidget(self.verdict)
        add = QPushButton("add input rule | إضافة قاعدة دخول")
        add.setObjectName("accent")
        add.clicked.connect(self._add)
        row.addWidget(add)
        row.addStretch(1)
        self.lay.addLayout(row)
        self._finish()

    def _list(self):
        args = ["nft", "list", "ruleset"]
        if _have("nft"):
            self.run(args, on_done=lambda o, c: self.out.setPlainText(
                "$ " + " ".join(args) + "\n" + (o or T("(no output - needs root?) | (لا يوجد ناتج - يتطلب root؟)"))))
        else:
            self._show(args)

    def _check(self):
        f, _ = QFileDialog.getOpenFileName(self, T("nftables config | إعداد nftables"))
        if not f:
            return
        args = ["nft", "-c", "-f", f]
        if _have("nft"):
            self.run(args, on_done=lambda o, c: self.out.setPlainText(
                "$ " + " ".join(args) + "\n" +
                (o or (T("config OK | الإعداد سليم") if c == 0 else T("config has errors | في الإعداد غلط")))))
        else:
            self._show(args)

    def rule_args(self):
        return ["nft", "add", "rule", "inet", "filter", "input",
                self.proto.currentText(), "dport",
                self.port.text().strip() or "22",
                self.verdict.currentText()]

    def _add(self):
        args = self.rule_args()
        self._show(args)
        self._apply(args)


class FirewallTabs(QWidget):
    """Inner tab set: ufw / iptables / nftables."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        lay.addWidget(self.tabs)
        self.ufw = UfwPage(run_in_terminal)
        self.iptables = IptablesPage(run_in_terminal)
        self.nftables = NftablesPage(run_in_terminal)
        self.tabs.addTab(self.ufw, "ufw")
        self.tabs.addTab(self.iptables, "iptables")
        self.tabs.addTab(self.nftables, "nftables")
