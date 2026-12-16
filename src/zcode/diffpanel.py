"""Diff tab: file-vs-file diff (unified + side-by-side) and folder-vs-folder
compare by real content hash. Pure stdlib (difflib, hashlib)."""
import difflib
import hashlib
import os
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QLineEdit,
    QPushButton, QPlainTextEdit, QFileDialog, QTreeWidget, QTreeWidgetItem,
    QSplitter, QTableWidget, QTableWidgetItem, QHeaderView,
)
from .i18n import T, lines_ar, set_textT
from . import icons
from . import theme


def read_lines(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compare_folders(left, right):
    """Walk both trees; return (only_left, only_right, changed, same_count)."""
    def rel_files(root):
        out = {}
        for dirpath, _dirs, files in os.walk(root):
            for fn in files:
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, root)
                out[rel] = full
        return out
    l, r = rel_files(left), rel_files(right)
    only_l = sorted(set(l) - set(r))
    only_r = sorted(set(r) - set(l))
    changed, same = [], 0
    for rel in sorted(set(l) & set(r)):
        try:
            if file_hash(l[rel]) != file_hash(r[rel]):
                changed.append(rel)
            else:
                same += 1
        except OSError:
            changed.append(rel)
    return only_l, only_r, changed, same


class FileDiffPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.left = QLineEdit()
        self.left.setPlaceholderText("left file | الملف الأول")
        b = QPushButton("...")
        b.clicked.connect(lambda: self._pick(self.left))
        self.right = QLineEdit()
        self.right.setPlaceholderText("right file | الملف الثاني")
        b2 = QPushButton("...")
        b2.clicked.connect(lambda: self._pick(self.right))
        go = QPushButton("Diff | فروقات")
        go.clicked.connect(self.diff)
        row.addWidget(self.left, 1)
        row.addWidget(b)
        row.addWidget(self.right, 1)
        row.addWidget(b2)
        row.addWidget(go)
        lay.addLayout(row)
        self.view = QTabWidget()
        self.side = QTableWidget(0, 3)
        self.side.setHorizontalHeaderLabels(["#", "left | يسار", "right | يمين"])
        hh = self.side.horizontalHeader()
        hh.setStretchLastSection(False)
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.side.verticalHeader().setVisible(False)
        self.unified = QPlainTextEdit()
        self.unified.setReadOnly(True)
        self.view.addTab(self.side, T("side by side | جنبًا إلى جنب"))
        self.view.addTab(self.unified, T("unified | موحّد"))
        lay.addWidget(self.view, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self, edit):
        p = QFileDialog.getOpenFileName(self, T("pick file | اختر ملف"))[0]
        if p:
            edit.setText(p)

    def diff(self):
        lp, rp = self.left.text().strip(), self.right.text().strip()
        if not (os.path.isfile(lp) and os.path.isfile(rp)):
            self.status.setText(T("pick two existing files | اختر ملفين موجودين"))
            return
        a, b = read_lines(lp), read_lines(rp)
        # unified
        uni = list(difflib.unified_diff(
            a, b, fromfile=os.path.basename(lp), tofile=os.path.basename(rp),
            lineterm=""))
        self.unified.setPlainText("\n".join(uni) if uni else "(متطابق) | (identical)")
        # side by side via ndiff
        dark = theme.is_dark(theme.current())
        c_add = QColor("#1e4620") if dark else QColor("#d4f7d4")
        c_del = QColor("#5a1d1d") if dark else QColor("#f7d4d4")
        rows = []
        for line in difflib.ndiff(a, b):
            tag, text = line[:2], line[2:]
            if tag == "? ":
                # ndiff caret hints ("?      ^^") are not a line of the file;
                # as their own row they read as a stub between the changes.
                continue
            rows.append((tag, text))
        self.side.setRowCount(len(rows))
        mono = QFont("monospace")
        for i, (tag, text) in enumerate(rows):
            num = QTableWidgetItem(str(i + 1))
            lit = QTableWidgetItem(text)
            rit = QTableWidgetItem(text)
            for it in (num, lit, rit):
                it.setFont(mono)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            if tag == "- ":
                lit.setBackground(c_del)
                rit.setText("")
            elif tag == "+ ":
                rit.setBackground(c_add)
                lit.setText("")
            self.side.setItem(i, 0, num)
            self.side.setItem(i, 1, lit)
            self.side.setItem(i, 2, rit)
        added = sum(1 for t, _ in rows if t == "+ ")
        removed = sum(1 for t, _ in rows if t == "- ")
        same = sum(1 for t, _ in rows if t == "  ")
        set_textT(self.status, "+%d / -%d / %d unchanged lines | +%d / -%d / %s بدون تغيير" % (added, removed, same, added, removed, lines_ar(same)))


class FolderDiffPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.left = QLineEdit()
        self.left.setPlaceholderText("left folder | المجلد الأول")
        b = QPushButton("...")
        b.clicked.connect(lambda: self._pick(self.left))
        self.right = QLineEdit()
        self.right.setPlaceholderText("right folder | المجلد الثاني")
        b2 = QPushButton("...")
        b2.clicked.connect(lambda: self._pick(self.right))
        go = QPushButton("Compare | مقارنة")
        go.clicked.connect(self.compare)
        row.addWidget(self.left, 1)
        row.addWidget(b)
        row.addWidget(self.right, 1)
        row.addWidget(b2)
        row.addWidget(go)
        lay.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["path | المسار", "state | الحالة"])
        lay.addWidget(self.tree, 1)
        self.status = QLabel("")
        lay.addWidget(self.status)

    def _pick(self, edit):
        p = QFileDialog.getExistingDirectory(self, T("pick folder | اختر مجلد"))
        if p:
            edit.setText(p)

    def compare(self):
        lp, rp = self.left.text().strip(), self.right.text().strip()
        if not (os.path.isdir(lp) and os.path.isdir(rp)):
            self.status.setText(T("pick two existing folders | اختر مجلدين موجودين"))
            return
        only_l, only_r, changed, same = compare_folders(lp, rp)
        self.tree.clear()
        dark = theme.is_dark(theme.current())
        c_add = QColor("#2e7d32") if dark else QColor("#1b5e20")
        c_del = QColor("#c62828") if dark else QColor("#b71c1c")
        c_chg = QColor("#e8b33c") if dark else QColor("#8a6d00")
        def group(title, items, color, state):
            if not items:
                return
            root = QTreeWidgetItem(["%s (%d)" % (title, len(items)), ""])
            root.setForeground(0, color)
            for rel in items:
                it = QTreeWidgetItem([rel, state])
                it.setForeground(1, color)
                root.addChild(it)
            self.tree.addTopLevelItem(root)
            root.setExpanded(True)
        group(T("changed | مختلفة"), changed, c_chg, "changed")
        group(T("only in left | في الأول فقط"), only_l, c_del, "only left")
        group(T("only in right | في الثاني فقط"), only_r, c_add, "only right")
        self.status.setText(T("identical files: %d | ملفات متطابقة: %d" % (same, same)))


class DiffPanel(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        _hint = QLabel(
            "Nothing compared yet: pick two files in Files, or two folders in Folders, then press "
            "Diff. | لا توجد مقارنة بعد: اختر ملفين في «ملفات» أو مجلدين في «مجلدات» وبعدها اضغط «مقارنة».")
        _hint.setWordWrap(True)
        _hint.setObjectName("hint")
        lay.addWidget(_hint)
        self.tabs = QTabWidget()
        self.file_page = FileDiffPage()
        self.folder_page = FolderDiffPage()
        self.tabs.addTab(self.file_page, icons.icon("files"),
                         "Files | ملفات")
        self.tabs.addTab(self.folder_page, icons.icon("search"),
                         "Folders | مجلدات")
        lay.addWidget(self.tabs)
