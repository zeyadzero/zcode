"""Row 26: the whole remote round trip against a real SSH server.

The app's own zcode.remotefs drives a real paramiko server through the stock
OpenSSH client: key auth and password auth, browse, open, new, upload,
download byte-exact, rename, delete, save-back, the sudo toggle, and the
interactive shell the terminal tab opens.

    python3 test/audit_i_ssh.py
    SSH_MUTATION=bytes|rename|shell  python3 test/audit_i_ssh.py   (red proofs)
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = tempfile.mkdtemp(prefix="zc_ssh_home_")
os.environ["HOME"] = HOME                      # no default keys leak into the client
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
sys.path.insert(0, HERE)

from zcode import remotefs                      # noqa: E402
from ssh_fixture import PW, USER, start, stop   # noqa: E402

PORT, ROOT, CLIENT_KEY = start(sudo="ok")
PORT_NO_SUDO, ROOT2, _ = start(sudo="password")
print("servers on 127.0.0.1:%d (sudo works) and :%d (sudo wants a password)" % (PORT, PORT_NO_SUDO))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def tgt(**kw):
    base = dict(host="127.0.0.1", user=USER, port=str(PORT), key=CLIENT_KEY)
    base.update(kw)
    return remotefs.Target("ssh", **base)


MUT = os.environ.get("SSH_MUTATION", "")
if MUT == "bytes":
    _wb = remotefs.write_bytes
    remotefs.write_bytes = lambda t, p, d: _wb(t, p, d.replace(b"\x00", b"?"))
elif MUT == "rename":
    remotefs.rename_path = lambda t, o, nw: None
elif MUT == "shell":
    remotefs.Target.shell_argv = lambda self: ["true"]
if MUT:
    print("MUTATION %s injected" % MUT)


def step(what, fn):
    try:
        return fn()
    except Exception as ex:
        ck(False, what, "%s: %s" % (type(ex).__name__, str(ex)[:120]))
        return None


T = tgt()

# 1. key auth, a command with its output
out = step("a key connection runs a command and the output comes back",
           lambda: remotefs.run(tgt(), "echo from-the-server").decode().strip())
if out is not None:
    ck(out == "from-the-server", "a key connection runs a command and the output comes back", repr(out)[:60])

# 2. password auth through the app's askpass
out = step("a password connection runs a command",
           lambda: remotefs.run(tgt(key="", password=PW), "echo pw-ok").decode().strip())
if out is not None:
    ck(out == "pw-ok", "a password connection runs a command", repr(out)[:60])

# 3. a wrong password is refused, not silently accepted
def pw_bad():
    try:
        remotefs.run(tgt(key="", password="wrong-" + PW), "echo x")
        return "no error"
    except Exception:
        return "refused"
r = step("a wrong password is refused", pw_bad)
if r is not None:
    ck(r == "refused", "a wrong password is refused, not silently accepted", r)

# 4. browse: a real listing with sizes and dates, dirs first
def browse():
    remotefs.make_dir(T, os.path.join(ROOT, "adir"))
    remotefs.write_file(T, os.path.join(ROOT, "bfile.txt"), "hello\n")
    return remotefs.listdir(T, ROOT)
rows = step("browse: the remote listing parses", browse)
if rows:
    names = [r[0] for r in rows]
    ck(names[0] == "adir", "browse: directories come first", repr(names[:4]))
    row = [r for r in rows if r[0] == "bfile.txt"]
    ok = bool(row) and row[0][2] == "6" and len(row[0][3]) >= 10
    ck(ok, "browse: a file row carries its size and its date", repr(row[0]) if row else "missing")

# 5. new file + open it
def new_and_open():
    p = os.path.join(ROOT, "new.txt")
    remotefs.write_file(T, p, "line one\nline two\n")
    return remotefs.read_file(T, p)
txt = step("new file then open it", new_and_open)
if txt is not None:
    ck(txt == "line one\nline two\n", "new file then open it, the text comes back whole", repr(txt)[:50])

# 6. save-back: edit and write over the same path
def save_back():
    p = os.path.join(ROOT, "new.txt")
    before = remotefs.read_file(T, p)
    remotefs.write_file(T, p, before.replace("one", "1") + "line three\n")
    return remotefs.read_file(T, p)
txt = step("save-back writes over the same path", save_back)
if txt is not None:
    ck(txt == "line 1\nline two\nline three\n", "save-back writes over the same path", repr(txt)[:60])

# 7. upload and download byte-exact
BLOB = os.urandom(300_000) + b"\x00\x01\x02" * 1000


def up_down():
    up = os.path.join(ROOT, "blob.bin")
    remotefs.write_bytes(T, up, BLOB)
    remote_sha = remotefs.run(T, "sha256sum -- %s | cut -d' ' -f1" % up).decode().strip()
    back = remotefs.read_bytes(T, up)
    return hashlib.sha256(BLOB).hexdigest(), remote_sha, hashlib.sha256(back).hexdigest(), len(back)
res = step("upload and download a 302 KB binary", up_down)
if res:
    want, on_server, got, blen = res
    ck(on_server == want, "upload: the bytes on the server match the file",
       "sha %s vs %s" % (on_server[:12], want[:12]))
    ck(got == want, "download: the bytes that come back match",
       "sha %s vs %s, bytes %d vs %d" % (got[:12], want[:12], blen, len(BLOB)))

# 8. a binary is refused as text, not shown as mojibake
def bin_as_text():
    try:
        remotefs.read_file(T, os.path.join(ROOT, "blob.bin"))
        return "shown"
    except remotefs.RemoteError as ex:
        return str(ex)
r = step("a binary opened as text is refused", bin_as_text)
if r is not None:
    ck(r == "binary file", "a binary opened as text is refused with a plain reason", repr(r)[:60])

# 9. rename
def rename():
    old = os.path.join(ROOT, "new.txt")
    new = os.path.join(ROOT, "renamed.txt")
    remotefs.rename_path(T, old, new)
    return remotefs.exists(T, old), remotefs.exists(T, new), remotefs.read_file(T, new)
res = step("rename moves the file", rename)
if res:
    old_there, new_there, body = res
    ck((not old_there) and new_there and body.startswith("line 1"),
       "rename: the old path is gone and the new one has the content",
       "old=%s new=%s" % (old_there, new_there))

# 10. delete
def delete():
    p = os.path.join(ROOT, "renamed.txt")
    remotefs.remove_path(T, p)
    return remotefs.exists(T, p)
gone = step("delete removes the file", delete)
if gone is not None:
    ck(gone is False, "delete: the file is gone afterwards", "exists=%s" % gone)

# 11. start dir
sd = step("the start directory is the remote HOME", lambda: remotefs.start_dir(T))
if sd:
    ck(sd[0] == ROOT and sd[1] is True, "the start directory is the remote HOME and it is writable", repr(sd))

# 12. the sudo toggle, both ways
def sudo_ok():
    mark = os.path.join(ROOT, ".sudo_used")
    if os.path.exists(mark):
        os.unlink(mark)
    m1 = T.mode()
    remotefs.run(T, "true")                    # not elevated: sudo must not run
    plain_mark = os.path.exists(mark)
    why = remotefs.sudo_check(T)               # elevated: sudo must run
    sudo_mark = os.path.exists(mark)
    T.elevated = True
    out = remotefs.run(T, "id -un").decode().strip()
    m2 = T.mode()
    T.elevated = False
    return m1, why, plain_mark, sudo_mark, out, m2
res = step("the sudo toggle elevates", sudo_ok)
if res:
    m1, why, plain_mark, sudo_mark, out, m2 = res
    ck(why == "" and m1 == USER and m2 == "sudo",
       "the sudo toggle: mode reads the plain user, then sudo", "%s -> %s, sudo_check=%r" % (m1, m2, why))
    ck((not plain_mark) and sudo_mark,
       "an elevated command really goes through sudo, a plain one does not",
       "sudo used: plain=%s elevated=%s" % (plain_mark, sudo_mark))

r = step("sudo that wants a password is reported",
         lambda: remotefs.sudo_check(tgt(port=str(PORT_NO_SUDO))))
if r is not None:
    ck("password" in r.lower(), "sudo that wants a password is reported in plain words", repr(r)[:80])

# 13. the interactive shell the terminal tab opens
def shell():
    argv = T.shell_argv()
    p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT)
    p.stdin.write(b"echo SHELL_OK\n")
    p.stdin.flush()
    seen = b""
    deadline = time.time() + 15
    while time.time() < deadline and b"SHELL_OK" not in seen:   # read until the marker lands
        ch = p.stdout.read(1)
        if not ch:
            break
        seen += ch
    try:
        p.stdin.write(b"exit\n")
        p.stdin.flush()
        p.stdin.close()
    except Exception:
        pass
    p.wait(timeout=15)
    return argv, seen.decode("utf-8", "replace")
res = step("the terminal tab's shell works", shell)
if res:
    argv, out = res
    ck("SHELL_OK" in out, "the terminal tab's shell runs a command on the server", repr(out[-60:]))

# 14. the container kinds say plainly that the client is missing
def kinds():
    said = []
    for k in ("docker", "podman", "k8s"):
        try:
            remotefs.list_targets(k)
            said.append("%s: listed" % k)
        except remotefs.RemoteError as ex:
            said.append("%s: %s" % (k, ex))
    return said
r = step("the container kinds answer", kinds)
if r:
    ok = all("is not installed on this machine" in s for s in r)
    ck(ok, "docker/podman/k8s say the client is not installed instead of failing silently",
       "; ".join(r)[:150])

stop()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
