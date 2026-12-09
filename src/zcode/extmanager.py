"""Extensions dialog: import a .vsix, list what is installed, remove, and read the honest report of what
could and could not be used. The grammar ceiling and the 'cannot run' list are always on screen."""
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLabel,
                             QFileDialog, QPlainTextEdit)
from .i18n import T, set_textT, pick
from . import vsix

# The empty-list row is a QListWidgetItem, not a widget, so the language walk cannot reach it.
EMPTY_PAIR = "No extensions installed | لا توجد امتدادات مثبتة"


def _cur():
    from .i18n import current_lang
    return current_lang()


class ExtManagerDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._i18n_title = "Extensions (.vsix) | الامتدادات (.vsix)"
        self._empty_item = None
        self.setWindowTitle(T(self._i18n_title))
        self.resize(640, 600)
        lay = QVBoxLayout(self)
        _limits_pair = (
            "Z Code imports what a .vsix contains as data: colour themes, snippets and TextMate grammars (simple rules only).\n"
            "It cannot run extension code, webviews, custom editors or debuggers, and it cannot download from the "
            "Marketplace: bring the .vsix file yourself. | "
            "يستورد Z Code ما تحتويه حزمة vsix كبيانات: سمات الألوان والمقتطفات وقواعد TextMate (قواعد بسيطة فقط).\n"
            "لا يستطيع تشغيل شيفرة الامتداد أو webviews أو المحررات المخصصة أو المنقّحات، "
            "ولا التنزيل من Marketplace. أحضر ملف vsix بنفسك.")
        self.limits = QLabel()
        set_textT(self.limits, _limits_pair)
        self.limits.setWordWrap(True)
        self.limits.setContentsMargins(10, 4, 10, 4)
        lay.addWidget(self.limits)
        self.list = QListWidget()
        self.list.setMaximumHeight(130)
        self.list.setMinimumHeight(70)
        lay.addWidget(self.list, 0)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.b_imp = QPushButton("Import | استيراد")
        self.b_rm = QPushButton("Remove | إزالة")
        self.b_close = QPushButton("Close | إغلاق")
        for b, pair, f in ((self.b_imp, "Import | استيراد", self.import_dialog),
                           (self.b_rm, "Remove | إزالة", self.remove_selected),
                           (self.b_close, "Close | إغلاق", self.accept)):
            set_textT(b, pair)
            b.clicked.connect(f)
            row.addWidget(b)
        lay.addLayout(row)
        self.fill()
        # built with raw "EN | AR" strings in places (the empty-list row), so split them once
        from .i18n import apply_language as _apply
        _apply(self, _cur())

    def fill(self):
        self.list.clear()
        self._empty_item = None
        if not vsix.installed():
            from PyQt5.QtWidgets import QListWidgetItem
            from PyQt5.QtGui import QBrush, QColor
            it = QListWidgetItem()
            it.setText(EMPTY_PAIR)   # setText keeps the pair; the constructor only keeps one side
            it.setTextAlignment(Qt.AlignCenter)
            it.setFlags(Qt.NoItemFlags)
            it.setForeground(QBrush(QColor("#7f8794")))
            it.setData(0x101, "placeholder")
            it.setSizeHint(QSize(100, 110))
            self.list.addItem(it)
            self._empty_item = it
            return
        for ext_id, meta in vsix.installed():
            m = meta.get("manifest", {})
            parts = []
            if meta.get("themes"):
                parts.append(T("themes | سمات") + " %d" % len(meta["themes"]))
            if meta.get("snippets"):
                parts.append(T("snippets | مقتطفات") + " %d" % len(meta["snippets"]))
            if meta.get("grammars"):
                parts.append(T("grammars | قواعد تلوين") + " %d" % len(meta["grammars"]))
            self.list.addItem("%s  %s\n    %s" % (m.get("displayName") or m.get("name") or ext_id, m.get("version") or "",
                                                  "  ·  ".join(parts) or "-"))
            self.list.item(self.list.count() - 1).setData(0x100, ext_id)

    def import_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, T("Import .vsix | استيراد vsix"), "", "VS Code extension (*.vsix)")
        if path:
            self.import_path(path)

    def import_path(self, path):
        try:
            r = vsix.install(path)
        except Exception as e:
            self.log.appendPlainText(T("Could not import: | تعذّر الاستيراد:") + " " + str(e)[:200])
            return None
        self.log.appendPlainText("== %s %s ==" % (r["name"], r["version"]))
        for line in r["report"]:
            self.log.appendPlainText(line)
        if r["imported_themes"]:
            self.win._rebuild_theme_menu()
        self.fill()
        return r

    def remove_selected(self):
        it = self.list.currentItem()
        if it and it.data(0x101) != "placeholder":
            vsix.remove(it.data(0x100))
            self.win._rebuild_theme_menu()
            self.log.appendPlainText(T("Removed: | تمت الإزالة:") + " " + it.text())
            self.fill()
