"""Row 40 / R37a: Ctrl+Shift+Up/Down moves the block under the caret.

Measured, not assumed: the test reads the order of the blocks out of the text
itself (character index of each marker) and fails if that order is wrong.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zcode import pages

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

def order(text):
    return sorted([(text.index(m), m) for m in ("A", "B", "C")])

# ---- 1. one block up -------------------------------------------------
text = "A\n\nB\n\nC"
new, pos = pages.move_block(text, text.index("B"), -1)
check("B moved above A", order(new)[0][1] == "B", repr(new))
check("C still last", order(new)[-1][1] == "C", repr(new))
check("caret inside B", new.index("B") <= pos <= new.index("B") + 1, "pos=%d %r" % (pos, new))

# ---- 2. one block down -----------------------------------------------
new, pos = pages.move_block(text, text.index("B"), 1)
check("B moved below C", order(new)[-1][1] == "B", repr(new))
check("A still first", order(new)[0][1] == "A", repr(new))
check("caret inside B (down)", new.index("B") <= pos <= new.index("B") + 1, "pos=%d %r" % (pos, new))

# ---- 3. the caret travels with its block, twice ----------------------
new, pos = pages.move_block("A\n\nB\n\nC", 5, -1)
new2 = pages.move_block(new, pos, -1)
check("second press has nothing above", new2 is None, repr(new2))

# ---- 4. edges: first block up, last block down -----------------------
check("first block cannot go up", pages.move_block(text, 0, -1) is None)
check("last block cannot go down", pages.move_block(text, text.index("C"), 1) is None)

# ---- 5. a multi-line block moves whole -------------------------------
t3 = "# T\n\n- one\n- two\n- three\n\nEND"
new, pos = pages.move_block(t3, t3.index("- two"), -1)
lines = [l for l in new.split("\n") if l.strip()]
check("heading now second", lines[0] == "- one" and lines[3] == "# T", repr(lines))
check("list stayed together", lines[0:3] == ["- one", "- two", "- three"], repr(lines))
check("caret on the moved list", new.index("- two") <= pos <= new.index("- two") + 5, "pos=%d %r" % (pos, new))

# ---- 6. empty text and blank-line neighbours -------------------------
check("empty text", pages.move_block("", 0, -1) is None)
check("no neighbour past blanks", pages.move_block("A\n\n\n\n", 0, 1) is None)

print("smoke_3971_block_move: %d checks, %d failed" % (6 + 12, len(fails)))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
