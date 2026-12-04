#!/usr/bin/env python3
"""3.24.6 Crypto tab UI: JWT studio flows, SSH key list/gen wiring, cert summary."""
import os, sys, json, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication([])

from zcode.cryptopanel import CryptoPanel
from zcode import jwtlib

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


p = CryptoPanel()
check("six sub-tabs", p.tabs.count() == 6)

j = p.jwt
# HS256 sign -> token filled -> decode -> verify
j.alg.setCurrentText("HS256")
j.key.setPlainText("topsecret")
j.claims.setPlainText('{"sub": "zeyad"}')
j.sign()
tok = j.token.toPlainText().strip()
check("HS sign fills token", tok.count(".") == 2)
h, pay, sig, si = jwtlib.decode(tok)
check("claims roundtrip", pay["sub"] == "zeyad" and h["alg"] == "HS256")
j.verify()
check("verify says valid", "VALID" in j.status.text())

# expiry helper sets exp
j._set_claim("exp", 900)
pay2 = json.loads(j.claims.toPlainText())
check("exp helper", abs(pay2["exp"] - (__import__("time").time() + 900)) < 5)

# decode populates claims and alg
j.decode()
check("decode fills claims", '"sub": "zeyad"' in j.claims.toPlainText())

# bad token rejected
j.token.setPlainText("not.a.token")
j.decode()
check("bad token flagged", "غلط" in j.status.text() or "invalid" in j.status.text())

# wrong key -> INVALID
j.alg.setCurrentText("HS256")
j.key.setPlainText("topsecret")
j.sign()
j.key.setPlainText("wrongsecret")
j.verify()
check("wrong key invalid", "INVALID" in j.status.text())

# SSH tab with a fake key pair
ssh = p.ssh
os.makedirs(ssh.ssh_dir, exist_ok=True)
open(os.path.join(ssh.ssh_dir, "id_demo"), "w").write("fake")
open(os.path.join(ssh.ssh_dir, "id_demo.pub"), "w").write("ssh-ed25519 AAAA demo")
ssh.refresh()
check("key listed", ssh.keys.count() == 1)

# mismatched passphrases blocked
ssh.k_name.setText("id_new")
ssh.k_pass.setText("a")
ssh.k_pass2.setText("b")
ssh.generate()
check("passphrase mismatch blocked", ("متطابقتين" in ssh.out.toPlainText()) or ("do not match" in ssh.out.toPlainText()))

# term_command signal wired for ssh-add
got = []
ssh.term_command.connect(got.append)
ssh.keys.setCurrentRow(0)
ssh.agent_add()
check("ssh-add goes to terminal", got and got[0].startswith("ssh-add "))

# cert summary parser on fabricated openssl output
sample = ("Certificate:\n    Data:\n        Subject: CN = example.com\n"
          "        Issuer: CN = Test CA\nnotBefore=Jan  1 00:00:00 2024 GMT\n"
          "notAfter=Jan  1 00:00:00 2099 GMT\n")
p.certs._show_text(sample, 0)
check("cert summary parsed", "example.com" in p.certs.summary.text()
      and "days left" in p.certs.summary.text())

# EN-mode runtime leak check, exactly as production (guards installed):
# no Arabic anywhere in the crypto panel after the sign/verify flows
import re as _re
from zcode.i18n import install_guards, apply_language
install_guards()
from PyQt5.QtWidgets import QLabel, QAbstractButton, QLineEdit, QPlainTextEdit
p2 = CryptoPanel()
apply_language(p2, "en", app)  # production: language applied at startup
j2 = p2.jwt
j2.key.setPlainText("s3cret")
j2.claims.setPlainText('{"sub": "z"}')
j2.sign()
j2.verify()
_AR = _re.compile(r"[\u0600-\u06FF]")
leaks = []
for wid in p2.findChildren((QLabel, QAbstractButton, QLineEdit, QPlainTextEdit)):
    for kind in ("text", "toPlainText", "placeholderText", "toolTip"):
        fn = getattr(wid, kind, None)
        if fn:
            v = fn()
            if v and _AR.search(v):
                leaks.append((type(wid).__name__, kind, v[:60]))
check("no Arabic leaks in EN mode after runtime flows", leaks == [])

print("TOTAL", "FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
