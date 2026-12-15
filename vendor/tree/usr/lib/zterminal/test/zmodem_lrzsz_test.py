#!/usr/bin/env python3
"""ZMODEM against the real lrzsz programs (lsz / lrz), through a real pty.

zmodem_test.py proves the engine against itself. This one puts the original
`sx`/`rx` code on the far side of the pty: the peer is lsz when the app
receives, and lrz when the app sends. The comparison is a sha256 of the bytes
on both ends, not a size.

An SSH tab in zterminal is a pty running ssh, so this is the same transport
the app uses for a transfer inside a remote session.

usage: zmodem_lrzsz_test.py [dir-with-lsz-and-lrz]
exit 0 = both directions identical, 1 = at least one failed.
"""
import hashlib
import os
import pty
import subprocess
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile
import termios
import tty

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import zmodem  # noqa: E402

BIN = sys.argv[1] if len(sys.argv) > 1 else "/tmp/lrzsz/lrzsz-0.12.20/src"
LSZ = os.path.join(BIN, "lsz")
LRZ = os.path.join(BIN, "lrz")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()



def hard_raw(fd):
    """ZMODEM refuses any echo or CR/LF translation on the wire, and a plain
    tty.setraw leaves parts of it on some kernels: the header CRC then fails
    on the first block."""
    tty.setraw(fd)
    a = termios.tcgetattr(fd)
    a[3] &= ~(termios.ECHO | termios.ICANON | termios.ISIG | termios.IEXTEN)
    a[1] &= ~(termios.OPOST | termios.ONLCR | termios.OCRNL)
    a[0] &= ~(termios.ICRNL | termios.INLCR | termios.IGNCR | termios.IXON)
    termios.tcsetattr(fd, termios.TCSANOW, a)


class _R(object):
    def __init__(self, fd):
        self.fd = fd

    def fileno(self):
        return self.fd

    def read(self, n=4096):
        return os.read(self.fd, 4096)


class _W(object):
    def __init__(self, fd):
        self.fd = fd

    def fileno(self):
        return self.fd

    def write(self, chunk):
        while chunk:
            chunk = chunk[os.write(self.fd, chunk):]

    def flush(self):
        pass


def receive_from_lsz():
    tmp = tempfile.mkdtemp(prefix="zt-lsz-")
    src = os.path.join(tmp, "payload.bin")
    data = bytes((i * 53 + 7) % 256 for i in range(20000))
    with open(src, "wb") as f:
        f.write(data)
    out_dir = os.path.join(tmp, "in")
    os.makedirs(out_dir)
    master, slave = pty.openpty()
    hard_raw(master)
    hard_raw(slave)
    peer = subprocess.Popen([LSZ, "--binary", src], stdin=slave, stdout=slave,
                            stderr=slave, close_fds=True)
    os.close(slave)
    err = None
    path = None
    try:
        path = zmodem.receive(_R(master), _W(master), out_dir, timeout=40)
    except Exception as exc:                            # noqa: BLE001
        err = exc
    finally:
        try:
            peer.wait(5)
        except Exception:
            peer.kill()
        os.close(master)
    if not path:
        return False, err or "nothing received"
    same = sha(path) == sha(src)
    return same, (err or ("" if same else "sha256 differs"))


def send_to_lrz():
    tmp = tempfile.mkdtemp(prefix="zt-lrz-")
    src = os.path.join(tmp, "outgoing.bin")
    data = bytes((i * 91 + 3) % 256 for i in range(20000))
    with open(src, "wb") as f:
        f.write(data)
    dest = os.path.join(tmp, "recv")
    os.makedirs(dest)
    master, slave = pty.openpty()
    hard_raw(master)
    hard_raw(slave)
    # lrz 0.12.20 has no --directory option: it writes into its own cwd
    peer = subprocess.Popen([LRZ, "--binary", "-y"],
                            cwd=dest, stdin=slave, stdout=slave, stderr=slave,
                            close_fds=True)
    os.close(slave)
    err = None
    try:
        zmodem.send(_R(master), _W(master), src, timeout=40)
    except Exception as exc:                            # noqa: BLE001
        err = exc
    finally:
        try:
            peer.wait(10)
        except Exception:
            peer.kill()
        os.close(master)
    got = os.path.join(dest, os.path.basename(src))
    if not os.path.exists(got):
        return False, err or "lrz wrote nothing"
    same = sha(got) == sha(src)
    return same, (err or ("" if same else "sha256 differs"))


def main():
    for path in (LSZ, LRZ):
        if not os.access(path, os.X_OK):
            # 2026-12-14: a skip is neither a pass nor a failure. This used to
            # return 1, so a machine without lrzsz read as red - and a red that
            # means "could not measure" is the same lie as a green that never
            # measured. It now exits 0 and says SKIP on its own line; the suite
            # counts SKIP apart from pass and fail.
            print("SKIP: %s is not executable - lrzsz is not built in this "
                  "rootfs, so the zmodem transfer was not measured" % path)
            print("SKIP zmodem_lrzsz_test")
            return 0
    ok, detail = receive_from_lsz()
    print("%s receive from lsz: %s" % ("PASS" if ok else "FAIL", detail or "sha256 identical"))
    ok2, detail2 = send_to_lrz()
    print("%s send to lrz: %s" % ("PASS" if ok2 else "FAIL", detail2 or "sha256 identical"))
    return _gate.finish("zmodem_lrzsz_test", 2, 2 - sum((ok, ok2)))
    return 0 if (ok and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
