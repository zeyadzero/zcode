#!/usr/bin/env python3
"""A ZMODEM peer that talks on its own stdin/stdout, for testing zterminal.

Run it inside a zterminal tab:

    python3 /usr/lib/zterminal/test/zmodem_peer.py send /tmp/payload.bin

It writes the ZMODEM frames to the terminal (stdout) and reads the terminal's
answers from stdin, so the terminal's own zmodem engine has a real counterpart
on the same pty. Nothing else is needed: no lrzsz, no network.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import zmodem  # noqa: E402

if os.environ.get("ZT_PEER_DEBUG"):
    import faulthandler
    import signal
    faulthandler.register(signal.SIGUSR1)


def main(argv):
    if len(argv) != 3 or argv[1] not in ("send", "recv"):
        sys.stderr.write("usage: zmodem_peer.py send FILE | recv DIR\n")
        return 2
    # a real sz/rz puts the tty in raw mode: without it the line discipline
    # echoes the terminal's answers back and rewrites CR/LF inside the frames.
    try:
        import termios
        import tty
        # TCSANOW, not the default TCSAFLUSH: the terminal may already have
        # written the opening ZRQINIT, and a flush would throw it away.
        tty.setraw(sys.stdin.fileno(), termios.TCSANOW)
    except Exception:
        pass
    path = argv[2]
    if argv[1] == "send" and not os.path.exists(path):
        sys.stderr.write("no such file: %s\n" % path)
        return 2
    if argv[1] == "recv":
        os.makedirs(path, exist_ok=True)
        try:
            got = zmodem.receive(sys.stdin.buffer, sys.stdout.buffer, path,
                                 timeout=180)
        except Exception as exc:                        # noqa: BLE001
            sys.stderr.write("\r\nzmodem peer recv failed: %s\r\n" % (exc,))
            return 1
        sys.stderr.write("\r\nzmodem peer saved %s\r\n" % got)
        return 0
    out = sys.stdout.buffer
    tap = os.environ.get("ZT_PEER_TAP")
    if tap:
        class _Tap(object):
            def __init__(self, inner, path):
                self.inner = inner
                self.f = open(path, "wb")

            def write(self, data):
                self.f.write(data)
                self.f.flush()
                self.inner.write(data)
                self.inner.flush()

            def flush(self):
                self.inner.flush()
        out = _Tap(out, tap)
    try:
        sent = zmodem.send(sys.stdin.buffer, out, path, timeout=120)
    except Exception as exc:                            # noqa: BLE001
        sys.stderr.write("\r\nzmodem peer failed: %s\r\n" % (exc,))
        return 1
    sys.stderr.write("\r\nzmodem peer sent %d bytes\r\n" % sent)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
