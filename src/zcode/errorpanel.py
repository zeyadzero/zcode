"""Run-output error panel: clickable error list + explain & fix (local rules)."""
import os
import re

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QTreeWidget, QTreeWidgetItem, QPlainTextEdit, QSplitter, QLineEdit)
from PyQt5.QtCore import Qt, pyqtSignal
from . import errors as errmod
from .i18n import T


from .i18n import set_textT


class ErrorPanel(QWidget):
    """Shows parsed errors from a captured run; click jumps, fix applies safe fixes."""
    jump_requested = pyqtSignal(str, int)          # file, line (1-based)
    fix_requested = pyqtSignal(str, int, dict)     # file, line0, payload(rule fix + match + msg + lang)

    def __init__(self, parent=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Ln | سطر", "Error | الخطأ", "File | الملف"])
        self.tree.setColumnWidth(0, 50)
        self.tree.setColumnWidth(2, 160)
        self.tree.currentItemChanged.connect(self._sel)
        self.tree.itemDoubleClicked.connect(self._jump)
        lay.addWidget(self.tree, 3)
        self.explain = QPlainTextEdit()
        self.explain.setReadOnly(True)
        self.explain.setMaximumHeight(110)
        lay.addWidget(self.explain)
        # the explanation says the suggested command is "below", so it is below: selectable
        # and copyable, for whoever would rather type it than click the button (row 71)
        self.cmd_line = QLineEdit()
        self.cmd_line.setReadOnly(True)
        self.cmd_line.setVisible(False)
        lay.addWidget(self.cmd_line)
        row = QHBoxLayout()
        self.fix_btn = QPushButton("شرح + إصلاح | Explain + Fix")
        self.fix_btn.setObjectName("accent")
        self.fix_btn.setEnabled(False)
        self.fix_btn.clicked.connect(self._fix)
        row.addWidget(self.fix_btn)
        self.install_btn = QPushButton()
        set_textT(self.install_btn, "Install the missing package | ثبّت المكتبة الناقصة")
        self.install_btn.setObjectName("accent")
        self.install_btn.setVisible(False)
        self.install_btn.setToolTip("")
        self.install_btn.clicked.connect(self._install_missing)
        row.addWidget(self.install_btn)
        self.status = QLabel("")
        row.addWidget(self.status, 1)
        lay.addLayout(row)
        self._errors = []
        self._current = None  # (err, fix, match)

    def set_errors(self, errs, cwd=""):
        self.tree.clear()
        self._errors = errs
        self._current = None
        self.explain.clear()
        self.fix_btn.setEnabled(False)
        self.install_btn.setVisible(False)
        self.cmd_line.setVisible(False)
        self.cmd_line.clear()
        self._missing = ""
        for e in errs:
            it = QTreeWidgetItem([str(e["line"]), e["msg"][:120] or e["lang"],
                                  os.path.basename(e["file"])])
            it.setToolTip(2, e["file"])
            it.setData(0, Qt.UserRole, e)
            self.tree.addTopLevelItem(it)
        if errs:
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def _sel(self, item, _prev=None):
        if not item:
            return
        e = item.data(0, Qt.UserRole)
        if not e:
            return
        rid, ar, en, fix, match = errmod.explain(e["msg"], e["lang"])
        from .i18n import current_lang
        self.explain.setPlainText(ar if current_lang() == "ar" else en)
        self._current = (e, fix, match)
        self.fix_btn.setEnabled(True)
        # row 71: the failure itself offers the install, so nobody has to hunt for the sentence
        self._missing = ""
        if rid == "py_module":
            m = re.search(r"No module named '?([\w.]+)'?", e["msg"])
            if m:
                self._missing = m.group(1).split(".")[0]
        cmd = ("pip install " + self._missing) if self._missing else ""
        self.install_btn.setToolTip(cmd)
        self.install_btn.setVisible(bool(self._missing))
        self.cmd_line.setText(cmd)
        self.cmd_line.setVisible(bool(self._missing))

    def retranslate(self):
        """Re-render the explanation in the active language after a toggle."""
        it = self.tree.currentItem()
        if it is not None:
            self._sel(it)

    def _jump(self, item, _col=0):
        e = item.data(0, Qt.UserRole)
        if e:
            self.jump_requested.emit(e["file"], e["line"])

    def _install_missing(self):
        """Offer the same dialog the panels use, for the module this failure names (row 71)."""
        if not getattr(self, "_missing", ""):
            return
        from .installdialog import InstallDialog
        InstallDialog("pip install " + self._missing, self).exec_()

    def _fix(self):
        if not self._current:
            return
        e, fix, match = self._current
        if fix is None:
            self.status.setText(T("لا يوجد إصلاح تلقائي — الشرح أعلاه | no auto-fix, see explanation"))
            return
        self.fix_requested.emit(e["file"], e["line"] - 1, {"fix": fix, "match": match, "msg": e["msg"], "lang": e["lang"]})

    def set_result(self, text):
        self.status.setText(text)
