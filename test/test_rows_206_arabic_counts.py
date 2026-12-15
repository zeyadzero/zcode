"""Row 206: a counted noun takes the form the number asks for.

Arabic counts a noun four ways - 1 singular, 2 dual, 3-10 plural, 11-99 singular
accusative - and a round hundred or thousand goes back to the singular. One form for
every count ("3 صف", "11 صف") is the mark of a translated interface, not an Arabic one
(measured 15 Dec 09:31).

Red on the old code: plural_word did not exist and plural_ar gave "100 ملفًا" for a
hundred and "0 ملفات" for zero; the app formatted "%d صف" everywhere.

The source scan below matches on word boundaries, not substrings: "%d صف" also matches
"%d صفحة" (pages), which is a different noun and a different count.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode.i18n import plural_word, plural_ar, rows_ar, items_ar, AR_FORMS  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


ROWS = ("صف", "صفان", "صفوف", "صفًا")
cases = {0: "صف", 1: "صف", 2: "صفان", 3: "صفوف", 10: "صفوف", 11: "صفًا", 40: "صفًا",
         100: "صف", 101: "صف", 111: "صفًا", 1000: "صف", 1000000: "صف"}
for n, want in sorted(cases.items()):
    got = plural_word(n, ROWS)
    check("%d rows -> %s" % (n, want), got == want, got)

check("a counted object uses the same rule", items_ar(3) == "3 عناصر" and items_ar(11) == "11 عنصرًا",
      (items_ar(3), items_ar(11)))
check("the phrase form keeps its number", plural_ar(3, AR_FORMS["file"]) == "3 ملفات",
      plural_ar(3, AR_FORMS["file"]))
check("rows_ar carries its number (the number is never dropped)",
      rows_ar(3) == "3 صفوف" and rows_ar(11) == "11 صفًا" and rows_ar(2) == "صفان", (rows_ar(3), rows_ar(11), rows_ar(2)))
check("a hundred files is singular, not accusative",
      plural_ar(100, AR_FORMS["file"]) == "100 ملف", plural_ar(100, AR_FORMS["file"]))
check("zero files is singular", plural_ar(0, AR_FORMS["file"]) == "0 ملف",
      plural_ar(0, AR_FORMS["file"]))
check("the dual carries no digits", plural_ar(2, AR_FORMS["file"]) == "ملفان",
      plural_ar(2, AR_FORMS["file"]))

# Source scan: no module formats a row count with one fixed form any more.
src = os.path.join(ROOT, "src", "zcode")
hard = re.compile(r"%d صف(?!ة)(?![ء-ي])")
hits = []
for name in sorted(os.listdir(src)):
    if not name.endswith(".py"):
        continue
    text = open(os.path.join(src, name), encoding="utf-8").read()
    for i, line in enumerate(text.splitlines(), 1):
        if hard.search(line) and "rows_ar" not in line:
            hits.append("%s:%d %s" % (name, i, line.strip()[:90]))
check("no row count is formatted with one fixed Arabic form", not hits, hits[:4])
check("a page count is not mistaken for a row count",
      not any("صفحة" in h for h in hits), [h for h in hits if "صفحة" in h])

print("\nFAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
