""".env manager | إدارة .env: table editor, masked secrets, diff between environments."""
import os
from .hint import need, say
from .i18n import T
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTableWidget, QTableWidgetItem, QLineEdit, QFileDialog,
                             QMessageBox, QHeaderView, QCheckBox)

SENSITIVE = ("pass", "secret", "token", "key", "pwd")


def parse_env(text):
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        rows.append((k.strip(), v.strip().strip('"').strip("'")))
    return rows


class EnvManager(QWidget):
    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText(".env path | مسار الملف")
        pick = QPushButton("…")
        pick.clicked.connect(self._pick)
        openb = QPushButton("فتح | Open")
        openb.clicked.connect(self.load)
        saveb = QPushButton("حفظ | Save")
        saveb.setObjectName("accent")
        saveb.clicked.connect(self.save)
        cmpb = QPushButton("مقارنة مع… | Diff with…")
        cmpb.clicked.connect(self.compare)
        row.addWidget(self.path, 1)
        for b in (pick, openb, saveb, cmpb):
            row.addWidget(b)
        lay.addLayout(row)
        self.mask = QCheckBox("إخفاء القيم الحساسة | mask sensitive")
        self.mask.setChecked(True)
        self.mask.toggled.connect(self._remask)
        lay.addWidget(self.mask)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Key", "Value | القيمة"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        addb = QPushButton("+ سطر | add row")
        addb.clicked.connect(lambda: self.table.insertRow(self.table.rowCount()))
        lay.addWidget(addb)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self._values = []

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(self, ".env", self.path.text() or os.path.expanduser("~"))
        if p:
            self.path.setText(p)
            self.load()

    def _is_sensitive(self, key):
        k = key.lower()
        return any(s in k for s in SENSITIVE)

    def load(self):
        try:
            with open(self.path.text(), "r", encoding="utf-8") as f:
                self._values = parse_env(f.read())
        except OSError as ex:
            self.status.setText(T("خطأ | error: %s" % ex))
            return
        self.table.setRowCount(len(self._values))
        for i, (k, v) in enumerate(self._values):
            self.table.setItem(i, 0, QTableWidgetItem(k))
            self.table.setItem(i, 1, QTableWidgetItem(v))
        self._remask()
        self.status.setText(T("loaded %s vars | تم تحميل %s متغير" % (len(self._values), len(self._values))))

    def _remask(self):
        for i in range(self.table.rowCount()):
            k = self.table.item(i, 0)
            v = self.table.item(i, 1)
            if not k or not v:
                continue
            if self.mask.isChecked() and self._is_sensitive(k.text()) and v.text() and not v.text().startswith("•"):
                v.setData(Qt.UserRole, v.text())
                v.setText("•" * min(len(v.text()), 12))
            elif v.text().startswith("•"):
                real = v.data(Qt.UserRole)
                if real:
                    v.setText(real)

    def _row_values(self):
        rows = []
        for i in range(self.table.rowCount()):
            k = self.table.item(i, 0)
            v = self.table.item(i, 1)
            if not k or not k.text().strip():
                continue
            val = v.text() if v else ""
            if val.startswith("•"):
                val = v.data(Qt.UserRole) or ""
            rows.append((k.text().strip(), val))
        return rows

    def save(self):
        if not need(self, self.path.text().strip(),
                    "Type the .env file path first. | اكتب مسار ملف .env أولًا."):
            return
        rows = self._row_values()
        target = self.path.text().strip()
        if os.path.exists(target):
            if QMessageBox.question(
                    self, T("استبدال | overwrite"),
                    T("%s will be overwritten with %d keys and the old file is not kept. Continue? | "
                      "سيُكتب فوق %s بعدد %d مفتاحًا، ولا نسخة من القديم. أنكمل؟"
                      % (target, len(rows), target, len(rows))),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
        try:
            with open(self.path.text(), "w", encoding="utf-8") as f:
                for k, v in rows:
                    f.write(f"{k}={v}\n")
            os.chmod(self.path.text(), 0o600)
            from .savefeedback import saved
            saved(self, target, status=self.status)
        except OSError as ex:
            self.status.setText(T("خطأ | error: %s" % ex))

    def compare(self):
        other, _ = QFileDialog.getOpenFileName(self, "قارن مع | compare with",
                                               os.path.dirname(self.path.text()) or os.path.expanduser("~"))
        if not other:
            return
        try:
            with open(other, "r", encoding="utf-8") as f:
                theirs = dict(parse_env(f.read()))
        except OSError as ex:
            self.status.setText(T("خطأ | error: %s" % ex))
            return
        mine = dict(self._row_values())
        lines = []
        for k in sorted(set(mine) | set(theirs)):
            if k not in mine:
                lines.append(f"- {k}  (only in {os.path.basename(other)}) | - {k}  (موجود فقط في {os.path.basename(other)})")
            elif k not in theirs:
                lines.append(f"+ {k}  (only in yours) | + {k}  (موجود في ملفك فقط)")
            elif mine[k] != theirs[k]:
                lines.append(f"≠ {k}: قيم مختلفة | values differ")
        self.status.setText("\n".join(lines) if lines else T("متطابقين ✓ | identical"))
