"""JSON <-> YAML converter with validation (both directions)."""
import json
from .hint import need, say
from .i18n import T
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit,
                             QPushButton, QLabel)

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


class JsonYamlTool(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        btns = QHBoxLayout()
        to_yaml = QPushButton(T("JSON → YAML | JSON إلى YAML"))
        to_yaml.setObjectName("accent")
        to_yaml.clicked.connect(lambda: self.convert("yaml"))
        to_json = QPushButton(T("YAML → JSON | YAML إلى JSON"))
        to_json.clicked.connect(lambda: self.convert("json"))
        pretty = QPushButton("Pretty JSON | تجميل")
        pretty.clicked.connect(lambda: self.convert("pretty"))
        btns.addWidget(to_yaml)
        btns.addWidget(to_json)
        btns.addWidget(pretty)
        btns.addStretch(1)
        lay.addLayout(btns)

        self.src = QPlainTextEdit()
        self.src.setPlaceholderText('{"name": "zeyad", "langs": ["en", "ar"]} | حط JSON أو YAML هنا')
        lay.addWidget(self.src, 1)

        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("النتيجة | result")
        lay.addWidget(self.out, 1)

        self.status = QLabel("")
        lay.addWidget(self.status)

    def convert(self, mode):
        text = self.src.toPlainText().strip()
        if not need(self, text,
                    "Paste JSON or YAML on the left first. | الصق JSON أو YAML على اليسار أولًا."):
            return
        try:
            if mode == "yaml":
                if not HAS_YAML:
                    self.status.setText(T("python3-yaml غير مثبّت | not installed"))
                    return
                data = json.loads(text)
                self.out.setPlainText(yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
                self.status.setText(T("valid JSON ✓ → YAML | JSON سليم ✓ → YAML"))
            elif mode == "json":
                if not HAS_YAML:
                    self.status.setText(T("python3-yaml غير مثبّت | not installed"))
                    return
                data = yaml.safe_load(text)
                self.out.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
                self.status.setText(T("valid YAML ✓ → JSON | YAML سليم ✓ → JSON"))
            else:
                data = json.loads(text)
                self.out.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
                self.status.setText(T("valid JSON ✓ | JSON سليم ✓"))
        except json.JSONDecodeError as ex:
            self.out.setPlainText("")
            self.status.setText(T("invalid JSON ✗ line %s: %s | JSON غلط ✗ سطر %s: %s" % (ex.lineno, ex.msg, ex.lineno, ex.msg)))
        except Exception as ex:
            self.out.setPlainText("")
            msg = str(ex).splitlines()[0] if str(ex) else type(ex).__name__
            self.status.setText(T("invalid YAML ✗ | YAML غلط ✗ %s" % msg[:200]))

    def set_text(self, text):
        self.src.setPlainText(text)
