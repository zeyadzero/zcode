"""Cloud CLIs tab: AWS (existing panel) + Azure (az) + Google Cloud (gcloud).

Read-only describe/list buttons run via CmdRunner with output shown. The one
state-changing action per provider (set subscription / set project) asks a
confirm that shows the exact command first. Login always runs in the app
terminal so the CLI asks for credentials itself - Z Code never sees or
stores them.
"""
import shutil
import socket
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QMessageBox, QTabWidget, QScrollArea,
)
from .i18n import T, set_textT
from .panels import CmdRunner, OutputBox, AWSPanel
from . import confirm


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
        r = confirm.ask(
            self, T("confirm | تأكيد"),
            T("Change the active value? | تغيير القيمة الحالية؟")
            + "\n\n$ " + " ".join(args))
        if not r:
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
        ("VMs | الأجهزة الافتراضية", ["vm", "list", "-d", "--output", "table"]),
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
        ("Instances | النسخ", ["compute", "instances", "list"]),
        ("Regions | المناطق", ["compute", "regions", "list"]),
    )
    SET_VERB = ("set project | ظبّط المشروع",
                ["config", "set", "project", "{val}"])
    MISSING_HINT = (
        "Google Cloud CLI (gcloud) is not installed. Install it (https://cloud.google.com/sdk/docs/install), "
        "then login via the terminal - credentials stay with gcloud, Z Code never stores them. | "
        "Google Cloud CLI (gcloud) غير مثبّت. ثبّته (https://cloud.google.com/sdk/docs/install)، ثم سجّل الدخول "
        "من الطرفية - البيانات تبقى عند gcloud، و Z Code لا يخزّن شيئًا.")


def _port_open(port, host="127.0.0.1", timeout=0.25):
    try:
        c = socket.create_connection((host, port), timeout)
        c.close()
        return True
    except OSError:
        return False


def server_facts():
    """What this machine really has, measured once: the three CLIs and 1433."""
    return {
        "clis": {c: _have(c) for c in ("aws", "az", "gcloud")},
        "sql_1433": _port_open(1433),
    }


def server_states():
    """Row 76 / R41: (name, state, needs) pairs for the server-only parts.

    Measured on this machine at the moment it is called: which CLIs are on the
    box, whether a SQL Server answers on 1433, and - for sync, collab and
    publish - the plain truth that no code for them exists in this build, so
    there is nothing to run offline either way.
    """
    facts = server_facts()
    have = [c for c, ok in facts["clis"].items() if ok]
    miss = [c for c, ok in facts["clis"].items() if not ok]
    if have and miss:
        cloud_state = ("installed: %s - not installed: %s | مثبّت: %s - غير مثبّت: %s"
                       % (", ".join(have), ", ".join(miss), ", ".join(have), ", ".join(miss)))
    elif have:
        cloud_state = ("all three CLIs are installed (%s) | الأدوات الثلاث مثبّتة (%s)"
                       % (", ".join(have), ", ".join(have)))
    else:
        cloud_state = ("none of aws, az, gcloud is installed on this machine | "
                       "لا توجد أي أداة من aws و az و gcloud مثبّتة على هذا الجهاز")
    sql = facts["sql_1433"]
    if sql:
        sql_state = ("a SQL Server answers on 127.0.0.1:1433 | يوجد SQL Server يستجيب على 127.0.0.1:1433")
        sql_needs = ("Agent jobs need a login with rights on that server | وظائف SQL Server Agent تحتاج حسابًا له حقوق على ذلك السيرفر")
    else:
        sql_state = ("no SQL Server on this machine - 127.0.0.1:1433 is closed | "
                     "لا يوجد SQL Server على هذا الجهاز - المنفذ 127.0.0.1:1433 مغلق")
        sql_needs = ("a SQL Server instance to talk to; this machine has none (same reason as row 89) | "
                     "نسخة SQL Server للاتصال بها؛ لا توجد على هذا الجهاز (نفس سبب صف 89)")
    not_built = ("not in this build - no code for it, so there is nothing to show offline | "
                 "غير موجود في هذا البناء - لا يوجد كود له، فلا شيء يُعرض بدون اتصال")
    return [
        ("Cloud CLIs | أدوات السحابة", cloud_state,
         "the provider CLI on this machine, and login done in the terminal - Z Code never stores credentials | "
         "أداة المزوّد على هذا الجهاز، وتسجيل الدخول من الطرفية - Z Code لا يخزّن بيانات الدخول"),
        ("Sync between machines | المزامنة بين الأجهزة", not_built,
         "a Z Code server to sync through, and a sync client in the app | سيرفر Z Code تتم المزامنة من خلاله، وعميل مزامنة في التطبيق"),
        ("Collab (shared editing) | التحرير المشترك", not_built,
         "a server that holds the shared document and its users | سيرفر يحتفظ بالمستند المشترك ومستخدميه"),
        ("Publish a site | نشر موقع", not_built,
         "a destination to publish to (host or account) and a publisher in the app | مكان للنشر عليه (هوست أو حساب) وناشر في التطبيق"),
        ("SQL Server Agent jobs | وظائف SQL Server Agent", sql_state, sql_needs),
    ]


class ServerFeaturesPage(QWidget):
    """The server-only parts, named and marked unavailable instead of missing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(body)
        outer.addWidget(scroll)
        lay = QVBoxLayout(body)
        self.head = QLabel()
        self.head.setWordWrap(True)
        set_textT(self.head,
                  "These parts need a server or an account. Each line says what it needs, and none of them "
                  "pretends to work offline. | هذه الأجزاء تحتاج سيرفرًا أو حسابًا. كل سطر يذكر ما يحتاجه، "
                  "ولا شيء منها يدّعي أنه يعمل بدون اتصال.")
        lay.addWidget(self.head)
        self.rows = []
        for _ in range(5):
            box = QWidget()
            v = QVBoxLayout(box)
            v.setContentsMargins(0, 6, 0, 6)
            name, state, needs = QLabel(), QLabel(), QLabel()
            name.setStyleSheet("font-weight: 600")
            state.setWordWrap(True)
            needs.setWordWrap(True)
            needs.setObjectName("hint")
            v.addWidget(name)
            v.addWidget(state)
            v.addWidget(needs)
            lay.addWidget(box)
            self.rows.append((name, state, needs))
        self.refresh_btn = QPushButton()
        set_textT(self.refresh_btn, "Re-check | إعادة الفحص")
        self.refresh_btn.clicked.connect(self.refresh)
        lay.addWidget(self.refresh_btn)
        lay.addStretch(1)
        self.refresh()

    def showEvent(self, ev):
        """Re-read the state every time the page is shown (row 76).

        The marking was a snapshot taken when the page was built: a server that came up
        afterwards stayed "unavailable" until the user found the re-check button. Showing the
        page is the moment the user is asking, so that is when it re-reads.
        """
        super().showEvent(ev)
        try:
            self.refresh()
        except Exception:
            pass

    def refresh(self):
        for (name, state, needs), (n, st, nd) in zip(self.rows, server_states()):
            set_textT(name, n)
            set_textT(state, st)
            set_textT(needs, nd)


class CloudTabsPanel(QWidget):
    """The Cloud tool: AWS + Azure + Google Cloud in flat sub-tabs."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        # Row 221: when the language switch flips this strip to RTL the bar gets narrower and
        # moves right, and the region it vacates was never painted - stale labels from the old
        # direction stayed on screen through update(), repaint(), a remap and a strip rebuild.
        # A background fill on the strip paints that region, and the tear is gone.
        self.tabs.setAutoFillBackground(True)
        lay.addWidget(self.tabs)
        self.aws = AWSPanel(run_in_terminal=run_in_terminal)
        self.azure = AzurePage(run_in_terminal=run_in_terminal)
        self.gcloud = GCloudPage(run_in_terminal=run_in_terminal)
        self.server = ServerFeaturesPage()
        self.tabs.addTab(self.server, T("Server features | ميزات السيرفر"))
        # row 76: switching to the tab is also "the user is asking now"
        self.tabs.currentChanged.connect(
            lambda _i: self.server.refresh() if self.tabs.currentWidget() is self.server else None)
        self.tabs.addTab(self.aws, "AWS")
        self.tabs.addTab(self.azure, "Azure")
        self.tabs.addTab(self.gcloud, "Google Cloud")
