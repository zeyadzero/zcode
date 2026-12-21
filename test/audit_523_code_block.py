"""Row 523: a code block keeps its language on the fence, its code untouched,
copies out without the fences, and a paragraph can become one without losing a word."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault
from zcode import pages

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

body = "for i in range(3):\n    print('سطر ' + str(i))"
doc = "مقدمة\n\n" + body + "\n\nبعد الكود"

wrapped, pos = pages.code_block(doc, doc.index("for i"), "python")
check("the fence carries the language", "```python" in wrapped, repr(wrapped[:40]))
check("the code lines are untouched", body in wrapped, repr(wrapped[40:90]))
check("the paragraph around it is untouched", wrapped.startswith("مقدمة") and wrapped.endswith("بعد الكود"))
check("the fence line reads as a code block", pages.block_kind("```python") == "code")
check("the caret stays on the same code line", wrapped[pos:pos + 3] == "for", repr(wrapped[pos:pos + 8]))

lang2, _ = pages.code_set_language(wrapped, wrapped.index("print"), "js")
check("changing the language leaves the code alone", body in lang2 and "```js" in lang2, repr(lang2[:30]))
check("changing the language drops the old one", "```python" not in lang2)

copied = pages.code_copy(wrapped, wrapped.index("print"))
check("copy returns the code without the fences", copied == body, repr(copied))
check("copy keeps the Arabic and the English in place", "print('سطر '" in copied and "range(3)" in copied)

plain, _ = pages.code_block("x = 1", 0)
check("a fence with no language is still a code block", pages.block_kind(plain.split("\n")[0]) == "code", repr(plain[:12]))
check("copy works on a fence with no language", pages.code_copy(plain, 2) == "x = 1", repr(pages.code_copy(plain, 2)))

again, _ = pages.code_block(wrapped, wrapped.index("for i"), "rust")
check("wrapping a code block again only sets its language", again.count("```") == 2 and "```rust" in again, repr(again.count("```")))

check("an unclosed fence is not a code block", pages.code_fence("```python\nx = 1", 2) is None)
check("a paragraph with no fence is not a code block", pages.code_fence("نص عادي", 2) is None)

# the language and the code survive the file
root = tempfile.mkdtemp(prefix="z523-")
v = Vault(root)
rel = pages.new_page(v, "كود")
v.write(rel, v.read(rel).rstrip("\n") + "\n\n" + wrapped + "\n")
back = v.read(rel)
check("the fence is still in the file", "```python" in back)
check("and it reads back as code with its language", pages.code_fence(back, back.index("for i"))[2] == "python")

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
