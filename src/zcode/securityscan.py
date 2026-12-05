"""Security scan (31): built-in checks for Dockerfile / compose / Terraform / .env / deps.
Built-in pattern checks only (no external scanner is called). No dependencies."""
import os
import re
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QLineEdit, QFileDialog, QTreeWidget, QTreeWidgetItem)
from PyQt5.QtGui import QColor
from .i18n import T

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
]

TARGETS = {
    "Dockerfile": ["Dockerfile"],
    "compose": ["docker-compose.yml", "docker-compose.yaml", "compose.yml"],
    "terraform": [".tf"],
    "env": [".env"],
    "requirements": ["requirements.txt"],
}


def scan_dir(root):
    findings = []  # (severity, file, line_no, message)
    for kind, names in TARGETS.items():
        for dirpath, _dirs, files in os.walk(root):
            for fn in files:
                if fn not in names and not (names[0].startswith(".") and fn.endswith(names[0])):
                    continue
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
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Severity | الخطورة", "File:line | ملف:سطر", "Issue | المشكلة"])
        lay.addWidget(self.tree, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "المشروع | project", self.dir.text() or os.path.expanduser("~"))
        if d:
            self.dir.setText(d)

    def scan(self):
        self.tree.clear()
        root = self.dir.text().strip()
        if not root or not os.path.isdir(root):
            self.status.setText(T("اختر مجلدًا صالحًا | pick a directory"))
            return
        from .i18n import T, set_textT
        findings = scan_dir(root)
        colors = {"HIGH": "#E06C75", "MED": "#E8B33C", "LOW": "#61AFEF", "INFO": "#8A94B8"}
        for sev, fp, ln, msg in findings:
            it = QTreeWidgetItem([sev, f"{os.path.relpath(fp, root)}:{ln}", T(msg)])
            it.setForeground(0, QColor(colors.get(sev, "#8A94B8")))
            self.tree.addTopLevelItem(it)
        n_high = sum(1 for f in findings if f[0] == "HIGH")
        set_textT(self.status,
                  ("found %d (%d high) - built-in pattern checks only | تم العثور على %d (%d خطيرة) - فحص مدمج بالأنماط فقط"
                   % (len(findings), n_high, len(findings), n_high))
                  if findings else "clean ✓ | نظيف ✓")
