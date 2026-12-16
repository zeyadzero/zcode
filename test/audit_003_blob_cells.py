"""Row 3: a BLOB cell is shown as text and must be written back as the bytes it was.

The display side was right: bytes that decode as utf-8 show as that text, anything else shows as
hex. The write-back side encoded whatever was on screen as utf-8, so the hex of a binary value
went back as ASCII and the cell lost its value. No database needed: the rule is pure.
"""
import sys, inspect
sys.path.insert(0, "src")
from zcode import dbclient as D

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

BIN = b"\xff\x00\x10"                      # not utf-8: shown as hex
TXT = "اسم".encode("utf-8")                # utf-8: shown as text

# the display side
ck(D.cell_text(None) == "", "NULL shows as an empty cell", repr(D.cell_text(None)))
ck(D.cell_text(TXT) == "اسم", "utf-8 bytes show as their text", repr(D.cell_text(TXT)))
ck(D.cell_text(BIN) == "ff0010", "binary bytes show as hex", repr(D.cell_text(BIN)))
ck(D.cell_text(7) == "7", "a number shows as its digits", repr(D.cell_text(7)))

# the write-back side: what the user saw, sent back untouched, must be the bytes it was
ck(D.binary_edit_bytes(BIN, D.cell_text(BIN)) == BIN,
   "a binary cell written back as shown is the same bytes", repr(D.binary_edit_bytes(BIN, D.cell_text(BIN))))
ck(D.binary_edit_bytes(TXT, D.cell_text(TXT)) == TXT,
   "a text cell written back as shown is the same bytes", repr(D.binary_edit_bytes(TXT, D.cell_text(TXT))))
ck(D.binary_edit_bytes(BIN, "ff0011") == b"\xff\x00\x11",
   "an edited hex cell is read as hex", repr(D.binary_edit_bytes(BIN, "ff0011")))
ck(D.binary_edit_bytes(TXT, "جديد") == "جديد".encode("utf-8"),
   "an edited text cell is read as text", repr(D.binary_edit_bytes(TXT, "جديد")))
ck(D.binary_edit_bytes(b"", "") == b"", "an empty blob stays empty", repr(D.binary_edit_bytes(b"", "")))
ck(D.binary_edit_bytes(b"\x00", "zz") == b"zz",
   "text that is not hex is kept as the text typed, not thrown away", repr(D.binary_edit_bytes(b"\x00", "zz")))

# and the save path must use it: the old line encoded the screen text directly
src = inspect.getsource(D)
ck("val = binary_edit_bytes(orig[j], val)" in src, "the save path calls the rule", "")
ck('val = val.encode("utf-8")' not in src, "the save path no longer encodes the screen text", "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
