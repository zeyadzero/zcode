# -*- coding: utf-8 -*-
"""JWT decoder: header, payload and signature, the time claims as real dates, and a
valid / expired verdict. An HMAC secret, when typed, verifies the signature here on
this machine - nothing in this panel ever touches the network."""
import base64
import datetime
import hashlib
import hmac
import json

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                             QSplitter, QVBoxLayout, QWidget)

from .i18n import T, set_textT


def _b64(part):
    pad = "=" * (-len(part) % 4)
    return base64.urlsafe_b64decode(part + pad)


def _json(part):
    try:
        return json.loads(_b64(part).decode("utf-8", "replace"))
    except Exception:
        return None


def _when(v):
    try:
        return datetime.datetime.fromtimestamp(int(v)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def decode(token):
    """{'ok', 'error', 'header', 'payload', 'signature', 'alg', 'times', 'verdict'}"""
    out = {"ok": False, "error": "", "header": None, "payload": None, "signature": "",
           "alg": "", "times": [], "verdict": ""}
    token = (token or "").strip().strip('"').strip()
    if not token:
        out["error"] = "no token"
        return out
    parts = token.split(".")
    if len(parts) != 3:
        out["error"] = "a JWT has three dot-separated parts, this has %d" % len(parts)
        return out
    head, body, sig = parts
    out["header"], out["payload"], out["signature"] = _json(head), _json(body), sig
    if out["header"] is None:
        out["error"] = "the header is not base64url JSON"
        return out
    out["alg"] = str(out["header"].get("alg", ""))
    out["ok"] = True
    now = datetime.datetime.now().timestamp()
    claims = out["payload"] if isinstance(out["payload"], dict) else {}
    for name in ("iat", "nbf", "exp"):
        if name in claims:
            when = _when(claims[name])
            out["times"].append((name, claims[name], when))
    exp = claims.get("exp")
    if exp is None:
        out["verdict"] = "no exp claim, this token does not expire"
        out["verdict_pair"] = "no exp claim, this token does not expire | لا يوجد exp، هذا التوكن لا ينتهي"
    elif _when(exp) and float(exp) < now:
        out["verdict"] = "EXPIRED on %s" % _when(exp)
        out["verdict_pair"] = "EXPIRED on %s | منتهي في %s" % (_when(exp), _when(exp))
    else:
        out["verdict"] = "valid until %s" % _when(exp)
        out["verdict_pair"] = "valid until %s | صالح لحد %s" % (_when(exp), _when(exp))
    return out


def verify_hs(token, secret):
    """('valid'|'invalid'|'unsupported'|'error', text) for an HMAC-signed token."""
    parts = (token or "").strip().split(".")
    if len(parts) != 3:
        return "error", "not a three-part token"
    header = _json(parts[0]) or {}
    alg = str(header.get("alg", ""))
    if not alg.startswith("HS"):
        return "unsupported", ("%s is not HMAC - verifying it needs the public key, "
                               "which this panel does not have" % (alg or "this algorithm"))
    digest = {"HS256": hashlib.sha256, "HS384": hashlib.sha384, "HS512": hashlib.sha512}.get(alg)
    if digest is None:
        return "unsupported", "%s is not a known HMAC algorithm" % alg
    signing_input = ("%s.%s" % (parts[0], parts[1])).encode()
    mac = hmac.new(secret.encode("utf-8"), signing_input, digest).digest()
    want = base64.urlsafe_b64encode(mac).decode().rstrip("=")
    if hmac.compare_digest(want, parts[2]):
        return "valid", "signature matches with this secret"
    return "invalid", "signature does NOT match this secret"


class JWTPanel(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.inp = QPlainTextEdit()
        self.inp.setPlaceholderText("الصق توكن JWT هنا | paste a JWT here")
        self.inp.setMaximumHeight(90)
        lay.addWidget(self.inp)
        # row 200: pasting a token used to leave the page empty until Decode was pressed.
        # A complete token (three dot-separated parts) decodes as soon as it lands.
        self.inp.textChanged.connect(self._auto_decode)
        row = QHBoxLayout()
        self.btn = QPushButton("Decode | فك الترميز")
        self.btn.clicked.connect(lambda: self.run())
        row.addWidget(self.btn)
        self.secret = QLineEdit()
        self.secret.setEchoMode(QLineEdit.Password)
        self.secret.setPlaceholderText("HMAC secret (optional) | السر (اختياري)")
        row.addWidget(self.secret, 1)
        self.claims = QPlainTextEdit()
        self.claims.setMaximumHeight(70)
        self.claims.setPlaceholderText('claims as JSON, e.g. {"sub": "zeyad"} | الحمولة كـ JSON')
        lay.addWidget(self.claims)
        self.pubkey = QPlainTextEdit()
        self.pubkey.setMaximumHeight(64)
        self.pubkey.setPlaceholderText("المفتاح العام (RS/ES) — PEM | public key for RS/ES, PEM")
        lay.addWidget(self.pubkey)
        self.jwkbtn = QPushButton("JWK | مفتاح JWK")
        self.jwkbtn.clicked.connect(lambda: self.export_jwk())
        row.addWidget(self.jwkbtn)
        self.genbtn = QPushButton("Generate | توليد")
        self.genbtn.clicked.connect(lambda: self.generate())
        row.addWidget(self.genbtn)
        self.vbtn = QPushButton("Verify | تحقّق")
        self.vbtn.clicked.connect(lambda: self.verify())
        row.addWidget(self.vbtn)
        lay.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        self.head = QPlainTextEdit(); self.head.setReadOnly(True)
        self.head.setPlaceholderText("الهيدر بيظهر هنا | the header appears here")
        self.body = QPlainTextEdit(); self.body.setReadOnly(True)
        self.body.setPlaceholderText("الحمولة بتظهر هنا | the payload appears here")
        split.addWidget(self.head); split.addWidget(self.body)
        lay.addWidget(split, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self._say("Paste a token and press Decode. Nothing here leaves this machine. | "
                  "الصق التوكن واضغط فك التشفير. لا يخرج أي شيء من هذا الجهاز.")

    def _auto_decode(self):
        """Decode on paste: a token that is whole is decoded without a second click."""
        text = self.inp.toPlainText().strip()
        if text.count(".") != 2 or any(ch.isspace() for ch in text):
            return
        if len(text) < 20:
            return
        self.run()

    def _say(self, pair):
        set_textT(self.status, pair)

    def run(self):
        d = decode(self.inp.toPlainText())
        if not d["ok"]:
            self.head.setPlainText("")
            self.body.setPlainText("")
            self._say(T("could not decode: %s | تعذّر فك التشفير: %s" % (d["error"], d["error"])))
            return
        self.head.setPlainText(json.dumps(d["header"], indent=2, ensure_ascii=False))
        body = json.dumps(d["payload"], indent=2, ensure_ascii=False) if d["payload"] is not None else "(not JSON)"
        extra = []
        for name, raw, when in d["times"]:
            extra.append("%s = %s  (%s)" % (name, raw, when or "not a timestamp"))
        self.body.setPlainText(body + ("\n\n" + "\n".join(extra) if extra else ""))
        pair = "algorithm %s · %s | الخوارزمية %s · %s" % (d["alg"], d["verdict"], d["alg"],
                                                           d.get("verdict_pair", "").split(" | ")[-1])
        self._say(T(pair))

    def export_jwk(self):
        """Show the pasted public key as a JWK, so it can be handed to a verifier elsewhere."""
        pem = self.pubkey.toPlainText().strip()
        if not pem:
            self._say(T("paste a public key first | الصق مفتاحًا عامًا الأول"))
            return
        try:
            jwk = public_key_to_jwk(pem)
        except Exception as e:
            self._say(T("could not export the key: %s | تعذّر تصدير المفتاح: %s" % (e, e)))
            return
        self.claims.setPlainText(json.dumps(jwk, indent=2))
        self._say(T("exported the key as JWK (%s) | تم تصدير المفتاح JWK (%s)"
                    % (jwk.get("kty"), jwk.get("kty"))))

    def generate(self):
        """Sign the claims with the secret and put the token in the box (row 200).

        The panel could read a token and check an HMAC, but it could not make one, so a user who
        wanted to try a claim had to go elsewhere. This is HS256 with the secret that is already
        on the page.
        """
        raw = self.claims.toPlainText().strip() or '{"sub": "zeyad"}'
        try:
            claims = json.loads(raw)
        except Exception as e:
            self._say(T("the claims are not JSON: %s | الحمولة ليست JSON: %s" % (e, e)))
            return
        secret = self.secret.text()
        if not secret:
            self._say(T("type the HMAC secret first | اكتب السر الأول"))
            return
        head = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"},
                                                   separators=(",", ":")).encode()).decode().rstrip("=")
        body = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":"),
                                                   ensure_ascii=False).encode()).decode().rstrip("=")
        signing_input = ("%s.%s" % (head, body)).encode()
        sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing_input,
                                                hashlib.sha256).digest()).decode().rstrip("=")
        token = "%s.%s.%s" % (head, body, sig)
        self.inp.setPlainText(token)
        state, _text = verify_hs(token, secret)
        self._say(T("generated HS256 · signature %s | تم التوليد HS256 · التوقيع %s"
                    % (state, state)))

    def verify(self):
        secret = self.secret.text()
        pem = self.pubkey.toPlainText().strip()
        if not secret and pem:
            state, detail = verify_public(self.inp.toPlainText(), pem)
            if state == "valid":
                self._say(T("signature matches this public key | التوقيع مطابق للمفتاح العام"))
            elif state == "invalid":
                self._say(T("signature does NOT match this public key | التوقيع غير مطابق للمفتاح العام"))
            else:
                self._say(T("could not verify: %s | تعذّر التحقق: %s" % (detail, detail)))
            return
        if not secret:
            self._say(T("type the HMAC secret or paste a public key | اكتب السر أو الصق مفتاحًا عامًا"))
            return
        state, text = verify_hs(self.inp.toPlainText(), secret)
        if state == "valid":
            self._say(T("signature matches this secret | التوقيع مطابق للسر"))
        elif state == "invalid":
            self._say(T("signature does NOT match this secret | التوقيع غير مطابق للسر"))
        elif state == "unsupported":
            alg = (decode(self.inp.toPlainText()).get("alg") or "this algorithm")
            self._say(T("%s is not HMAC - verifying it needs the public key, which this panel does not have | "
                        "%s ليس HMAC - التحقق منه يحتاج المفتاح العام، وهذه اللوحة لا تملكه" % (alg, alg)))
        else:
            self._say(T("could not verify: %s | تعذّر التحقق: %s" % (text, text)))

def verify_public(token, pem_text):
    """("valid"|"invalid"|"unsupported", detail) for RS*/PS*/ES* with a PEM public key.

    HMAC is symmetric: the same secret signs and checks. RS/PS/ES are not, so the panel needed a
    public key before it could say anything about those tokens (row 200). ES signatures in a JWT
    are raw r||s, while cryptography wants DER, so they are re-wrapped before checking.
    """
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec, padding, utils
    except Exception as e:
        return "unsupported", "cryptography is not available: %s" % e
    parts = token.strip().split(".")
    if len(parts) != 3:
        return "unsupported", "not a JWT"
    try:
        head = json.loads(base64.urlsafe_b64decode(parts[0] + "=" * (-len(parts[0]) % 4)))
    except Exception as e:
        return "unsupported", "header is not JSON: %s" % e
    alg = str(head.get("alg") or "").upper()
    try:
        key = serialization.load_pem_public_key(pem_text.encode())
    except Exception as e:
        return "unsupported", "the key did not parse: %s" % e
    signing_input = ("%s.%s" % (parts[0], parts[1])).encode()
    sig = base64.urlsafe_b64decode(parts[2] + "=" * (-len(parts[2]) % 4))
    h = {"256": hashes.SHA256(), "384": hashes.SHA384(), "512": hashes.SHA512()}
    try:
        if alg.startswith("RS") or alg.startswith("PS"):
            bits = alg[2:]
            if bits not in h:
                return "unsupported", "%s is not supported here" % alg
            pad = padding.PSS(mgf=padding.MGF1(h[bits]), salt_length=padding.PSS.AUTO) \
                if alg.startswith("PS") else padding.PKCS1v15()
            key.verify(sig, signing_input, pad, h[bits])
            return "valid", ""
        if alg.startswith("ES"):
            bits = alg[2:]
            if bits not in h:
                return "unsupported", "%s is not supported here" % alg
            size = {"256": 32, "384": 48, "512": 66}[bits]
            if len(sig) != 2 * size:
                return "invalid", "signature length is %d, expected %d" % (len(sig), 2 * size)
            der = utils.encode_dss_signature(int.from_bytes(sig[:size], "big"),
                                             int.from_bytes(sig[size:], "big"))
            key.verify(der, signing_input, ec.ECDSA(h[bits]))
            return "valid", ""
    except InvalidSignature:
        return "invalid", ""
    except Exception as e:
        return "unsupported", "%s: %s" % (type(e).__name__, e)
    return "unsupported", "%s is not an asymmetric algorithm" % (alg or "?")

def public_key_to_jwk(pem_text):
    """The pasted public key as a JWK dict (row 200: the panel could read a key, not export it)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    key = serialization.load_pem_public_key(pem_text.encode())
    if isinstance(key, rsa.RSAPublicKey):
        n = key.public_numbers()
        return {"kty": "RSA", "n": b64url(n.n.to_bytes((n.n.bit_length() + 7) // 8, "big")),
                "e": b64url(n.e.to_bytes((n.e.bit_length() + 7) // 8, "big"))}
    if isinstance(key, ec.EllipticCurvePublicKey):
        num = key.public_numbers()
        size = (num.curve.key_size + 7) // 8
        crv = {256: "P-256", 384: "P-384", 521: "P-521"}.get(num.curve.key_size, "P-256")
        return {"kty": "EC", "crv": crv, "x": b64url(num.x.to_bytes(size, "big")),
                "y": b64url(num.y.to_bytes(size, "big"))}
    raise ValueError("this key type has no JWK form here")


def b64url(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")
