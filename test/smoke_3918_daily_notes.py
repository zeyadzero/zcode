"""Row 39 / R35e: the day's note is created once and never overwritten."""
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


root = tempfile.mkdtemp(prefix="vault-daily-")
try:
    v = Vault(root)
    day = datetime.date(2026, 12, 8)
    check("path is daily/YYYY-MM-DD.md", v.daily_rel(day) == "daily/2026-12-08.md", v.daily_rel(day))

    rel, created = v.daily_note(day)
    check("first press creates it", created and os.path.exists(v.path_of(rel)))
    check("it starts with its own date as a heading", v.read(rel).startswith("# 2026-12-08"))

    v.write(rel, v.read(rel) + "wrote something in the morning\n")
    rel2, created2 = v.daily_note(day)
    check("second press does not recreate", rel2 == rel and created2 is False)
    check("second press keeps the morning's text", "wrote something in the morning" in v.read(rel), v.read(rel))

    d2 = datetime.date(2026, 12, 9)
    rel3, c3 = v.daily_note(d2, template="- [ ] standup\n")
    check("template lands in a new note", c3 and "- [ ] standup" in v.read(rel3), v.read(rel3))
    v.write(rel3, "edited\n")
    v.daily_note(d2, template="- [ ] standup\n")
    check("template does not come back over an edited note", v.read(rel3) == "edited\n", v.read(rel3))

    check("the note is in the vault's own list", rel in v.notes(), str(v.notes()))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
