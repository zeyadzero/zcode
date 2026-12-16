"""Row 10: the JSON export carries the column's type, as the JSON view does.

The view kept numbers as numbers and NULL as null; the export stringified every cell, so the file
said "1" where the screen said 1. Excel already kept numbers numeric - that side is checked too.
"""
import sys, os, json, zipfile, tempfile, decimal, datetime
sys.path.insert(0, "src")
from zcode import dbclient as D

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

J = D.json_value
ck(J(1) == 1 and isinstance(J(1), int), "an int stays an int", repr(J(1)))
ck(J(2.5) == 2.5, "a float stays a float", repr(J(2.5)))
ck(J(True) is True, "a bool stays a bool", repr(J(True)))
ck(J(None) is None, "NULL stays null", repr(J(None)))
ck(J("x") == "x", "text stays text", repr(J("x")))
ck(J(decimal.Decimal("1.50")) == 1.5, "a DECIMAL becomes a number, not a string", repr(J(decimal.Decimal("1.50"))))
ck(J(b"\xd8\xa7") == "ا", "utf-8 bytes become their text", repr(J(b"\xd8\xa7")))
ck(isinstance(J(datetime.date(2026, 12, 16)), str), "a date becomes text, since JSON has none", repr(J(datetime.date(2026, 12, 16))))

# the file the export writes, through the same rows
rows = [(1, "zeyad", None, 2.5), (7, "x", True, 0.0)]
cols = ["id", "name", "flag", "score"]
doc = [dict(zip(cols, [D.json_value(v) for v in r])) for r in rows]
text = json.dumps(doc, indent=2, ensure_ascii=False, default=str)
back = json.loads(text)
ck(back[0]["id"] == 1 and isinstance(back[0]["id"], int), "the exported file reads back an int", back[0]["id"])
ck(back[0]["flag"] is None, "the exported NULL reads back null", back[0]["flag"])
ck(back[1]["flag"] is True, "the exported bool reads back true", back[1]["flag"])

# and the export path uses it, not str()
import inspect
src = inspect.getsource(D)
ck("[json_value(v) for v in r]" in src, "the export builds its rows with json_value", "")
ck('[None if v is None else str(v) for v in r]' not in src, "and no longer stringifies every cell", "")

# Excel: a number is written as a number, not as inline text
p = os.path.join(tempfile.mkdtemp(), "t.xlsx")
D.write_xlsx(p, cols, rows)
sheet = zipfile.ZipFile(p).read("xl/worksheets/sheet1.xml").decode()
import re
a2 = re.search(r'<c r="A2"[^>]*>.*?</c>|<c r="A2"[^>]*/>', sheet)
ck(a2 is not None and "<v>1</v>" in a2.group(0) and 't="inlineStr"' not in a2.group(0),
   "Excel writes 1 as a number, not as text", a2.group(0) if a2 else "no A2 cell")
b2 = re.search(r'<c r="B2"[^>]*>.*?</c>', sheet)
ck(b2 is not None and "inlineStr" in b2.group(0), "and writes text as text", b2.group(0)[:60] if b2 else "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
