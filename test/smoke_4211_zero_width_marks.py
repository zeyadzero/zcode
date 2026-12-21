"""A zero-width bidi mark must not stop the rest of the row.

Measured 22 Dec 00:26: pyte's Screen.draw ends its loop at a zero-width character that is
not combining ("else: break  # Unprintable character or doesn't advance the cursor"), so a
zeroshell help line carrying U+2068 FSI / U+2069 PDI lost everything after the first mark:
"setopt  <arabic>" drew 6 cells of 24 and the Arabic never appeared.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode", "_vendor"))

import pyte
from zcode.emulator import EmuScreen

def row(text, cols=40):
    s = EmuScreen(cols, 5)
    pyte.ByteStream(s).feed(text.encode("utf-8"))
    return s, [s.buffer[0][x].data for x in range(cols)]

fails = []
# 1. FSI ... PDI around Arabic: every glyph still reaches the screen
s, cells = row("setopt  \u2068لا تحفظ التاريخ\u2069")
drawn = [c for c in cells if c.strip()]
arabic = [c for c in drawn if any("\u0600" <= ch <= "\u06ff" for ch in c)]
want = "setopt  لا تحفظ التاريخ"
got = "".join(cells).rstrip()
if got != want:
    fails.append("FSI/PDI line drew %r, not %r" % (got, want))
if not arabic:
    fails.append("no Arabic cell survived the FSI/PDI line (%r)" % ("".join(cells).rstrip(),))
# 2. plain text after a leading FSI is not swallowed either
s2, cells2 = row("\u2068abc\u2069")
if "".join(cells2).strip() != "abc":
    fails.append("FSI-led 'abc' drew %r" % ("".join(cells2).rstrip(),))
# 3. a line with no marks is untouched (the fix must not change ordinary rows)
s3, cells3 = row("setopt  x")
if "".join(cells3).strip() != "setopt  x":
    fails.append("plain line drew %r" % ("".join(cells3).rstrip(),))
# 4. ZWNJ keeps its place inside the word instead of cutting the row
s4, cells4 = row("می\u200cخواهم")
joined = "".join(cells4).rstrip()
if "خواهم" not in joined:
    fails.append("ZWNJ cut the row: %r" % (joined,))
if "\u200c" not in joined:
    fails.append("ZWNJ was dropped from the cell text: %r" % (joined,))

print("zero_width_marks: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
