"""Theme manager: live picker over every theme (the 16 built-in plus imported VS Code themes),
import a VS Code theme .json, delete imported ones. Built-in themes are never deletable."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton,
                             QLabel, QFileDialog, QMessageBox)
from PyQt5.QtGui import QColor, QPixmap, QIcon
from .i18n import T, set_textT
from . import theme as TH
from . import themeimport as TI


class ThemeManagerDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._i18n_title = "Theme manager | مدير السمات"
        self.setWindowTitle(T(self._i18n_title))
        self.resize(520, 560)
        lay = QVBoxLayout(self)
        self.note = QLabel()
        set_textT(self.note, "Click a theme to see it live. Import reads a VS Code theme .json file. | "
                   "انقر على سمة لمعاينتها مباشرة. الاستيراد يقرأ ملف سمة VS Code بصيغة json.")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        self.msg = QLabel("")
        self.msg.setWordWrap(True)
        lay.addWidget(self.msg)
        row = QHBoxLayout()
        self.btn_import = QPushButton("Import | استيراد")
        self.btn_delete = QPushButton("Delete | حذف")
        self.btn_close = QPushButton("Close | إغلاق")
        for b, pair, f in ((self.btn_import, "Import | استيراد", self.import_dialog),
                           (self.btn_delete, "Delete | حذف", self.delete_selected),
                           (self.btn_close, "Close | إغلاق", self.accept)):
            set_textT(b, pair)
            b.clicked.connect(f)
            row.addWidget(b)
        lay.addLayout(row)
        self.list.currentItemChanged.connect(self._picked)
        self.fill()

    def fill(self, select=None):
        self.list.blockSignals(True)
        self.list.clear()
        cur = select or getattr(self.win, "mode", TH.DEFAULT_THEME)
        for name in TH.THEMES:
            builtin = name in TI.builtin_names()
            it = QListWidgetItem(name + ("" if builtin else "   " + T("imported | مستورد")))
            it.setData(Qt.UserRole, name)
            c = TH.THEMES[name]
            pm = QPixmap(46, 16)
            pm.fill(QColor(c["editor_bg"]))
            from PyQt5.QtGui import QPainter
            p = QPainter(pm)
            for i, k in enumerate(("keyword", "string", "number", "func", "cls")):
                p.fillRect(4 + i * 8, 4, 6, 8, QColor(c[k]))
            p.end()
            it.setIcon(QIcon(pm))
            self.list.addItem(it)
            if name == cur:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self._sync()

    def _name(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _sync(self):
        n = self._name()
        self.btn_delete.setEnabled(bool(n) and n not in TI.builtin_names())

    def _picked(self, *_):
        n = self._name()
        if n:
            self.win.apply_theme(n)
        self._sync()

    def import_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, T("Import VS Code theme | استيراد سمة VS Code"), "",
                                               "VS Code theme (*.json)")
        if path:
            self.import_path(path)

    def import_path(self, path):
        try:
            name = TI.import_file(path)
        except Exception as e:
            self.msg.setText(T("Could not import: | تعذّر الاستيراد:") + " " + str(e)[:200])
            return None
        self.win._rebuild_theme_menu()
        self.fill(select=name)
        self.win.apply_theme(name)
        self.msg.setText(T("Imported and applied: | تم الاستيراد والتطبيق:") + " " + name)
        return name

    def delete_selected(self):
        n = self._name()
        if not n:
            return
        if n in TI.builtin_names():
            self.msg.setText(T("Built-in themes cannot be deleted. | لا يمكن حذف السمات المدمجة."))
            return
        was_current = getattr(self.win, "mode", None) == n
        ok, m = TI.delete_user_theme(n)
        if ok:
            if was_current:
                self.win.apply_theme(TH.DEFAULT_THEME)
            self.win._rebuild_theme_menu()
            self.fill()
            self.msg.setText(T("Deleted: | تم الحذف:") + " " + n)
        else:
            self.msg.setText(m)
