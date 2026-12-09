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
        row = QHBoxLayout()
        self.btn = QPushButton("Decode | فك الترميز")
        self.btn.clicked.connect(lambda: self.run())
        row.addWidget(self.btn)
        self.secret = QLineEdit()
        self.secret.setEchoMode(QLineEdit.Password)
        self.secret.setPlaceholderText("HMAC secret (optional) | السر (اختياري)")
        row.addWidget(self.secret, 1)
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

    def verify(self):
        secret = self.secret.text()
        if not secret:
            self._say(T("type the HMAC secret first | اكتب السر الأول"))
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
