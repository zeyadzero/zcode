"""Row 200 -- the panel can make a token, not only read one.

The last item on the row: claims and a generated token. The panel signs the claims box with the
secret on the page (HS256), puts the token in the input box, and says whether its own signature
checks out.

Run: xvfb-run -a python3 test/test_rows_200_generate.py
"""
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


panel = jwtpanel.JWTPanel()
panel.secret.setText("s3cret")
panel.claims.setPlainText('{"sub": "zeyad", "admin": true}')
panel.generate()
app.processEvents()

token = panel.inp.toPlainText().strip()
print("   token: %s..." % token[:40])
check("200 a token was produced", token.count("."), 2)
decoded = jwtpanel.decode(token)
check("200 its header says HS256", (decoded.get("header") or {}).get("alg"), "HS256")
check("200 the claims came back", (decoded.get("payload") or {}).get("sub"), "zeyad")
check("200 the boolean survived", (decoded.get("payload") or {}).get("admin"), True)
check("200 the signature verifies with the same secret",
      jwtpanel.verify_hs(token, "s3cret")[0], "valid")
check("200 and fails with another", jwtpanel.verify_hs(token, "nope")[0], "invalid")
check("200 the status says it was generated", "generated" in panel.status.text() or "تم التوليد" in panel.status.text(), True,
      extra=panel.status.text()[:60])

# no secret: nothing is signed, and the page says why
panel.secret.setText("")
panel.claims.setPlainText('{"a": 1}')
before = panel.inp.toPlainText()
panel.generate()
check("200 without a secret nothing is generated", panel.inp.toPlainText(), before)
check("200 and the page says so", "secret" in panel.status.text() or "السر" in panel.status.text(), True,
      extra=panel.status.text()[:50])

# bad JSON is refused with a reason
panel.secret.setText("s3cret")
panel.claims.setPlainText("{not json")
panel.generate()
check("200 broken JSON is refused with a reason", "JSON" in panel.status.text(), True,
      extra=panel.status.text()[:60])

panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
