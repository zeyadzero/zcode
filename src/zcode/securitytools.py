"""Security tools: Trivy, SonarQube (sonar-scanner) and HashiCorp Vault.

Real CLIs only: trivy, sonar-scanner, vault.  Missing tool -> plain "not
installed" message.  Tokens are never written to disk: SONAR_TOKEN and
VAULT_TOKEN come from the environment or a masked prompt and live only in
memory for the process (Z Code does not save them).
"""
import json
import os
import re

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QTreeWidget,
                             QTreeWidgetItem, QPlainTextEdit, QMessageBox,
                             QInputDialog, QSplitter, QTabWidget, QFileDialog,
                             QHeaderView)

from .cliwidgets import CliRunner, make_output
from .i18n import T
import shutil

SEV_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 4}
SEV_COLOR = {"CRITICAL": "#E5484D", "HIGH": "#F76B15", "MEDIUM": "#E8B33C",
             "LOW": "#4C9BD8", "UNKNOWN": "#8A94B8"}


# ---------------- Trivy ----------------
def trivy_cmd(mode, target, severities=None):
    """mode: fs | config | image."""
    sev = ",".join(severities) if severities else "UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL"
    base = {"fs": ["fs", "--scanners", "vuln,secret,misconfig"],
            "config": ["config"], "image": ["image"]}[mode]
    return base + ["--format", "json", "--quiet", "--severity", sev, target]


def parse_trivy(text):
    """-> list of (severity, target, id, title, package, installed, fixed, line)."""
    try:
        data = json.loads(text or "{}")
    except Exception:
        return []
    rows = []
    for res in (data.get("Results") or []):
        tgt = res.get("Target", "")
        for v in (res.get("Vulnerabilities") or []):
            rows.append((v.get("Severity", "UNKNOWN"), tgt, v.get("VulnerabilityID", ""),
                         v.get("Title", "") or v.get("Description", "")[:100],
                         v.get("PkgName", ""), v.get("InstalledVersion", ""),
                         v.get("FixedVersion", ""), 0))
        for m in (res.get("Misconfigurations") or []):
            line = ((m.get("CauseMetadata") or {}).get("StartLine")) or 0
            rows.append((m.get("Severity", "UNKNOWN"), tgt, m.get("ID", ""),
                         m.get("Title", ""), "", "", m.get("Resolution", ""), line))
        for sct in (res.get("Secrets") or []):
            rows.append((sct.get("Severity", "UNKNOWN"), tgt, sct.get("RuleID", ""),
                         sct.get("Title", ""), "", "", "", sct.get("StartLine", 0)))
    rows.sort(key=lambda r: (SEV_ORDER.get(r[0], 9), r[1], r[2]))
    return rows


def severity_counts(rows):
    c = {k: 0 for k in SEV_ORDER}
    for r in rows:
        c[r[0] if r[0] in c else "UNKNOWN"] += 1
    return c


def valid_target(t):
    return bool(t) and not t.startswith("-") and "\n" not in t


# ---------------- Sonar ----------------
SONAR_PROPS = """sonar.projectKey={key}
sonar.projectName={key}
sonar.sources=.
sonar.exclusions=**/node_modules/**,**/.git/**,**/venv/**,**/.venv/**
sonar.sourceEncoding=UTF-8
"""


def valid_key(k):
    return bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,400}", k or ""))


def valid_url(u):
    return bool(re.fullmatch(r"https?://[^\s/$.?#][^\s]*", u or ""))


def sonar_cmd(key, url, props_exists):
    a = ["-Dsonar.host.url=" + url]
    if not props_exists:
        a += ["-Dsonar.projectKey=" + key, "-Dsonar.sources=."]
    return a


def sonar_dashboard_url(url, key):
    return url.rstrip("/") + "/dashboard?id=" + key


# ---------------- Vault ----------------
def vault_env(addr, token):
    e = {}
    if addr:
        e["VAULT_ADDR"] = addr
    if token:
        e["VAULT_TOKEN"] = token
    return e


def parse_vault_status(text):
    try:
        d = json.loads(text or "{}")
    except Exception:
        return {}
    return {"initialized": d.get("initialized"), "sealed": d.get("sealed"),
            "version": d.get("version", ""), "cluster": d.get("cluster_name", ""),
            "storage": d.get("storage_type", "")}


def parse_vault_list(text):
    try:
        d = json.loads(text or "[]")
    except Exception:
        return []
    return [x for x in d if isinstance(x, str)] if isinstance(d, list) else []


def parse_vault_kv(text):
    """`vault kv get -format=json` (KV v1/v2) -> (data dict, version or '')."""
    try:
        d = json.loads(text or "{}")
    except Exception:
        return {}, ""
    data = d.get("data") or {}
    if isinstance(data, dict) and "data" in data and "metadata" in data:
        return data.get("data") or {}, str((data.get("metadata") or {}).get("version", ""))
    return data if isinstance(data, dict) else {}, ""


def mask(v):
    return "•" * min(max(len(str(v)), 6), 16)


def valid_path(p):
    return bool(re.fullmatch(r"[A-Za-z0-9_./@:-]+", p or "")) and not p.startswith("-")


class SecurityTools(QWidget):
    def __init__(self, get_cwd=lambda: os.getcwd(), open_file=None, open_url=None, parent=None):
        super().__init__(parent)
        self.get_cwd = get_cwd
        self.open_file = open_file or (lambda p, line=0: None)
        self.open_url = open_url or (lambda u: None)
        self._vault_token = ""        # memory only
        self._rows = []
        lay = QVBoxLayout(self)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        split = QSplitter(Qt.Vertical)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("subTabs")
        from .fitbar import fit_tabs
        fit_tabs(self.tabs)
        split.addWidget(self.tabs)
        self.out = make_output()
        split.addWidget(self.out)
        split.setSizes([380, 110])
        lay.addWidget(split, 1)
        self.runner = CliRunner(self.out, self)
        self.runner.finished.connect(self._finished)
        self.runner.busy_changed.connect(self._busy)
        self.cancel_btn = QPushButton("Cancel | إلغاء")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.runner.cancel)
        lay.addWidget(self.cancel_btn)
        self._buttons = []
        self._build_trivy()
        self._build_sonar()
        self._build_vault()
        self.apply_icons()
        self._tool_state()

    def _btn(self, text, slot, row):
        b = QPushButton(text)
        b.clicked.connect(slot)
        self._buttons.append(b)
        row.addWidget(b)
        return b

    def _busy(self, on):
        for b in self._buttons:
            b.setEnabled(not on)
        self.cancel_btn.setEnabled(on)

    def _tool_state(self):
        have = {t: shutil.which(t) is not None for t in ("trivy", "sonar-scanner", "vault")}
        self.status.setText("trivy: %s   sonar-scanner: %s   vault: %s" % tuple(
            "+" if have[t] else "-" for t in ("trivy", "sonar-scanner", "vault")))
        return have

    def showEvent(self, e):
        super().showEvent(e)
        if not self.t_target.text() and self.get_cwd():
            self.t_target.setText(self.get_cwd())
            self.s_dir.setText(self.get_cwd())
        self._tool_state()

    # ---- Trivy tab ----
    def apply_icons(self):
        """Official Trivy / SonarQube / Vault logos on the sub-tabs."""
        from .hub import _tool_icon
        for i in range(self.tabs.count()):
            self.tabs.setTabIcon(i, _tool_icon(self.tabs.tabText(i), "#888888"))

    def _build_trivy(self):
        w = QWidget(); v = QVBoxLayout(w)
        r = QHBoxLayout()
        self.t_mode = QComboBox()
        self.t_mode.addItems(["fs", "config", "image"])
        self.t_target = QLineEdit()
        self.t_target.setPlaceholderText("Folder or image name | مجلد أو اسم صورة")
        self.t_sev = QComboBox()
        self.t_sev.addItems(["All severities | كل الدرجات", "HIGH,CRITICAL", "MEDIUM,HIGH,CRITICAL"])
        r.addWidget(self.t_mode); r.addWidget(self.t_target, 1); r.addWidget(self.t_sev)
        self._btn("Scan | فحص", self.trivy_scan, r)
        v.addLayout(r)
        self.t_summary = QLabel("")
        v.addWidget(self.t_summary)
        self.t_tree = QTreeWidget()
        self.t_tree.setHeaderLabels(["Severity | الخطورة", "Target | الهدف", "ID", "Title | العنوان",
                                     "Package | الحزمة", "Installed | مثبّتة", "Fixed / Fix | الإصلاح"])
        self.t_tree.setRootIsDecorated(False)
        self.t_tree.setSortingEnabled(False)
        self.t_tree.itemDoubleClicked.connect(self._trivy_open)
        for c in (0, 1, 2, 4, 5, 6):
            self.t_tree.header().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.t_tree.header().setSectionResizeMode(3, QHeaderView.Stretch)
        self.t_tree.header().setMinimumSectionSize(110)
        v.addWidget(self.t_tree, 1)
        self.t_filter = QComboBox()
        self.t_filter.addItems(["Show all | الكل"] + list(SEV_ORDER))
        self.t_filter.currentIndexChanged.connect(self._fill_trivy)
        v.addWidget(self.t_filter)
        self.tabs.addTab(w, "Trivy")

    def trivy_scan(self):
        mode, target = self.t_mode.currentText(), self.t_target.text().strip()
        if not valid_target(target):
            self.status.setText(T("Enter a folder or image name. | اكتب مجلد أو صورة"))
            return
        sev = self.t_sev.currentText()
        sevs = None if sev.startswith("All") else sev.split(",")
        self.runner.run("trivy", "trivy", trivy_cmd(mode, target, sevs),
                        cwd=self.get_cwd(), quiet=True)
        self.status.setText(T("Scanning… (Trivy may download its vulnerability DB the first time) | جارٍ الفحص…"))

    def _fill_trivy(self, *_):
        f = self.t_filter.currentText()
        self.t_tree.clear()
        for r in self._rows:
            if f in SEV_ORDER and r[0] != f:
                continue
            it = QTreeWidgetItem([r[0], r[1], r[2], r[3], r[4], r[5], r[6]])
            it.setForeground(0, QColor(SEV_COLOR.get(r[0], "#8A94B8")))
            it.setData(1, Qt.UserRole, r[7])
            self.t_tree.addTopLevelItem(it)

    def _trivy_open(self, item, _col):
        base = self.t_target.text().strip()
        tgt = item.text(1)
        path = tgt if os.path.isabs(tgt) else os.path.join(base if os.path.isdir(base) else "", tgt)
        if os.path.isfile(path):
            self.open_file(path, int(item.data(1, Qt.UserRole) or 0))

    # ---- Sonar tab ----
    def _build_sonar(self):
        w = QWidget(); v = QVBoxLayout(w)
        g = QHBoxLayout()
        self.s_dir = QLineEdit(); self.s_dir.setPlaceholderText("Project folder | مجلد المشروع")
        b = QPushButton("…"); b.clicked.connect(self._s_pick)
        g.addWidget(self.s_dir, 1); g.addWidget(b)
        v.addLayout(g)
        g2 = QHBoxLayout()
        self.s_url = QLineEdit(os.environ.get("SONAR_HOST_URL", "http://localhost:9000"))
        self.s_key = QLineEdit(); self.s_key.setPlaceholderText("Project key | مفتاح المشروع")
        g2.addWidget(QLabel("Server | الخادم")); g2.addWidget(self.s_url, 1); g2.addWidget(self.s_key, 1)
        v.addLayout(g2)
        self.s_note = QLabel("Token: read from the SONAR_TOKEN environment variable, otherwise asked in a masked "
                             "prompt for this run only. It is never saved. | التوكن لا يُحفظ.")
        self.s_note.setWordWrap(True)
        v.addWidget(self.s_note)
        r = QHBoxLayout()
        self._btn("Create sonar-project.properties | ملف الإعدادات", self.sonar_props, r)
        self._btn("Run scan | شغّل الفحص", self.sonar_run, r)
        self._btn("Open dashboard | افتح الداشبورد", self.sonar_dash, r)
        v.addLayout(r)
        self.s_props = QPlainTextEdit()
        self.s_props.setPlaceholderText("sonar-project.properties")
        v.addWidget(self.s_props, 1)
        r2 = QHBoxLayout()
        self._btn("Load | فتح", self.sonar_load, r2)
        self._btn("Save | حفظ", self.sonar_save, r2)
        v.addLayout(r2)
        self.tabs.addTab(w, "SonarQube")

    def _s_pick(self):
        d = QFileDialog.getExistingDirectory(self, "Sonar", self.s_dir.text() or self.get_cwd())
        if d:
            self.s_dir.setText(d)

    def _props_path(self):
        return os.path.join(self.s_dir.text().strip(), "sonar-project.properties")

    def sonar_load(self):
        p = self._props_path()
        if os.path.isfile(p):
            self.s_props.setPlainText(open(p, encoding="utf-8", errors="replace").read())

    def sonar_props(self):
        k = self.s_key.text().strip() or os.path.basename(self.s_dir.text().rstrip("/")) or "project"
        if not valid_key(k):
            self.status.setText(T("Invalid project key. | مفتاح غير صالح"))
            return
        if os.path.exists(self._props_path()):
            self.status.setText(T("sonar-project.properties already exists; loading it, not overwriting. | موجود، هفتحه"))
            self.sonar_load()
            return
        self.s_props.setPlainText(SONAR_PROPS.format(key=k))

    def sonar_save(self):
        d = self.s_dir.text().strip()
        if os.path.isdir(d):
            p = self._props_path()
            open(p, "w", encoding="utf-8").write(self.s_props.toPlainText())
            from .savefeedback import saved
            saved(self, p, status=self.status)

    def sonar_run(self):
        d, url, key = self.s_dir.text().strip(), self.s_url.text().strip(), self.s_key.text().strip()
        if not os.path.isdir(d) or not valid_url(url):
            self.status.setText(T("Pick a folder and a valid http(s) server URL. | اختر مجلدًا وURL صحيحًا"))
            return
        exists = os.path.isfile(self._props_path())
        if not exists and not valid_key(key):
            self.status.setText(T("Enter a project key (or create the properties file). | اكتب مفتاح المشروع"))
            return
        token = os.environ.get("SONAR_TOKEN", "")
        if not token:
            token, ok = QInputDialog.getText(self, "SonarQube", "Token (not saved) | التوكن", QLineEdit.Password)
            if not ok or not token.strip():
                return
        self.runner.run("sonar", "sonar-scanner", sonar_cmd(key, url, exists), cwd=d,
                        env={"SONAR_TOKEN": token.strip()})

    def sonar_dash(self):
        url, key = self.s_url.text().strip(), self.s_key.text().strip()
        if valid_url(url) and valid_key(key):
            self.open_url(sonar_dashboard_url(url, key))
        else:
            self.status.setText(T("Need a valid server URL and project key. | يلزم URL ومفتاح"))

    # ---- Vault tab ----
    def _build_vault(self):
        w = QWidget(); v = QVBoxLayout(w)
        r = QHBoxLayout()
        self.v_addr = QLineEdit(os.environ.get("VAULT_ADDR", "http://127.0.0.1:8200"))
        r.addWidget(QLabel("Address | العنوان")); r.addWidget(self.v_addr, 1)
        self._btn("Status | الحالة", self.vault_status, r)
        self._btn("Set token… | التوكن", self.vault_token, r)
        v.addLayout(r)
        self.v_info = QLabel("")
        self.v_info.setWordWrap(True)
        v.addWidget(self.v_info)
        r2 = QHBoxLayout()
        self.v_path = QLineEdit("secret/")
        self.v_path.setPlaceholderText("KV path | مسار")
        r2.addWidget(self.v_path, 1)
        self._btn("List | عرض", self.vault_list, r2)
        self._btn("Get | جلب", self.vault_get, r2)
        v.addLayout(r2)
        sp = QSplitter(Qt.Horizontal)
        self.v_list = QTreeWidget(); self.v_list.setHeaderLabels(["Path | المسار"]); self.v_list.setRootIsDecorated(False)
        self.v_list.itemDoubleClicked.connect(self._vault_pick)
        self.v_data = QTreeWidget(); self.v_data.setHeaderLabels(["Key | المفتاح", "Value | القيمة"]); self.v_data.setRootIsDecorated(False)
        sp.addWidget(self.v_list); sp.addWidget(self.v_data)
        v.addWidget(sp, 1)
        r3 = QHBoxLayout()
        self._btn("Reveal values | اظهر", self.vault_reveal, r3)
        self._btn("Put key=value… | إضافة", self.vault_put, r3)
        v.addLayout(r3)
        self._vault_data = {}
        self.tabs.addTab(w, "Vault")

    def _venv(self):
        tok = os.environ.get("VAULT_TOKEN", "") or self._vault_token
        return vault_env(self.v_addr.text().strip(), tok)

    def vault_token(self):
        t, ok = QInputDialog.getText(self, "Vault", "Token (kept in memory only, never saved) | التوكن", QLineEdit.Password)
        if ok:
            self._vault_token = t.strip()
            self.v_info.setText(T("Token set for this session (memory only). | Token في الذاكرة فقط"))

    def vault_status(self):
        self.runner.run("v-status", "vault", ["status", "-format=json"], env=self._venv(), quiet=True)

    def vault_list(self):
        p = self.v_path.text().strip()
        if valid_path(p):
            self.runner.run("v-list", "vault", ["kv", "list", "-format=json", p], env=self._venv(), quiet=True)
        else:
            self.v_info.setText(T("Invalid path. | مسار غير صالح"))

    def vault_get(self):
        p = self.v_path.text().strip()
        if valid_path(p):
            self.runner.run("v-get", "vault", ["kv", "get", "-format=json", p], env=self._venv(), quiet=True)
        else:
            self.v_info.setText(T("Invalid path. | مسار غير صالح"))

    def _vault_pick(self, item, _c):
        base = self.v_path.text().strip()
        if not base.endswith("/"):
            base = base.rsplit("/", 1)[0] + "/" if "/" in base else base + "/"
        self.v_path.setText(base + item.text(0))
        if not item.text(0).endswith("/"):
            self.vault_get()
        else:
            self.vault_list()

    def _fill_vault_data(self, reveal=False):
        self.v_data.clear()
        for k, val in sorted(self._vault_data.items()):
            self.v_data.addTopLevelItem(QTreeWidgetItem([k, str(val) if reveal else mask(val)]))

    def vault_reveal(self):
        if not self._vault_data:
            return
        r = QMessageBox.question(self, "Vault", "Show secret values on screen? | تظهر القيم؟")
        if r == QMessageBox.Yes:
            self._fill_vault_data(True)

    def vault_put(self):
        p = self.v_path.text().strip()
        if not valid_path(p) or p.endswith("/"):
            self.v_info.setText(T("Put needs a full secret path, not a folder. | يلزم مسار كامل"))
            return
        kv, ok = QInputDialog.getText(self, "Vault put", "key=value | مفتاح=قيمة", QLineEdit.Password)
        if not ok or "=" not in kv:
            return
        k, val = kv.split("=", 1)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", k):
            self.v_info.setText(T("Invalid key name. | اسم مفتاح غير صالح"))
            return
        if QMessageBox.question(self, "Vault", "Write key '%s' to %s? This changes the secret. | تكتب؟" % (k, p)) != QMessageBox.Yes:
            return
        # value goes through stdin as JSON, never on the command line
        self.runner.run("v-put", "vault", ["kv", "patch", p, "-"] if self._vault_data else ["kv", "put", p, "-"],
                        env=self._venv(), stdin=json.dumps({k: val}))

    # ---- results ----
    def _finished(self, job, code, buf):
        if job == "trivy":
            if code != 0 and not buf.strip():
                self.status.setText(T("Trivy failed, see output. | فشل"))
                return
            self._rows = parse_trivy(buf)
            c = severity_counts(self._rows)
            self.t_summary.setText("  ".join("%s: %d" % (k, c[k]) for k in SEV_ORDER))
            self._fill_trivy()
            self.status.setText(T("%d finding(s). | النتائج: %d" % (len(self._rows), len(self._rows))))
        elif job == "v-status":
            s = parse_vault_status(buf)
            if s:
                self.v_info.setText("initialized=%s sealed=%s version=%s storage=%s" % (
                    s["initialized"], s["sealed"], s["version"], s["storage"]))
            else:
                self.v_info.setText(T("Vault status failed (address / TLS / sealed?). | فشل"))
        elif job == "v-list":
            self.v_list.clear()
            for n in parse_vault_list(buf):
                self.v_list.addTopLevelItem(QTreeWidgetItem([n]))
            if code != 0:
                self.v_info.setText(T("List failed (token / path?). | فشل"))
        elif job == "v-get":
            self._vault_data, ver = parse_vault_kv(buf)
            self._fill_vault_data(False)
            self.v_info.setText(T("%d key(s)%s. Values are masked. | القيم مخفية" % (
                len(self._vault_data), T(" (version %s) | (إصدار %s)" % (ver, ver)) if ver else "")))
        elif job in ("sonar", "v-put"):
            self.out.appendPlainText("[exit %d] %s" % (code, "done | تم" if code == 0 else "failed | فشل"))
