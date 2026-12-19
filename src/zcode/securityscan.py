"""Security scan (31): built-in checks for Dockerfile / compose / Terraform / .env / deps.
Built-in pattern checks only (no external scanner is called). No dependencies."""
import os
import re
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QFileDialog, QTreeWidget, QTreeWidgetItem)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from .i18n import T, files_ar

RULES = [
    ("Dockerfile", re.compile(r"^FROM .*:latest", re.M), "HIGH", "صورة :latest — ثبت نسخة | pin a version"),
    ("Dockerfile", re.compile(r"^USER root", re.M | re.I), "HIGH", "يعمل بـ root — أضف USER عادي | run as non-root"),
    ("Dockerfile", re.compile(r"^ADD ", re.M), "MED", "ADD — استخدم COPY | prefer COPY"),
    ("Dockerfile", re.compile(r"(?i)(password|secret|token|api[_-]?key)\s*[= ]\s*\S+"), "HIGH", "سر في الصورة | secret in image"),
    ("compose", re.compile(r":latest"), "MED", "image :latest في compose | pin versions"),
    ("compose", re.compile(r'"(?:0\.0\.0\.0)?(\d+):'), "LOW", "منافذ مكشوفة — راجع ما يحتاج 0.0.0.0 | review exposed ports"),
    ("terraform", re.compile(r"0\.0\.0\.0/0"), "HIGH", "CIDR مفتوح للعالم | 0.0.0.0/0 open to the world"),
    ("terraform", re.compile(r'(?i)(password|secret)\s*=\s*"[^"$]'), "HIGH", "سر هاردكود في terraform | hardcoded secret"),
    ("env", re.compile(r".+"), "INFO", "ملف .env — تحقّق من وجوده في .gitignore وأن صلاحياته 600 | keep out of git, chmod 600"),
    ("requirements", re.compile(r"^([a-zA-Z0-9_-]+)$", re.M), "LOW", "حزمة بدون تثبيت نسخة | unpinned dependency"),
    ("source", re.compile(r"\bos\.system\s*\("), "HIGH", "os.system - shell command built from a string"),
    ("source", re.compile(r"\bsubprocess\.[a-z_]+\s*\([^)]*shell\s*=\s*True"), "HIGH", "subprocess with shell=True"),
    ("source", re.compile(r"(?<![\w.])eval\s*\("), "MED", "eval runs text as code"),
    ("source", re.compile(r"(?<![\w.])exec\s*\("), "MED", "exec runs text as code"),
    ("source", re.compile(r"\bpickle\.loads?\s*\("), "HIGH", "unpickling can run code"),
    ("source", re.compile(r"\byaml\.load\s*\((?![^)]*Loader)"), "MED", "yaml.load without SafeLoader"),
    ("source", re.compile(r"(?i)^\s*[A-Z_]*?(password|passwd|secret|api_key|token)[A-Z_]*\s*=\s*[\"'][^\"']{4,}[\"']", re.M), "HIGH", "secret written in the code"),
]

TARGETS = {
    "Dockerfile": ["Dockerfile"],
    "compose": ["docker-compose.yml", "docker-compose.yaml", "compose.yml"],
    "terraform": [".tf"],
    "env": [".env"],
    "requirements": ["requirements.txt"],
    "source": [".py", ".js", ".ts"],
}


SKIP_DIRS = ("_vendor", "vendor", "node_modules", "third_party", "site-packages",
             "data", ".git", "__pycache__")


def scan_dir(root, progress=None, skip_vendored=True, stats=None):
    """Pattern scan of one folder. Vendored and bundled code is skipped by default:
    flagging the standard library that ships inside a debugger is noise, not a finding."""
    findings = []  # (severity, file, line_no, message)
    walked = 0
    skipped = 0
    for kind, names in TARGETS.items():
        for dirpath, _dirs, files in os.walk(root):
            if skip_vendored and any(part in SKIP_DIRS for part in dirpath.replace(root, "").split(os.sep)):
                skipped += len(files)
                continue
            for fn in files:
                if not any(fn == n or (n.startswith(".") and fn.endswith(n)) for n in names):
                    continue
                walked += 1
                if progress is not None and walked % 25 == 0:
                    progress(walked)
                fp = os.path.join(dirpath, fn)
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read()
                except OSError:
                    continue
                for k, rx, sev, msg in RULES:
                    if k != kind:
                        continue
                    for m in rx.finditer(text):
                        ln = text[:m.start()].count("\n") + 1
                        findings.append((sev, fp, ln, msg))
                        if sev == "INFO":
                            break
    if progress is not None:
        progress(walked)
    scan_dir.last_skipped = skipped
    if stats is not None:
        # the panel reads the count from here: walking the tree a second time on the
        # GUI thread just to count files is the same freeze the worker was added to
        # remove, and on a big folder it is the longer of the two walks
        stats["checked"] = walked
        stats["skipped"] = skipped
    order = {"HIGH": 0, "MED": 1, "LOW": 2, "INFO": 3}
    findings.sort(key=lambda x: (order.get(x[0], 9), x[1]))
    return findings


class SecurityScanPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.dir = QLineEdit()
        self.dir.setPlaceholderText("مجلد المشروع | project directory")
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        go = QPushButton("فحص | Scan")
        go.setObjectName("accent")
        go.clicked.connect(self.scan)
        for x in (self.dir, pick, go):
            row.addWidget(x)
        row.setStretch(0, 1)
        lay.addLayout(row)
        # the final status line is long: wrap it and keep it above the grid so it is never cut off
        self.status = QLabel("")
        _mutate = os.environ.get("ZC_MUTATE_147B") == "1"
        if _mutate:
            # the shape before the fix: one clipped line, not selectable, under the grid
            self.status.setWordWrap(False)
            self.status.setTextInteractionFlags(Qt.NoTextInteraction)
        else:
            self.status.setWordWrap(True)
            self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if not _mutate:
            lay.addWidget(self.status)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Severity | الخطورة", "File:line | ملف:سطر", "Issue | المشكلة"])
        lay.addWidget(self.tree, 1)
        if _mutate:
            lay.addWidget(self.status)
        self._fit_headers()

    def _fit_headers(self):
        """Make every header column wide enough for its own words (row 238).

        The first column held "Severity | الخطورة", and at the default width the header came
        out elided -- the column was sized for the severity words in the cells, not for the
        title above them. Each column is now at least as wide as its header's ink plus the
        header's own padding, in whichever language is showing.
        """
        head = self.tree.header()
        fm = head.fontMetrics()
        for i in range(head.count()):
            item = self.tree.headerItem()
            text = item.text(i) if item is not None else ""
            need = fm.horizontalAdvance(text) + 24
            if head.sectionSize(i) < need:
                head.resizeSection(i, need)

    def _i18n_retranslate(self, lang):
        # the headers change with the language, so the widths have to follow them
        try:
            self._fit_headers()
        except Exception:
            pass

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "المشروع | project", self.dir.text() or os.path.expanduser("~"))
        if d:
            self.dir.setText(d)

    def scan(self):
        """Walk the folder on a worker thread, so a real project does not freeze the window."""
        import threading
        from PyQt5.QtCore import QTimer
        self.tree.clear()
        root = self.dir.text().strip()
        if not root or not os.path.isdir(root):
            self.status.setText(T("اختر مجلدًا صالحًا | pick a directory"))
            return
        from .i18n import set_textT
        holder = {"walked": 0}
        set_textT(self.status, T("جارٍ المسح… | scanning…"))

        def work():
            try:
                holder["findings"] = scan_dir(
                    root, progress=lambda n: holder.__setitem__("walked", n), stats=holder)
            except Exception as e:
                holder["err"] = "%s" % e

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def poll():
            if th.is_alive():
                set_textT(self.status, T("جارٍ المسح… %s | scanning… %d file(s)"
                                         % (files_ar(holder.get("walked", 0)), holder.get("walked", 0))))
                QTimer.singleShot(150, poll)
                return
            if holder.get("err"):
                set_textT(self.status, T("خطأ | error: %s" % holder["err"]))
                return
            self._show(root, holder.get("findings") or [],
                       holder.get("checked", 0), holder.get("skipped", 0))

        QTimer.singleShot(150, poll)

    def _show(self, root, findings, checked=0, skipped=0):
        from .i18n import set_textT
        colors = {"HIGH": "#E06C75", "MED": "#E8B33C", "LOW": "#61AFEF", "INFO": "#8A94B8"}
        for sev, fp, ln, msg in findings:
            it = QTreeWidgetItem([sev, f"{os.path.relpath(fp, root)}:{ln}", T(msg)])
            it.setForeground(0, QColor(colors.get(sev, "#8A94B8")))
            self.tree.addTopLevelItem(it)
        n_high = sum(1 for f in findings if f[0] == "HIGH")
        scope = ("Dockerfile / compose / .tf / .env / requirements / .py,.js,.ts source - "
                 "pattern-based, not dataflow: a secret assembled at runtime is not flagged - "
                 "vendored/bundled folders skipped (%d file(s))" % skipped)
        set_textT(self.status,
                  (T("found %d (%d high) in %d file(s) - checked: %s | "
                     "تم العثور على %d (%d خطيرة) في %s - المفحوص: %s"
                     % (len(findings), n_high, checked, scope, len(findings), n_high, files_ar(checked), scope))
                   if findings else
                   T("clean in %d file(s) - checked: %s. anything else in this folder was not looked at | "
                     "نظيف في %s - المفحوص: %s. أي شيء آخر في هذا المجلد لم يُفحص"
                     % (checked, scope, files_ar(checked), scope))))
