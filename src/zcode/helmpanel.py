"""Charts panel: Helm and kustomize, a GUI over the real CLIs.

Read-only commands (list, status, values, search, lint, template, build, diff)
run directly. Anything that changes a cluster (install, upgrade, rollback,
uninstall, apply) is shown as the exact command together with the current
kubectl context, and runs only after a confirmation. Z Code stores no
credentials: kubeconfig and registry logins stay with helm/kubectl.
"""
import json
import os
import re
import shutil

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QHeaderView, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QComboBox, QLineEdit, QTreeWidget, QTreeWidgetItem, QMessageBox,
                             QSplitter, QTabWidget, QFileDialog, QCheckBox)

from .cliwidgets import CliRunner, make_output
from .i18n import T, set_textT
from . import confirm


def _which_or_local(name, which=shutil.which):
    """shutil.which, then ~/.local/bin.

    The Tool Installer puts tools in ~/.local/bin, and a GUI that is already
    running keeps the PATH it started with, so a panel that only asks PATH
    keeps saying "not installed" right after the installer finished. Ask PATH
    first, then the installer's own folder.
    """
    try:
        p = which(name)
    except Exception:
        p = None
    if p:
        return p
    cand = os.path.join(os.path.expanduser("~/.local/bin"), name)
    if os.path.isfile(cand) and os.access(cand, os.X_OK):
        return cand
    return None

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-\.]{0,62}$")
CHART_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-\.]*(/[A-Za-z0-9][A-Za-z0-9_\-\.]*)?$|^oci://[A-Za-z0-9_\-\./:]+$")
URL_RE = re.compile(r"^(https?|oci)://[A-Za-z0-9_\-\./:~%@+]+$")


def valid_name(s):
    return bool(NAME_RE.match(s or ""))


def valid_chart(s):
    return bool(CHART_RE.match(s or ""))


def valid_url(s):
    return bool(URL_RE.match(s or ""))


# ----- parsers (helm -o json / yaml files) -----
def _loads(text):
    try:
        v = json.loads(text)
        return v if isinstance(v, list) else []
    except (ValueError, TypeError):
        return []


def parse_repos(text):
    return [(r.get("name", ""), r.get("url", "")) for r in _loads(text)]


def parse_releases(text):
    return [(r.get("name", ""), r.get("namespace", ""), str(r.get("revision", "")), r.get("status", ""),
             r.get("chart", ""), r.get("app_version", "")) for r in _loads(text)]


def parse_search(text):
    return [(r.get("name", ""), r.get("version", ""), r.get("app_version", ""), r.get("description", ""))
            for r in _loads(text)]


def parse_kustomization(text):
    """(resources, patches, extras) from a kustomization.yaml; tolerant of bad YAML."""
    try:
        import yaml
        d = yaml.safe_load(text) or {}
    except Exception:
        return [], [], {}
    if not isinstance(d, dict):
        return [], [], {}
    res = [str(x) for k in ("resources", "bases", "components") for x in (d.get(k) or [])]
    patches = []
    for k in ("patches", "patchesStrategicMerge", "patchesJson6902"):
        for p in d.get(k) or []:
            if isinstance(p, dict):
                patches.append(str(p.get("path") or "inline patch"))
            else:
                patches.append(str(p).splitlines()[0][:60] if "\n" in str(p) else str(p))
    extras = {k: d[k] for k in ("namespace", "namePrefix", "nameSuffix", "images", "configMapGenerator",
                                "secretGenerator", "commonLabels", "labels") if k in d}
    return res, patches, extras


def chart_info(chart_dir):
    try:
        import yaml
        with open(os.path.join(chart_dir, "Chart.yaml"), encoding="utf-8") as f:
            d = yaml.safe_load(f) or {}
        return d.get("name", ""), str(d.get("version", ""))
    except Exception:
        return "", ""


def find_kustomization(d):
    for n in ("kustomization.yaml", "kustomization.yml", "Kustomization"):
        p = os.path.join(d or "", n)
        if os.path.isfile(p):
            return p
    return None


# ----- command builders: argument lists, never shell strings -----
def helm_cmd(action, **k):
    ns = k.get("ns", "")
    nsa = ["-n", ns] if ns and ns != "*" else []
    if action == "list":
        return ["list", "-o", "json"] + (["-A"] if ns in ("", "*") else nsa)
    if action in ("status", "history", "get-values"):
        if not (valid_name(k.get("name")) and (not ns or ns == "*" or valid_name(ns))):
            return None
        sub = {"status": ["status"], "history": ["history"], "get-values": ["get", "values", "-a"]}[action]
        return sub + [k["name"]] + nsa
    if action == "rollback":
        if not (valid_name(k.get("name")) and valid_name(ns) and str(k.get("rev", "")).isdigit()):
            return None
        return ["rollback", k["name"], str(k["rev"]), "-n", ns]
    if action == "uninstall":
        if not (valid_name(k.get("name")) and valid_name(ns)):
            return None
        return ["uninstall", k["name"], "-n", ns]
    if action in ("install", "upgrade"):
        if not (valid_name(k.get("name")) and valid_chart(k.get("chart")) and valid_name(ns)):
            return None
        a = (["upgrade", "--install"] if action == "upgrade" else ["install"]) + [k["name"], k["chart"]]
        a += ["-n", ns, "--create-namespace"]
        if k.get("dry"):
            a.append("--dry-run")
        return a
    if action == "repo-add":
        return ["repo", "add", k["name"], k["url"]] if valid_name(k.get("name")) and valid_url(k.get("url")) else None
    if action == "repo-remove":
        return ["repo", "remove", k["name"]] if valid_name(k.get("name")) else None
    if action == "repo-update":
        return ["repo", "update"]
    if action == "repo-list":
        return ["repo", "list", "-o", "json"]
    if action in ("search-repo", "search-hub"):
        q = (k.get("q") or "").strip()
        if not re.match(r"^[A-Za-z0-9_\-\./ ]{1,80}$", q):
            return None
        return ["search", "repo" if action == "search-repo" else "hub"] + q.split() + ["-o", "json"]
    if action == "show-values":
        return ["show", "values", k["chart"]] if valid_chart(k.get("chart")) else None
    if action in ("lint", "dep-update", "package", "template"):
        d = k.get("dir", "")
        if not os.path.isfile(os.path.join(d, "Chart.yaml")):
            return None
        if action == "template":
            nm = k.get("name") or "release"
            return ["template", nm, d] if valid_name(nm) else None
        return {"lint": ["lint", d], "dep-update": ["dependency", "update", d],
                "package": ["package", d, "-d", d]}[action]
    return None


def kustomize_cmd(action, d, have_kustomize=True):
    """(program, args) for build / diff / dry-run / apply in directory d."""
    if not find_kustomization(d):
        return None
    if action == "build":
        return ("kustomize", ["build", d]) if have_kustomize else ("kubectl", ["kustomize", d])
    if action == "diff":
        return ("kubectl", ["diff", "-k", d])
    if action == "dry-run":
        return ("kubectl", ["apply", "-k", d, "--dry-run=client"])
    if action == "apply":
        return ("kubectl", ["apply", "-k", d])
    return None


def _tree(headers):
    t = QTreeWidget()
    t.setHeaderLabels(headers)
    t.setRootIsDecorated(False)
    t.header().setSectionResizeMode(QHeaderView.ResizeToContents)
    return t


class _Base(QWidget):
    """Status line + output pane + runner shared by both pages."""

    def __init__(self, which=shutil.which, parent=None):
        super().__init__(parent)
        self._which = which
        self.lay = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        self.lay.addWidget(self.status)
        self.out = make_output(5000)
        self.runner = CliRunner(self.out, self)
        self.runner.finished.connect(self._job_done)
        self.ctx = ""
        self._queue = []

    def _job_done(self, job, code, out):
        pass

    def confirm_cluster(self, cmdline):
        ctx = self.ctx or T("unknown | غير معروف")
        return confirm.ask(
            self, "Z Code",
            T("This changes the cluster.\n\nContext: %s\nCommand: %s\n\nRun it? | سيغيّر العنقود (cluster).\n\n"
              "السياق: %s\nالأمر: %s\n\nتنفذه؟") % (ctx, cmdline))

    def run_cli(self, job, prog, args, quiet=False):
        path = _which_or_local(prog, self._which)
        if not path:
            self.runner.log("%s is not installed. | %s غير مثبّت." % (prog, prog))
            return False
        return self.runner.run(job, path, args, quiet=quiet)

    def chain(self, steps):
        """Quiet read-only probes, one after another (the runner runs one job at a time)."""
        self._queue = list(steps)
        self._next()

    def _next(self):
        from PyQt5.QtCore import QTimer
        if not self._queue:
            return
        job, prog, args = self._queue.pop(0)
        if not self._which(prog) or not self.runner.run(job, prog, args, quiet=True):
            QTimer.singleShot(0, self._next)

    def _after(self):
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, self._next)


class HelmPage(_Base):
    def __init__(self, project_root=None, open_file=None, run_cluster_confirm=None, which=shutil.which, parent=None):
        super().__init__(which, parent)
        self.project_root = project_root or (lambda: os.getcwd())
        self.open_file = open_file or (lambda p: None)
        self.bin = _which_or_local("helm", which)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        self._build_releases()
        self._build_repos()
        self._build_chart()
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.tabs)
        split.addWidget(self.out)
        split.setSizes([320, 160])
        self.lay.addWidget(split, 1)
        self.refresh()

    def showEvent(self, ev):
        """Re-resolve helm when the tab is opened.

        The Tool Installer can put helm in ~/.local/bin while this page is
        already built, and the page is not rebuilt afterwards. Cheap check,
        and the full refresh only runs when the answer actually changed.
        """
        super().showEvent(ev)
        try:
            b = _which_or_local("helm", self._which)
            if b != self.bin:
                self.bin = b
                self.refresh()
        except Exception:
            pass

    # ----- status -----
    def refresh(self):
        self.bin = _which_or_local("helm", self._which)
        if not self.bin:
            set_textT(self.status, "Helm is not installed. See helm.sh/docs/intro/install | Helm غير مثبّت. راجع توثيق التثبيت الرسمي.")
        else:
            set_textT(self.status, "Helm found: %s | Helm موجود: %s" % (self.bin, self.bin))
        for b in self._cluster_btns:
            b.setEnabled(bool(self.bin))
        if self.bin:
            self.chain([("version", "helm", ["version", "--short"]),
                        ("ctx", "kubectl", ["config", "current-context"]),
                        ("releases", "helm", helm_cmd("list", ns=self.ns_box.currentText() if hasattr(self, "ns_box") else "*")),
                        ("repos", "helm", helm_cmd("repo-list"))])

    def _job_done(self, job, code, out):
        if job == "version":
            self._ver = out.strip()
            set_textT(self.status, "Helm %s | Helm %s" % (self._ver, self._ver))
        elif job == "ctx":
            self.ctx = out.strip() if code == 0 else ""
            base = self.status.text()
            if self.ctx and "kubectl:" not in base:
                self.status.setText(base + "  ·  kubectl: " + self.ctx)
        elif job == "releases":
            self._fill_releases(parse_releases(out) if code == 0 else [])
        elif job == "repos":
            self._fill_repos(parse_repos(out) if code == 0 else [])
        elif job == "search":
            self._fill_search(parse_search(out) if code == 0 else [])
        if job in ("version", "ctx", "releases", "repos"):
            self._after()

    # ----- releases -----
    def _build_releases(self):
        w = QWidget()
        v = QVBoxLayout(w)
        row = QHBoxLayout()
        row.addWidget(QLabel("Namespace | النيمسبيس:"))
        self.ns_box = QComboBox()
        self.ns_box.setEditable(True)
        self.ns_box.addItem("*")
        self.ns_box.setToolTip("* = all namespaces | * = كل النطاقات")
        row.addWidget(self.ns_box, 1)
        b = QPushButton("Refresh | تحديث")
        b.clicked.connect(self.refresh)
        row.addWidget(b)
        v.addLayout(row)
        self.rel = _tree(["Name | الاسم", "Namespace | النيمسبيس", "Rev | رقم", "Status | الحالة",
                          "Chart | المخطط", "App | التطبيق"])
        v.addWidget(self.rel, 1)
        row = QHBoxLayout()
        self._cluster_btns = []
        for label, fn in (("Status | الحالة", lambda: self._rel("status")), ("Values | القيم", lambda: self._rel("get-values")),
                          ("History | السجل", lambda: self._rel("history")),
                          ("Rollback… | رجوع", self.rollback), ("Uninstall… | إزالة", self.uninstall)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self._cluster_btns.append(b)
        v.addLayout(row)
        self.tabs.addTab(w, T("Releases | الإصدارات"))

    def _sel_release(self):
        it = self.rel.currentItem()
        return (it.text(0), it.text(1), it.text(2)) if it else None

    def _rel(self, action):
        s = self._sel_release()
        if not s:
            return
        a = helm_cmd(action, name=s[0], ns=s[1])
        if a:
            self.run_cli(action, "helm", a)

    def rollback(self):
        s = self._sel_release()
        if not s:
            return
        rev = int(s[2]) - 1 if s[2].isdigit() else 0
        a = helm_cmd("rollback", name=s[0], ns=s[1], rev=rev)
        if a and rev >= 1 and self.confirm_cluster("helm " + " ".join(a)):
            self.run_cli("rollback", "helm", a)
            self.refresh()

    def uninstall(self):
        s = self._sel_release()
        if not s:
            return
        a = helm_cmd("uninstall", name=s[0], ns=s[1])
        if a and self.confirm_cluster("helm " + " ".join(a)):
            self.run_cli("uninstall", "helm", a)
            self.refresh()

    def _fill_releases(self, rows):
        self.rel.clear()
        for r in rows:
            self.rel.addTopLevelItem(QTreeWidgetItem(list(r)))

    # ----- repos and search -----
    def _build_repos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.repos = _tree(["Repo | المستودع", "URL | الرابط"])
        self.repos.setMaximumHeight(110)
        v.addWidget(self.repos)
        row = QHBoxLayout()
        self.r_name = QLineEdit()
        self.r_name.setPlaceholderText("name | الاسم")
        self.r_url = QLineEdit()
        self.r_url.setPlaceholderText("https://charts.example.com")
        row.addWidget(self.r_name)
        row.addWidget(self.r_url, 2)
        for label, fn in (("Add | إضافة", self.repo_add), ("Remove | إزالة", self.repo_remove),
                          ("Update | تحديث", lambda: self.run_cli("repo-update", "helm", helm_cmd("repo-update")))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self._cluster_btns.append(b)
        v.addLayout(row)
        row = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("search charts | ابحث عن شارت")
        self.q.returnPressed.connect(lambda: self.search("search-repo"))
        row.addWidget(self.q, 1)
        for label, act in (("Search repos | بحث في الريبوهات", "search-repo"), ("Search Hub | بحث في الهَب", "search-hub")):
            b = QPushButton(label)
            b.clicked.connect(lambda _c, a=act: self.search(a))
            row.addWidget(b)
            self._cluster_btns.append(b)
        v.addLayout(row)
        self.found = _tree(["Chart | المخطط", "Version | الإصدار", "App | التطبيق", "Description | الوصف"])
        v.addWidget(self.found, 1)
        row = QHBoxLayout()
        self.i_name = QLineEdit()
        self.i_name.setPlaceholderText("release name | اسم الإصدار")
        self.i_ns = QLineEdit("default")
        self.i_dry = QCheckBox("Dry run | تجربة")
        self.i_dry.setChecked(True)
        row.addWidget(self.i_name)
        row.addWidget(self.i_ns)
        row.addWidget(self.i_dry)
        b = QPushButton("Show values | إظهار القيم")
        b.clicked.connect(self.show_values)
        row.addWidget(b)
        b2 = QPushButton("Install… | تثبيت")
        b2.clicked.connect(lambda: self.install("install"))
        b3 = QPushButton("Upgrade… | ترقية")
        b3.clicked.connect(lambda: self.install("upgrade"))
        for x in (b2, b3):
            row.addWidget(x)
            self._cluster_btns.append(x)
        self._cluster_btns.append(b)
        v.addLayout(row)
        self.tabs.addTab(w, T("Repos | المستودعات"))

    def _fill_repos(self, rows):
        self.repos.clear()
        for r in rows:
            self.repos.addTopLevelItem(QTreeWidgetItem(list(r)))

    def _fill_search(self, rows):
        self.found.clear()
        for r in rows[:300]:
            self.found.addTopLevelItem(QTreeWidgetItem(list(r)))

    def repo_add(self):
        a = helm_cmd("repo-add", name=self.r_name.text().strip(), url=self.r_url.text().strip())
        if not a:
            self.runner.log("Invalid repo name or URL. | اسم أو رابط الريبو غلط.")
            return
        self.run_cli("repo-add", "helm", a)
        self.refresh()

    def repo_remove(self):
        it = self.repos.currentItem()
        a = helm_cmd("repo-remove", name=it.text(0)) if it else None
        if a and confirm.ask(self, "Z Code", T("Remove repo %s? | تشيل الريبو %s؟" % (it.text(0), it.text(0)))):
            self.run_cli("repo-remove", "helm", a)
            self.refresh()

    def search(self, action):
        a = helm_cmd(action, q=self.q.text())
        if a:
            self.run_cli("search", "helm", a, quiet=True)

    def _chart_sel(self):
        it = self.found.currentItem()
        return it.text(0) if it else ""

    def show_values(self):
        a = helm_cmd("show-values", chart=self._chart_sel())
        if a:
            self.run_cli("show", "helm", a)

    def install(self, action):
        a = helm_cmd(action, name=self.i_name.text().strip(), chart=self._chart_sel(),
                     ns=self.i_ns.text().strip(), dry=self.i_dry.isChecked())
        if not a:
            self.runner.log("Pick a chart and give a valid release name and namespace. | اختر شارت واكتب اسمًا صالحًا وNamespace صالحًا.")
            return
        if self.i_dry.isChecked() or self.confirm_cluster("helm " + " ".join(a)):
            self.run_cli(action, "helm", a)

    # ----- local chart -----
    def _build_chart(self):
        w = QWidget()
        v = QVBoxLayout(w)
        row = QHBoxLayout()
        self.c_dir = QLineEdit()
        self.c_dir.setPlaceholderText("chart folder (has Chart.yaml) | مجلد الشارت")
        b = QPushButton("Browse… | استعراض")
        b.clicked.connect(self.pick_dir)
        row.addWidget(self.c_dir, 1)
        row.addWidget(b)
        v.addLayout(row)
        self.c_info = QLabel()
        self.c_info.setObjectName("hint")
        v.addWidget(self.c_info)
        row = QHBoxLayout()
        self.c_name = QLineEdit("release")
        row.addWidget(QLabel("Release name | اسم الإصدار:"))
        row.addWidget(self.c_name)
        v.addLayout(row)
        row = QHBoxLayout()
        for label, act in (("Lint | فحص", "lint"), ("Template | قالب", "template"),
                           ("Dependency update | تحديث الاعتماديات", "dep-update"), ("Package | الحزمة", "package")):
            b = QPushButton(label)
            b.clicked.connect(lambda _c, a=act: self.chart_action(a))
            row.addWidget(b)
            self._cluster_btns.append(b)
        v.addLayout(row)
        row = QHBoxLayout()
        for label, fn in (("Open Chart.yaml | فتح Chart.yaml", lambda: self._open("Chart.yaml")),
                          ("Open values.yaml | فتح values.yaml", lambda: self._open("values.yaml"))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        v.addLayout(row)
        v.addStretch(1)
        self.c_dir.textChanged.connect(self._chart_info)
        self.tabs.addTab(w, T("Chart | المخطط"))

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Chart folder", self.project_root())
        if d:
            self.c_dir.setText(d)

    def _chart_info(self):
        n, ver = chart_info(self.c_dir.text().strip())
        self.c_info.setText(("%s %s" % (n, ver)) if n else T("No Chart.yaml in this folder. | لا يوجد Chart.yaml هنا."))

    def chart_action(self, act):
        a = helm_cmd(act, dir=self.c_dir.text().strip(), name=self.c_name.text().strip())
        if a:
            self.run_cli(act, "helm", a)
        else:
            self.runner.log("Pick a folder that contains Chart.yaml. | اختر مجلدًا يحتوي على Chart.yaml.")

    def _open(self, name):
        p = os.path.join(self.c_dir.text().strip(), name)
        if os.path.isfile(p):
            self.open_file(p)


class KustomizePage(_Base):
    def __init__(self, project_root=None, open_file=None, which=shutil.which, parent=None):
        super().__init__(which, parent)
        self.project_root = project_root or (lambda: os.getcwd())
        self.open_file = open_file or (lambda p: None)
        self.k_bin = _which_or_local("kustomize", which)
        self.kubectl = _which_or_local("kubectl", which)
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText("folder with kustomization.yaml | مجلد يحتوي على kustomization.yaml")
        b = QPushButton("Browse… | استعراض")
        b.clicked.connect(self.pick_dir)
        row.addWidget(self.dir, 1)
        row.addWidget(b)
        self.lay.addLayout(row)
        self.tree = _tree(["Kind | النوع", "Entry | العنصر"])
        self.tree.setMaximumHeight(130)
        self.lay.addWidget(self.tree)
        row = QHBoxLayout()
        self.btns = []
        for label, fn in (("Build | بناء", lambda: self.act("build")), ("Diff | فروقات", lambda: self.act("diff")),
                          ("Dry-run apply | تجربة", lambda: self.act("dry-run")), ("Apply… | تطبيق", lambda: self.act("apply")),
                          ("Open kustomization | فتح", self.open_k)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.btns.append(b)
        self.lay.addLayout(row)
        self.lay.addWidget(self.out, 1)
        self.dir.textChanged.connect(self.reload)
        self.reload()
        if self.kubectl:
            self.chain([("ctx", "kubectl", ["config", "current-context"])])

    def _job_done(self, job, code, out):
        if job == "ctx":
            self.ctx = out.strip() if code == 0 else ""
            self._status()
            self._after()

    def _status(self):
        ctx = (" (%s)" % self.ctx) if self.ctx else ""
        en = "kustomize: %s  ·  kubectl: %s%s" % (
            self.k_bin or "not installed (kubectl kustomize is used if present)",
            self.kubectl or "not installed", ctx)
        ar = "kustomize: %s  ·  kubectl: %s%s" % (
            self.k_bin or "غير مثبّت (سيستخدم kubectl kustomize إن وُجد)",
            self.kubectl or "غير مثبّت", ctx)
        set_textT(self.status, en + " | " + ar)

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Kustomize folder", self.project_root())
        if d:
            self.dir.setText(d)

    def reload(self):
        self._status()
        self.tree.clear()
        k = find_kustomization(self.dir.text().strip())
        for b in self.btns:
            b.setEnabled(bool(k))
        if not k:
            return
        try:
            with open(k, encoding="utf-8") as f:
                res, patches, extras = parse_kustomization(f.read())
        except OSError:
            return
        for r in res:
            self.tree.addTopLevelItem(QTreeWidgetItem([T("resource | مورد"), r]))
        for p in patches:
            self.tree.addTopLevelItem(QTreeWidgetItem([T("patch | باتش"), p]))
        for key, val in extras.items():
            self.tree.addTopLevelItem(QTreeWidgetItem([key, json.dumps(val, ensure_ascii=False)[:120]]))

    def act(self, action):
        c = kustomize_cmd(action, self.dir.text().strip(), have_kustomize=bool(self.k_bin))
        if not c:
            self.runner.log("Pick a folder that contains kustomization.yaml. | اختر مجلدًا يحتوي على kustomization.yaml.")
            return
        prog, args = c
        if action == "apply" and not self.confirm_cluster("%s %s" % (prog, " ".join(args))):
            return
        self.run_cli(action, prog, args)

    def open_k(self):
        k = find_kustomization(self.dir.text().strip())
        if k:
            self.open_file(k)


class ChartsPanel(QWidget):
    def __init__(self, project_root=None, open_file=None, which=shutil.which, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        self.helm = HelmPage(project_root, open_file, None, which)
        self.kustomize = KustomizePage(project_root, open_file, which)
        self.tabs.addTab(self.helm, "Helm")
        self.tabs.addTab(self.kustomize, "Kustomize")
        lay.addWidget(self.tabs)
        self.apply_icons()

    def apply_icons(self):
        from .hub import _tool_icon
        for i in range(self.tabs.count()):
            self.tabs.setTabIcon(i, _tool_icon(self.tabs.tabText(i), "#888888"))
