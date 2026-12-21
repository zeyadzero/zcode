"""Row 521: bullets and numbers behave like a list - Enter makes the next item at the
same level, Tab indents, Shift+Tab takes a level off, and the numbers run 1..n again
after an item is removed. Arabic text keeps its words through all of it."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import pages

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

t = "- بند أول\n- بند تاني"
new, pos = pages.list_enter(t, t.index("أول") + 1)
check("Enter starts a bullet below", new.startswith("- بند أول\n- ") and "\n- \n" in new, repr(new))
check("the words of the other items are untouched", "بند تاني" in new)

num, _ = pages.list_enter("1. أول", 3)
check("Enter on a numbered item continues the numbers", num.startswith("1. أول\n1. "), repr(num))

# an empty item ends the list instead of adding one more
empty, _ = pages.list_enter("- أ\n- \n- ج", 5)
check("Enter on an empty item ends the list", empty == "- أ\n- ج", repr(empty))

ind, _ = pages.list_indent("- بند", 2, 1)
check("Tab indents one level", ind.startswith("  - بند"), repr(ind))
back, _ = pages.list_indent(ind, 4, -1)
check("Shift+Tab takes the level off", back == "- بند", repr(back))

ren = pages.list_renumber("1. أ\n3. ب\n7. ج")
check("numbers run 1..n again", ren == "1. أ\n2. ب\n3. ج", repr(ren))
nested = pages.list_renumber("1. أ\n  1. أ١\n  5. أ٢\n2. ب")
check("each indent level counts alone", nested == "1. أ\n  1. أ١\n  2. أ٢\n2. ب", repr(nested))
mixed = pages.list_renumber("1. أ\n- ب\n1. ج")
check("a bullet between numbers starts the numbers over", mixed == "1. أ\n- ب\n1. ج", repr(mixed))
check("a line that is not a list is left alone", pages.list_line_marks("نص عادي") is None)

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
