"""Row 40 / R37a: a new page gets its frontmatter, its parent, and never overwrites."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import pages  # noqa: E402
from zcode.mdvault import Vault  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="pages-new-")
try:
    v = Vault(root)
    open(os.path.join(root, "home.md"), "w", encoding="utf-8").write("---\ntitle: Home\n---\n")

    rel = pages.new_page(v, "Meeting notes")
    check("file named from the title", rel == "Meeting notes.md", rel)
    text = v.read(rel)
    check("frontmatter carries the title", "title: Meeting notes" in text, text[:60])
    check("body starts with the title as a heading", text.rstrip().endswith("# Meeting notes"), text[-40:])

    rel2 = pages.new_page(v, "Meeting notes")
    check("the same title gets its own file", rel2 == "Meeting notes-2.md", rel2)

    rel3 = pages.new_page(v, "Q1/Q2 plan")
    check("a slash cannot make a folder", rel3 == "Q1-Q2 plan.md", rel3)

    rel4 = pages.new_page(v, "Child", parent="home.md")
    check("parent written into the frontmatter", "parent: home.md" in v.read(rel4), v.read(rel4)[:80])

    found = pages.scan(root)
    t = pages.tree(found)
    home = [n for n in t if n["page"]["title"] == "Home"][0]
    check("the child nests under its parent in the tree",
          [c["page"]["title"] for c in home["children"]] == ["Child"],
          str([c["page"]["title"] for c in home["children"]]))

    try:
        pages.new_page(v, "   ")
        check("an empty title is refused", False)
    except ValueError:
        check("an empty title is refused", True)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
