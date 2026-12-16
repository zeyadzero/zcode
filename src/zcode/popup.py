"""Completion dropdown popup."""
from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtWidgets import QListWidget, QListWidgetItem, QStyle
from PyQt5.QtGui import QIcon
from .theme import ACCENT
from .i18n import T

class CompletionPopup(QListWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
        # row 383: a floating surface has to stand off the pane behind it. It was filled
        # with the same colour as the pane, so it had no edge and read as "not painted".
        self.setObjectName("zcFloating")
        self.editor = editor
        # Row 214: a long flag description is now WRAPPED instead of cut, so the whole text is on
        # screen for a keyboard user too -- a tooltip is only reachable with a mouse. Uniform item
        # sizes had to go: a wrapped row is taller than a one-line row.
        self.setUniformItemSizes(False)
        self.setWordWrap(True)
        self.setTextElideMode(Qt.ElideNone)
        self.setMouseTracking(True)
        self.setMaximumHeight(240)
        self.setMinimumWidth(320)
        self.itemActivated.connect(self.accept_current)
        self.itemClicked.connect(lambda _i: self.accept_current())
        self._suggestions = []

    def set_suggestions(self, suggestions):
        self._suggestions = suggestions
        self.clear()
        style = self.editor.style()
        dir_icon = style.standardIcon(QStyle.SP_DirIcon)
        file_icon = style.standardIcon(QStyle.SP_FileIcon)
        tpl_icon = style.standardIcon(QStyle.SP_ArrowForward)
        word_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        for s in suggestions:
            if s.kind == "path":
                icon = dir_icon if s.is_dir else file_icon
            elif s.kind == "template":
                icon = tpl_icon
            else:
                icon = word_icon
            it = QListWidgetItem(icon, s.label)
            if s.kind == "template":
                it.setToolTip(T("قالب سطر كامل | whole-line template"))
            elif s.kind == "flag":
                it.setToolTip(s.label)  # row 214: the full description, never the elided one
            self.addItem(it)
        if suggestions:
            self.setCurrentRow(0)

    def accept_current(self):
        row = self.currentRow()
        if 0 <= row < len(self._suggestions):
            self.editor.accept_suggestion(self._suggestions[row])
        self.hide_popup()

    def move_selection(self, delta):
        r = self.currentRow()
        n = self.count()
        if n:
            self.setCurrentRow((r + delta) % n)

    def show_at(self, global_pos):
        if not self._suggestions:
            self.hide_popup()
            return
        w = max(self.sizeHintForColumn(0) + 40, 320)
        rows = min(len(self._suggestions), 9)
        h = rows * (self.sizeHintForRow(0) or 22) + 8
        self.resize(min(w, 520), h)
        self.move(global_pos)
        self.show()
        self.raise_()

    def hide_popup(self):
        self.hide()
        self._suggestions = []

    def event(self, ev):
        if ev.type() == QEvent.KeyPress:
            key = ev.key()
            if key == Qt.Key_Escape:
                self.hide_popup()
                self.editor.setFocus()
                return True
        return super().event(ev)
