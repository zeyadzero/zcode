"""Row 88: Z Code's remote file layer against a REAL OpenSSH sshd, not a stand-in.

The row was closed on a live measurement that nothing could repeat: the earlier driver used a
paramiko server, and the smokes in test/ stub `ssh` out. This starts the actual
openssh-server 8.9p1 binary (extracted from the deb, since there is no root) as this user on
127.0.0.1 and drives `remotefs` over it: listdir must return real names, sizes and dates,
write_file/read_file must round-trip, and killing the server must surface an honest error.

`sshd -d` handles one connection and exits, so a supervisor thread restarts it; each ssh call
in remotefs opens its own connection.

Needs the extracted package at /tmp/sshd/root (the test fails loudly when it is gone rather
than skipping, because a skipped check proves nothing).
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import remotefs  # noqa: E402

SSHD = "/tmp/sshd/root/usr/sbin/sshd"
SFTP = "/tmp/sshd/root/usr/lib/openssh/sftp-server"

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


if not os.path.exists(SSHD):
    print("FAIL  the extracted openssh package is not at %s - extract the deb first" % SSHD)
    sys.exit(1)

D = tempfile.mkdtemp(prefix="r88-")
for k in ("hostkey", "userkey"):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-f", os.path.join(D, k), "-N", ""], check=True)
AUTH = os.path.join(D, "authorized_keys")
shutil.copyfile(os.path.join(D, "userkey.pub"), AUTH)
os.chmod(AUTH, 0o600)

share = os.path.join(D, "share")
os.makedirs(os.path.join(share, "sub"))
open(os.path.join(share, "alpha.txt"), "w").write("x" * 512)   # ls -lh prints a plain size for 512
open(os.path.join(share, "sub", "beta.txt"), "w").write("y" * 77)

s = socket.socket()
s.bind(("127.0.0.1", 0))
PORT = s.getsockname()[1]
s.close()

CFG = os.path.join(D, "sshd_config")
open(CFG, "w").write("""Port %d
ListenAddress 127.0.0.1
HostKey %s
PidFile %s/sshd.pid
AuthorizedKeysFile %s
PasswordAuthentication no
KbdInteractiveAuthentication no
UsePAM no
PermitRootLogin no
StrictModes no
Subsystem sftp %s
LogLevel ERROR
""" % (PORT, os.path.join(D, "hostkey"), D, AUTH, SFTP))

stop = threading.Event()


def supervise():
    """sshd -d serves one connection and exits; keep a listener up for every ssh call."""
    while not stop.is_set():
        try:
            p = subprocess.Popen([SSHD, "-d", "-f", CFG, "-E", os.path.join(D, "sshd.log")],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return
        while p.poll() is None and not stop.is_set():
            time.sleep(0.05)
        if stop.is_set():
            try:
                p.kill()
            except OSError:
                pass


th = threading.Thread(target=supervise, daemon=True)
th.start()
time.sleep(0.6)

user = os.environ.get("USER") or "sandbox"
target = remotefs.Target("ssh", host="127.0.0.1", user=user, port=str(PORT),
                         key=os.path.join(D, "userkey"))


def attempt(fn, tries=4):
    last = None
    for _ in range(tries):
        try:
            return fn()
        except Exception as e:          # a restart window looks like "connection refused"
            last = e
            time.sleep(0.25)
    raise last


try:
    rows = attempt(lambda: remotefs.listdir(target, share))
    names = {r[0]: r for r in rows}
    check("listdir over real sshd sees the files (%s)" % sorted(names), {"alpha.txt", "sub"} <= set(names))
    if "alpha.txt" in names:
        _n, is_dir, size, mtime = names["alpha.txt"]
        check("the size is the real size (512)", "512" in str(size), size)
        check("the date is the real date (%s)" % mtime, bool(str(mtime).strip()) and str(mtime)[:2] == "20", mtime)
        check("a file is not reported as a directory", is_dir is False, is_dir)
    if "sub" in names:
        check("a directory is reported as one", names["sub"][1] is True, names["sub"])

    far = os.path.join(share, "round.txt")
    attempt(lambda: remotefs.write_file(target, far, "hello-from-z-code\n"))
    back = attempt(lambda: remotefs.read_file(target, far))
    text = back.decode() if isinstance(back, (bytes, bytearray)) else str(back)
    check("write_file then read_file round-trips", text.strip() == "hello-from-z-code", back)
    check("the file really exists on disk", os.path.exists(far))

    attempt(lambda: remotefs.make_dir(target, os.path.join(share, "made")))
    check("make_dir created a real directory", os.path.isdir(os.path.join(share, "made")))

    attempt(lambda: remotefs.remove_path(target, far))
    check("remove_path deleted a real file", not os.path.exists(far))
finally:
    stop.set()
    time.sleep(0.2)

# with the server gone the layer must say so instead of pretending
try:
    remotefs.listdir(target, share)
    check("a dead server raises instead of returning nothing", False, "no exception")
except Exception as e:
    check("a dead server raises an honest error (%s)" % str(e)[:60], "refused" in str(e).lower() or "connect" in str(e).lower())

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
