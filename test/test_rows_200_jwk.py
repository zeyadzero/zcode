"""Row 200 -- the public key can leave the panel as a JWK.

Run: xvfb-run -a python3 test/test_rows_200_jwk.py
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
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec, rsa  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


rk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
rpem = rk.public_key().public_bytes(serialization.Encoding.PEM,
                                    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
jwk = jwtpanel.public_key_to_jwk(rpem)
print("   RSA jwk keys: %s" % sorted(jwk))
check("200 an RSA key exports as RSA", jwk.get("kty"), "RSA")
n = int.from_bytes(base64.urlsafe_b64decode(jwk["n"] + "=="), "big")
check("200 its modulus matches the key", n, rk.public_key().public_numbers().n)
check("200 the exponent is 65537", int.from_bytes(base64.urlsafe_b64decode(jwk["e"] + "=="), "big"), 65537)

ek = ec.generate_private_key(ec.SECP256R1())
epem = ek.public_key().public_bytes(serialization.Encoding.PEM,
                                    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
ejwk = jwtpanel.public_key_to_jwk(epem)
print("   EC jwk keys: %s" % sorted(ejwk))
check("200 an EC key exports as EC", ejwk.get("kty"), "EC")
check("200 with its curve", ejwk.get("crv"), "P-256")

panel = jwtpanel.JWTPanel()
panel.pubkey.setPlainText(rpem)
panel.export_jwk()
shown = json.loads(panel.claims.toPlainText())
check("200 the panel puts the JWK on the page", shown.get("kty"), "RSA")
check("200 and says what it did", "JWK" in panel.status.text(), True, extra=panel.status.text()[:50])

panel.pubkey.setPlainText("not a key")
panel.export_jwk()
check("200 a broken key is refused with a reason", "could not export" in panel.status.text() or "تعذّر" in panel.status.text(), True,
      extra=panel.status.text()[:60])

panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
