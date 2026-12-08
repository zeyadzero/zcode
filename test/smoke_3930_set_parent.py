"""Row 40 / R37a: re-parenting writes frontmatter and refuses to make a loop."""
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
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra)) if extra and not cond else ("ok   " if cond else "FAIL ") + name)
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="pages-parent-")
try:
    v = Vault(root)
    open(os.path.join(root, "a.md"), "w", encoding="utf-8").write("---\ntitle: A\n---\n\n# A\n")
    open(os.path.join(root, "b.md"), "w", encoding="utf-8").write("---\ntitle: B\n---\n\n# B\n")
    open(os.path.join(root, "plain.md"), "w", encoding="utf-8").write("no frontmatter here\n")

    check("b moves under a", pages.set_parent(v, "b.md", "a.md") is True)
    check("the frontmatter carries it", "parent: a.md" in v.read("b.md"), v.read("b.md")[:60])
    check("the body is untouched", v.read("b.md").rstrip().endswith("# B"), v.read("b.md")[-20:])

    t = pages.tree(pages.scan(root))
    a = [n for n in t if n["page"]["title"] == "A"][0]
    check("the tree nests b under a", [c["page"]["title"] for c in a["children"]] == ["B"],
          str([c["page"]["title"] for c in a["children"]]))

    try:
        pages.set_parent(v, "a.md", "b.md")
        check("a loop is refused", False)
    except ValueError:
        check("a loop is refused", "parent: a.md" not in v.read("a.md"))

    check("a page can go back to the top", pages.set_parent(v, "b.md", "") is True)
    check("the parent line is gone", "parent:" not in v.read("b.md"), v.read("b.md")[:40])

    check("a page with no frontmatter gains one", pages.set_parent(v, "plain.md", "a.md") is True)
    text = v.read("plain.md")
    check("and keeps its body", text.startswith("---") and "no frontmatter here" in text, text[:60])
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
