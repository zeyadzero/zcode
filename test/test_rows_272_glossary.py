"""The glossary is the only source of Arabic terms, and this counts what still ignores it.

The parent's rule (12 Dec 13:50): a word stays Latin when it names an object or a product
(commit, playbook, Role, kubectl, sudo); it is translated when it is a general interface word
with a settled Arabic. `docs/glossary-ar.md` records each decision and its reason, and no new
term is translated before it is written there.

This reads that file and checks two things: the table is well formed (no duplicate, no empty
cell), and no word the glossary says to translate is still sitting untranslated inside an
Arabic sentence. The count is the translation work left; it goes to zero one term at a time.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GLOSSARY = os.path.join(ROOT, "docs", "glossary-ar.md")
AR = re.compile("[\u0600-\u06FF]")

fails = []
rows = []
with open(GLOSSARY, encoding="utf-8") as fh:
    for line in fh:
        if not line.startswith("|") or line.startswith("| ---") or "المصطلح" in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 4:
            fails.append("a row does not have four cells: %r" % line[:60])
            continue
        rows.append(cells)

terms = [r[0] for r in rows]
print("  glossary rows: %d" % len(rows))
if len(set(terms)) != len(terms):
    fails.append("a term is written twice")
for term, arabic, decision, reason in rows:
    if not (term and arabic and decision and reason):
        fails.append("an empty cell in the row for %r" % term)

# a term can have two rows: the general word (translate) and a product name (keep Latin).
# The product row wins for that spelling - Argo's "Workflows" is a product, not prose.
keep_latin = {t.split(" (")[0].lower() for t, a, d, _ in rows if d.startswith("يفضل")}
translate = [(t, a) for t, a, d, _ in rows
             if d.startswith("يُترجم") and t.split(" (")[0].lower() not in keep_latin]
print("  terms the glossary says to translate: %d" % len(translate))

# every Arabic sentence in the command catalogue, checked for a term that should be Arabic
left = {}
cat = os.path.join(ROOT, "src", "zcode", "data", "devops_command.json")
with open(cat, encoding="utf-8") as fh:
    blob = json.load(fh)


def walk(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


for text in walk(blob):
    if not AR.search(text):
        continue
    # a command block is data: `nft add rule ... ct state established` must stay exactly as
    # the user has to type it. Only prose descriptions are held to the glossary.
    if "\u00a7" in text or any(t in text for t in ("{", "}", "=", "sudo ", " -")):
        continue
    for term, arabic in translate:
        if re.search(r"\b%s\b" % re.escape(term), text, re.I) and arabic not in text:
            left.setdefault(term, []).append(text[:60])

print("  terms still untranslated inside Arabic sentences: %d" % len(left))
for term, samples in sorted(left.items()):
    print("     %-12s x%-3d %r" % (term, len(samples), samples[0]))

if left:
    fails.append("%d glossary terms are still untranslated in the catalogue" % len(left))

print("FAILS: %s" % (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
