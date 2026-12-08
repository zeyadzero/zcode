"""Row 40 / R37a: the page tree nests by frontmatter and survives loops."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import pages  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p) or root, exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)


root = tempfile.mkdtemp(prefix="pages-")
try:
    write(root, "home.md", "---\ntitle: Home\norder: 2\n---\n# ignored heading\n")
    write(root, "projects/index.md", "---\ntitle: Projects\norder: 1\n---\n")
    write(root, "projects/alpha.md", "---\ntitle: Alpha\nparent: projects/index.md\norder: 2\n---\n")
    write(root, "projects/beta.md", "---\ntitle: Beta\nparent: projects/index.md\norder: 1\n---\n")
    write(root, "orphan.md", "---\ntitle: Orphan\nparent: nowhere.md\n---\n")
    write(root, "loop_a.md", "---\ntitle: Loop A\nparent: loop_b.md\n---\n")
    write(root, "loop_b.md", "---\ntitle: Loop B\nparent: loop_a.md\n---\n")
    write(root, "untitled.md", "# A heading title\n")

    found = pages.scan(root)
    check("every .md is a page", len(found) == 8, str(len(found)))
    by = {p["rel"]: p for p in found}
    check("title from frontmatter", by["home.md"]["title"] == "Home")
    check("title falls back to the first heading", by["untitled.md"]["title"] == "A heading title")

    t = pages.tree(found)
    top = [n["page"]["title"] for n in t]
    check("ordered pages first, then the rest by title", top[:2] == ["Projects", "Home"] and top[2:] == sorted(top[2:]), str(top))
    check("a missing parent goes to the top", "Orphan" in top, str(top))
    check("a loop does not hide pages", "Loop A" in top and "Loop B" in top, str(top))
    proj = [n for n in t if n["page"]["title"] == "Projects"][0]
    check("children nest under their parent", [c["page"]["title"] for c in proj["children"]] == ["Beta", "Alpha"],
          str([c["page"]["title"] for c in proj["children"]]))

    rows = pages.flat(t)
    check("flat() carries depth", rows[0][0] == 0 and any(d == 1 for d, _ in rows), str([(d, p["title"]) for d, p in rows]))

    check("slash matches by prefix", [s[0] for s in pages.slash_matches("h")] == ["h1", "h2", "h3"],
          str([s[0] for s in pages.slash_matches("h")]))
    check("empty slash shows everything", len(pages.slash_matches("")) == len(pages.SLASH))
    md, caret = pages.block_text("todo")
    check("todo inserts a checkbox with the caret after it", md == "- [ ] " and caret == len(md), (md, caret))
    md, caret = pages.block_text("code")
    check("code puts the caret inside the fence", md == "```\n\n```" and caret == 4, (md, caret))
    check("unknown trigger inserts nothing", pages.block_text("nope") == (None, None))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
