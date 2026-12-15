#!/usr/bin/env python3
"""Row 59, the half the source checks could not do: the link panel's details, as drawn.

The labels in linkpanel.show_details go through the module's own _t(pair). The source check in
smoke_4034 proves the call is there; this proves the QLabel the user reads holds the Arabic and
none of the English words. It builds the real panel, gives it a container node, and reads the
label - not the dictionary.

Run:  xvfb-run -a python3 test/smoke_4104_linkpanel_rendered_arabic.py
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

from rendered_text import pin_arabic, assert_shows_arabic, is_on_screen  # noqa: E402

ARABIC = pin_arabic()
app.setFont(QFont(ARABIC, 10))

from zcode import i18n  # noqa: E402
i18n._CURRENT = "ar"

from zcode.linkpanel import LinkPanel  # noqa: E402

panel = LinkPanel()
panel.resize(900, 700)
panel.show()
for _ in range(3):
    app.processEvents()

fails = 0

node_ct = {"kind": "ct", "name": "web1", "data": {
    "name": "web1", "image": "nginx:1.25", "status": "running",
    "ports": ["8080:80"], "ips": {"172.18.0.2": "bridge"},
    "cpu": "0.4%", "mem": "12MiB"}}
panel.show_details(node_ct)
for _ in range(2):
    app.processEvents()
try:
    assert_shows_arabic(panel.details_text, name="container details",
                        must_contain=["الحالة", "المنافذ", "المعالج", "الذاكرة"],
                        must_not_contain=["status:", "ports:", "cpu:", "mem:"])
except SystemExit:
    fails += 1

node_host = {"kind": "host", "name": "box", "driver": "overlay2"}
panel.show_details(node_host)
for _ in range(2):
    app.processEvents()
try:
    assert_shows_arabic(panel.details_text, name="host details",
                        must_contain=["السواقة"], must_not_contain=["driver:"])
except SystemExit:
    fails += 1

print("details label on screen: %r" % (is_on_screen(panel.details_text),))
if not is_on_screen(panel.details_text):
    print("FAIL the details label is not on screen - the user does not see this text")
    fails += 1

print("%d failed" % fails)
sys.exit(0 if fails == 0 else 1)
