"""AI assistant panel (3.83.0): chat with the user's own provider.

The API key lives in memory for the session only (ai.set_api_key) and is
never saved. Provider, base URL and model persist as ordinary preferences.
All network I/O runs on a worker thread; replies come back via a signal.
"""
from PyQt5.QtCore import QObject, pyqtSignal, QSettings, Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPlainTextEdit, QPushButton, QLineEdit, QComboBox,
                             QDialog, QDialogButtonBox, QFormLayout)
import threading

from . import ai
from .hint import need, say
from .i18n import T, set_textT


class _Bridge(QObject):
    reply = pyqtSignal(str)
    error = pyqtSignal(str)


class AISettingsDialog(QDialog):
    """Provider, base URL and model persist; the key is session-only."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("AI Settings | إعدادات الذكاء"))
        st = QSettings("Zeyad", "Z Code")
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.provider = QComboBox()
        for p in ai.PROVIDERS:
            self.provider.addItem(p, p)
        self.provider.setCurrentText(ai.get_provider(st))
        form.addRow(T("Provider | المزود"), self.provider)
        self.base = QLineEdit(ai.get_base_url(st))
        form.addRow(T("Base URL | الرابط"), self.base)
        self.model = QLineEdit(ai.get_model(st))
        form.addRow(T("Model | الموديل"), self.model)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(T(
            "Typed per session, never saved | تُكتب لكل جلسة، ولا تُحفظ"))
        if ai.has_api_key():
            self.key.setText(ai.api_key())
        form.addRow(T("API key (this session only) | مفتاح الجلسة فقط"), self.key)
        lay.addLayout(form)
        note = QLabel(T(
            "Your own provider and your own key. The key stays in memory and is "
            "never written to disk. | المزوّد والمفتاح من اختيارك. المفتاح يبقى في الذاكرة "
            "ولا يُكتب على القرص إطلاقًا."))
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def accept(self):
        st = QSettings("Zeyad", "Z Code")
        ai.set_provider(st, self.provider.currentData())
        ai.set_base_url(st, self.base.text())
        ai.set_model(st, self.model.text())
        if self.key.text().strip():
            ai.set_api_key(self.key.text())
        st.sync()
        super().accept()


class AIPanel(QWidget):
    """Chat tab: history on top, input + Send at the bottom."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bridge = _Bridge()
        self._bridge.reply.connect(self._on_reply)
        self._bridge.error.connect(self._on_error)
        self._busy = False

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.settings_btn = QPushButton("Settings | الإعدادات")
        self.settings_btn.clicked.connect(self.open_settings)
        top.addWidget(self.settings_btn)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        top.addWidget(self.status, 1)
        lay.addLayout(top)

        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        lay.addWidget(self.history, 3)

        lay.addWidget(QLabel("Ask | اسأل"))
        self.input = QPlainTextEdit()
        self.input.setMaximumHeight(70)
        lay.addWidget(self.input)
        row = QHBoxLayout()
        self.send_btn = QPushButton("Send | إرسال")
        self.send_btn.clicked.connect(self.send)
        row.addWidget(self.send_btn)
        self.clear_btn = QPushButton("Clear | مسح")
        self.clear_btn.clicked.connect(self.history.clear)
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self._refresh_status()

    def _refresh_status(self):
        st = QSettings("Zeyad", "Z Code")
        ready = ai.has_api_key() and ai.get_model(st) and ai.get_base_url(st)
        set_textT(self.status,
            "Ready (%s) | جاهز (%s)" % (ai.get_model(st), ai.get_model(st))
            if ready else "Set your provider and key first | اضبط المزوّد والمفتاح أولًا")

    def open_settings(self):
        if AISettingsDialog(self).exec_() == QDialog.Accepted:
            self._refresh_status()

    def ask(self, prompt, context=""):
        """Send a prompt (used by editor actions and the Send button)."""
        if self._busy:
            return
        self._busy = True
        self.send_btn.setEnabled(False)
        self.history.appendPlainText(T("You: | أنت:") + " " + prompt)
        self.history.appendPlainText("…")
        def work():
            try:
                self._bridge.reply.emit(ai.ask(prompt, QSettings("Zeyad", "Z Code"),
                                               context=context))
            except Exception as e:
                self._bridge.error.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def send(self):
        text = self.input.toPlainText().strip()
        if not need(self, text, "Type a question first. | اكتب سؤالك أولًا."):
            return
        self.input.clear()
        self.ask(text)

    def _on_reply(self, text):
        self._busy = False
        self.send_btn.setEnabled(True)
        self.history.appendPlainText(T("AI: | الذكاء:") + " " + text)
        self.history.verticalScrollBar().setValue(
            self.history.verticalScrollBar().maximum())

    def _on_error(self, msg):
        self._busy = False
        self.send_btn.setEnabled(True)
        self.history.appendPlainText(T("Error: | خطأ:") + " " + msg)
