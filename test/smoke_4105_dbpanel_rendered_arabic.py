#!/usr/bin/env python3
"""Row 59, the second half: the DB panel's success line, read from the widget.

smoke_4104 proved the link panel's labels; this proves the database panel's write result.
The panel's own handler writes the write result into out - the QPlainTextEdit the user reads.
This drives that handler and reads the widget: the Arabic must be there and the English words
must not. The handler is the app's code, not a string built here.

The widget must be on screen: text in a hidden widget is not text the user sees.

Run:  xvfb-run -a python3 test/smoke_4105_dbpanel_rendered_arabic.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from PyQt5.QtWidgets import QApplication  # noqa: E402
from PyQt5.QtGui import QFont  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv[:1])

from rendered_text import pin_arabic, assert_shows_arabic  # noqa: E402

ARABIC = pin_arabic()
app.setFont(QFont(ARABIC, 10))

from zcode import i18n  # noqa: E402
i18n._CURRENT = "ar"

fails = 0

# ---- 2. the panel's own handler, into the widget the user reads
from zcode.datapanel import FakeDataPage  # noqa: E402

page = FakeDataPage()
page.resize(1000, 700)
page.show()
for _ in range(3):
    app.processEvents()

page._insert_done(("ok", 3))
for _ in range(2):
    app.processEvents()

try:
    assert_shows_arabic(page.out, name="db write result",
                        must_contain=["أُدخل"], must_not_contain=["inserted", "row(s) into"])
except SystemExit:
    fails += 1

print("%d failed" % fails)
sys.exit(0 if fails == 0 else 1)
