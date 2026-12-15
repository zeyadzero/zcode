import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.i18n import plural_ar, AR_FORMS, plural_pair
F = AR_FORMS["file"]
# The rule the app documents in i18n.plural_word: 1 singular, 2 dual, 3-10 plural,
# 11-99 singular accusative, and a round hundred or zero takes the singular again
# ("100 ملف", "0 ملف") because zero speaks of absence and a hundred is a round count.
# The test used to expect "0 ملفات" and "100 ملفًا", which is the opposite of that rule.
want = {0: "0 ملف", 1: "1 ملف", 2: "ملفان", 3: "3 ملفات", 10: "10 ملفات", 11: "11 ملفًا", 100: "100 ملف", 12: "12 ملفًا"}
bad = [(n, plural_ar(n, F), w) for n, w in want.items() if plural_ar(n, F) != w]
print("plural_ar", "OK" if not bad else bad)
assert plural_pair(2, "file", oblique=True)[1] == "ملفين" and plural_pair(2, "file")[1] == "ملفان"
assert plural_pair(1, "file")[0] == "1 file" and plural_pair(3, "file")[0] == "3 files"
sys.exit(1 if bad else 0)
