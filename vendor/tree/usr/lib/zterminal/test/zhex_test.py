#!/usr/bin/env python3
"""The header layer against bytes the original lsz put on the wire.

The sample below was captured from a real `lsz` transfer that the original
`lrz` accepted (sha256 identical, see zmodem_lrzsz_test.py), so it is the
protocol as it exists, not as we imagined it. It covers the three frames a
receiver must understand before any data arrives:

  ZRQINIT  as a ZHEX header   ** ZDLE 'B' + 2 hex type + 8 hex data + 4 hex CRC
  ZFILE    as a ZBIN32 header ZDLE 'C' + type + 4 data + CRC32 (little endian)
  ZDATA    as a ZBIN32 header ZDLE 'C' + type + 4 data + CRC32

usage: zhex_test.py      exit 0 = every frame parsed, 1 = something broke.
"""
import io
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)

import zmodem  # noqa: E402

# the first bytes of a real lsz transfer, hex
SAMPLE = bytes.fromhex(
    "727a0d"                                  # "rz\r"
    "2a2a1842" "3030303030303030303030303030" "0d8a" "11"
    "2a1843" "04" "00000001" "4b61a544"
    "2a1843" "0a" "00000000" "bcef928c")


class Reader(object):
    def __init__(self, data):
        self.data = data

    def read(self, n=4096):
        out, self.data = self.data[:n], self.data[n:]
        return out

    def fileno(self):
        return None


def main():
    stream = zmodem.Stream(Reader(SAMPLE), io.BytesIO(), 5)
    want = [(0, b"\x00\x00\x00\x00", "hex"),
            (4, b"\x00\x00\x00\x01", "bin32"),
            (10, b"\x00\x00\x00\x00", "bin32")]
    bad = 0
    checks = 0
    for i, expected in enumerate(want):
        got = stream.read_header()
        ok = got == expected
        checks += 1
        bad += 0 if ok else 1
        print("%s frame %d: got %r expected %r"
              % ("PASS" if ok else "FAIL", i, got, expected))
    # the writer must produce the same ZRQINIT bytes lsz produces
    out = io.BytesIO()
    zmodem.Stream(io.BytesIO(), out, 5).send_hex(zmodem.ZRQINIT)
    produced = out.getvalue()
    # lsz writes ZRQINIT then an XON: measured on the wire, /tmp/wire.bin
    expected = b"**\x18B" + b"0" * 14 + b"\r\x8a\x11"
    ok = produced == expected
    checks += 1
    bad += 0 if ok else 1
    print("%s send_hex ZRQINIT: %r" % ("PASS" if ok else "FAIL", produced))
    return _gate.finish("zhex_test", checks, bad)


if __name__ == "__main__":
    sys.exit(main())
