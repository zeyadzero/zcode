"""Harbor + Nexus registry browsers (3.45).

Real REST APIs over urllib on worker threads (no new dependencies).
Credentials are typed per session and never saved anywhere: no QSettings,
no files, password field echoes dots. `docker login` runs in the app
terminal so docker asks for the password itself.
"""
import base64
import json
import urllib.request
import urllib.error
import urllib.parse
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget,
)
from .i18n import T
from .netpanel import _Worker


def _basic(user, pw):
    return "Basic " + base64.b64encode(
        ("%s:%s" % (user, pw)).encode()).decode()


def _get_json(url, user=None, pw=None, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "zcode/1.0"})
    if user:
        req.add_header("Authorization", _basic(user, pw or ""))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def harbor_projects(base, user, pw):
    return [(p.get("name", ""), p.get("repo_count", 0),
             "yes" if p.get("metadata", {}).get("public") == "true" else "no")
            for p in _get_json(base.rstrip("/") + "/api/v2.0/projects", user, pw)]


def harbor_repos(base, user, pw, project):
    return [(r.get("name", "").split("/", 1)[-1], r.get("pull_count", 0),
             r.get("artifact_count", 0))
            for r in _get_json(base.rstrip("/") + "/api/v2.0/projects/" +
                               urllib.parse.quote(project, safe="") +
                               "/repositories", user, pw)]


def nexus_repositories(base, user, pw):
    return [(r.get("name", ""), r.get("format", ""), r.get("type", ""))
            for r in _get_json(base.rstrip("/") + "/service/rest/v1/repositories",
                               user, pw)]


def nexus_components(base, user, pw, repo):
    data = _get_json(base.rstrip("/") + "/service/rest/v1/components?repository=" +
                     urllib.parse.quote(repo, safe=""), user, pw)
    return [(c.get("name", ""), c.get("version", ""))
            for c in data.get("items", [])]


class _RegPage(QWidget):
    """Shared connect row + table + status; subclasses implement fetch."""

    TITLE = ""
    HEADERS = []

    def __init__(self, run_in_terminal=None, parent=None):
        super().__init__(parent)
        self._term = run_in_terminal
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(self.TITLE))
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("http://registry.example:8080")
        row.addWidget(self.url, 2)
        self.user = QLineEdit()
        self.user.setPlaceholderText("username | اسم المستخدم")
        row.addWidget(self.user, 1)
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        self.pw.setPlaceholderText("password | كلمة المرور")
        row.addWidget(self.pw, 1)
        go = QPushButton("connect | اتصل")
        go.setObjectName("accent")
        go.clicked.connect(self.connect)
        row.addWidget(go)
        login = QPushButton("docker login")
        login.clicked.connect(self._login)
        row.addWidget(login)
        lay.addLayout(row)
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemSelectionChanged.connect(self._sel)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

    def _creds(self):
        base = self.url.text().strip()
        if not base:
            self.status.setText(T("enter the registry URL first | اكتب عنوان السجل أولًا"))
            return None
        if not base.startswith("http"):
            base = "http://" + base
        return base, self.user.text().strip(), self.pw.text()

    def _login(self):
        host = self.url.text().strip().split("://")[-1].split("/")[0]
        if not host:
            self.status.setText(T("enter the registry URL first | اكتب عنوان السجل أولًا"))
            return
        cmd = "docker login " + host
        if self._term:
            self.status.setText(T(
                "running in the terminal - docker asks for the password itself; nothing is stored | "
                "يعمل في الطرفية - docker يسأل عن كلمة المرور بنفسه؛ لا شيء يُخزَّن"))
            self._term(cmd)
        else:
            self.status.setText("$ " + cmd)

    def connect(self):
        c = self._creds()
        if not c:
            return
        self.status.setText(T("connecting... | جارٍ الاتصال..."))
        _Worker.start_fn(self, "_worker", lambda: self._fetch(*c), self._done)

    def _done(self, res):
        if isinstance(res, Exception):
            msg = str(res)
            if isinstance(res, urllib.error.HTTPError) and res.code == 401:
                msg = T("unauthorized - check username/password | مرفوض - تحقّق من اسم المستخدم وكلمة المرور")
            self.status.setText(T("connection failed: %s | فشل الاتصال: %s" % (msg, msg)))
            return
        rows, note = res
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                self.table.setItem(i, j, QTableWidgetItem(str(val)))
        self.status.setText(note)

    def _sel(self):
        pass


class HarborPage(_RegPage):
    """Harbor: projects, then repositories of the selected project."""

    TITLE = ("Real Harbor API (read-only browse). Credentials stay in this dialog only - never saved. | "
             "واجهة Harbor الحقيقية (تصفح للقراءة فقط). بيانات الدخول تبقى في هذه الصفحة فقط - لا تُخزَّن أبدًا.")
    HEADERS = ["project/repo | المشروع/المستودع", "repos/pulls | المستودعات والسحبات", "public/artifacts | عام والحزم"]

    def __init__(self, run_in_terminal=None, parent=None):
        self._project = None
        super().__init__(run_in_terminal, parent)

    def _fetch(self, base, user, pw):
        if self._project:
            rows = harbor_repos(base, user, pw, self._project)
            return rows, T("%d repositories in %s | المستودعات: %d في %s" % (len(rows), self._project, len(rows), self._project))
        rows = harbor_projects(base, user, pw)
        return rows, T("%d projects - select one to list its repositories | المشاريع: %d - اختر واحدًا لعرض مستودعاته" % (len(rows), len(rows)))

    def _sel(self):
        r = self.table.currentRow()
        if r >= 0 and not self._project:
            self._project = self.table.item(r, 0).text()
            self.status.setText(T("project %s - connect again for its repositories | مشروع %s - اتصل مرة أخرى لعرض مستودعاته" % (self._project, self._project)))

    def connect(self):
        if not self._project:
            self.table.setRowCount(0)
        super().connect()


class NexusPage(_RegPage):
    """Nexus: repositories, then components of the selected repository."""

    TITLE = ("Real Nexus API (read-only browse). Credentials stay in this dialog only - never saved. | "
             "واجهة Nexus الحقيقية (تصفح للقراءة فقط). بيانات الدخول تبقى في هذه الصفحة فقط - لا تُخزَّن أبدًا.")
    HEADERS = ["repository/component | المستودع/المكوّن", "format/version | الصيغة والإصدار", "type | النوع"]

    def __init__(self, run_in_terminal=None, parent=None):
        self._repo = None
        super().__init__(run_in_terminal, parent)

    def _fetch(self, base, user, pw):
        if self._repo:
            rows = nexus_components(base, user, pw, self._repo)
            rows = [(n, v, "") for n, v in rows]
            return rows, T("%d components in %s | المكوّنات: %d في %s" % (len(rows), self._repo, len(rows), self._repo))
        rows = nexus_repositories(base, user, pw)
        return rows, T("%d repositories - select one to list its components | المستودعات: %d - اختر واحدًا لعرض مكوّناته" % (len(rows), len(rows)))

    def _sel(self):
        r = self.table.currentRow()
        if r >= 0 and not self._repo:
            self._repo = self.table.item(r, 0).text()
            self.status.setText(T("repository %s - connect again for its components | مستودع %s - اتصل مرة أخرى لعرض مكوّناته" % (self._repo, self._repo)))

    def connect(self):
        if not self._repo:
            self.table.setRowCount(0)
        super().connect()


class RegistriesTabs(QWidget):
    """Inner tab set: Harbor / Nexus."""

    def __init__(self, parent=None, run_in_terminal=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        self.harbor = HarborPage(run_in_terminal)
        self.nexus = NexusPage(run_in_terminal)
        self.tabs.addTab(self.harbor, "Harbor")
        self.tabs.addTab(self.nexus, "Nexus")
