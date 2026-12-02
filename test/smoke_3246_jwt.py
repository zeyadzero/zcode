#!/usr/bin/env python3
"""3.24.6 JWT library: RFC 7515 known vector, HMAC roundtrips, DER conversions,
openssl RSA/EC/EdDSA roundtrips, expiry info."""
import os, sys, shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zcode import jwtlib

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# RFC 7515 Appendix A.1 - HMAC SHA-256 known vector
key = jwtlib.b64d("AyM1SysPpbyDfgZld3umj1qzKObwVMkoqQ-EstJQLr_T-1qS0gZH75"
                  "aKtMN3Yj0iPS4hcgUuTwjAzZr1Z9CAow")
si = ("eyJ0eXAiOiJKV1QiLA0KICJhbGciOiJIUzI1NiJ9."
      "eyJpc3MiOiJqb2UiLA0KICJleHAiOjEzMDA4MTkzODAsDQogImh0dHA6Ly9leGFt"
      "cGxlLmNvbS9pc19yb290Ijp0cnVlfQ")
sig = jwtlib.sign("HS256", si, key)
check("RFC7515 A.1 HS256 signature",
      jwtlib.b64e(sig) == "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")
ok, err = jwtlib.verify("HS256", si, sig, key)
check("RFC7515 A.1 verifies", ok and not err)
ok, _ = jwtlib.verify("HS256", si, sig, b"wrong key")
check("HS256 wrong key rejected", not ok)

# HMAC roundtrips all sizes
for alg in ("HS256", "HS384", "HS512"):
    tok = jwtlib.encode_and_sign(alg, {"sub": "z", "exp": 9999999999}, "s3cret")
    h, p, s2, si2 = jwtlib.decode(tok)
    ok, _ = jwtlib.verify(alg, si2, s2, "s3cret")
    check(alg + " roundtrip", ok and p["sub"] == "z" and h["alg"] == alg)

# DER conversions
raw = bytes(range(1, 33)) + bytes(range(50, 82))
der = jwtlib.raw_to_der(raw, 32)
check("DER roundtrip", jwtlib.der_to_raw(der, 32) == raw)
raw0 = b"\x00" * 31 + b"\x01" + b"\x00" * 31 + b"\x80"  # leading zeros + high bit
check("DER roundtrip edge", jwtlib.der_to_raw(jwtlib.raw_to_der(raw0, 32), 32) == raw0)

# expiry info
info = {k: (t, bad) for k, t, bad in jwtlib.expiry_info({"exp": 2000, "iat": 1000, "nbf": 500}, now=1500)}
check("expiry ok flags", info["exp"][1] is False and info["nbf"][1] is False)
expired = {k: (t, bad) for k, t, bad in jwtlib.expiry_info({"exp": 1000}, now=1500)}
check("expired flagged", expired["exp"][1] is True)

# openssl asymmetric roundtrips (skip cleanly if openssl missing)
if shutil.which("openssl"):
    for alg in ("RS256", "PS256", "ES256", "ES384", "EdDSA"):
        priv, pub = jwtlib.gen_keypair(alg)
        tok = jwtlib.encode_and_sign(alg, {"sub": "zeyad"}, priv)
        h, p, s3, si3 = jwtlib.decode(tok)
        ok, err = jwtlib.verify(alg, si3, s3, pub)
        check(alg + " openssl roundtrip", ok and not err)
        ok2, _ = jwtlib.verify(alg, si3 + "x", s3, pub)
        check(alg + " tamper rejected", not ok2)
else:
    print("SKIP openssl roundtrips (no openssl)")

print("TOTAL", "FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
