#!/usr/bin/env python3
"""Row 445: no generator ships a credential that is written in the code.

Found by reading the public repo (main, 18 Dec 14:11): the docker-compose generator wrote
`DATABASE_URL=postgres://app:app@db:5432/app` and `POSTGRES_PASSWORD=app`. A user who runs the
file Z Code generated for them gets a database whose password is in the source of the tool that
generated it.

This walks every generator body and fails on a credential that is not a placeholder:
  * PASSWORD / PASSWD / SECRET / TOKEN / API_KEY / ACCESS_KEY followed by a literal value,
  * a URL with user:password@ where the password is not ${...}.
A value counts as a placeholder when it is ${NAME}, $NAME, empty, or `changeme`-style text that
says to change it.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))

from zcode.generators import GENERATORS  # noqa: E402

KEYS = r"(?:PASSWORD|PASSWD|SECRET|SECRET_KEY|TOKEN|API_KEY|ACCESS_KEY|PRIVATE_KEY)"
ASSIGN = re.compile(KEYS + r"""["']?\s*[=:]\s*["']?([^\s"'\\]+)""", re.I)
URLPW = re.compile(r"://[^/\s:@]+:([^@\s]+)@")

PLACEHOLDER = re.compile(r"^(\$\{[^}]+\}|\$[A-Za-z_][A-Za-z0-9_]*|changeme|CHANGEME|<[^>]+>|)$")


def is_placeholder(value):
    # ${{ secrets.X }} in a workflow is cut at the space by the pattern above, so any value
    # that starts with $ is a reference to something the runner fills in, not a literal.
    return bool(PLACEHOLDER.match(value)) or value.startswith("$")

problems = []
for g in GENERATORS:
    body = g.get("body", "")
    # a comment is advice to the reader, not a value the file sets: the generated compose file
    # opens with a line that tells the user where the placeholder's value comes from
    body = "\n".join(ln for ln in body.split("\n") if not ln.lstrip().startswith("#"))
    for m in ASSIGN.finditer(body):
        value = m.group(1)
        if not is_placeholder(value):
            problems.append((g["name"], m.group(0)[:60]))
    for m in URLPW.finditer(body):
        value = m.group(1)
        if not is_placeholder(value):
            problems.append((g["name"], "url password: " + value))

# project templates carry credentials too: the Django settings file shipped one SECRET_KEY for
# every project ever generated from it
from zcode.projecttemplates import TEMPLATES  # noqa: E402

for tpl in TEMPLATES:
    for rel, content in (tpl.get("files") or {}).items():
        if not isinstance(content, str):
            continue
        text = "\n".join(ln for ln in content.split("\n") if not ln.lstrip().startswith("#"))
        for m in ASSIGN.finditer(text):
            value = m.group(1)
            if not is_placeholder(value):
                problems.append((tpl.get("id", "?"), rel + ": " + m.group(0)[:50]))

# the same file must not carry the same credential twice: two files made from the templates are
# rendered here and their credentials compared, which is the defect the row is about
from zcode.gencreds import render as render_creds, TOKENS  # noqa: E402

first = render_creds("pw=${GEN_DB_PASSWORD} key=${GEN_SECRET_KEY}")
second = render_creds("pw=${GEN_DB_PASSWORD} key=${GEN_SECRET_KEY}")
print("two renders share no credential: %s" % (first != second))
if first == second:
    problems.append(("gencreds", "two generated files share the same credentials"))

left = [t for t in TOKENS if t in render_creds(" ".join(t for t in TOKENS))]
if left:
    problems.append(("gencreds", "tokens left unrendered: " + ", ".join(left)))

print("generators scanned: %d" % len(GENERATORS))
for name, hit in problems:
    print("  CONSTANT CREDENTIAL in %-40s %s" % (name, hit))
print("%d constant credential(s)" % len(problems))
sys.exit(1 if problems else 0)
