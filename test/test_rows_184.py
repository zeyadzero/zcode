"""Row 184 -- the Remote tab is one card per machine, not a list plus a form.

Zeyad's words: «والتاب بتاعة الريموت اعملي الكارت لكل جهاز». This builds the panel over a
real settings file with three saved machines and reads what the user sees: one bordered card
per machine, each with a bold name, protocol and host:port on one line, the user, a state in
plain words, and its own Connect button inside the card.

Run: xvfb-run -a python3 test/test_rows_184.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

app = QApplication([])
from zcode import remotedesktop as R  # noqa: E402
from zcode import i18n  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


home = tempfile.mkdtemp(prefix="r184-")
cfg = os.path.join(home, "remote.json")
json.dump([
    {"name": "shop-api", "protocol": "ssh", "host": "10.0.0.5", "port": 22, "user": "zeyad"},
    {"name": "db-1", "protocol": "sftp", "host": "10.0.0.9", "port": 2222, "user": "root"},
    {"name": "home", "protocol": "ssh", "host": "192.168.1.20", "port": 22, "user": "zeyad"},
], open(cfg, "w"))

i18n._CURRENT = "ar"
p = R.RemotePanel(cfg_path=cfg, which=lambda _n: None)
p.resize(1100, 700)
p.show()
app.processEvents()

cards = getattr(p, "_cards", [])
print("   cards: %d" % len(cards))
check("184 one card per saved machine", len(cards), 3)

for card, prof in cards:
    tag = prof["name"]
    labels = card.findChildren(QLabel)
    texts = [l.text() for l in labels]
    bold = [l for l in labels if l.font().bold()]
    check("184 %s: the name is on the card" % tag, prof["name"] in texts, True)
    check("184 %s: and it is bold" % tag, len(bold) >= 1 and bold[0].text() == prof["name"], True)
    # the target label elides to fit one line, so the full string is what the card holds
    full = getattr(getattr(card, "target", None), "_full", "")
    check("184 %s: protocol and host:port on the card" % tag,
          prof["protocol"].upper() in full and prof["host"] in full and str(prof["port"]) in full, True)
    check("184 %s: the user is on the card" % tag, any(prof["user"] in t for t in texts), True)
    btns = [b for b in card.findChildren(QPushButton) if "اتصل" in b.text() or "Connect" in b.text()]
    check("184 %s: its own Connect button is inside the card" % tag, len(btns), 1)
    check("184 %s: the card is a bordered frame" % tag, card.frameShape() != R.QFrame.NoFrame, True)
    check("184 %s: the card has a state in words" % tag, len(getattr(card, "state", QLabel()).text()) > 0, True)

print("   state of the first card: %s" % (cards[0][0].state.text() if hasattr(cards[0][0], "state") else "?"))
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
