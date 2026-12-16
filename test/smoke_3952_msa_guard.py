#!/usr/bin/env python3
"""smoke_3952: the UI speaks MSA, never Egyptian colloquial.

Zeyad's decision (9 Dec 04:27): Z Code is a product people see and buy, so its Arabic is
MSA; colloquial is for talking to him and for voice in the courses.

This guard reads the source itself (AST over src/zcode/*.py), not a hand-written list of
lines, so a new string is covered the moment it is written. A string is a hit when it
contains Arabic and one of the colloquial words below as a WHOLE word: "مشروع" and
"مشكلة" contain "مش" as a substring and must not fire, so every word is matched with
non-letter boundaries. Docstrings are skipped: they are notes for whoever reads the code,
not text on screen. English strings never match (they carry no Arabic).
"""
import ast
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")

# the words main named, plus the ones the 04:27 inventory found
# narrow 10 Dec 04:11, main's decision: "فيه" and "فيها" are correct MSA
# ("المكتبة فيها 3 ملاحظات" = "the library has 3 notes"), so they came off the list;
# a real colloquial sentence of that shape still fires on "حاجة"/"مش"/"مفيش".
WORDS = ["مفيش", "مش", "اللي", "ده", "دي", "دول", "حاجة", "لسه", "لسة",
         "دلوقتي", "كده", "بتاع", "اتعمل", "بقى", "بقت", "عايز", "عايزة", "علشان", "عشان",
         "كمان", "هيحصل", "بيحصل", "خلاص", "إيه", "ايه", "محتاج", "برضه", "شوية", "يعني",
         # added after the first sweep: Egyptian-only words the first list missed, found by
         # reading a live frame whose status line still said "عملت ملاحظة النهاردة"
         "النهاردة", "النهارده", "وظايف", "بتاع", "بتاعت", "عشان", "امبارح", "خالص", "برضو", "أيوة", "أيوه", "طيب", "كفاية",
         "بالظبط", "ينفع", "شوف", "بص", "عايز", "عاوز", "هتبقى", "هيبقى", "هتعمل", "هيعمل",
         "بيتعمل", "بتتعمل", "اتعملت", "اتحفظ", "اتخزن", "اتغيّر", "اتبعت", "اتبعتت",
         "اتمسح", "اتفتح", "اتقفل", "اتحمل", "اتحملت", "اتنقل", "اتنقلت", "بتاعت", "بتوع",
         "ديال", "حاجات", "مقدرش", "بيفضل", "هيتحذف", "هيتكتب", "هيتبعت",
         # main's list (16 Dec 06:07) after scanning the 119 pairs: the colloquial future and
         # passive forms that survived the first pass. "هيرجّع" was left glued to a formal
         # "لن", which is neither register: the rule below catches that shape on its own.
         "أكتر", "هيرجّع", "هيرجع", "هيبني", "هيعمل", "هيحصل", "هتكون", "هيكون",
         "يتمسح", "هتمسح", "هيتشال", "هتتشال", "هيتضاف", "هيتغيّر", "هيتغير", "هيفضل",
         "هيظهر", "هتظهر", "هيتعمل", "هيتقفل", "هيتفتح", "هيشتغل"]
# A formal particle followed by a word starting with هـ is a half-conversion: nobody writes
# "لن هيرجّع". This catches the shape whatever the verb is, so the next one fails the guard
# instead of waiting for someone to read Arabic. Demonstratives and pronouns after the
# particle are correct MSA ("لا هذا ولا ذاك"), so those words are exempt.
HALF = re.compile(r"(?<![\u0621-\u064A])(?:لن|لم|لا|سوف)\s+(ه[\u0621-\u064A]+)")
HALF_OK = {"هذا", "هذه", "هؤلاء", "هناك", "هنا", "هو", "هي", "هم", "هما"}

# words that are ALSO correct MSA in a fixed phrase: "بما فيه/بما فيها" means "including",
# not "there is". Drop the match when that phrase is what fired.
MSA_PHRASE = re.compile(r"بما\s+(?:فيه|فيها)")
AR = re.compile(r"[\u0600-\u06FF]")
# a colloquial word can carry a prefix: "ومفيش", "فمش", "بس" - catch those too
PAT = {w: re.compile(r"(?<![\u0621-\u064A])[وفبلك]?" + re.escape(w) + r"(?![\u0621-\u064A])")
       for w in WORDS}


def docstring_nodes(tree):
    """The string nodes that are module/class/function docstrings - notes, not UI."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None) or []
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                out.add(id(body[0].value))
    return out


hits = []
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    try:
        tree = ast.parse(io.open(path, encoding="utf-8").read())
    except SyntaxError as e:
        print("SKIP %s: %s" % (name, e))
        continue
    skip = docstring_nodes(tree)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in skip or not AR.search(node.value):
            continue
        text = node.value
        if MSA_PHRASE.search(text):
            text = MSA_PHRASE.sub(" ", text)
        found = sorted({w for w in WORDS if PAT[w].search(text)})
        for m in HALF.finditer(text):
            if m.group(1) not in HALF_OK:
                found = sorted(set(found) | {"half:" + m.group(1)})
        if found:
            hits.append((name, node.lineno, found, node.value.replace("\n", " ")[:120]))

for name, line, found, text in hits:
    print("FAIL %s:%d %s  %s" % (name, line, ",".join(found), text))
print("colloquial UI strings: %d in %d file(s)" % (len(hits), len({h[0] for h in hits})))
if hits:
    print("FAILS: %d" % len(hits))
    sys.exit(1)
print("ALL CHECKS PASSED")
