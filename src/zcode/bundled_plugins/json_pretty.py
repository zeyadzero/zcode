"""JSON Pretty: format or minify JSON text | تنسيق JSON: تنسيق نص JSON أو ضغطه"""
import json
from zcode.i18n import T, set_textT
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QPlainTextEdit, QLabel


class JsonPretty(QWidget):
    def __init__(self, api):
        super().__init__()
        lay = QVBoxLayout(self)
        self.box = QPlainTextEdit()
        lay.addWidget(self.box)
        row = QHBoxLayout()
        for label, fn in (("Format | نسّق", self.fmt), ("Minify | تصغير", self.mini)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.msg = QLabel("")
        lay.addWidget(self.msg)

    def _run(self, **kw):
        try:
            self.box.setPlainText(json.dumps(json.loads(self.box.toPlainText()), ensure_ascii=False, **kw))
            set_textT(self.msg, "OK | تم")
        except ValueError as e:
            set_textT(self.msg, T("JSON error: line %d, column %d | خطأ JSON: السطر %d، العمود %d") % (getattr(e, "lineno", 0), getattr(e, "colno", 0)))

    def fmt(self):
        self._run(indent=2)

    def mini(self):
        self._run(separators=(",", ":"))


def register(api):
    api.add_tab("JSON Pretty | تنسيق JSON", JsonPretty(api))
