"""Row 200 -- a pasted token decodes by itself, instead of waiting for a click.

The row: the token box did not auto-decode on paste; you pressed Decode. A whole token now
decodes as soon as it lands, and anything that is not a whole token leaves the page alone.

Run: xvfb-run -a python3 test/test_rows_200_autodecode.py
"""
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import jwtpanel  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def b64(obj):
    raw = json.dumps(obj, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


token = "%s.%s.%s" % (b64({"alg": "HS256", "typ": "JWT"}),
                      b64({"sub": "zeyad", "iat": 1700000000}), "sig")

panel = jwtpanel.JWTPanel()
panel.show()
app.processEvents()

panel.inp.setPlainText(token)          # a paste, as the widget sees it
app.processEvents()

print("   header box: %r" % panel.head.toPlainText()[:60])
check("200 the pasted token decoded without pressing Decode", "HS256" in panel.head.toPlainText(), True)
check("200 the payload is on screen too", "zeyad" in panel.body.toPlainText(), True)
check("200 the status line says what it is", panel.status.text() != "", True,
      extra=panel.status.text()[:60])

# half a token leaves the page alone
panel.inp.setPlainText("abc.def")
app.processEvents()
check("200 a partial token does not decode", "HS256" in panel.head.toPlainText(), True)

panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
