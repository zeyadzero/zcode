"""JSON Pretty: format or minify JSON text | تنسيق JSON: بينسّق أو بيضغط نص JSON"""
import json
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
            self.msg.setText("OK")
        except ValueError as e:
            self.msg.setText("JSON error: %s" % e)

    def fmt(self):
        self._run(indent=2)

    def mini(self):
        self._run(separators=(",", ":"))


def register(api):
    api.add_tab("JSON Pretty | تنسيق JSON", JsonPretty(api))
