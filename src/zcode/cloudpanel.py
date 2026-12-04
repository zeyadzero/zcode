"""Cloud CLIs tab: AWS (existing panel) + Azure (az) + Google Cloud (gcloud).

Read-only describe/list buttons run via CmdRunner with output shown. The one
state-changing action per provider (set subscription / set project) asks a
confirm that shows the exact command first. Login always runs in the app
terminal so the CLI asks for credentials itself - Z Code never sees or
stores them.
"""
import shutil
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QMessageBox, QTabWidget,
)
from .i18n import T, set_textT
from .panels import CmdRunner, OutputBox, AWSPanel


def _have(tool):
    return shutil.which(tool) is not None


class _CloudCliPage(CmdRunner):
    """Shared shape for az / gcloud pages."""

    TOOL = ""
    LOGIN_CMD = []
    ACTS_LABEL = ""
    FIELD_LABEL = ""
    BUTTONS = ()          # (label, args) read-only, run with the field value
    SET_VERB = ""         # (label, args-template) for the confirm-gated setter
    MISSING_HINT = ""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self.run_in_terminal = run_in_terminal
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Acts on | يعمل على:"))
        bar.addWidget(QLabel(self.FIELD_LABEL))
        self.field = QComboBox()
        self.field.setEditable(True)
        bar.addWidget(self.field, 1)
        lay.addLayout(bar)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self._cmd_buttons = []
        for label, args in self.BUTTONS:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, a=args: self._cli(a))
            row.addWidget(b)
            self._cmd_buttons.append(b)
        lay.addLayout(row)
        row = QHBoxLayout()
        setlabel, tmpl = self.SET_VERB
        setb = QPushButton(setlabel)
        setb.clicked.connect(lambda: self._set(tmpl))
        row.addWidget(setb)
        self._cmd_buttons.append(setb)
        login = QPushButton("login via terminal | تسجيل الدخول من الطرفية")
        login.clicked.connect(self._login)
        row.addWidget(login)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        if not _have(self.TOOL):
            set_textT(self.note, self.MISSING_HINT)
            for b in self._cmd_buttons:
                b.setEnabled(False)

    def _with_field(self, args):
        """Append the acts-on field flag for commands that take one."""
        val = self.field.currentText().strip()
        if val and self.FIELD_FLAG:
            return args + [self.FIELD_FLAG, val]
        return args

    def _cli(self, args):
        args = [self.TOOL] + self._with_field(args)
        self.run(args, on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + o))

    def _set(self, tmpl):
        val = self.field.currentText().strip()
        if not val:
            self.out.setPlainText(T("enter a value first | اكتب قيمة أولًا"))
            return
        args = [self.TOOL] + [a.replace("{val}", val) for a in tmpl]
        r = QMessageBox.question(
            self, T("confirm | تأكيد"),
            T("Change the active value? | تغيير القيمة الحالية؟")
            + "\n\n$ " + " ".join(args))
        if r != QMessageBox.Yes:
            return
        self.run(args, on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(args) + "\n" + o))

    def _login(self):
        cmd = " ".join([self.TOOL] + self.LOGIN_CMD)
        if self.run_in_terminal:
            self.out.setPlainText(T(
                "running in the terminal - %s asks for credentials itself; Z Code never stores them | "
                "يعمل في الطرفية - %s يسأل عن بيانات الدخول بنفسه؛ Z Code لا يخزّن شيئًا"
                % (self.TOOL, self.TOOL)))
            self.run_in_terminal(cmd)
        else:
            self.out.setPlainText("$ " + cmd)


class AzurePage(_CloudCliPage):
    TOOL = "az"
    LOGIN_CMD = ["login"]
    FIELD_LABEL = "subscription | الاشتراك:"
    FIELD_FLAG = "--subscription"
    BUTTONS = (
        ("Whoami | مين أنا", ["account", "show", "--output", "table"]),
        ("Subscriptions | الاشتراكات", ["account", "list", "--output", "table"]),
        ("Groups | المجموعات", ["group", "list", "--output", "table"]),
        ("VMs", ["vm", "list", "-d", "--output", "table"]),
        ("Regions | المناطق", ["account", "list-locations", "--output", "table"]),
    )
    SET_VERB = ("set subscription | ظبّط الاشتراك",
                ["account", "set", "--subscription", "{val}"])
    MISSING_HINT = (
        "Azure CLI (az) is not installed. Install it (https://aka.ms/installazurecli), then login via the "
        "terminal - credentials stay with the az cli, Z Code never stores them. | "
        "Azure CLI (az) غير مثبّت. ثبّته (https://aka.ms/installazurecli)، ثم سجّل الدخول من الطرفية - "
        "البيانات تبقى عند az، و Z Code لا يخزّن شيئًا.")


class GCloudPage(_CloudCliPage):
    TOOL = "gcloud"
    LOGIN_CMD = ["auth", "login"]
    FIELD_LABEL = "project | المشروع:"
    FIELD_FLAG = "--project"
    BUTTONS = (
        ("Whoami | مين أنا", ["auth", "list", "--format=table(account,status)"]),
        ("Projects | المشاريع", ["projects", "list"]),
        ("Instances", ["compute", "instances", "list"]),
        ("Regions | المناطق", ["compute", "regions", "list"]),
    )
    SET_VERB = ("set project | ظبّط المشروع",
                ["config", "set", "project", "{val}"])
    MISSING_HINT = (
        "Google Cloud CLI (gcloud) is not installed. Install it (https://cloud.google.com/sdk/docs/install), "
        "then login via the terminal - credentials stay with gcloud, Z Code never stores them. | "
        "Google Cloud CLI (gcloud) غير مثبّت. ثبّته (https://cloud.google.com/sdk/docs/install)، ثم سجّل الدخول "
        "من الطرفية - البيانات تبقى عند gcloud، و Z Code لا يخزّن شيئًا.")


class CloudTabsPanel(QWidget):
    """The Cloud tool: AWS + Azure + Google Cloud in flat sub-tabs."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.aws = AWSPanel(run_in_terminal=run_in_terminal)
        self.azure = AzurePage(run_in_terminal=run_in_terminal)
        self.gcloud = GCloudPage(run_in_terminal=run_in_terminal)
        self.tabs.addTab(self.aws, "AWS")
        self.tabs.addTab(self.azure, "Azure")
        self.tabs.addTab(self.gcloud, "Google Cloud")
