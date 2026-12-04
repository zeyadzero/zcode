"""UUID and Time: make UUIDs and convert Unix timestamps | معرّف ووقت: إنشاء UUID وتحويل الطابع الزمني"""
import time
from zcode.i18n import set_textT
import uuid
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLineEdit, QLabel


class UuidTime(QWidget):
    def __init__(self, api):
        super().__init__()
        lay = QVBoxLayout(self)
        b = QPushButton("New UUID | UUID جديد")
        b.clicked.connect(lambda: self.u.setText(str(uuid.uuid4())))
        lay.addWidget(b)
        self.u = QLineEdit()
        self.u.setReadOnly(True)
        lay.addWidget(self.u)
        self.ts = QLineEdit(str(int(time.time())))
        lay.addWidget(self.ts)
        c = QPushButton("Convert timestamp | تحويل الطابع الزمني")
        c.clicked.connect(self.conv)
        lay.addWidget(c)
        self.out = QLabel("")
        lay.addWidget(self.out)
        lay.addStretch(1)

    def conv(self):
        try:
            v = float(self.ts.text())
            if v > 1e11:
                v /= 1000.0
            self.out.setText(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(v)) + "  |  UTC " +
                             time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(v)))
        except ValueError:
            set_textT(self.out, "Not a number | ليست رقمًا")


def register(api):
    api.add_tab("UUID and Time | معرّف ووقت", UuidTime(api))
