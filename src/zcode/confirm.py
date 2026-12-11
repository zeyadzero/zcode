"""Confirmations that look like the app, not like Qt's stock box (row 254).

Every destructive question in the app went through QMessageBox.question, which draws the
platform's own box: grey chrome, a question-mark icon, and buttons that belong to no other
window in the program. Zeyad saw it on the drop-column confirmation and called it a screen
from a different program, which is what it is.

This is one dialog with the app's own widgets: the same font and palette, the message, and
two buttons that say what they do. No icon. Enter takes the primary, Esc the secondary.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QBoxLayout)
from PyQt5.QtCore import Qt

from .i18n import T, set_textT

PRIMARY = "yes | نعم"
SECONDARY = "no | لأ"


class AskDialog(QDialog):
    def __init__(self, parent, title, body, primary=PRIMARY, secondary=SECONDARY):
        QDialog.__init__(self, parent)
        self.setWindowTitle(T(title) if " | " in title else title)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)
        self.body = QLabel(T(body) if " | " in body else body)
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.RichText)
        self.body.setMinimumWidth(360)
        lay.addWidget(self.body, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.primary_btn = QPushButton()
        set_textT(self.primary_btn, primary)
        self.primary_btn.setDefault(True)
        self.primary_btn.clicked.connect(self.accept)
        self.secondary_btn = QPushButton()
        set_textT(self.secondary_btn, secondary)
        self.secondary_btn.clicked.connect(self.reject)
        row.addWidget(self.primary_btn)     # the side is measured in showEvent
        row.addWidget(self.secondary_btn)
        self._stretch = row.addStretch(1)   # the two sit together, not at opposite ends
        lay.addLayout(row)
        self._row = row
        # the affirmative is the first button the eye meets in the language's own
        # direction: rightmost in Arabic. Mirroring the row alone did not do it, because
        # the dialog is built before the language is applied (measured on a frame).
        self._i18n_retranslate(_current_lang())
        # the buttons are the only way out of a destructive question: Esc means no
        self.setSizeGripEnabled(False)

    def _i18n_retranslate(self, lang):
        """Mirror the row with the language, then let measurement put the affirmative on
        the side the eye starts from. Mirroring alone was wrong twice: which widget ends up
        rightmost depends on the direction the dialog itself inherits, so the side is
        measured once the dialog is on screen instead of reasoned about."""
        self._row.setDirection(QBoxLayout.RightToLeft if lang == "ar" else QBoxLayout.LeftToRight)
        self._side_fixed = False
        self._i18n_lang = lang

    def _ensure_primary_side(self):
        if getattr(self, "_side_fixed", True):
            return
        self._side_fixed = True
        row = self._row
        for _ in range(2):
            if self.primary_btn.x() >= self.secondary_btn.x():
                return
            row.removeWidget(self.primary_btn)
            row.removeWidget(self.secondary_btn)
            row.removeItem(self._stretch)
            if self._i18n_lang == "ar":
                row.addWidget(self.secondary_btn)
                row.addWidget(self.primary_btn)
            else:
                row.addWidget(self.primary_btn)
                row.addWidget(self.secondary_btn)
            row.addStretch(1)
            self._stretch = row.itemAt(row.count() - 1)
            self.layout().activate()
            self._i18n_lang = "en" if self._i18n_lang == "ar" else "ar"

    def showEvent(self, ev):
        QDialog.showEvent(self, ev)
        self._ensure_primary_side()


def _current_lang():
    from .i18n import _CURRENT
    return _CURRENT


def ask(parent, title, body, primary=PRIMARY, secondary=SECONDARY):
    """True when the operator confirms. Same call shape as QMessageBox.question."""
    d = AskDialog(parent, title, body, primary, secondary)
    return d.exec_() == QDialog.Accepted
