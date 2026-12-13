"""Quick Commands: saved commands you run in the terminal with a click | أوامر سريعة: أوامر محفوظة تُشغَّل في الطرفية بنقرة"""
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QListWidget


class QuickCommands(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        lay = QVBoxLayout(self)
        self.lst = QListWidget()
        for c in api.get_setting("cmds", ["git status", "ls -la", "df -h"]):
            self.lst.addItem(c)
        self.lst.itemDoubleClicked.connect(lambda it: api.run_in_terminal(it.text()))
        lay.addWidget(self.lst)
        row = QHBoxLayout()
        self.edit = QLineEdit()
        row.addWidget(self.edit, 1)
        for label, fn in (("Add | إضافة", self.add), ("Run | تشغيل", self.run), ("Remove | إزالة", self.rm)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)

    def _save(self):
        self.api.set_setting("cmds", [self.lst.item(i).text() for i in range(self.lst.count())])

    def add(self):
        if self.edit.text().strip():
            self.lst.addItem(self.edit.text().strip())
            self.edit.clear()
            self._save()

    def run(self):
        it = self.lst.currentItem()
        if it:
            self.api.run_in_terminal(it.text())

    def rm(self):
        r = self.lst.currentRow()
        if r >= 0:
            self.lst.takeItem(r)
            self._save()


def register(api):
    api.add_tab("Quick Commands | أوامر سريعة", QuickCommands(api))
