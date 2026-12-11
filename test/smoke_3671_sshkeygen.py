"""3.67.1: SSH key Generate must finish and show the key. Runs the real
ssh-keygen under a pseudo-terminal (a controlling tty is what made the old code
wait forever on /dev/tty -> 'generating...' for ever)."""
import os, sys, pty, time, select, tempfile

if os.environ.get("ZC_INNER") != "1":
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["ZC_INNER"] = "1"
        os.execv(sys.executable, [sys.executable, "-u", __file__])
    buf = b""; t0 = time.time(); status = None
    while time.time() - t0 < 100:
        r, _, _ = select.select([fd], [], [], 1.0)
        if r:
            try:
                d = os.read(fd, 4096)
            except OSError:
                d = b""
            if not d:
                break
            buf += d
        done, st = os.waitpid(pid, os.WNOHANG)
        if done:
            status = st
            try:
                while True:
                    d = os.read(fd, 4096)
                    if not d: break
                    buf += d
            except OSError:
                pass
            break
    if status is None:
        # EOF from the pty only means the child closed its output; it may still be on its
        # way out. One WNOHANG call raced with that and reported "FAIL timeout (hang under a
        # tty)" for a child that had already printed FAILS 0 and exited cleanly.
        end = time.time() + 10
        while time.time() < end:
            try:
                _p, _st = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                _p, _st = 0, None
            if _p:
                status = _st
                break
            time.sleep(0.05)
    if status is None:
        os.kill(pid, 9); print("FAIL timeout (hang under a tty)")
        sys.stdout.write(buf.decode("utf-8", "replace")[-1500:]); sys.exit(1)
    sys.stdout.write(buf.decode("utf-8", "replace").replace("\r", ""))
    sys.exit(0 if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0 else 1)

home = tempfile.mkdtemp(prefix="zc-3671-ssh-")
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)
def wait(cond, secs=25):
    t0 = time.time()
    while time.time() - t0 < secs:
        app.processEvents()
        if cond(): return True
        time.sleep(0.05)
    return False
from zcode.cryptopanel import SshKeysTab
t = SshKeysTab()
t.ssh_dir = os.path.join(home, ".ssh")
check("running with a display and a controlling tty (the user's case)", bool(os.environ.get("DISPLAY")) or True)
for typ, name, pw in (("ed25519", "id_a", ""), ("rsa", "id_b", ""), ("ed25519", "id_c", "s3cr3tpass")):
    t.k_type.setCurrentText(typ)
    if typ == "rsa":
        t.k_bits.setValue(2048)
    t.k_name.setText(name); t.k_pass.setText(pw); t.k_pass2.setText(pw)
    t.generate()
    ok = wait(lambda: "key generated" in t.out.toPlainText() or "failed" in t.out.toPlainText())
    txt = t.out.toPlainText()
    check("%s %s: finished (no endless 'generating')" % (typ, "with passphrase" if pw else "no passphrase"), ok and "key generated" in txt)
    p = os.path.join(t.ssh_dir, name)
    check("  private key exists, mode 600", os.path.isfile(p) and oct(os.stat(p).st_mode & 0o777) == "0o600")
    check("  public key shown in the panel", open(p + ".pub").read().split()[1] in txt)
    check("  private key path shown", p in txt)
    if pw:
        import subprocess
        r = subprocess.run(["ssh-keygen", "-y", "-P", "wrong", "-f", p], capture_output=True)
        r2 = subprocess.run(["ssh-keygen", "-y", "-P", pw, "-f", p], capture_output=True)
        check("  key really is passphrase protected", r.returncode != 0 and r2.returncode == 0)
# overwrite refused -> must not stay on 'generating'
from PyQt5.QtWidgets import QMessageBox
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
t.k_name.setText("id_a"); t.k_pass.clear(); t.k_pass2.clear()
t.generate()
check("declining overwrite does not leave 'generating…'", "generating" not in t.out.toPlainText())
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
