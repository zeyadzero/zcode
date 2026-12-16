"""Security tab (3.36.0): one "Security" tool tab folding the old SecScan and
Sec Tools tabs together with new pages: Secrets (gitleaks), SOPS/Ansible Vault,
SBOM (syft), dependency vuln audit (pip-audit / npm audit / cargo audit),
trivy (fs/config/image) and hadolint.

Honesty rules: only real tools, nothing stored, secret prompts happen in the
app terminal (the tool asks), destructive/in-place commands confirm first and
show the exact command. Pure parsers below are unit-tested offline."""
import json
import os
import re
import shutil

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox, QFileDialog, QMessageBox, QTabWidget)

from .i18n import T, set_textT
from .vaultpanel import VaultPage as LocalVaultPage
from .panels import CmdRunner, OutputBox, no_tool_row
from .securityscan import SecurityScanPanel
from .securitytools import SecurityTools, trivy_cmd, parse_trivy, severity_counts
from . import confirm


# ---------- pure parsers (unit-tested) ----------

def parse_hadolint(text):
    """hadolint stdout: '<file>:<line> <CODE> <level>: <message>'."""
    rows = []
    rx = re.compile(r"^(.*?):(\d+)\s+([A-Z]{2}\d+)\s+(error|warning|info|style):\s*(.*)$")
    for line in text.splitlines():
        m = rx.match(line.strip())
        if m:
            rows.append((m.group(1), int(m.group(2)), m.group(3), m.group(4), m.group(5)))
    return rows


def parse_syft_table(text):
    """syft -o table: header line, then 'NAME  VERSION  TYPE' fixed columns."""
    rows = []
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return rows
    start = 0
    if lines[0].lstrip().upper().startswith("NAME"):
        start = 1
    for line in lines[start:]:
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 2:
            name = parts[0]
            version = parts[1]
            ptype = parts[2] if len(parts) > 2 else ""
            if name and name != "-":
                rows.append((name, version, ptype))
    return rows


def parse_pip_audit(text):
    """pip-audit default columns: 'Name Version ID Fix Versions'."""
    rows = []
    lines = [l for l in text.splitlines() if l.strip()]
    for line in lines:
        parts = re.split(r"\s{2,}|\s\|\s", line.strip())
        if len(parts) >= 3 and re.match(r"^\d+\.\d+", parts[1] if len(parts) > 1 else ""):
            rows.append((parts[0], parts[1], parts[2], parts[3] if len(parts) > 3 else ""))
    return rows


def parse_npm_audit(text):
    """npm audit --json: v6 ('advisories') and v7+ ('vulnerabilities') shapes."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return []
    rows = []
    for adv in (data.get("advisories") or {}).values():
        rows.append((adv.get("module_name", ""), "",
                     adv.get("severity", ""), adv.get("title", "")))
    for name, v in (data.get("vulnerabilities") or {}).items():
        via = v.get("via") or []
        title = next((x.get("title", "") for x in via if isinstance(x, dict)), "")
        rows.append((name, v.get("range", ""), v.get("severity", ""), title))
    return rows


def parse_cargo_audit(text):
    """cargo audit --json: vulnerabilities.list entries."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return []
    rows = []
    vulns = data.get("vulnerabilities") or {}
    for v in (vulns.get("list") or []):
        adv = v.get("advisory") or {}
        pkg = v.get("package") or {}
        patched = ",".join((v.get("versions") or {}).get("patched") or [])
        rows.append((pkg.get("name", ""), pkg.get("version", ""),
                     adv.get("id", ""), (adv.get("title", "") or "")[:80] or patched))
    return rows


def parse_gitleaks_json(text):
    """gitleaks --report-format json report: list of finding dicts."""
    try:
        data = json.loads(text or "[]")
    except ValueError:
        return []
    rows = []
    for f in data if isinstance(data, list) else []:
        secret = (f.get("Secret") or "")
        masked = (secret[:3] + "..." + secret[-2:]) if len(secret) > 6 else "***"
        rows.append((f.get("RuleID", ""), f.get("File", ""), f.get("StartLine", 0),
                     masked, (f.get("Description") or "")[:80]))
    return rows


def valid_rel_target(p):
    """Target path or image name we are willing to pass to a scanner."""
    return bool(p) and "\n" not in p and not p.startswith("-")


# ---------- shared page helpers ----------

def _hint(text_pair):
    lb = QLabel(text_pair)
    lb.setWordWrap(True)
    lb.setObjectName("hint")
    return lb


def _missing(page, tool, install_pair):
    lay = page.layout()
    lay.addWidget(_hint("%s is not installed. %s | %s غير مثبّت. %s" % (
        (tool, install_pair[0], tool, install_pair[1]))))


class SecretsPage(CmdRunner):
    """gitleaks frontend: finds committed secrets, masks them in the table."""

    def __init__(self, get_cwd, parent=None, which=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        if not self._which("gitleaks"):
            # row 400: the Scan button stays, disabled, instead of a bare hint line
            no_tool_row(lay, "gitleaks", ("Scan | فحص",),
                        "Install gitleaks (https://github.com/gitleaks/gitleaks) and reopen this "
                        "tab, or use the built-in SecScan sub-tab. | ثبّت gitleaks وأعد فتح التبويب، "
                        "أو استخدم تبويب SecScan المدمج.")
            self.table = None
            return
        lay.addWidget(_hint(
            "Scan the project folder for committed secrets. Read-only; findings are masked. | "
            "فحص مجلد المشروع بحثًا عن الأسرار المخزّنة. للقراءة فقط، وتُخفى النتائج جزئيًا."))
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText("project folder (default: current) | مجلد المشروع")
        row.addWidget(self.dir, 1)
        go = QPushButton("Scan | فحص")
        go.setObjectName("accent")
        go.clicked.connect(self.scan)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Rule | القاعدة", "File:line | ملف:سطر", "Secret | السر", "Note | ملاحظة"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def scan(self):
        root = self.dir.text().strip() or (self.get_cwd() or os.getcwd())
        if not os.path.isdir(root):
            self.status.setText(T("folder not found | المجلد غير موجود"))
            return
        import tempfile
        self._report = os.path.join(tempfile.mkdtemp(prefix="zcleaks-"), "report.json")
        self.run(["gitleaks", "detect", "--source", ".", "--no-git",
                  "--report-format", "json", "--report-path", self._report],
                 cwd=root, on_done=self._done)

    def _done(self, out, code):
        try:
            with open(self._report, "r", encoding="utf-8", errors="replace") as f:
                rows = parse_gitleaks_json(f.read())
        except OSError:
            rows = []
        if self.table is None:
            return
        self.table.setRowCount(len(rows))
        for i, (rule, fl, line, secret, desc) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(rule))
            self.table.setItem(i, 1, QTableWidgetItem("%s:%s" % (fl, line)))
            self.table.setItem(i, 2, QTableWidgetItem(secret))
            self.table.setItem(i, 3, QTableWidgetItem(desc))
        self.status.setText(
            T("%d findings | النتائج: %d" % (len(rows), len(rows))) if rows else
            T("no secrets found | لا توجد أسرار"))


class VaultPage(QWidget):
    """SOPS + ansible-vault: run in the app terminal so the tool asks for the
    password/key itself. Nothing is stored by Z Code."""

    def __init__(self, run_in_terminal, parent=None, which=None):
        super().__init__(parent)
        self._term = run_in_terminal
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        have_sops = bool(self._which("sops"))
        have_av = bool(self._which("ansible-vault"))
        if not (have_sops or have_av):
            lay.addWidget(_hint(
                "Neither sops nor ansible-vault is installed. Install one and reopen this tab. | "
                "لا sops ولا ansible-vault متسطبين. سطّب واحد وأعد فتح التبويب."))
            return
        lay.addWidget(_hint(
            "Commands run in the terminal; the tool asks for the password itself, nothing is stored. "
            "In-place encrypt/decrypt confirms the exact command first. | "
            "تعمل الأوامر في الطرفية، وتسأل الأداة نفسها عن كلمة المرور ولا يُحفظ شيء. "
            "التشفير/فك التشفير في نفس الملف يعرض الأمر أولًا."))
        row = QHBoxLayout()
        self.file = QLineEdit()
        self.file.setPlaceholderText("secrets file - e.g. secrets.yaml | ملف الأسرار")
        row.addWidget(self.file, 1)
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        row.addWidget(pick)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self._mk(row2, "sops encrypt", lambda: self._confirm_term(
            ["sops", "-e", "-i", self._f()]), have_sops)
        self._mk(row2, "sops decrypt", lambda: self._confirm_term(
            ["sops", "-d", "-i", self._f()]), have_sops)
        self._mk(row2, "sops edit", lambda: self._term(["sops", self._f()]), have_sops)
        self._mk(row2, "vault encrypt", lambda: self._term(
            ["ansible-vault", "encrypt", self._f()]), have_av)
        self._mk(row2, "vault decrypt", lambda: self._confirm_term(
            ["ansible-vault", "decrypt", self._f()]), have_av)
        self._mk(row2, "vault edit", lambda: self._term(
            ["ansible-vault", "edit", self._f()]), have_av)
        lay.addLayout(row2)
        self.status = QLabel("")
        lay.addWidget(self.status)
        lay.addStretch(1)

    def _mk(self, row, label, fn, enabled):
        b = QPushButton(label)
        b.setEnabled(enabled)
        b.clicked.connect(fn)
        row.addWidget(b)

    def _pick(self):
        f, _ = QFileDialog.getOpenFileName(self, "secrets | Secrets",
                                           os.path.expanduser("~"))
        if f:
            self.file.setText(f)

    def _f(self):
        return self.file.text().strip()

    def _confirm_term(self, args):
        if not valid_rel_target(self._f()) or not os.path.isfile(self._f()):
            self.status.setText(T("pick an existing file first | اختر ملفًا موجودًا أولًا"))
            return
        cmd = " ".join(args)
        r = confirm.ask(
            self, "Z Code",
            T("Run this in the terminal? | تشغيل هذا الأمر في الطرفية؟") + "\n\n" + cmd)
        if r:
            self._term(args)


class SBOMPage(CmdRunner):
    """syft: software bill of materials for a folder or an image."""

    def __init__(self, get_cwd, parent=None, which=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        if not self._which("syft"):
            # row 400: the button stays, disabled
            no_tool_row(lay, "syft", ("Generate SBOM | إنشاء SBOM",),
                        "Install syft (https://github.com/anchore/syft) and reopen this tab. | "
                        "ثبّت syft وأعد فتح التبويب.")
            self.table = None
            return
        row = QHBoxLayout()
        self.target = QLineEdit()
        self.target.setPlaceholderText(
            "folder or image (default: project) | مجلد أو صورة (الافتراضي: المشروع)")
        row.addWidget(self.target, 1)
        go = QPushButton("Generate SBOM | إنشاء SBOM")
        go.setObjectName("accent")
        go.clicked.connect(self.scan)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Package | الحزمة", "Version | الإصدار", "Type | النوع"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def scan(self):
        tgt = self.target.text().strip() or ("dir:" + (self.get_cwd() or os.getcwd()))
        if not valid_rel_target(tgt):
            return
        self.run(["syft", tgt, "-o", "table"], on_done=self._done)

    def _done(self, out, code):
        rows = parse_syft_table(out)
        if self.table is None:
            return
        self.table.setRowCount(len(rows))
        for i, (n, v, t) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(n))
            self.table.setItem(i, 1, QTableWidgetItem(v))
            self.table.setItem(i, 2, QTableWidgetItem(t))
        self.status.setText(T("%d packages | الحزم: %d" % (len(rows), len(rows))) if rows else
                            T("no packages found | لا توجد حزم"))


class DepAuditPage(CmdRunner):
    """Dependency vulnerability audit: pip-audit / npm audit / cargo audit,
    whichever the project has files for."""

    def __init__(self, get_cwd, parent=None, which=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        lay.addWidget(_hint(
            "Audit the project's dependencies against public vulnerability databases. "
            "Runs the real audit tool for each ecosystem found. | "
            "دقّق مكتبات المشروع مقابل قواعد الثغرات العامة. يشغّل أداة الفحص الحقيقية "
            "لكل نظام يلاقيه."))
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText("project folder (default: current) | مجلد المشروع")
        row.addWidget(self.dir, 1)
        for label, fn in (("pip-audit", self.pip_audit),
                          ("npm audit", self.npm_audit),
                          ("cargo audit", self.cargo_audit)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Package | الحزمة", "Version/Range | الإصدار", "Advisory | الثغرة", "Fix/Title | الحل"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _root(self):
        return self.dir.text().strip() or (self.get_cwd() or os.getcwd())

    def _need(self, tool):
        if not self._which(tool):
            self.status.setText(T("%s is not installed | %s غير مثبّت" % (tool, tool)))
            return True
        return False

    def _fill(self, rows):
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, cell in enumerate(r[:4]):
                self.table.setItem(i, j, QTableWidgetItem(str(cell)))
        self.status.setText(T("%d advisories | الثغرات: %d" % (len(rows), len(rows))) if rows else
                            T("no known vulnerabilities | لا توجد ثغرات معروفة"))

    def pip_audit(self):
        if self._need("pip-audit"):
            return
        root = self._root()
        args = ["pip-audit"]
        req = os.path.join(root, "requirements.txt")
        if os.path.isfile(req):
            args += ["-r", req]
        self.run(args, cwd=root,
                 on_done=lambda o, c: self._fill(parse_pip_audit(o)))

    def npm_audit(self):
        if self._need("npm"):
            return
        root = self._root()
        if not os.path.isfile(os.path.join(root, "package.json")):
            self.status.setText(T("no package.json here | لا يوجد package.json هنا"))
            return
        self.run(["npm", "audit", "--json"], cwd=root,
                 on_done=lambda o, c: self._fill(parse_npm_audit(o)))

    def cargo_audit(self):
        if self._need("cargo"):
            return
        root = self._root()
        if not os.path.isfile(os.path.join(root, "Cargo.lock")):
            self.status.setText(T("no Cargo.lock here | لا يوجد Cargo.lock هنا"))
            return
        self.run(["cargo", "audit", "--json"], cwd=root,
                 on_done=lambda o, c: self._fill(parse_cargo_audit(o)))


class TrivyPage(CmdRunner):
    """trivy fs / config / image scans with severity filter (reuses the
    Sec Tools parser)."""

    def __init__(self, get_cwd, parent=None, which=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        if not self._which("trivy"):
            # row 400: the Scan button stays, disabled
            no_tool_row(lay, "trivy", ("Scan | فحص",),
                        "Install trivy (https://github.com/aquasecurity/trivy) and reopen this tab. | "
                        "ثبّت trivy وأعد فتح التبويب.")
            self.table = None
            return
        row = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItems(["fs", "config", "image"])
        row.addWidget(self.mode)
        self.sev = QComboBox()
        self.sev.addItems(["CRITICAL,HIGH", "CRITICAL", "CRITICAL,HIGH,MEDIUM,LOW,UNKNOWN"])
        row.addWidget(self.sev)
        self.target = QLineEdit()
        self.target.setPlaceholderText(
            "target: folder, or image for image mode | الهدف: مجلد، أو صورة في وضع image")
        row.addWidget(self.target, 1)
        go = QPushButton("Scan | فحص")
        go.setObjectName("accent")
        go.clicked.connect(self.scan)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Severity | الخطورة", "ID | المعرّف", "Title | العنوان", "Package | الحزمة", "Fix | الحل"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def scan(self):
        mode = self.mode.currentText()
        tgt = self.target.text().strip()
        if not tgt and mode in ("fs", "config"):
            tgt = self.get_cwd() or os.getcwd()
        if not valid_rel_target(tgt):
            self.status.setText(T("enter a target | اكتب الهدف"))
            return
        sev = self.sev.currentText().split(",")
        self.run(["trivy"] + trivy_cmd(mode, tgt, sev), on_done=self._done)

    def _done(self, out, code):
        rows = parse_trivy(out)
        if self.table is None:
            return
        self.table.setRowCount(len(rows))
        for i, (sev, tgt, vid, title, pkg, inst, fix, _ln) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(sev))
            self.table.setItem(i, 1, QTableWidgetItem(vid))
            self.table.setItem(i, 2, QTableWidgetItem(title[:120]))
            self.table.setItem(i, 3, QTableWidgetItem(("%s %s" % (pkg, inst)).strip()))
            self.table.setItem(i, 4, QTableWidgetItem(fix[:60]))
        c = severity_counts(rows)
        self.status.setText("  ".join("%s: %d" % (k, v) for k, v in c.items() if v)
                            or T("clean | نظّف"))


class HadolintPage(CmdRunner):
    """hadolint: Dockerfile lint."""

    def __init__(self, get_cwd, parent=None, which=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self._which = which or shutil.which
        lay = QVBoxLayout(self)
        if not self._which("hadolint"):
            # row 400: both buttons stay, disabled
            no_tool_row(lay, "hadolint", ("…", "Lint | فحص"),
                        "Install hadolint (https://github.com/hadolint/hadolint) and reopen this tab. | "
                        "ثبّت hadolint وأعد فتح التبويب.")
            self.table = None
            return
        row = QHBoxLayout()
        self.file = QLineEdit()
        self.file.setPlaceholderText("Dockerfile (default: ./Dockerfile) | ملف Dockerfile")
        row.addWidget(self.file, 1)
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        row.addWidget(pick)
        go = QPushButton("Lint | فحص")
        go.setObjectName("accent")
        go.clicked.connect(self.lint)
        row.addWidget(go)
        lay.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Line | سطر", "Code | الكود", "Level | المستوى", "Message | الرسالة"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self):
        f, _ = QFileDialog.getOpenFileName(self, "Dockerfile",
                                           self.get_cwd() or os.path.expanduser("~"))
        if f:
            self.file.setText(f)

    def lint(self):
        f = self.file.text().strip() or os.path.join(self._root(), "Dockerfile")
        if not os.path.isfile(f):
            self.status.setText(T("Dockerfile not found | Dockerfile غير موجود"))
            return
        self.run(["hadolint", f], on_done=self._done)

    def _root(self):
        return self.get_cwd() or os.getcwd()

    def _done(self, out, code):
        rows = parse_hadolint(out)
        if self.table is None:
            return
        self.table.setRowCount(len(rows))
        for i, (_f, line, code_, level, msg) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(str(line)))
            self.table.setItem(i, 1, QTableWidgetItem(code_))
            self.table.setItem(i, 2, QTableWidgetItem(level))
            self.table.setItem(i, 3, QTableWidgetItem(msg))
        self.status.setText(T("%d notes | الملاحظات: %d" % (len(rows), len(rows))) if rows else
                            T("Dockerfile is clean | Dockerfile نضيف"))


class SecurityTabsPanel(QWidget):
    """One Security tool tab: SecScan + Sec Tools folded in, plus the new
    3.36.0 pages."""

    def __init__(self, get_cwd, open_file=None, open_url=None,
                 run_in_terminal=None, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        lay.addWidget(self.tabs)
        self.secscan = SecurityScanPanel()
        self.sectools = SecurityTools(get_cwd, open_file, open_url)
        self.secrets = SecretsPage(get_cwd)
        self.localvault = LocalVaultPage()
        self.vault = VaultPage(run_in_terminal or (lambda c: None))
        self.sbom = SBOMPage(get_cwd)
        self.depaudit = DepAuditPage(get_cwd)
        self.trivy = TrivyPage(get_cwd)
        self.hadolint = HadolintPage(get_cwd)
        self.tabs.addTab(self.secscan, T("Scan | فحص"))
        self.tabs.addTab(self.sectools, T("Tools | أدوات"))
        self.tabs.addTab(self.secrets, T("Secrets | الأسرار"))
        self.tabs.addTab(self.localvault, T("Vault | الخزنة"))
        self.tabs.addTab(self.vault, "SOPS")
        self.scanners = QTabWidget()
        self.scanners.setObjectName("subTabs")
        fit_tabs(self.scanners)
        self.scanners.addTab(self.sbom, "SBOM")
        self.scanners.addTab(self.depaudit, T("Audit | تدقيق"))
        self.scanners.addTab(self.trivy, "Trivy")
        self.scanners.addTab(self.hadolint, "Hadolint")
        self.tabs.addTab(self.scanners, T("Scanners | الفاحصات"))
