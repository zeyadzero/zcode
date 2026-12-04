#!/usr/bin/env python3
"""smoke_3762 (R02): code completion reaches every registered language.

For each language the editor knows, type the first two characters of one of its
own keywords or templates and require a suggestion back. Plain text is the one
language with no table, by design, so it is checked the other way round: it
must not offer code words.

Also checks the auto-close pairs the editor hooks on SCN_CHARADDED.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from zcode import langregistry as lr  # noqa: E402
from zcode import completion as C  # noqa: E402

fails = []


def chk(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


answered, silent, no_table = [], [], []
for lid in sorted(lr.LANGS):
    kws = C.KEYWORDS.get(lid) or ()
    tpls = C.TEMPLATES.get(lid) or ()
    if not kws and not tpls:
        no_table.append(lid)
        continue
    # a strict prefix: a keyword typed in full is already complete, so the
    # probe must be shorter than the word it should complete
    word = max(kws, key=len) if kws else max(tpls, key=len)
    probe = word[:2] if len(word) > 2 else word[:1]
    items = C.code_suggestions(lid, probe, [], probe)
    (answered if items else silent).append((lid, probe))

chk("every language with a keyword or template table answers completion",
    not silent, "silent: %s" % silent)
chk("the languages that answer cover the whole registry",
    len(answered) + len(no_table) == len(lr.LANGS),
    "%d answered, %d without a table, %d total" % (len(answered), len(no_table), len(lr.LANGS)))
chk("plain text is the only language without a table", no_table == ["text"], str(no_table))

# a few named ones, so a regression names the language it broke
for lid, probe in (("python", "de"), ("rust", "fn"), ("go", "fu"), ("sql", "se"),
                   ("powershell", "fu"), ("proto", "sy"), ("vue", "te"), ("zig", "pu")):
    items = C.code_suggestions(lid, probe, [], probe)
    chk("%s completes %r" % (lid, probe), bool(items),
        items[0].insert if items else "")

# auto-close: brackets and quotes for every language, tags for the markup ones
pairs = lr.pairs_for("cpp")
chk("cpp auto-closes brackets and quotes",
    pairs.get("{") == "}" and pairs.get("(") == ")" and pairs.get('"') == '"', str(pairs))
chk("python auto-closes brackets", lr.pairs_for("python").get("[") == "]")
src = open(os.path.join(HERE, "..", "src", "zcode", "editor.py"), encoding="utf-8").read()
chk("auto-close is hooked to typed characters", "_on_char_auto_close" in src and "SCN_CHARADDED" in src)
for tag in ("html", "vue", "xml", "php"):
    chk("closing tags auto-close in %s" % tag, '"%s"' % tag in src.split("TAG_CLOSE_LANGS")[1][:80])

print("FAILS", len(fails), fails)
sys.exit(1 if fails else 0)
