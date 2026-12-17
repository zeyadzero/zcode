""".NET toolchain + Azure App Service deploy (3.47).

Real dotnet CLI for the toolchain side (info/templates/new/build/run/test/
publish). The deploy side composes `az webapp up` and only runs it after a
confirm that shows the exact command plus the resource, region and estimated
monthly cost (App Service can bill). Login/credentials stay with the CLIs -
Z Code never sees or stores them.
"""
import os
import shutil
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QMessageBox, QTabWidget,
)
from .i18n import T, set_textT
from .panels import CmdRunner, OutputBox
from . import confirm


def _dotnet_exe():
    """the dotnet binary this app should run: the PATH first, then where the installer puts it."""
    found = shutil.which("dotnet")
    if found:
        return found
    for _p in (os.environ.get("DOTNET_ROOT"), os.path.expanduser("~/.dotnet")):
        if _p:
            _exe = os.path.join(_p, "dotnet")
            if os.path.isfile(_exe) and os.access(_exe, os.X_OK):
                return _exe
    return "dotnet"


def _have(tool):
    if tool == "dotnet":
        # the same resolver the commands use, so "found" and "runnable" cannot disagree
        return _dotnet_exe() != "dotnet" or shutil.which("dotnet") is not None
    if shutil.which(tool) is not None:
        return True
    # dotnet-install.sh, Microsoft's own installer, puts the CLI in ~/.dotnet (or $DOTNET_ROOT)
    # and only adds it to the PATH when the profile line is sourced. Asking the PATH alone told a
    # machine with a working SDK to go install the SDK it already had, and disabled every button
    # on this panel (row: false negative, 18 Dec 00:02).
    if tool == "dotnet":
        for _p in (os.environ.get("DOTNET_ROOT"), os.path.expanduser("~/.dotnet")):
            if _p:
                _exe = os.path.join(_p, "dotnet")
                if os.path.isfile(_exe) and os.access(_exe, os.X_OK):
                    return True
    return False


# approximate Linux App Service monthly prices, for the confirm dialog only;
# the dialog says to check the portal for current pricing
SKUS = [
    ("F1 (free shared)", "F1", "$0"),
    ("B1 (basic)", "B1", "~$13/month | حوالي $13 في الشهر"),
    ("P1v3 (premium)", "P1V3", "~$73/month | حوالي $73 في الشهر"),
]
LOCATIONS = ["westeurope", "northeurope", "eastus", "eastus2", "uaenorth"]


class DotNetPage(CmdRunner):
    """Real dotnet CLI: info, templates, new, build, run, test, publish."""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        # row 389: an unwrapped intro label sets the page's floor from its single line - this
        # one asked for 1164 px inside a 606 px dock, so the folder field, publish and run sat
        # outside the frame with no way to reach them
        self.intro = QLabel(
            "Real dotnet CLI. Run starts your app in the app terminal; the rest run here with output shown. | "
            "أداة dotnet الحقيقية. زر Run يشغّل التطبيق في الطرفية؛ والباقي يعمل هنا والناتج ظاهر.")
        self.intro.setWordWrap(True)
        lay.addWidget(self.intro)
        row = QHBoxLayout()
        row.addWidget(QLabel("project folder | مجلد المشروع:"))
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("/path/to/project | مجلد المشروع")
        row.addWidget(self.folder, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("template | القالب:"))
        self.template = QComboBox()
        self.template.addItems(["console", "web", "mvc", "webapi", "classlib", "xunit"])
        self.template.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        row.addWidget(self.template)
        row.addWidget(QLabel("name | الاسم:"))
        self.name = QLineEdit("MyApp")
        row.addWidget(self.name)
        new = QPushButton("new | جديد")
        new.clicked.connect(self._new)
        row.addWidget(new)
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        self._cmd_buttons = []
        for label, args in (("info | معلومات", ["--info"]),
                            ("templates | القوالب", ["new", "list"]),
                            ("build | بناء", ["build"]),
                            ("test | اختبارات", ["test"]),
                            ("publish | نشر", ["publish", "-c", "Release"])):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, a=args: self._dotnet(a))
            row.addWidget(b)
            self._cmd_buttons.append(b)
        runb = QPushButton("run | تشغيل")
        runb.setObjectName("accent")
        runb.clicked.connect(self._run)
        row.addWidget(runb)
        self._cmd_buttons.append(runb)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        if not _have("dotnet"):
            set_textT(self.note,
                      "dotnet SDK is a separate Microsoft package that Z Code cannot bundle; install it from your system software center, then reopen this tab. | "
                      "dotnet SDK حزمة منفصلة من Microsoft ولا يمكن تضمينها داخل Z Code؛ ثبّتها من مركز البرامج في النظام ثم افتح التبويب مرة أخرى.")
            for b in self._cmd_buttons:
                b.setEnabled(False)

    def _cwd(self):
        return self.folder.text().strip() or None

    def _dotnet(self, args):
        full = [_dotnet_exe()] + args
        self.run(full, cwd=self._cwd(), on_done=lambda o, c: self.out.setPlainText(
            "$ " + " ".join(full) + "\n" + o))

    def _new(self):
        name = self.name.text().strip()
        if not name:
            self.out.setPlainText(T("enter a project name | اكتب اسم المشروع"))
            return
        self._dotnet(["new", self.template.currentText(), "-n", name])

    def _run(self):
        if not self._cwd():
            self.out.setPlainText(T("pick a project folder first | اختر مجلد المشروع أولًا"))
            return
        if self._term:
            # the resolved binary, so a ~/.dotnet install off the PATH runs too (row 442)
            self._term(" ".join((_dotnet_exe(), "run")), cwd=self._cwd())
        else:
            self._dotnet(["run"])


class AzureDeployPage(CmdRunner):
    """Compose + confirm + run `az webapp up` for a .NET project."""

    def __init__(self, run_in_terminal=None):
        super().__init__()
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        # row 389: this label's single unwrapped line set the whole tab's floor at 1142 px
        # inside a 606 px dock - the folder field, publish and run sat outside the frame
        self.az_intro = QLabel(
            "Deploys a .NET project to Azure App Service with the real az cli. App Service can bill, so the confirm "
            "shows the resource, region and estimated cost before anything runs. Login stays with az. | "
            "ينشر مشروع .NET على Azure App Service بأداة az الحقيقية. النشر قد يكلّف، فالتأكيد يعرض "
            "المزوّد والمنطقة والتكلفة التقريبية قبل التنفيذ. تسجيل الدخول يبقى عند az.")
        self.az_intro.setWordWrap(True)
        lay.addWidget(self.az_intro)
        row = QHBoxLayout()
        row.addWidget(QLabel("app name | اسم التطبيق:"))
        self.appname = QLineEdit("myapp")
        row.addWidget(self.appname, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("resource group | مجموعة الموارد:"))
        self.rg = QLineEdit("rg-myapp")
        row.addWidget(self.rg, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("region | المنطقة:"))
        self.location = QComboBox()
        self.location.setEditable(True)
        self.location.addItems(LOCATIONS)
        self.location.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        row.addWidget(self.location)
        row.addWidget(QLabel("SKU"))
        self.sku = QComboBox()
        for label, _, _ in SKUS:
            self.sku.addItem(label)
        self.sku.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        row.addWidget(self.sku)
        row.addWidget(QLabel("runtime | وقت التشغيل"))
        self.runtime = QComboBox()
        self.runtime.addItems(["DOTNETCORE:8.0", "DOTNETCORE:9.0"])
        self.runtime.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        row.addWidget(self.runtime)
        row.addStretch(1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("project folder | مجلد المشروع:"))
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("/path/to/project | مجلد المشروع")
        row.addWidget(self.folder, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.deploy = QPushButton("deploy | نشر")
        self.deploy.setObjectName("accent")
        self.deploy.clicked.connect(self._deploy)
        row.addWidget(self.deploy)
        login = QPushButton("az login via terminal | تسجيل دخول az من الطرفية")
        login.clicked.connect(self._login)
        row.addWidget(login)
        row.addStretch(1)
        lay.addLayout(row)
        self.out = OutputBox()
        lay.addWidget(self.out, 1)
        self.note = QLabel()
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        if not _have("az"):
            set_textT(self.note,
                      "Azure CLI (az) is not installed. Install it (https://aka.ms/installazurecli). | "
                      "Azure CLI (az) غير مثبّت. ثبّته (https://aka.ms/installazurecli).")
            self.deploy.setEnabled(False)

    def deploy_args(self):
        sku = SKUS[self.sku.currentIndex()][1]
        return ["az", "webapp", "up",
                "--name", self.appname.text().strip(),
                "--resource-group", self.rg.text().strip(),
                "--location", self.location.currentText().strip(),
                "--sku", sku,
                "--runtime", self.runtime.currentText(),
                "--os-type", "linux"]

    def _deploy(self):
        if not self.appname.text().strip() or not self.rg.text().strip():
            self.out.setPlainText(T("enter app name and resource group | اكتب اسم التطبيق ومجموعة الموارد"))
            return
        args = self.deploy_args()
        sku_label, _, cost = SKUS[self.sku.currentIndex()]
        r = confirm.ask(
            self, T("confirm deploy | تأكيد النشر"),
            T("Create/update this App Service (can bill)? | إنشاء/تحديث هذا التطبيق (قد تترتب عليه تكلفة)؟")
            + "\n\n" + T("resource | المورد") + ": %s (%s)" % (self.appname.text().strip(), sku_label)
            + "\n" + T("region | المنطقة") + ": " + self.location.currentText().strip()
            + "\n" + T("estimated cost | التكلفة التقريبية") + ": " + T(cost)
            + "\n" + T("check the Azure portal for current pricing | تحقّق من الأسعار الحالية في بوابة Azure")
            + "\n\n$ " + " ".join(args))
        if not r:
            return
        if self._term:
            self.out.setPlainText(T(
                "running in the terminal - az uses its own login; Z Code never stores credentials | "
                "يعمل في الطرفية - az يستخدم تسجيل دخوله هو؛ Z Code لا يخزّن بيانات"))
            self._term(" ".join(args), cwd=self.folder.text().strip() or None)
        else:
            self.out.setPlainText("$ " + " ".join(args))

    def _login(self):
        if self._term:
            self._term("az login")
        else:
            self.out.setPlainText("$ az login")


class DotNetTabs(QWidget):
    """Inner tab set: Toolchain / Azure deploy."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.toolchain = DotNetPage(run_in_terminal)
        self.deploy = AzureDeployPage(run_in_terminal)
        self.tabs.addTab(self.toolchain, T("Toolchain | سلسلة الأدوات"))
        self.tabs.addTab(self.deploy, T("Azure deploy | النشر"))
