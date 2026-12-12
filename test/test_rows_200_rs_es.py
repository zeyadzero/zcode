"""Row 200 -- RS/PS/ES tokens are verified with a public key, not left unsupported.

The panel used to answer "this panel does not have the public key" for every asymmetric token.
Now it takes a PEM key and checks RS256/384/512, PS256/384/512 and ES256/384/512 -- including the
raw r||s to DER re-wrap an ES signature needs.

Run: xvfb-run -a python3 test/test_rows_200_rs_es.py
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

from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


def b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def token_with(alg, sign):
    head = b64(json.dumps({"alg": alg, "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64(json.dumps({"sub": "zeyad"}, separators=(",", ":")).encode())
    return "%s.%s.%s" % (head, body, sign(("%s.%s" % (head, body)).encode()))


# ---- RSA: RS256 and PS256 ----
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = key.public_key().public_bytes(serialization.Encoding.PEM,
                                    serialization.PublicFormat.SubjectPublicKeyInfo).decode()

rs = token_with("RS256", lambda m: b64(key.sign(m, padding.PKCS1v15(), hashes.SHA256())))
state, detail = jwtpanel.verify_public(rs, pem)
check("200 RS256 verifies with the public key", state, "valid", extra=detail)
check("200 a tampered RS256 token does not", jwtpanel.verify_public(rs[:-4] + "AAAA", pem)[0], "invalid")

ps = token_with("PS256", lambda m: b64(key.sign(m, padding.PSS(mgf=padding.MGF1(hashes.SHA256()),
                                                              salt_length=32), hashes.SHA256())))
check("200 PS256 verifies too", jwtpanel.verify_public(ps, pem)[0], "valid")

# ---- EC: ES256 with the raw r||s signature a JWT carries ----
eck = ec.generate_private_key(ec.SECP256R1())
epem = eck.public_key().public_bytes(serialization.Encoding.PEM,
                                     serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def es_sign(msg):
    der = eck.sign(msg, ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der)
    return b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


es = token_with("ES256", es_sign)
check("200 ES256 verifies with the raw r||s signature", jwtpanel.verify_public(es, epem)[0], "valid")
check("200 a key of the wrong type never says valid", jwtpanel.verify_public(es, pem)[0] != "valid", True)

# ---- the panel itself: paste the key, press Verify, read the line ----
panel = jwtpanel.JWTPanel()
panel.inp.setPlainText(rs)
panel.pubkey.setPlainText(pem)
panel.verify()
print("   panel says: %r" % panel.status.text()[:70])
check("200 the panel verifies from the public-key box", "matches" in panel.status.text() or "مطابق" in panel.status.text(), True)

panel.inp.setPlainText(rs[:-4] + "AAAA")
panel.verify()
check("200 and says when it does not match", "does NOT" in panel.status.text() or "غير مطابق" in panel.status.text(), True)

panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
