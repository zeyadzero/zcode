"""Row 39 / R35e: templates are read from templates/, filled, and never overwrite."""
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


root = tempfile.mkdtemp(prefix="vault-tpl-")
try:
    v = Vault(root)
    check("no templates folder means an empty list", v.templates() == [])

    os.makedirs(os.path.join(root, "templates"))
    open(os.path.join(root, "templates", "meeting.md"), "w", encoding="utf-8").write(
        "# {{title}}\n\n{{date}}\n\n## notes\n\n## {{unknown}}\n")
    open(os.path.join(root, "templates", "daily.md"), "w", encoding="utf-8").write("# {{date}}\n")
    open(os.path.join(root, "templates", "notes.txt"), "w", encoding="utf-8").write("not a template")
    check("templates lists .md only, sorted", v.templates() == ["daily", "meeting"], str(v.templates()))

    day = datetime.date(2026, 12, 8)
    rel = v.new_from_template("meeting", "meetings/standup.md", day=day)
    body = v.read(rel)
    check("title placeholder filled from the note name", body.startswith("# standup"), body[:40])
    check("date placeholder filled", "2026-12-08" in body, body)
    check("an unknown placeholder stays visible", "{{unknown}}" in body, body)

    try:
        v.new_from_template("meeting", "meetings/standup.md", day=day)
        check("refuses to overwrite", False)
    except FileExistsError:
        check("refuses to overwrite", v.read(rel).count("# standup") == 1)

    check("a filled note is a normal note in the vault", rel in v.notes(), str(v.notes()))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
