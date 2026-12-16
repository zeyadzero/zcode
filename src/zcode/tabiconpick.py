"""Row 276: the screen the user picks a tab's icon from.

tabicons already stores and applies a choice; this is the door to it. A grid of the motifs
the icons are drawn from, each drawn in the current accent colour and named, plus the way
back to the automatic icon. Nothing is stored unless the user presses a motif, and an empty
pick clears the choice (tabicons.set_choice treats "" as "go back to automatic").
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QDialogButtonBox, QGridLayout, QLabel, QPushButton,
                             QVBoxLayout, QWidget)

from .i18n import T
from . import tabicons, toolicons


class TabIconPicker(QDialog):
    """Pick a motif for one tab, or go back to the automatic one."""

    def __init__(self, label, parent=None):
        super().__init__(parent)
        self.label = label
        self.motif = ""
        self.setWindowTitle(T("the tab's icon: %s | أيقونة التاب: %s") % tabicons.english_name(label))
        self.resize(560, 420)
        lay = QVBoxLayout(self)
        head = QLabel(T("pick a motif for this tab | اختر موتيفًا لهذا التاب"))
        lay.addWidget(head)
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setSpacing(6)
        from .hub import _tool_icon
        from .theme import THEMES, DEFAULT_THEME
        colour = THEMES.get(getattr(parent, "mode", DEFAULT_THEME), THEMES[DEFAULT_THEME])["accent"]
        current = tabicons.get_choice(label)
        self.buttons = {}
        for i, name in enumerate(toolicons.MOTIFS):
            b = QPushButton(name)
            ic = _tool_icon(name, colour, name)
            if ic is not None:
                b.setIcon(ic)
            b.setCheckable(True)
            b.setChecked(name == current)
            b.setToolTip(T("use this motif | استخدم هذا الموتيف"))
            b.clicked.connect(lambda _c=False, n=name: self._pick(n))
            grid.addWidget(b, i // 5, i % 5)
            self.buttons[name] = b
        lay.addWidget(grid_w)
        self.hint = QLabel(T("current: %s | الحالي: %s")
                           % (current or T("automatic | أوتوماتيك")))
        lay.addWidget(self.hint)
        box = QDialogButtonBox()
        auto = box.addButton(T("back to automatic | رجّع الأوتوماتيك"), QDialogButtonBox.ResetRole)
        auto.clicked.connect(self._auto)
        close = box.addButton(T("done | تم"), QDialogButtonBox.AcceptRole)
        close.clicked.connect(self.accept)
        lay.addWidget(box)

    def _pick(self, name):
        self.motif = name
        for n, b in self.buttons.items():
            b.setChecked(n == name)
        self.hint.setText(T("current: %s | الحالي: %s") % name)

    def _auto(self):
        self.motif = ""
        for b in self.buttons.values():
            b.setChecked(False)
        self.hint.setText(T("current: %s | الحالي: %s") % T("automatic | أوتوماتيك"))


def pick_for(parent, label):
    """Open the picker and store what the user chose. Returns True when something changed."""
    dlg = TabIconPicker(label, parent)
    if not dlg.exec_():
        return False
    return tabicons.set_choice(label, dlg.motif)
