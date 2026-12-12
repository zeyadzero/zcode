"""Row 223: a toggle is a bullet that owns the lines under it, and folding it touches no file.

The row said toggles were not built. They are in `pages.toggle_span`: markdown already says
a deeper line belongs to the bullet above it, so the only thing of ours is the span, and the
open/closed state lives in `.zcode/` instead of the .md.

This pins the span rules, including the two that are easy to get wrong: a blank line inside a
list does not end the toggle, and a bullet followed only by a blank line owns nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import pages  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


L = ["- head", "  - child one", "  - child two", "- second"]
check("a bullet owns the deeper lines under it", pages.toggle_span(L, 0) == (1, 3), pages.toggle_span(L, 0))
check("the next bullet at the same depth is not owned", pages.toggle_span(L, 3) == (4, 4), pages.toggle_span(L, 3))

L2 = ["- head", "", "  - child", ""]
check("a blank line inside the list does not end the toggle",
      pages.toggle_span(L2, 0) == (1, 3), pages.toggle_span(L2, 0))
check("trailing blank lines are not children", pages.toggle_span(["- head", "", ""], 0) == (1, 1),
      pages.toggle_span(["- head", "", ""], 0))

L3 = ["- head", "  - a", "   - deeper", "text"]
check("a deeper nesting stays inside the same toggle", pages.toggle_span(L3, 0) == (1, 3),
      pages.toggle_span(L3, 0))
check("an unindented line ends it", pages.toggle_span(L3, 0)[1] == 3)

check("a non-bullet line is not a toggle start", pages.is_bullet("plain text") is False)
check("all three markdown bullets count", all(pages.is_bullet(x) for x in ("- a", "* b", "+ c")))
check("out of range is None, not a crash", pages.toggle_span(L, 99) is None)

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
