"""Row 309: building the toolbox must not import jsonschema.

Importing jsonschema pulls in rfc3987_syntax and cost 2.16s, and ValidatePage
imported it in __init__, so the cost was paid while the window was being built
for a tab nobody had opened. The fix asks the path whether the package is there
(importlib.util.find_spec, which does not execute it) and leaves the real
import to the first validation.

The check is the observable the old code cannot produce: after the toolbox is
built, "jsonschema" is not in sys.modules. It also asks that validation still
works, so deferring the import cannot quietly disable the feature.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s%s" % (what, (" - " + why) if why else ""))


import importlib.util                                # noqa: E402

have = importlib.util.find_spec("jsonschema") is not None
sys.modules.pop("jsonschema", None)

from zcode.toolbox import ToolboxPanel               # noqa: E402

panel = ToolboxPanel()
ck("jsonschema" not in sys.modules,
   "building the toolbox does not import jsonschema",
   "it is in sys.modules after construction")
ck(panel.validate_page._js == have,
   "the page still knows whether the package is installed",
   "_js=%s but installed=%s" % (panel.validate_page._js, have))

# and the feature still works: a document against a schema, through the panel
panel.validate_page.doc.setPlainText('{"a": 1}')
panel.validate_page.schema.setPlainText('{"type": "object", "required": ["a"]}')
panel.validate_page.validate()
out_ok = panel.validate_page.out.toPlainText()
ck("valid" in out_ok.lower() or "صح" in out_ok or "سليم" in out_ok,
   "validation still answers after the import moved", repr(out_ok[:80]))

panel.validate_page.doc.setPlainText('{"b": 2}')
panel.validate_page.validate()
out_bad = panel.validate_page.out.toPlainText()
ck(out_bad.strip() != out_ok.strip(),
   "and a document that breaks the schema is still reported as broken",
   repr(out_bad[:80]))

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
