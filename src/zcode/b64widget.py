"""Base64 tool: Encode/Decode toggle, live output, Copy, and live hashes of the input
(MD5, SHA-1, SHA-256, SHA-512) each with its own Copy button."""
import base64
import hashlib
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel,
                             QPlainTextEdit, QPushButton, QLineEdit, QApplication)
from .i18n import pick, current_lang

HASHES = (("MD5", "md5"), ("SHA-1", "sha1"), ("SHA-256", "sha256"), ("SHA-512", "sha512"))


def b64_convert(text, mode):
    """Returns (output, error). mode: 'encode' or 'decode'."""
    if mode == "encode":
        return base64.b64encode(text.encode("utf-8")).decode("ascii"), ""
    s = "".join(text.split())
    if not s:
        return "", ""
    try:
        s2 = s + "=" * (-len(s) % 4)
        raw = (base64.urlsafe_b64decode(s2) if ("-" in s or "_" in s) else base64.b64decode(s2, validate=True))
        return raw.decode("utf-8", "replace"), ""
    except Exception as ex:
        return "", str(ex)[:120]


def hashes_of(text):
    d = text.encode("utf-8")
    return {n: hashlib.new(a, d).hexdigest() for n, a in HASHES}


class Base64Widget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItem("Encode | تشفير", "encode")
        self.mode.addItem("Decode | فك الترميز", "decode")
        top.addWidget(self.mode); top.addStretch(1)
        lay.addLayout(top)
        lay.addWidget(QLabel("Input text | النص"))
        self.src = QPlainTextEdit(); lay.addWidget(self.src, 2)
        row = QHBoxLayout()
        self.clear_btn = QPushButton("Clear | مسح")
        row.addWidget(self.clear_btn); row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(QLabel("Output | المخرجات"))
        self.out = QPlainTextEdit(); self.out.setReadOnly(True); lay.addWidget(self.out, 2)
        self.err = QLabel(""); self.err.setObjectName("hint"); lay.addWidget(self.err)
        self.copy_btn = QPushButton("Copy | نسخ"); lay.addWidget(self.copy_btn)
        lay.addWidget(QLabel("Hashes of input | هاشات النص"))
        self.hash_edits = {}
        for name, _a in HASHES:
            r = QHBoxLayout()
            lab = QLabel(name); lab.setMinimumWidth(70)
            e = QLineEdit(); e.setReadOnly(True)
            b = QPushButton("Copy | نسخ")
            b.clicked.connect(lambda _=False, ed=e: self._copy(ed.text(), "hash"))
            r.addWidget(lab); r.addWidget(e, 1); r.addWidget(b)
            lay.addLayout(r)
            self.hash_edits[name] = e
        self.src.textChanged.connect(self.refresh)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.clear_btn.clicked.connect(self.src.clear)
        self.copy_btn.clicked.connect(lambda: self._copy(self.out.toPlainText(), "output"))
        self.refresh()

    def _copy(self, text, what):
        if not text:
            self.err.setText(pick("nothing to copy yet | لا يوجد ما يمكن نسخه بعد", current_lang()))
            return
        QApplication.clipboard().setText(text)
        self.err.setText(pick("copied %s ✓ | تم النسخ %s ✓" % (what, what), current_lang()))

    def refresh(self):
        text = self.src.toPlainText()
        out, err = b64_convert(text, self.mode.currentData() or "encode")
        self.out.setPlainText(out)
        self.err.setText(("✗ " + err) if err else "")
        for n, h in hashes_of(text).items():
            self.hash_edits[n].setText(h if text else "")
