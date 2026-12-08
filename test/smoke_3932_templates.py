"""Row 40 / R37f: a page can start from a template, and a template is not a page."""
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


root = tempfile.mkdtemp(prefix="pages-tpl-")
try:
    v = Vault(root)
    open(os.path.join(root, "home.md"), "w", encoding="utf-8").write("---\ntitle: Home\n---\n")
    tdir = os.path.join(root, pages.TEMPLATES_DIR)
    os.makedirs(tdir)
    open(os.path.join(tdir, "Meeting.md"), "w", encoding="utf-8").write(
        "---\ntitle: Meeting template\nowner: nobody\n---\n"
        "# {{title}}\n\n## الحضور\n\n- \n\n## القرارات\n\n> {{date}}\n")
    open(os.path.join(tdir, "Weekly Review.md"), "w", encoding="utf-8").write(
        "# Weekly review of {{title}}\n")
    open(os.path.join(tdir, "notes.txt"), "w", encoding="utf-8").write("not a template\n")

    t = pages.templates(root)
    check("only the .md files are templates", [x["name"] for x in t] == ["Meeting", "Weekly Review"],
          str([x["name"] for x in t]))
    check("a template is named by its file, not its frontmatter title",
          t[0]["name"] == "Meeting", t[0]["name"])
    check("the template's own frontmatter is not part of its body",
          "owner: nobody" not in t[0]["body"], t[0]["body"][:60])

    body = pages.template_body(root, "Meeting", "Standup", date="2026-12-08")
    check("{{title}} is filled in", body.startswith("# Standup"), body[:30])
    check("{{date}} is filled in", "2026-12-08" in body and "{{date}}" not in body, body[-40:])
    check("the template's own structure is kept", "## الحضور" in body and "## القرارات" in body, body[:80])

    try:
        pages.template_body(root, "Missing", "X")
        check("an unknown template is refused", False)
    except ValueError:
        check("an unknown template is refused", True)

    rel = pages.new_page(v, "Standup notes", template="Meeting")
    text = v.read(rel)
    check("the new page starts from the template body",
          "## الحضور" in text and "# Standup notes" in text, text[:120])
    check("it still gets its own frontmatter", "title: Standup notes" in text, text[:60])

    rel2 = pages.new_page(v, "Review", parent="home.md", template="Weekly Review")
    text2 = v.read(rel2)
    check("parent is written alongside the template", "parent: home.md" in text2, text2[:80])
    check("the template's placeholders are gone from the new page", "{{" not in text2, text2[:120])

    tree_pages = [p["rel"] for p in pages.scan(root)]
    check("a template does not show up as a page",
          not any(p.startswith(pages.TEMPLATES_DIR) for p in tree_pages), str(tree_pages))

    try:
        pages.new_page(v, "Blank", template="Missing")
        check("a page from a missing template is refused", False)
    except ValueError:
        check("a page from a missing template is refused", True)

    shutil.rmtree(tdir)
    check("no templates folder means no templates", pages.templates(root) == [])
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
