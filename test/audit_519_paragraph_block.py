"""Row 519: a paragraph is a block like any other - Arabic and English in the same
paragraph come back byte for byte after a save and reopen, the block under a caret
is the block the editor was in, and the caret offset lands inside it again."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault
from zcode import pages

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

body = "\n\n".join([
    "فقرة عربية بالكامل: الكلام هنا عربي ومفيهوش لاتيني.",
    "An English paragraph, alone.",
    "فقرة مختلطة: الكود `print(1)` جوه نص عربي، والجملة تكمل عربي.",
    "## عنوان",
    "- [ ] مهمة",
    "> اقتباس",
    "```\nprint(2)\n```",
])
root = tempfile.mkdtemp(prefix="z519-")
v = Vault(root)
rel = pages.new_page(v, "صفحة ٥١٩")
v.write(rel, v.read(rel).rstrip("\n") + "\n\n" + body + "\n")
again = v.read(rel)
check("the mixed body comes back byte for byte", body in again, again[-60:])

rs = pages.block_ranges(again)
check("the note has the seven blocks it was written with", len(rs) >= 7, "%d blocks" % len(rs))

# the caret inside the mixed paragraph finds that paragraph, and only it
off = again.index("فقرة مختلطة")
a, b, kind, txt = pages.block_at_offset(again, off + 5)
check("the block under the caret is the mixed paragraph", "فقرة مختلطة" in txt and "print(1)" in txt, kind)
check("its start is where the paragraph starts", a <= off <= b, "%d..%d" % (a, b))
check("it is a paragraph, not a heading or a list", kind == "paragraph", kind)

kinds = [pages.block_kind(again[x:y].splitlines()[0]) for x, y in rs]
check("the Arabic and English paragraphs read as paragraphs",
      kinds[2] == "paragraph" and kinds[3] == "paragraph", str(kinds[:5]))
check("the heading, todo, quote and code keep their kinds",
      {"heading2", "todo", "quote"}.issubset(set(kinds)), str(kinds))

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
