"""The fonts page: a Latin font, an Arabic font of its own, and two sizes.

The Arabic font is not a fallback the app picks quietly - it is a choice on this page,
because most programming fonts have no Arabic in them and a note is written in Arabic as
often as in English (row 529, Ziyad 21 Dec 05:17).
"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel,
                             QLineEdit, QSpinBox, QVBoxLayout, QWidget)

from . import fonts

SETTINGS_KEYS = {"latin": "fonts/latin", "arabic": "fonts/arabic",
                 "editor_size": "fonts/editor_size", "terminal_size": "fonts/terminal_size"}


def _face(widget, family, size):
    """Put a family and size on one preview widget, over any sheet the window sets."""
    widget.setFont(QFont(family, int(size)))
    widget.setStyleSheet("font-family: \"%s\"; font-size: %dpt" % (family, int(size)))


class FontPanel(QWidget):
    """The font settings: what to pick, and what it will look like before you pick it."""

    def __init__(self, path=None, parent=None):
        super().__init__(parent)
        self.path = path
        self.settings_ = fonts.FontSettings.load(path) if path else fonts.FontSettings()

        lay = QVBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)

        # 1652 fonts in a dropdown is not a list, it is a wall: a box to type in and a switch
        # for monospace only, because code in a proportional font stops lining up (owner 06:32)
        self.filter = QLineEdit()
        self.filter.setObjectName("font-filter")
        self.filter.setPlaceholderText("اكتب اسم الخط…")
        form.addRow(QLabel("بحث"), self.filter)
        self.mono_only = QCheckBox("ثابت العرض بس (monospace)")
        self.mono_only.setObjectName("font-mono-only")
        form.addRow(QLabel(""), self.mono_only)

        self.latin = QComboBox()
        self.latin.setObjectName("font-latin")
        self._all = fonts.choices()
        form.addRow(QLabel("خط الكود"), self.latin)

        # only fonts that can draw Arabic are offered here: a list that includes the others is
        # a list that hands the reader empty boxes
        self.arabic = QComboBox()
        self.arabic.setObjectName("font-arabic")
        self.arabic.addItem("تلقائي | automatic", "")
        for fam in fonts.arabic_families():
            self.arabic.addItem(fam, fam)
        form.addRow(QLabel("خط النص العربي"), self.arabic)

        self.editor_size = QSpinBox()
        self.editor_size.setObjectName("font-editor-size")
        self.editor_size.setRange(6, 48)
        self.editor_size.setValue(int(self.settings_.editor_size or 12))
        form.addRow(QLabel("حجم المحرر"), self.editor_size)

        self.terminal_size = QSpinBox()
        self.terminal_size.setObjectName("font-terminal-size")
        self.terminal_size.setRange(6, 48)
        self.terminal_size.setValue(int(self.settings_.terminal_size or 11))
        form.addRow(QLabel("حجم الطرفية"), self.terminal_size)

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

        self.term_preview = QLabel()
        self.term_preview.setObjectName("font-term-preview")
        self.term_preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.term_preview)
        lay.addStretch(1)

        self.filter.textChanged.connect(self._fill_latin)
        self.mono_only.toggled.connect(self._fill_latin)
        for w in (self.latin, self.arabic):
            w.currentIndexChanged.connect(self._refresh)
        for w in (self.editor_size, self.terminal_size):
            w.valueChanged.connect(self._refresh)

        self._fill_latin()
        if self.settings_.latin:
            i = self.latin.findData(self.settings_.latin)
            if i >= 0:
                self.latin.setCurrentIndex(i)
        if self.settings_.arabic:
            i = self.arabic.findData(self.settings_.arabic)
            if i >= 0:
                self.arabic.setCurrentIndex(i)
        self._fill_latin()

    def _fill_latin(self, *_):
        """Fill the code font list from what was typed and from the monospace switch."""
        want = (self.filter.text() or "").strip().lower()
        keep = self.latin.currentData()
        mono = set(fonts.monospace_families()) if self.mono_only.isChecked() else None
        self.latin.blockSignals(True)
        self.latin.clear()
        for c in self._all:
            if want and want not in c["family"].lower():
                continue
            if mono is not None and c["family"] not in mono:
                continue
            self.latin.addItem(c["family"], c["family"])
        self.latin.blockSignals(False)
        if keep:
            i = self.latin.findData(keep)
            if i >= 0:
                self.latin.setCurrentIndex(i)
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
        return self.preview.text() + "\n" + self.arabic_preview.text() + "\n" + self.term_preview.text()

    def _refresh(self, *_):
        # the code-font list is filled before the Arabic box exists, so nothing here may assume
        # it does until the page is built
        if not hasattr(self, "arabic") or not hasattr(self, "term_preview"):
            return
        s = self.settings()
        code_fam, code_size = fonts.resolve(s, fonts.SAMPLE_CODE)
        ar_fam, ar_size = fonts.resolve(s, fonts.SAMPLE_ARABIC)
        self.preview.setText(fonts.SAMPLE_CODE)
        self.arabic_preview.setText(fonts.SAMPLE_ARABIC)
        # the font goes on the widget's own sheet as well as on the font: the app's window
        # sheet sets a family for labels and wins over setFont, so a preview that only called
        # setFont kept the same pixels whatever was chosen (owner, 21 Dec 09:18)
        if code_fam:
            _face(self.preview, code_fam, code_size or 12)
        _face(self.arabic_preview, ar_fam or "sans-serif", ar_size or 12)
        # the terminal size is only a number until it is shown as a terminal line
        self.term_preview.setText(fonts.sample_term())
        if code_fam:
            _face(self.term_preview, code_fam, s.terminal_size or 11)
            self.term_preview.setStyleSheet("background:#0d1117; color:#c9d1d9; padding:4px;")

    def save(self):
        if self.path:
            self.settings().save(self.path)


def apply_font_settings(mw, settings):
    """Put the chosen fonts on the editors and keep them for the next start.

    Nothing is written when nothing was chosen: the app's own default stays exactly as it
    was for a user who never opened this page (row 529).
    """
    from PyQt5.QtCore import QSettings
    st = QSettings("Zeyad", "Z Code")
    for key, val in (("latin", settings.latin), ("arabic", settings.arabic),
                     ("editor_size", settings.editor_size), ("terminal_size", settings.terminal_size)):
        if val is not None:
            st.setValue(SETTINGS_KEYS[key], val)
    st.sync()
    if settings.latin:
        mw.set_editor_pref("family", settings.latin)
    if settings.editor_size:
        mw.set_editor_pref("size", int(settings.editor_size))
    return True
