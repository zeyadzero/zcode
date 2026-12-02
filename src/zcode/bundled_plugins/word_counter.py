"""Word Counter: counts lines, words and characters of the open file | عداد الكلمات: بيعد السطور والكلمات والحروف في الملف المفتوح"""
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel


class WordCounter(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        lay = QVBoxLayout(self)
        b = QPushButton("Count current file | عدّ الملف الحالي")
        b.clicked.connect(self.count)
        lay.addWidget(b)
        self.out = QLabel("")
        lay.addWidget(self.out)
        lay.addStretch(1)

    def count(self):
        ed = self.api.current_editor()
        if ed is None:
            self.out.setText("No file open | مفيش ملف مفتوح")
            return
        t = ed.text()
        self.out.setText("%d / %d / %d" % (len(t.splitlines()), len(t.split()), len(t)))


def register(api):
    api.add_tab("Word Count | عداد الكلمات", WordCounter(api))
