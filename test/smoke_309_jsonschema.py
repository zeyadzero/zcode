"""Row 309: building the toolbox must not pay for jsonschema.

The import costs ~1.2s here (measured 14 Dec 09:09: 1.24 / 1.16 / 1.17 over
three cold processes) and it used to be paid while the window was being built,
for a page nobody had opened. The deferral is only real if two things hold:

  1. after MainWindow() is built, jsonschema is NOT in sys.modules
  2. the moment the page is used, the real Draft7 validator answers - not the
     built-in subset, which has no minLength. A schema that only Draft7 can
     reject proves which validator ran.

Run: QT_QPA_PLATFORM=offscreen python3 test/smoke_309_jsonschema.py
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-309-"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from zcode.mainwindow import MainWindow
w = MainWindow()
app.processEvents()

bad = []
if "jsonschema" in sys.modules:
    bad.append("jsonschema was imported while the window was being built")
else:
    print("ok - jsonschema is not imported at build")

from zcode.toolbox import ValidatePage
p = ValidatePage()
if not p._js:
    bad.append("the page thinks jsonschema is missing, so the real validator can never run")
else:
    # minLength is not in _mini_check, so only the real Draft7 validator rejects this
    p.doc.setPlainText('{"n": "ab"}')
    p.schema.setPlainText('{"type": "object", "properties": {"n": {"type": "string", "minLength": 5}}}')
    p.validate()
    out = p.out.toPlainText()
    print("validate() said:", out.replace("\n", " / ")[:160])
    if "valid" == out.strip():
        bad.append("the subset answered instead of the real validator: minLength was not caught")
    if "minLength" not in out and "too short" not in out:
        bad.append("the real validator ran but did not name the violation: %r" % out[:120])
    if "jsonschema" not in sys.modules:
        bad.append("the page validated without ever importing jsonschema")
    else:
        print("ok - the real validator loaded on use and rejected the document")

# and a document that IS valid must still come back clean
p.doc.setPlainText('{"n": "abcdef"}')
p.validate()
if p.out.toPlainText().strip() != "valid":
    bad.append("a valid document was not reported valid: %r" % p.out.toPlainText()[:120])
else:
    print("ok - a valid document still comes back valid")

if bad:
    for b in bad:
        print("FAIL:", b)
    sys.exit(1)
print("ok - row 309 holds")
