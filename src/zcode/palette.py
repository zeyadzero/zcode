"""Ctrl+P quick open and Ctrl+Shift+P command palette."""
import os
from PyQt5.QtCore import Qt, QStringListModel
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem)


def _fuzzy(pattern, text):
    """Subsequence match, returns score (lower = better) or None."""
    if not pattern:
        return 0
    p = pattern.lower()
    t = text.lower()
    score = 0
    ti = 0
    for ch in p:
        found = t.find(ch, ti)
        if found < 0:
            return None
        score += found - ti
        ti = found + 1
    return score


class _PaletteBase(QDialog):
    def __init__(self, parent, placeholder):
        super().__init__(parent)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        # row 383: same as the completion dropdown - a floating surface needs an edge, or
        # it reads as part of the pane it sits on.
        self.setObjectName("zcFloating")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.list = QListWidget()
        lay.addWidget(self.edit)
        lay.addWidget(self.list, 1)
        self.edit.textChanged.connect(self.refill)
        self.edit.returnPressed.connect(self._accept_current)
        self.list.itemActivated.connect(lambda _it: self._accept_current())
        self.list.itemClicked.connect(lambda _it: self._accept_current())

    def show_centered(self):
        parent = self.parent()
        w = min(700, int(parent.width() * 0.6))
        self.resize(w, 360)
        self.move(parent.geometry().center() - self.rect().center())
        self.show()
        self.edit.setFocus()
        self.refill(self.edit.text())

    def _accept_current(self):
        it = self.list.currentItem() or (self.list.item(0) if self.list.count() else None)
        if it is not None:
            self.chosen(it)
            self.accept()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.reject()
            return
        if ev.key() == Qt.Key_Down:
            self.list.setFocus()
            if self.list.currentRow() < 0 and self.list.count():
                self.list.setCurrentRow(0)
            return
        super().keyPressEvent(ev)


class QuickOpenDialog(_PaletteBase):
    """Fuzzy file picker over the explorer root + recent files."""

    def __init__(self, parent, root, recents, on_open):
        super().__init__(parent, "اكتب اسم ملف | type a file name…")
        self.root = root
        self.recents = list(recents)
        self.on_open = on_open
        self._files = self._collect()
        self.refill("")
        self.show_centered()

    def _collect(self):
        files = [f for f in self.recents if os.path.isfile(f)]
        root = self.root
        if root and os.path.isdir(root):
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if d not in
                               (".git", "node_modules", "__pycache__", ".venv", "dist")]
                for fn in filenames:
                    files.append(os.path.join(dirpath, fn))
                if len(files) > 5000:
                    break
        # dedupe, recents first
        seen = set()
        out = []
        for f in files:
            if f not in seen:
                seen.add(f)
                out.append(f)
        return out

    def refill(self, text):
        self.list.clear()
        root = self.root or ""
        scored = []
        for f in self._files:
            rel = os.path.relpath(f, root) if root else f
            s = _fuzzy(text, rel)
            if s is not None:
                scored.append((s, f, rel))
        scored.sort(key=lambda x: x[0])
        for _s, f, rel in scored[:100]:
            it = QListWidgetItem(rel)
            it.setData(Qt.UserRole, f)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def chosen(self, item):
        self.on_open(item.data(Qt.UserRole))


class CommandPalette(_PaletteBase):
    """Searchable list of (label, shortcut, callback)."""

    def __init__(self, parent, commands):
        super().__init__(parent, "اكتب أمر | type a command…")
        self.commands = commands  # list of (label, shortcut, fn)
        self.refill("")
        self.show_centered()

    def refill(self, text):
        self.list.clear()
        for label, sc, fn in self.commands:
            if _fuzzy(text, label) is not None:
                it = QListWidgetItem(f"{label}    {sc}")
                it.setData(Qt.UserRole, fn)
                self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def chosen(self, item):
        item.data(Qt.UserRole)()
