#!/usr/bin/env python3
"""ZMODEM engine test for zterminal, no external packages and no lrzsz.

Four checks, all real:

  1. roundtrip - a 3 KB binary file goes through the engine over a socket and
     the bytes that land on disk must be identical to the source.
  2. corrupt   - the same transfer with one bit flipped in a block CRC. The
     receiver must refuse it and leave nothing behind. If this check ever
     passes silently, the CRC is not doing its job.
  3. pty       - 20000 bytes through a real pty with the peer as the sender.
     This is the check that caught the seq 0x18 escape bug.
  4. pty send  - the same 20000 bytes the other way, the app as the sender.

Run:  python3 test/zmodem_test.py        (exit 0 green, 1 red)
"""

import os
import socket
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile
import time
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import zmodem  # noqa: E402


def _pairs():
    a, b = socket.socketpair()
    return a, b


def roundtrip(corrupt=False):
    tmp = tempfile.mkdtemp(prefix="zt-zmodem-")
    src = os.path.join(tmp, "payload.bin")
    data = bytes(range(256)) * 12            # 3072 bytes, every byte value
    with open(src, "wb") as f:
        f.write(data)

    rx, tx = _pairs()
    out_dir = os.path.join(tmp, "in")
    os.makedirs(out_dir)
    result = {}

    def run_receiver():
        rf = os.fdopen(os.dup(rx.fileno()), "rb", 0)
        wf = os.fdopen(os.dup(rx.fileno()), "wb", 0)
        try:
            result["path"] = zmodem.receive(rf, wf, out_dir, timeout=15)
        except Exception as exc:                       # noqa: BLE001
            result["error"] = exc
        finally:
            rx.close()

    thread = threading.Thread(target=run_receiver)
    thread.start()
    rf = os.fdopen(os.dup(tx.fileno()), "rb", 0)
    wf = os.fdopen(os.dup(tx.fileno()), "wb", 0)
    send_error = None
    try:
        zmodem.send(rf, wf, src, timeout=15, corrupt=corrupt)
    except Exception as exc:                           # noqa: BLE001
        send_error = exc
    finally:
        tx.close()
    thread.join(20)
    return data, out_dir, result, send_error


def pty_roundtrip():
    """The real path: the peer runs on the far side of a pty, exactly like a
    program inside a terminal tab. This is the check that caught the seq 0x18
    escape bug - a socket never escaped the sequence byte."""
    import pty
    import subprocess
    tmp = tempfile.mkdtemp(prefix="zt-zmodem-pty-")
    src = os.path.join(tmp, "big.bin")
    data = bytes((i * 37 + 11) % 256 for i in range(20000))
    with open(src, "wb") as f:
        f.write(data)
    out_dir = os.path.join(tmp, "in")
    os.makedirs(out_dir)
    master, slave = pty.openpty()
    # the app puts the tty in raw mode for the transfer, so the test must too:
    # without it the line discipline rewrites bytes and nothing matches
    import tty as _tty
    _tty.setraw(master)
    peer = subprocess.Popen([sys.executable, os.path.join(HERE, "zmodem_peer.py"),
                             "send", src], stdin=slave, stdout=slave,
                            stderr=slave, close_fds=True)
    os.close(slave)

    class _R(object):
        # fileno() matters: the engine selects on the fd and does its own
        # timed os.read. Without it a plain read() on the master blocks
        # forever once the peer stops writing, which is what hung this test.
        def fileno(self):
            return master

        def read(self, n=4096):
            return os.read(master, 4096)

    class _W(object):
        def fileno(self):
            return master

        def write(self, chunk):
            while chunk:
                chunk = chunk[os.write(master, chunk):]

        def flush(self):
            pass

    err = None
    path = None
    try:
        path = zmodem.receive(_R(), _W(), out_dir, timeout=30)
    except Exception as exc:                            # noqa: BLE001
        err = exc
    finally:
        try:
            peer.wait(5)
        except Exception:
            peer.kill()
        os.close(master)
    ok = bool(path) and open(path, "rb").read() == data
    return ok, (err or ("" if ok else "bytes differ"))


def pty_send_roundtrip():
    """The other direction: the app is the sender and the peer is rz.

    The engine speaks first with ZRQINIT, exactly as it does from the app menu,
    and the peer on the far side of a real pty writes the bytes to disk.
    """
    import pty
    import subprocess
    tmp = tempfile.mkdtemp(prefix="zt-zmodem-send-")
    src = os.path.join(tmp, "out.bin")
    data = bytes((i * 91 + 7) % 256 for i in range(20000))
    with open(src, "wb") as f:
        f.write(data)
    out_dir = os.path.join(tmp, "recv")
    os.makedirs(out_dir)
    master, slave = pty.openpty()
    import tty as _tty
    _tty.setraw(master)
    peer = subprocess.Popen([sys.executable, os.path.join(HERE, "zmodem_peer.py"),
                             "recv", out_dir], stdin=slave, stdout=slave,
                            stderr=slave, close_fds=True)
    os.close(slave)

    class _R(object):
        # fileno() matters: the engine selects on the fd and does its own
        # timed os.read. Without it a plain read() on the master blocks
        # forever once the peer stops writing, which is what hung this test.
        def fileno(self):
            return master

        def read(self, n=4096):
            return os.read(master, 4096)

    class _W(object):
        def fileno(self):
            return master

        def write(self, chunk):
            while chunk:
                chunk = chunk[os.write(master, chunk):]

        def flush(self):
            pass

    time.sleep(0.4)      # let the peer put its tty in raw mode first
    err = None
    try:
        zmodem.send(_R(), _W(), src, timeout=8)
    except Exception as exc:                            # noqa: BLE001
        err = exc
    finally:
        try:
            peer.wait(5)
        except Exception:
            peer.kill()
        os.close(master)
    files = [n for n in os.listdir(out_dir) if not n.endswith(".part")]
    ok = bool(files) and open(os.path.join(out_dir, files[0]), "rb").read() == data
    return ok, (err or ("" if ok else "peer wrote %r" % (files,)))


def main():
    red = 0
    checks = 0
    data, out_dir, result, send_error = roundtrip()
    got = result.get("path")
    checks += 1
    ok = bool(got) and open(got, "rb").read() == data
    if not ok:
        red += 1
        print("FAIL roundtrip: %r send=%r got=%r"
              % (result.get("error"), send_error, got))
    else:
        print("PASS roundtrip: %d bytes identical, saved as %s"
              % (len(data), os.path.basename(got)))

    data, out_dir, result, send_error = roundtrip(corrupt=True)
    checks += 1
    files = [n for n in os.listdir(out_dir) if not n.endswith(".part")]
    refused = "error" in result and not files
    if refused:
        print("PASS corrupt block refused: %s" % (result["error"],))
    else:
        red += 1
        print("FAIL corrupt block was accepted: files=%r error=%r"
              % (files, result.get("error")))

    checks += 1
    ok, detail = pty_roundtrip()
    if ok:
        print("PASS pty roundtrip: 20000 bytes identical through a real pty")
    else:
        red += 1
        print("FAIL pty roundtrip: %r" % (detail,))

    checks += 1
    ok, detail = pty_send_roundtrip()
    if ok:
        print("PASS pty send: 20000 bytes identical, app is the sender")
    else:
        red += 1
        print("FAIL pty send: %r" % (detail,))

    return _gate.finish("zmodem_test", checks, red)


if __name__ == "__main__":
    sys.exit(main())
