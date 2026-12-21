"""The fonts page: a Latin font, an Arabic font of its own, and two sizes.

The Arabic font is not a fallback the app picks quietly - it is a choice on this page,
because most programming fonts have no Arabic in them and a note is written in Arabic as
often as in English (row 529, Ziyad 21 Dec 05:17).
"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLabel, QSpinBox,
                             QVBoxLayout, QWidget)

from . import fonts


class FontPanel(QWidget):
    """The font settings: what to pick, and what it will look like before you pick it."""

    def __init__(self, path=None, parent=None):
        super().__init__(parent)
        self.path = path
        self.settings_ = fonts.FontSettings.load(path) if path else fonts.FontSettings()

        lay = QVBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)

        self.latin = QComboBox()
        self.latin.setObjectName("font-latin")
        for c in fonts.choices():
            self.latin.addItem(c["family"], c["family"])
        form.addRow(QLabel("خط الكود"), self.latin)

        # only fonts that can draw Arabic are offered here: a list that includes the others is
        # a list that hands the reader empty boxes
        self.arabic = QComboBox()
        self.arabic.setObjectName("font-arabic")
        self.arabic.addItem("تلقائي | automatic", "")
        for fam in fonts.arabic_families():
            self.arabic.addItem(fam, fam)
        form.addRow(QLabel("خط العربي"), self.arabic)

        self.editor_size = QSpinBox()
        self.editor_size.setObjectName("font-editor-size")
        self.editor_size.setRange(6, 48)
        self.editor_size.setValue(int(self.settings_.editor_size or 12))
        form.addRow(QLabel("حجم المحرر"), self.editor_size)

        self.terminal_size = QSpinBox()
        self.terminal_size.setObjectName("font-terminal-size")
        self.terminal_size.setRange(6, 48)
        self.terminal_size.setValue(int(self.settings_.terminal_size or 11))
        form.addRow(QLabel("حجم الترمنال"), self.terminal_size)

        row = QHBoxLayout()
        self.preview = QLabel()
        self.preview.setObjectName("font-preview")
        self.preview.setWordWrap(True)
        self.preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.arabic_preview = QLabel()
        self.arabic_preview.setObjectName("font-arabic-preview")
        self.arabic_preview.setWordWrap(True)
        self.arabic_preview.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.preview, 1)
        row.addWidget(self.arabic_preview, 1)
        lay.addLayout(row)
        lay.addStretch(1)

        for w in (self.latin, self.arabic):
            w.currentIndexChanged.connect(self._refresh)
        for w in (self.editor_size, self.terminal_size):
            w.valueChanged.connect(self._refresh)

        if self.settings_.latin:
            i = self.latin.findData(self.settings_.latin)
            if i >= 0:
                self.latin.setCurrentIndex(i)
        if self.settings_.arabic:
            i = self.arabic.findData(self.settings_.arabic)
            if i >= 0:
                self.arabic.setCurrentIndex(i)
        self._refresh()

    def settings(self):
        """What the user chose. An empty Arabic choice means "the first font that can draw it"."""
        return fonts.FontSettings(
            latin=self.latin.currentData() or None,
            arabic=self.arabic.currentData() or None,
            editor_size=self.editor_size.value(),
            terminal_size=self.terminal_size.value())

    def preview_text(self):
        """Both lines the page shows for the chosen fonts."""
        return self.preview.text() + "\n" + self.arabic_preview.text()

    def _refresh(self, *_):
        s = self.settings()
        code_fam, code_size = fonts.resolve(s, fonts.SAMPLE_CODE)
        ar_fam, ar_size = fonts.resolve(s, fonts.SAMPLE_ARABIC)
        self.preview.setText(fonts.SAMPLE_CODE)
        self.arabic_preview.setText(fonts.SAMPLE_ARABIC)
        if code_fam:
            self.preview.setFont(QFont(code_fam, code_size or 12))
        self.arabic_preview.setStyleSheet(
            "font-family: '%s'; font-size: %dpt;" % (ar_fam or "sans-serif", ar_size or 12))

    def save(self):
        if self.path:
            self.settings().save(self.path)
