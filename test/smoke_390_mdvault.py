"""The markdown vault core: links, backlinks, tags, search, rename."""
import sys, tempfile
sys.path.insert(0, "src")
from zcode.mdvault import Vault, parse_properties

fails = []
def check(name, ok):
    if not ok:
        fails.append(name)
    print(("PASS " if ok else "FAIL ") + name)

v = Vault(tempfile.mkdtemp())
v.create("Index.md", "---\ntags: [home, map]\nstatus: active\n---\n# Index\n\nSee [[Alpha]] and [[Beta|the second]].\n")
v.create("Alpha.md", "# Alpha\n\nBack to [[Index]]. #work #team/infra\n\n```\n[[NotALink]]\n#notatag\n```\n")
v.create("Beta.md", "# Beta\n\nMentions Alpha in plain text.\n")

check("notes listed", v.notes() == ["Alpha.md", "Beta.md", "Index.md"])
check("frontmatter parsed", parse_properties(v.read("Index.md")) == {"tags": ["home", "map"], "status": "active"})
check("links with alias", v.links("Index.md") == [("Alpha", ""), ("Beta", "the second")])
check("backlinks", v.backlinks("Index.md") == ["Alpha.md"])
check("unlinked mentions", v.unlinked_mentions("Alpha.md") == ["Beta.md"])
check("tags skip code fences", v.tags("Alpha.md") == ["team/infra", "work"])
check("tag index", v.tag_index()["work"] == ["Alpha.md"])
check("outline", v.outline("Alpha.md") == [(1, "Alpha")])
check("search text", [h[0] for h in v.search("Alpha")] == ["Alpha.md", "Beta.md", "Index.md"])
check("search by tag", [h[0] for h in v.search(tag="work")] == ["Alpha.md"])
check("resolve by name", v.resolve("Beta", current="Index.md") == "Beta.md")
check("rename repoints links", v.rename("Alpha.md", "Alpha Renamed.md") == ["Index.md"])
check("link rewritten", "[[Alpha Renamed]]" in v.read("Index.md"))
check("backlinks follow rename", v.backlinks("Alpha Renamed.md") == ["Index.md"])
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
