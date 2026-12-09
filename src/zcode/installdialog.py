"""The install dialog (row 71): show the exact command, run it only on a button.

Constructing this dialog runs nothing. It shows the command depinstall.plan_for()
found, offers Copy for every plan (including apt lines that need root), and
offers Install only for a plan that needs no root - a pip install into this
interpreter. When Install is pressed the child's output streams into the log
and the result line says whether the import works afterwards.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPlainTextEdit, QPushButton, QApplication)

from . import depinstall as D
from .i18n import T, set_textT, current_lang, isolate


class InstallDialog(QDialog):
    def __init__(self, hint, parent=None):
        super().__init__(parent)
        self.plan = D.plan_for(hint)
        # A dialog built after the language switch is never walked by apply_language,
        # so it has to take the direction itself or the words turn Arabic and the
        # layout stays left-to-right (the same defect apply_language exists to stop).
        self.setLayoutDirection(Qt.RightToLeft if current_lang() == "ar" else Qt.LeftToRight)
        self.setWindowTitle(T("Install a missing dependency | تثبيت اعتمادية ناقصة"))
        self.resize(600, 340)

        lay = QVBoxLayout(self)
        self.headline = QLabel(isolate(self._headline()))
        self.headline.setWordWrap(True)
        lay.addWidget(self.headline)

        self.cmd = QLineEdit(self.plan.text if self.plan else (hint or ""))
        self.cmd.setReadOnly(True)
        self.cmd.setLayoutDirection(Qt.LeftToRight)
        lay.addWidget(self.cmd)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setLayoutDirection(Qt.LeftToRight)
        self.log.setPlaceholderText(T("The installer's output appears here. | تظهر مخرجات التثبيت هنا."))
        lay.addWidget(self.log, 1)

        row = QHBoxLayout()
        self.copy_btn = QPushButton(T("Copy the command | انسخ الأمر"))
        self.copy_btn.clicked.connect(self._copy)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        self.run_btn = QPushButton(T("Install now | ثبّت الآن"))
        self.run_btn.clicked.connect(self._install)
        self.run_btn.setEnabled(self.can_install())
        row.addWidget(self.run_btn)
        self.close_btn = QPushButton(T("Close | إغلاق"))
        self.close_btn.clicked.connect(self.accept)
        row.addWidget(self.close_btn)
        lay.addLayout(row)

        self.result_line = QLabel("")
        self.result_line.setWordWrap(True)
        lay.addWidget(self.result_line)

    def can_install(self):
        return self.plan is not None and not self.plan.needs_root

    def _headline(self):
        if self.plan is None:
            return T("No install command was found in this message. | لا يوجد أمر تثبيت في هذه الرسالة.")
        if self.plan.needs_root:
            return T("This one needs root, so Z Code will not run it. Copy the line and run it yourself. | "
                     "هذا الأمر يحتاج root، فلن يشغّله Z Code. انسخ السطر وشغّله بنفسك.")
        return T("Z Code can install this for you, into its own Python. | "
                 "يستطيع Z Code تثبيتها لك في بايثونه الخاص.")

    def _copy(self):
        QApplication.clipboard().setText(self.cmd.text())
        set_textT(self.result_line, "Copied to the clipboard. | تم النسخ.")

    def _install(self):
        if not self.can_install():
            return
        self.run_btn.setEnabled(False)
        set_textT(self.result_line, "Installing... | جارٍ التثبيت...")
        QApplication.processEvents()
        rc, tail = D.run(self.plan, on_line=self._on_line)
        if rc == 0:
            ok = D.verify(self.plan.package)
            if ok:
                set_textT(self.result_line, "Installed, and the import works now. | تم التثبيت، والاستيراد يعمل الآن.")
            else:
                set_textT(self.result_line,
                          "The installer finished but the import still fails - read the log. | "
                          "انتهى التثبيت لكن الاستيراد لا يزال يفشل — راجع السجل.")
        else:
            set_textT(self.result_line,
                      "The install did not finish - read the log. | لم ينتهِ التثبيت — راجع السجل.")
        self.run_btn.setEnabled(self.can_install())

    def _on_line(self, line):
        self.log.appendPlainText(line)
        QApplication.processEvents()
