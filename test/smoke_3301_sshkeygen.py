#!/usr/bin/env python3
"""3.30.1: SSH workbench key generation - dialog validation + real ssh-keygen end to end."""
import os, sys, tempfile, time, stat, shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication
from zcode import panels
from zcode.panels import SSHPanel, SSHKeyGenDialog

app = QApplication([])
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# dialog validation
d = SSHKeyGenDialog()
d.k_path.setText("")
d._accept()
check("empty path rejected", d.result is None)
d.k_path.setText(os.path.join(_TMP, "id_ed25519"))
d.k_pass.setText("a"); d.k_pass2.setText("b")
d._accept()
check("mismatched passphrases rejected", d.result is None)
d.k_pass.setText("s3cret"); d.k_pass2.setText("s3cret")
d._accept()
check("valid dialog returns tuple", d.result is not None and d.result[1] == "ed25519"
      and d.result[0].endswith("id_ed25519") and d.result[4] == "s3cret")
check("passphrase fields cleared after accept", not d.k_pass.text() and not d.k_pass2.text())

d2 = SSHKeyGenDialog()
d2.k_type.setCurrentText("rsa")
check("bits enabled for rsa, default path renamed",
      d2.k_bits.isEnabled() and d2.k_path.text().endswith("id_rsa"))

# end-to-end real generation through the panel (no passphrase)
p = SSHPanel()
keypath = os.path.join(_TMP, "keys", "id_ed25519")
os.makedirs(os.path.dirname(keypath), exist_ok=True)


class FakeDialog:
    def __init__(self, _parent):
        self.result = (keypath, "ed25519", 0, "test@z-code", "")

    def exec_(self):
        return True


panels.SSHKeyGenDialog = FakeDialog
if shutil.which("ssh-keygen"):
    p._gen_key()
    t0 = time.time()
    while time.time() - t0 < 15 and p.f_key.text() != keypath:
        app.processEvents()
        time.sleep(0.05)
    check("key pair generated", os.path.exists(keypath) and os.path.exists(keypath + ".pub"))
    check("private key chmod 600", stat.S_IMODE(os.stat(keypath).st_mode) == 0o600)
    check("form key field filled", p.f_key.text() == keypath)
else:
    print("SKIP real keygen (no ssh-keygen)")

print("TOTAL PASS" if not fails else "FAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
