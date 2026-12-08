"""Local history dialog + unified-diff viewer (3.52)."""
import difflib
import html
import time

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget,
                             QListWidgetItem, QPushButton, QLabel, QTextBrowser)
from PyQt5.QtGui import QFontDatabase

from .i18n import T, ask_yes_no
from . import theme as _theme


def diff_html(old_text, new_text, old_name, new_name):
    """Unified diff as colored HTML, theme-aware."""
    dark = _theme.is_dark(_theme.current())
    add_c = "#3fb950" if dark else "#1a7f37"
    del_c = "#f85149" if dark else "#cf222e"
    hunk_c = "#d29922" if dark else "#9a6700"
    meta_c = "#8b949e" if dark else "#57606a"
    bg = "#0d1117" if dark else "#ffffff"
    fg = "#c9d1d9" if dark else "#24292f"
    lines = list(difflib.unified_diff(
        old_text.splitlines(), new_text.splitlines(),
        fromfile=old_name, tofile=new_name, lineterm=""))
    if not lines:
        return None
    out = ['<html><body style="background:%s;color:%s;white-space:pre;'
           'font-family:monospace;">' % (bg, fg)]
    for ln in lines:
        esc = html.escape(ln) if ln else "&nbsp;"
        if ln.startswith("+++") or ln.startswith("---"):
            out.append('<span style="color:%s;">%s</span>' % (meta_c, esc))
        elif ln.startswith("+"):
            out.append('<span style="color:%s;">%s</span>' % (add_c, esc))
        elif ln.startswith("-"):
            out.append('<span style="color:%s;">%s</span>' % (del_c, esc))
        elif ln.startswith("@@"):
            out.append('<span style="color:%s;">%s</span>' % (hunk_c, esc))
        else:
            out.append('<span>%s</span>' % esc)
    out.append("</body></html>")
    return "\n".join(out)


def entry_labels(entries):
    """One line per saved copy, with two from the same second told apart.

    A second is coarse enough that a person editing quickly saves twice inside
    it, and two rows reading the same time are a trap: they cannot tell which one
    they want. Every copy is still listed (the texts differ, so none is dropped);
    the ones that share a second get a number, oldest first, so the row a person
    picks is the row they meant.
    """
    import os as _os
    out = []
    seen = {}
    for ts, file in entries:
        second = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
        seen[second] = seen.get(second, 0) + 1
        try:
            size = _os.path.getsize(file)
        except OSError:
            size = 0
        out.append((ts, second, seen[second], size))
    total = {}
    for _ts, second, _n, _size in out:
        total[second] = total.get(second, 0) + 1
    labels = []
    for _ts, second, n, size in out:
        if total[second] > 1:
            # "[2/3]" says which of that second's copies this is; a dot would read
            # as a fraction of a second, which it is not
            labels.append("%s [%d/%d]  (%d bytes)" % (second, n, total[second], size))
        else:
            labels.append("%s  (%d bytes)" % (second, size))
    return labels


class DiffDialog(QDialog):
    def __init__(self, parent, old_text, new_text, old_name, new_name):
        super().__init__(parent)
        self.setWindowTitle(T("diff | فروقات"))
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        body = diff_html(old_text, new_text, old_name, new_name)
        view = QTextBrowser()
        view.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        if body is None:
            view.setPlainText(T("no differences | لا يوجد فرق"))
        else:
            view.setHtml(body)
        lay.addWidget(view, 1)
        close = QPushButton(T("close | إغلاق"))
        close.clicked.connect(self.accept)
        lay.addWidget(close)


class HistoryDialog(QDialog):
    """Snapshots of the current file: view, diff against the buffer, restore."""

    def __init__(self, mw, path, store):
        super().__init__(mw)
        self.mw = mw
        self.path = path
        self.store = store
        self.setWindowTitle(T("local history | السجل المحلي"))
        self.resize(560, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(path))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        self._entries = list(reversed(store.entries(path)))  # newest first
        for label in entry_labels(self._entries):
            QListWidgetItem(label, self.list)
        if self._entries:
            self.list.setCurrentRow(0)
        row = QHBoxLayout()
        self.b_view = QPushButton(T("view | عرض"))
        self.b_diff = QPushButton(T("diff with current | مقارنة بالحالي"))
        self.b_restore = QPushButton(T("restore | استعادة"))
        b_close = QPushButton(T("close | إغلاق"))
        self.b_view.clicked.connect(self._view)
        self.b_diff.clicked.connect(self._diff)
        self.b_restore.clicked.connect(self._restore)
        b_close.clicked.connect(self.accept)
        for b in (self.b_view, self.b_diff, self.b_restore, b_close):
            row.addWidget(b)
        lay.addLayout(row)
        for b in (self.b_view, self.b_diff, self.b_restore):
            b.setEnabled(bool(self._entries))

    def _selected(self):
        i = self.list.currentRow()
        return self._entries[i] if 0 <= i < len(self._entries) else None

    def _view(self):
        sel = self._selected()
        if sel:
            DiffDialog(self, self.store.read(sel[1]), "",
                       time.strftime("%H:%M:%S", time.localtime(sel[0])), "").exec_()

    def _diff(self):
        sel = self._selected()
        if not sel:
            return
        ed = self.mw.current_editor()
        cur = ed.text() if ed and ed.file_path == self.path else ""
        DiffDialog(self, self.store.read(sel[1]), cur,
                   time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(sel[0])),
                   T("current | الحالي")).exec_()

    def _restore(self):
        sel = self._selected()
        ed = self.mw.current_editor()
        if not sel or not ed or ed.file_path != self.path:
            return
        if not ask_yes_no(self, T("restore | استعادة"),
                          T("Replace the current buffer with this snapshot? | استبدال المحتوى الحالي بهذه النسخة؟")):
            return
        ed.setText(self.store.read(sel[1]))
        ed.setModified(True)
        self.accept()
