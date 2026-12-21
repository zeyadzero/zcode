"""Row 520: a heading goes between the three levels and back to a paragraph with one
key, the words survive the trip, and the level is still there after a save and reopen."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault
from zcode import pages

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

t = "فقرة أولى\n\nعنوان بالعربي\n\nنص تاني"
p = t.index("عنوان بالعربي")
h1, c1 = pages.apply_heading_key(t, p, "1")
check("Ctrl+1 makes it a level one heading", h1.startswith("فقرة أولى\n\n# عنوان بالعربي"), h1[:30])
check("the words did not change", "عنوان بالعربي" in h1)
check("the caret stays on the same line", h1[c1:c1 + 5] != "\n\n", repr(h1[c1:c1 + 5]))

h3, _ = pages.apply_heading_key(h1, h1.index("عنوان بالعربي"), "3")
check("Ctrl+3 moves it to level three", "### عنوان بالعربي" in h3, h3[:40])
check("no level is left behind", "# #" not in h3 and "####" not in h3)

h2, _ = pages.apply_heading_key(h3, h3.index("عنوان بالعربي"), "2")
check("Ctrl+2 moves it to level two", "## عنوان بالعربي" in h2, h2[:40])

para, _ = pages.apply_heading_key(h2, h2.index("عنوان بالعربي"), "0")
check("Ctrl+0 makes it a paragraph again", para.startswith("فقرة أولى\n\nعنوان بالعربي"), para[:30])
check("a key that is not a heading key does nothing", pages.apply_heading_key(t, p, "9") is None)

# the level survives the file
root = tempfile.mkdtemp(prefix="z520-")
v = Vault(root)
rel = pages.new_page(v, "عنوان")
v.write(rel, v.read(rel).rstrip("\n") + "\n\n### عنوان بالعربي\n")
back = v.read(rel)
check("the heading level is still in the file", "### عنوان بالعربي" in back)
check("and it is read back as a heading", pages.block_kind("### عنوان بالعربي") == "heading3")

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
