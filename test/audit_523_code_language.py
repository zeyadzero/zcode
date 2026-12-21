"""Row 523: the preview carries the fence's language on the code element, so a code block can be
coloured by the language it is written in, and a fence with no language gets no class."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault
from zcode import notepreview

fails = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)

root = tempfile.mkdtemp(prefix="z523lang-")
v = Vault(root)
rel = v.new("كود") if hasattr(v, "new") else None
if rel is None:
    from zcode import pages
    rel = pages.new_page(v, "كود")

body = "مقدمة\n\n```python\nfor i in range(3):\n    print(i)\n```\n\nبعد الكود"
v.write(rel, body)
html = notepreview.render(v, rel)
check("the code element carries the fence language", 'class="language-python"' in html, html[html.find("<pre>"):html.find("<pre>") + 80])
check("the code itself is still escaped and intact", "for i in range(3)" in html and "print(i)" in html)
check("the paragraph before and after are still there", "مقدمة" in html and "بعد الكود" in html)

v.write(rel, "```js\nlet x = 1;\n```")
html2 = notepreview.render(v, rel)
check("another language rides too", 'class="language-js"' in html2, html2[html2.find("<pre>"):html2.find("<pre>") + 60])

v.write(rel, "```\nx = 1\n```")
html3 = notepreview.render(v, rel)
check("a fence with no language gets no class, not a guess", "class=" not in html3.split("<pre>")[1].split(">")[0], html3[html3.find("<pre>"):html3.find("<pre>") + 40])
check("and its code still renders", "x = 1" in html3)

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
