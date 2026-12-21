"""Row 522: a to-do ticks and unticks with its words untouched, the state is in the file,
and a line that is not a to-do is not turned into one."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault
from zcode import pages

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

t = "- [ ] اشتري لبن\n- [x] خلص التقرير\n- بند عادي"
new, pos = pages.todo_toggle(t, 3)
check("ticking writes an x in the box", new.startswith("- [x] اشتري لبن"), repr(new[:20]))
check("the words are untouched", "اشتري لبن" in new and "خلص التقرير" in new)
check("the caret does not jump", new[pos - 2:pos + 2] != "\n\n", repr(new[pos - 3:pos + 3]))

untick, _ = pages.todo_toggle(new, 3)
check("unticking puts the box back", untick.startswith("- [ ] اشتري لبن"), repr(untick[:20]))

second, _ = pages.todo_toggle(t, t.index("خلص"))
check("a ticked item unticks", second.split("\n")[1].startswith("- [x] خلص") is False, repr(second.split("\n")[1][:16]))

plain = pages.todo_toggle(t, t.index("بند عادي") + 2)
check("a plain bullet is not turned into a to-do", plain is None, repr(plain))
check("a paragraph is not turned into a to-do", pages.todo_toggle("نص عادي", 2) is None)

# the state survives the file
root = tempfile.mkdtemp(prefix="z522-")
v = Vault(root)
rel = pages.new_page(v, "مهام")
v.write(rel, v.read(rel).rstrip("\n") + "\n\n" + new + "\n")
back = v.read(rel)
check("the box state is still in the file", "- [x] اشتري لبن" in back)
check("and it reads back as a to-do", pages.block_kind("- [x] اشتري لبن") == "todo")

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
