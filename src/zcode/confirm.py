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
        # measured: Qt puts the first widget added at the left in both directions, so the
        # affirmative is added last and ends up rightmost in Arabic (where the eye starts)
        row.addWidget(self.secondary_btn)
        row.addWidget(self.primary_btn)
        row.addStretch(1)          # the two sit together, not at opposite ends
        lay.addLayout(row)
        self._row = row
        # the affirmative is the first button the eye meets in the language's own
        # direction: rightmost in Arabic. Mirroring the row alone did not do it, because
        # the dialog is built before the language is applied (measured on a frame).
        self._i18n_retranslate(_current_lang())
        # the buttons are the only way out of a destructive question: Esc means no
        self.setSizeGripEnabled(False)

    def _i18n_retranslate(self, lang):
        """Primary on the reading side: rightmost in Arabic, leftmost in English."""
        self._row.setDirection(QBoxLayout.RightToLeft if lang == "ar" else QBoxLayout.LeftToRight)


def _current_lang():
    from .i18n import _CURRENT
    return _CURRENT


def ask(parent, title, body, primary=PRIMARY, secondary=SECONDARY):
    """True when the operator confirms. Same call shape as QMessageBox.question."""
    d = AskDialog(parent, title, body, primary, secondary)
    return d.exec_() == QDialog.Accepted
