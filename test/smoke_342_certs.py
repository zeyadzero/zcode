"""smoke_342: Certbot page, openssl tools, WireGuard keys/config."""
import os, sys, tempfile, shutil, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

FAILS = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)

from zcode.certpanel import openssl_modulus_hash, wg_keypair

have_ossl = shutil.which("openssl") is not None
if have_ossl:
    tmp0 = tempfile.mkdtemp()
    key = os.path.join(tmp0, "a.key")
    crt = os.path.join(tmp0, "a.crt")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", key, "-out", crt, "-days", "30", "-nodes",
                    "-subj", "/CN=t.local"], capture_output=True, timeout=30)
    hc = openssl_modulus_hash("cert", crt)
    hk = openssl_modulus_hash("key", key)
    check("match: real cert+key match", hc and hk and hc == hk)
    key2 = os.path.join(tmp0, "b.key")
    subprocess.run(["openssl", "genrsa", "-out", key2, "2048"],
                   capture_output=True, timeout=30)
    check("match: different key differs",
          openssl_modulus_hash("key", key2) != hc)
    check("match: garbage -> None", openssl_modulus_hash("cert", key) is None)
else:
    check("match: real cert+key match (skipped)", True)
    check("match: different key differs (skipped)", True)
    check("match: garbage -> None (skipped)", True)

kp = wg_keypair()
if shutil.which("wg"):
    check("wg: keypair generated", kp is not None and len(kp[0]) == 44
          and len(kp[1]) == 44 and kp[0] != kp[1])
else:
    check("wg: keypair generated (no wg tool, honest None)", kp is None)

# GUI
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["HOME"] = tmp
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, ".config")
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode.cryptopanel import CryptoPanel

terms = []
cp = CryptoPanel(run_in_terminal=lambda c: terms.append(c))
titles = [cp.tabs.tabText(i) for i in range(cp.tabs.count())]
check("crypto: 6 sub-tabs", titles == ["JWT", "SSH Keys | مفاتيح",
      "Certificates | شهادات", "Certbot", "OpenSSL", "WireGuard"])

# certbot arg building (dry-run, no execution)
cb = cp.certbot
cb.domain.setText("example.org")
cb.email.setText("a@example.org")
captured = []
cb._run = lambda args, confirm=False: captured.append((args, confirm))
cb._issue()
args, confirm = captured[0]
check("certbot: dry-run args", "--dry-run" in args and "certonly" in args
      and "-d" in args and "example.org" in args)
check("certbot: dry-run no confirm", confirm is False)
cb.dry.setChecked(False)
cb._issue()
check("certbot: real run asks confirm", captured[1][1] is True
      and "--dry-run" not in captured[1][0])
cb.domain.setText("nodot")
cb._issue()
check("certbot: bad domain refused", len(captured) == 2)

# openssl page
osl = cp.openssl
osl.cn.setText("test.local")
osl.days.setText("90")
osl.workdir.setText(tmp0 if have_ossl else tmp)
# refuse-overwrite path: files a.crt exist only if openssl ran; use cn "a"
osl.cn.setText("a" if have_ossl else "test.local")
if have_ossl:
    osl._selfsigned()
    check("openssl: refuses existing files",
          "refused" in osl.out.toPlainText())

# wireguard page
wgp = cp.wireguard
if kp:
    wgp._gen()
    check("wg page: pubkey shown", "public key" in wgp.status.text())
    wgp.mode.setCurrentText("server")
    wgp.peer.setText("PEERPUBKEY=")
    wgp._build()
    conf = wgp.out.toPlainText()
    check("wg conf: server", "ListenPort = 51820" in conf
          and "PrivateKey = " in conf and "PublicKey = PEERPUBKEY=" in conf)
    wgp.mode.setCurrentText("client")
    wgp._build()
    check("wg conf: client", "Endpoint = SERVER_IP:51820"
          in wgp.out.toPlainText())
else:
    wgp._gen()
    check("wg page: honest without tool", "not available" in wgp.status.text())
    wgp._build()
    check("wg conf: needs keypair", "first" in wgp.status.text())

shutil.rmtree(tmp, ignore_errors=True)
if have_ossl:
    shutil.rmtree(tmp0, ignore_errors=True)
print("TOTAL FAILS: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
