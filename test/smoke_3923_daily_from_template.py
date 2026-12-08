"""Row 39 / R35e: a daily note takes templates/daily.md when the vault has one."""
import datetime
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode.mdvault import Vault  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-dailytpl-")
try:
    v = Vault(root)
    day = datetime.date(2026, 12, 8)

    # no template: the date heading, as before
    rel, created = v.daily_note(day)
    check("no template still starts with the date heading",
          created and v.read(rel).startswith("# 2026-12-08"), v.read(rel)[:30])

    # with templates/daily.md the template is the page
    os.makedirs(os.path.join(root, "templates"))
    open(os.path.join(root, "templates", "daily.md"), "w", encoding="utf-8").write(
        "# {{title}}\n\n## done\n\n## next\n")
    d2 = datetime.date(2026, 12, 9)
    rel2, c2 = v.daily_note(d2)
    body = v.read(rel2)
    check("the daily template is used", c2 and "## done" in body and "## next" in body, body)
    check("{{title}} became the date", body.startswith("# 2026-12-09"), body[:30])
    check("the template itself is not listed as a note", "templates/daily.md" not in v.notes(), str(v.notes()))

    # an explicit template still wins over the vault's daily.md
    rel3, _ = v.daily_note(datetime.date(2026, 12, 10), template="only this\n")
    check("an explicit template wins", v.read(rel3) == "only this\n", repr(v.read(rel3)))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
