"""Row 212: a command whose --help lists flags with no prose still gets its flags.

gawk prints its options in two columns with nothing after them ("-f progfile   --file=progfile").
The parser threw away every flag that had no description, so gawk gave 2 flags of about 45, and
the whole list of them was invisible to the suggestion popup. Two things were wrong: the
flags-only line pattern needed two or more leading spaces and no space between the columns, and
the "no description" case was dropped on purpose.

Red on the old code: gawk yields 2 flags, and "gawk --fi" suggests nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import manflags, completion

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


g = manflags.options("gawk")
print("   gawk flags: %d" % len(g))
check("212 a page with no prose still yields its flags", len(g) >= 30, True)
check("212 including the ones it lists as '-f progfile'", [f for f in ("-f", "--file") if f not in g], [])
check("212 every flag is a flag", [f for f in g if not f.startswith("-")], [])
check("212 and no flag carries a section title as its description",
      [f for f, d in g.items() if "GNU long options" in (d.get("text") or "")
       or "POSIX options" in (d.get("text") or "")], [])

# the commands that DO carry prose keep it: this fix must not flatten descriptions
ls = manflags.options("ls")
check("212 a page with prose keeps its descriptions", bool((ls.get("--all") or {}).get("text")), True)
check("212 and it did not lose flags", len(ls) >= 80, True)
check("212 tar still has its long list", len(manflags.options("tar")) >= 200, True)

# the popup really serves them
sugg = completion.shell_flag_suggestions("gawk --fi")
labels = [s.label for s in sugg]
print("   suggestions for 'gawk --fi': %r" % (labels[:4],))
check("212 the popup offers gawk's own flags", any(x.startswith("--file") for x in labels), True)

# unchanged on purpose (the row's other half): a plain word does not wait on a man page
check("212 a plain word still gets nothing from this path", completion.shell_flag_suggestions("gawk fi"), [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
