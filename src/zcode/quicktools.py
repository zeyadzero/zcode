"""Quick DevOps tools: JWT decode, base64, hashes, regex tester,
env<->json, secrets scanner. Pure Python, no dependencies."""
import base64
import hashlib
import json
import os
import re
import time
from PyQt5.QtWidgets import (QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QComboBox,
                             QPlainTextEdit, QPushButton, QLabel, QLineEdit,
                             QFileDialog, QTreeWidget, QTreeWidgetItem)


def _page(lay_parent):
    w = QWidget()
    QVBoxLayout(w).setContentsMargins(10, 8, 10, 8)
    return w, w.layout()


class QuickTools(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        tabs.addTab(self._jwt(), "JWT")
        tabs.addTab(self._base64(), "Base64")
        tabs.addTab(self._hash(), "Hash")
        tabs.addTab(self._regex(), "Regex")
        tabs.addTab(self._envjson(), "env⇄json")
        tabs.addTab(self._secrets(), "Secrets | أسرار")

    def _jwt(self):
        w, lay = _page(self)
        src = QPlainTextEdit()
        src.setPlaceholderText("الصق التوكن | paste JWT…")
        out = QPlainTextEdit(); out.setReadOnly(True)
        status = QLabel("")
        def dec():
            t = src.toPlainText().strip()
            try:
                h, p, *_ = t.split(".")
                pad = lambda s: s + "=" * (-len(s) % 4)
                header = json.loads(base64.urlsafe_b64decode(pad(h)))
                payload = json.loads(base64.urlsafe_b64decode(pad(p)))
                if "exp" in payload:
                    left = int(payload["exp"]) - int(time.time())
                    payload["_expires_in"] = f"{left // 60} min" if left > 0 else "EXPIRED | منتهي"
                out.setPlainText(json.dumps({"header": header, "payload": payload},
                                            ensure_ascii=False, indent=2))
                status.setText("سليم ✓ (التوقيع مش متفحص | signature not verified)")
            except Exception as ex:
                out.setPlainText("")
                status.setText("invalid token ✗ | توكن غلط ✗ " + str(ex)[:120])
        btn = QPushButton("Decode | فك")
        btn.setObjectName("accent")
        btn.clicked.connect(dec)
        lay.addWidget(src, 1); lay.addWidget(btn); lay.addWidget(out, 1); lay.addWidget(status)
        return w

    def _base64(self):
        w, lay = _page(self)
        src = QPlainTextEdit()
        out = QPlainTextEdit(); out.setReadOnly(True)
        def enc():
            out.setPlainText(base64.b64encode(src.toPlainText().encode()).decode())
        def dec():
            try:
                out.setPlainText(base64.b64decode(src.toPlainText().strip()).decode("utf-8", "replace"))
            except Exception as ex:
                out.setPlainText("✗ " + str(ex)[:120])
        row = QHBoxLayout()
        b1 = QPushButton("Encode"); b1.clicked.connect(enc)
        b2 = QPushButton("Decode"); b2.clicked.connect(dec)
        row.addWidget(b1); row.addWidget(b2); row.addStretch(1)
        lay.addWidget(src, 1); lay.addLayout(row); lay.addWidget(out, 1)
        return w

    def _hash(self):
        w, lay = _page(self)
        src = QPlainTextEdit()
        out = QPlainTextEdit(); out.setReadOnly(True)
        def go():
            d = src.toPlainText().encode()
            out.setPlainText("\n".join(
                f"{n:8} {hashlib.new(n, d).hexdigest()}"
                for n in ("md5", "sha1", "sha256", "sha512")))
        btn = QPushButton("Hash"); btn.setObjectName("accent"); btn.clicked.connect(go)
        lay.addWidget(src, 1); lay.addWidget(btn); lay.addWidget(out, 1)
        return w

    def _regex(self):
        w, lay = _page(self)
        pat = QLineEdit()
        pat.setPlaceholderText(r"pattern, e.g. (\d+)-(\d+) | النمط، مثال: (\d+)-(\d+)")
        flags_row = QHBoxLayout()
        from PyQt5.QtWidgets import QCheckBox
        f_i = QCheckBox("i"); f_m = QCheckBox("m"); f_s = QCheckBox("s")
        for f in (f_i, f_m, f_s):
            flags_row.addWidget(f)
        flags_row.addStretch(1)
        src = QPlainTextEdit(); src.setPlaceholderText("النص | test text…")
        out = QPlainTextEdit(); out.setReadOnly(True)
        def go():
            flags = 0
            if f_i.isChecked(): flags |= re.I
            if f_m.isChecked(): flags |= re.M
            if f_s.isChecked(): flags |= re.S
            try:
                rx = re.compile(pat.text(), flags)
            except re.error as ex:
                out.setPlainText("invalid regex ✗ | regex غلط ✗ " + str(ex))
                return
            lines = []
            for i, m in enumerate(rx.finditer(src.toPlainText())):
                g = "  groups=" + repr(m.groups()) if m.groups() else ""
                lines.append(f"[{m.start()}..{m.end()}] {m.group(0)!r}{g}")
                if i >= 99:
                    lines.append("…")
                    break
            out.setPlainText("\n".join(lines) or "مفيش matches | no matches")
        for wdg in (pat, f_i, f_m, f_s):
            if isinstance(wdg, QLineEdit):
                wdg.textChanged.connect(go)
            else:
                wdg.toggled.connect(go)
        src.textChanged.connect(go)
        lay.addWidget(pat)
        brow = QHBoxLayout()
        block = QComboBox()
        BLOCKS = [
            ("رقم \\d | digit", r"\\d"),
            ("حرف/كلمة \\w | word char", r"\\w"),
            ("مسافة \\s | space", r"\\s"),
            ("أي حاجة .+ | anything", r".+"),
            ("حروف صغيرة | lowercase", r"[a-z]+"),
            ("حروف كبيرة | uppercase", r"[A-Z]+"),
            ("إيميل | email", r"[\\w.+-]+@[\\w-]+\\.[\\w.]+"),
            ("IPv4", r"(?:\\d{1,3}\\.){3}\\d{1,3}"),
            ("تاريخ yyyy-mm-dd | date", r"\\d{4}-\\d{2}-\\d{2}"),
            ("نص بين تنصيص | quoted", r"\"[^\"]*\""),
            ("مجموعة أو | alternation (a|b)", r"(a|b)"),
        ]
        for label, rx in BLOCKS:
            block.addItem(label, rx.replace("\\\\", "\\"))
        addb = QPushButton("+ أضف | add")
        clrb = QPushButton("مسح | clear")
        brow.addWidget(block, 1); brow.addWidget(addb); brow.addWidget(clrb)
        lay.addLayout(brow)
        addb.clicked.connect(lambda: pat.setText(pat.text() + block.currentData()))
        clrb.clicked.connect(lambda: pat.setText("")); lay.addLayout(flags_row)
        lay.addWidget(src, 1); lay.addWidget(out, 1)
        return w

    def _envjson(self):
        w, lay = _page(self)
        src = QPlainTextEdit()
        src.setPlaceholderText("NAME=value\n... | الاسم=القيمة")
        out = QPlainTextEdit(); out.setReadOnly(True)
        def to_json():
            d = {}
            for line in src.toPlainText().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    d[k.strip()] = v.strip().strip('"').strip("'")
            out.setPlainText(json.dumps(d, ensure_ascii=False, indent=2))
        def to_env():
            try:
                d = json.loads(src.toPlainText())
                out.setPlainText("\n".join(f'{k}="{v}"' for k, v in d.items()))
            except Exception as ex:
                out.setPlainText("✗ " + str(ex)[:120])
        row = QHBoxLayout()
        b1 = QPushButton("env → json"); b1.clicked.connect(to_json)
        b2 = QPushButton("json → env"); b2.clicked.connect(to_env)
        row.addWidget(b1); row.addWidget(b2); row.addStretch(1)
        lay.addWidget(src, 1); lay.addLayout(row); lay.addWidget(out, 1)
        return w

    SECRET_RES = [
        ("AWS key", re.compile(r"AKIA[0-9A-Z]{16}")),
        ("Private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
        ("Password", re.compile(r"(?i)(password|passwd|pwd)\s*[:=]\s*['\"]?[^\s'\"]{4,}")),
        ("Token", re.compile(r"(?i)(api[_-]?key|token|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{12,}")),
        ("GitHub token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ]

    def _secrets(self):
        w, lay = _page(self)
        row = QHBoxLayout()
        path = QLineEdit(os.path.expanduser("~"))
        pick = QPushButton("…")
        pick.clicked.connect(lambda: path.setText(
            QFileDialog.getExistingDirectory(w, "المجلد | directory", path.text()) or path.text()))
        go = QPushButton("Scan | افحص")
        go.setObjectName("accent")
        row.addWidget(path, 1); row.addWidget(pick); row.addWidget(go)
        tree = QTreeWidget()
        tree.setHeaderLabels(["Type | النوع", "File:line | الملف"])
        status = QLabel("")
        def scan():
            tree.clear()
            root = path.text()
            count = 0
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if d not in
                               (".git", "node_modules", "__pycache__", ".venv", "dist")]
                for fn in filenames:
                    fp = os.path.join(dirpath, fn)
                    try:
                        if os.path.getsize(fp) > 2_000_000:
                            continue
                        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                            for i, line in enumerate(f, 1):
                                for name, rx in self.SECRET_RES:
                                    if rx.search(line):
                                        it = QTreeWidgetItem([name, f"{fp}:{i}"])
                                        tree.addTopLevelItem(it)
                                        count += 1
                    except OSError:
                        continue
                    if count > 300:
                        break
            status.setText(f"لقيت {count} | found {count}" if count else "نظيف ✓ | clean")
        go.clicked.connect(scan)
        lay.addLayout(row); lay.addWidget(tree, 1); lay.addWidget(status)
        return w
