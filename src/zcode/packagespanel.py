"""Packages manager: pip / npm / cargo / go, project- and venv-aware.

Everything runs through the real tools (pip, npm, cargo, go) in a
QProcess, so nothing blocks the UI and the output streams live.  The
parsing and command-building helpers are plain functions so they can be
tested without the tools installed.  Z Code never talks to a package
registry itself and never stores credentials.
"""
import json
import os
import re
import shutil
import sys

from PyQt5.QtCore import Qt, QProcess, QProcessEnvironment
from .i18n import T
from . import confirm
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QTreeWidget,
                             QTreeWidgetItem, QPlainTextEdit, QMessageBox,
                             QInputDialog, QSplitter, QHeaderView)

ECOS = ("pip", "npm", "cargo", "go")
TOOL = {"pip": "pip", "npm": "npm", "cargo": "cargo", "go": "go"}


# ---------- detection ----------
def find_venv_python(project):
    """Return the python of a project venv (.venv/venv/env) or None."""
    for d in (".venv", "venv", "env"):
        for rel in (("bin", "python"), ("Scripts", "python.exe")):
            p = os.path.join(project, d, *rel)
            if os.path.isfile(p):
                return p
    return None


def detect_ecosystems(project):
    found = []
    if not project or not os.path.isdir(project):
        return found
    has = lambda *n: any(os.path.exists(os.path.join(project, x)) for x in n)
    if has("requirements.txt", "pyproject.toml", "setup.py", "Pipfile") \
            or find_venv_python(project):
        found.append("pip")
    if has("package.json"):
        found.append("npm")
    if has("Cargo.toml"):
        found.append("cargo")
    if has("go.mod"):
        found.append("go")
    return found


def tool_path(eco):
    return shutil.which(TOOL[eco])


def python_for(project):
    """(python, is_venv). Falls back to the interpreter running Z Code."""
    v = find_venv_python(project) if project else None
    if v:
        return v, True
    return (shutil.which("python3") or sys.executable), False


# ---------- parsers ----------
def parse_pip_list(text):
    try:
        data = json.loads(text or "[]")
    except Exception:
        return []
    return [(d.get("name", ""), d.get("version", ""), "") for d in data]


def parse_pip_outdated(text):
    try:
        data = json.loads(text or "[]")
    except Exception:
        return {}
    return {d.get("name", "").lower(): d.get("latest_version", "") for d in data}


def parse_npm_list(text):
    try:
        data = json.loads(text or "{}")
    except Exception:
        return []
    deps = data.get("dependencies", {}) or {}
    return sorted((n, (v or {}).get("version", ""), "") for n, v in deps.items())


def parse_npm_outdated(text):
    try:
        data = json.loads(text or "{}")
    except Exception:
        return {}
    return {n: (v or {}).get("latest", "") for n, v in data.items()
            if isinstance(v, dict)}


def parse_cargo_toml(text):
    """Dependencies from Cargo.toml (name, requirement). Simple TOML subset."""
    out, sect = [], None
    for raw in (text or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.match(r"\[(.+)\]$", line)
        if m:
            sect = m.group(1).strip()
            continue
        if sect and re.match(r"(dev-|build-)?dependencies$", sect.split(".")[-1]) \
                and "=" in line:
            name, val = [x.strip() for x in line.split("=", 1)]
            ver = ""
            mv = re.match(r'^"([^"]*)"$', val)
            if mv:
                ver = mv.group(1)
            else:
                mv = re.search(r'version\s*=\s*"([^"]*)"', val)
                ver = mv.group(1) if mv else val[:20]
            out.append((name, ver, ""))
    return out


def parse_go_list(text):
    out = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2:  # first line (main module) has no version
            out.append((parts[0], parts[1], ""))
    return out


def parse_go_outdated(text):
    """`go list -m -u all` lines: 'mod v1 [v2]'."""
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^(\S+)\s+\S+\s+\[(\S+)\]", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


# ---------- command builders: (program, args) ----------
def list_cmd(eco, project):
    if eco == "pip":
        py, _ = python_for(project)
        return py, ["-m", "pip", "list", "--format=json"]
    if eco == "npm":
        return "npm", ["ls", "--json", "--depth=0"]
    if eco == "go":
        return "go", ["list", "-m", "all"]
    return None  # cargo: read Cargo.toml


def outdated_cmd(eco, project):
    if eco == "pip":
        py, _ = python_for(project)
        return py, ["-m", "pip", "list", "--outdated", "--format=json"]
    if eco == "npm":
        return "npm", ["outdated", "--json"]
    if eco == "go":
        return "go", ["list", "-m", "-u", "all"]
    if eco == "cargo":
        return "cargo", ["update", "--dry-run"]
    return None


def install_cmd(eco, project, spec):
    if eco == "pip":
        py, venv = python_for(project)
        a = ["-m", "pip", "install"]
        if not venv:
            a.append("--user")
        return py, a + [spec]
    if eco == "npm":
        return "npm", ["install", spec]
    if eco == "cargo":
        return "cargo", ["add", spec]
    return "go", ["get", spec]


def uninstall_cmd(eco, project, name):
    if eco == "pip":
        py, _ = python_for(project)
        return py, ["-m", "pip", "uninstall", "-y", name]
    if eco == "npm":
        return "npm", ["uninstall", name]
    if eco == "cargo":
        return "cargo", ["remove", name]
    # go has no uninstall: drop the import, then tidy
    return "go", ["mod", "tidy"]


def upgrade_cmd(eco, project, name):
    if eco == "pip":
        py, venv = python_for(project)
        a = ["-m", "pip", "install", "--upgrade"]
        if not venv:
            a.append("--user")
        return py, a + [name]
    if eco == "npm":
        return "npm", ["install", name + "@latest"]
    if eco == "cargo":
        return "cargo", ["update", "-p", name]
    return "go", ["get", name + "@latest"]


def valid_spec(spec):
    """Reject anything that could be read as a flag or contains whitespace."""
    return bool(spec) and not spec.startswith("-") and not re.search(r"\s", spec)


class PackagesPanel(QWidget):
    def __init__(self, get_cwd=lambda: os.getcwd(), parent=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self.proc = None
        self._job = None
        self._buf = ""
        self._outdated = {}
        self._rows = []
        self._pending_refresh = False
        self._job_key = None
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.eco = QComboBox()
        self.eco.addItems(ECOS)
        from .hub import _tool_icon
        for i, e in enumerate(ECOS):
            self.eco.setItemIcon(i, _tool_icon(e, "#888888"))
        self.eco.currentIndexChanged.connect(self.refresh)
        self.project = QLineEdit()
        self.project.setPlaceholderText("Project folder | مجلد المشروع")
        self.project.editingFinished.connect(self.refresh)
        self.refresh_btn = QPushButton("Refresh | تحديث")
        self.refresh_btn.clicked.connect(self.refresh)
        self.check_btn = QPushButton("Check updates | عرض التحديثات")
        self.check_btn.clicked.connect(self.check_outdated)
        for w in (self.eco, self.project, self.refresh_btn, self.check_btn):
            top.addWidget(w)
        top.setStretch(1, 1)
        lay.addLayout(top)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter | فلتر")
        self.filter.textChanged.connect(self._fill)
        lay.addWidget(self.filter)
        split = QSplitter(Qt.Vertical)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Package | الحزمة", "Version | الإصدار",
                                   "Latest | الأحدث"])
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.header().setMinimumSectionSize(110)
        split.addWidget(self.tree)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(5000)
        split.addWidget(self.out)
        split.setSizes([300, 160])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        self.install_btn = QPushButton("Install | تثبيت")
        self.upgrade_btn = QPushButton("Upgrade selected | ترقية")
        self.remove_btn = QPushButton("Uninstall | حذف")
        self.cancel_btn = QPushButton("Cancel | إلغاء")
        self.install_btn.clicked.connect(self.install)
        self.upgrade_btn.clicked.connect(self.upgrade)
        self.remove_btn.clicked.connect(self.uninstall)
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.setEnabled(False)
        for w in (self.install_btn, self.upgrade_btn, self.remove_btn,
                  self.cancel_btn):
            row.addWidget(w)
        lay.addLayout(row)
        self._buttons = (self.install_btn, self.upgrade_btn, self.remove_btn,
                         self.refresh_btn, self.check_btn)

    # ----- state -----
    def current_project(self):
        t = self.project.text().strip()
        return t if t else (self.get_cwd() or "")

    def set_project(self, path):
        self.project.setText(path or "")
        auto = detect_ecosystems(path or "")
        if auto:
            self.eco.blockSignals(True)
            self.eco.setCurrentText(auto[0])
            self.eco.blockSignals(False)
        self.refresh()

    def showEvent(self, e):
        super().showEvent(e)
        if not self._rows and not self.project.text():
            self.set_project(self.get_cwd())

    def _busy(self, on):
        for b in self._buttons:
            b.setEnabled(not on)
        self.cancel_btn.setEnabled(on)

    def _env_note(self, eco, project):
        if eco == "pip":
            py, venv = python_for(project)
            return ("venv: " + py) if venv else T(
                "No project venv found: installs go to --user (system python: %s) | "
                "لا يوجد venv للمشروع: سيتم التثبيت في --user (Python النظام: %s)" % (py, py))
        return ""

    # ----- run -----
    def _start(self, job, prog, args, cwd):
        if self.proc is not None:
            return False
        exe = prog if os.path.isabs(prog) else shutil.which(prog)
        if not exe:
            self.status.setText(T("'%s' is not installed. | '%s' غير مثبّت." % (prog, prog)))
            return False
        self._job, self._buf = job, ""
        self._job_key = (self.eco.currentText(), self.current_project())
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(cwd if os.path.isdir(cwd or "") else os.getcwd())
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("NO_COLOR", "1")
        self.proc.setProcessEnvironment(env)
        self.proc.readyReadStandardOutput.connect(self._on_out)
        self.proc.readyReadStandardError.connect(self._on_err)
        self.proc.finished.connect(self._on_done)
        self.proc.errorOccurred.connect(self._on_error)
        if job.startswith(("install", "upgrade", "uninstall")):
            self.out.appendPlainText("$ %s %s" % (os.path.basename(exe), " ".join(args)))
        self._busy(True)
        self.proc.start(exe, args)
        return True

    def _on_out(self):
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._buf += data
        if self._job and self._job.startswith(("install", "upgrade", "uninstall")):
            self.out.appendPlainText(data.rstrip("\n"))

    def _on_err(self):
        data = bytes(self.proc.readAllStandardError()).decode("utf-8", "replace")
        if data.strip():
            self.out.appendPlainText(data.rstrip("\n"))

    def _on_error(self, err):
        if err == QProcess.FailedToStart:
            self.status.setText(T("Could not start the tool | مقدرتش أشغل الأداة"))
            self._finish()

    def _finish(self):
        p, self.proc = self.proc, None
        if p is not None:
            p.deleteLater()
        self._busy(False)
        if self._pending_refresh:
            self._pending_refresh = False
            self.refresh()

    def _on_done(self, code, _st):
        job, buf = self._job, self._buf
        eco, jproj = self._job_key
        self._finish()
        if (eco, jproj) != (self.eco.currentText(), self.current_project()):
            return   # user switched ecosystem/folder meanwhile: reload happens via pending refresh
        if job == "list":
            self._set_rows(eco, buf, code)
        elif job == "outdated":
            if eco == "pip":
                self._outdated = parse_pip_outdated(buf)
            elif eco == "npm":
                self._outdated = parse_npm_outdated(buf)   # npm exits 1 when outdated
            elif eco == "go":
                self._outdated = parse_go_outdated(buf)
            else:
                self._outdated = {}
                self.out.appendPlainText(buf)
            self._fill()
            self.status.setText(T("%d package(s) with updates | حزم بها تحديث: %d"
                                % (len(self._outdated), len(self._outdated))))
        else:
            ok = code == 0
            self.out.appendPlainText("[exit %d] %s" % (code, "done | تم" if ok else "failed | فشل"))
            self.refresh()

    def cancel(self):
        if self.proc is not None:
            self.proc.kill()
            self.out.appendPlainText("[cancelled] | [تم الإلغاء]")

    # ----- actions -----
    def refresh(self, *_):
        if self.proc is not None:
            if self._job_key != (self.eco.currentText(), self.current_project()):
                self._pending_refresh = True   # eco/folder changed: reload after the job
            return
        eco, project = self.eco.currentText(), self.current_project()
        self._outdated = {}
        note = self._env_note(eco, project)
        if tool_path(eco) is None and eco != "pip":
            self.status.setText(T("%s is not installed on this machine. | الأداة %s غير مثبّتة." % (TOOL[eco], TOOL[eco])))
            self._rows = []
            self._fill()
            return
        if eco == "cargo":
            try:
                with open(os.path.join(project, "Cargo.toml"), encoding="utf-8") as f:
                    self._rows = parse_cargo_toml(f.read())
                self.status.setText(T("التبعيات من Cargo.toml (معلنة، غير محلولة). | Dependencies from Cargo.toml (declared, not resolved). ") + note)
            except Exception:
                self._rows = []
                self.status.setText(T("No Cargo.toml in this folder. | لا يوجد Cargo.toml"))
            self._fill()
            return
        prog, args = list_cmd(eco, project)
        self.status.setText((T("جارٍ التحميل…  | Loading… ") + note).strip())
        self._start("list", prog, args, project)

    def _set_rows(self, eco, buf, code):
        project = self.current_project()
        if eco == "pip":
            self._rows = parse_pip_list(buf)
        elif eco == "npm":
            self._rows = parse_npm_list(buf)
        else:
            self._rows = parse_go_list(buf)
        self.status.setText(T("%d package(s) | الحزم: %d" % (len(self._rows), len(self._rows))) + ". " + self._env_note(eco, project))
        self._fill()

    def _fill(self, *_):
        q = self.filter.text().strip().lower()
        self.tree.clear()
        for name, ver, _x in self._rows:
            if q and q not in name.lower():
                continue
            latest = self._outdated.get(name) or self._outdated.get(name.lower(), "")
            it = QTreeWidgetItem([name, ver, latest])
            self.tree.addTopLevelItem(it)

    def check_outdated(self):
        eco, project = self.eco.currentText(), self.current_project()
        c = outdated_cmd(eco, project)
        if c:
            self.status.setText(T("Checking for updates (contacts the registry)… | جارٍ التحقق من التحديثات…"))
            self._start("outdated", c[0], c[1], project)

    def _selected(self):
        return [i.text(0) for i in self.tree.selectedItems()]

    def install(self):
        eco, project = self.eco.currentText(), self.current_project()
        spec, ok = QInputDialog.getText(self, "Install | تثبيت",
                                        "Package name (e.g. requests==2.31 or lodash@4) | اسم الحزمة")
        spec = spec.strip()
        if not ok or not spec:
            return
        if not valid_spec(spec):
            self.status.setText(T("Invalid package spec (no spaces or leading '-'). | اسم غير صالح"))
            return
        prog, args = install_cmd(eco, project, spec)
        self._start("install", prog, args, project)

    def upgrade(self):
        eco, project = self.eco.currentText(), self.current_project()
        names = self._selected()
        if not names:
            self.status.setText(T("Select a package first. | اختر حزمةً"))
            return
        prog, args = upgrade_cmd(eco, project, names[0])
        if len(names) > 1:
            self.out.appendPlainText(T("ترقية واحدة واحدة، ونبدأ بـ  | Upgrading one at a time; starting with ") + names[0])
        self._start("upgrade", prog, args, project)

    def uninstall(self):
        eco, project = self.eco.currentText(), self.current_project()
        names = self._selected()
        if not names:
            self.status.setText(T("Select a package first. | اختر حزمةً"))
            return
        if eco == "go":
            confirm.notice(self, "go",
                "Go has no uninstall. Remove the import from your code, then Z Code runs 'go mod tidy'. | "
                "امسح الـ import من الكود وبعدين بنشغل go mod tidy.")
        else:
            r = confirm.ask(self, "Uninstall | حذف",
                                     "Uninstall %s? | تحذف %s؟" % (names[0], names[0]))
            if not r:
                return
        prog, args = uninstall_cmd(eco, project, names[0])
        self._start("uninstall", prog, args, project)
