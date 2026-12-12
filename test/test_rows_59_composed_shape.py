"""Row 59: what the 206 "composed" strings actually are, measured instead of assumed.

The row counts "English glued to a variable" as translation work, and the number is the one the
master quotes. Measured 12 Dec 10:11, most of it is not screen prose: generated config lines
("server_name %s;"), header and scheme prefixes ("Bearer ", "zcode-"), and config keys
("PrivateKey = ", "Address = ") that must stay Latin. This buckets them so the next batch of
real translation work is aimed at the part that is really prose.

This is a measurement, not a guard: it passes on the code before and after, and its value is
the split it prints.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

import i18n_audit as A

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


CONFIG = re.compile(r"^\s*(?:<|server|proxy|location|upstream|listen|root|alias|ssl_|"
                    r"SSLCertificate|DocumentRoot|ServerName|ServerAlias|ErrorLog)\w*[^\n]*;?\s*$")
KEYVAL = re.compile(r"^[A-Za-z_][\w.-]*\s*=\s*$")            # "PrivateKey = ", "Address = "
PREFIX = re.compile(r"^[A-Za-z][\w.-]*\s*$|^\s*[|/]\s*\S*\s*$")  # "Bearer ", "  |  UTC ", "zcode-"
# a piece of a statement the app builds: " DEFAULT %s", " AND tbl_name = '%s'", " USING %s"
SQLPIECE = re.compile(r"^\s*(?:AND|OR|DEFAULT|USING|CONSTRAINT|SET|WHERE|VALUES|GROUP|ORDER|LIMIT|"
                      r"OFFSET|EXPLAIN|SELECT|FROM|JOIN|ON|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|"
                      r"PRIMARY|FOREIGN|REFERENCES|TABLE|INDEX)\b")
URLPATH = re.compile(r"://|^[\w.-]*/$|^/")                     # "sqlite:///", "queues/"
SWITCH = re.compile(r"^\s*(?:-{1,2}[\w-]+|#\s*[A-Z_]+)\s*$")  # "-inferior-tty-set ", "# ZCODE_OFF "


def bucket(text):
    t = text.strip()
    if CONFIG.match(text) and (";" in text or " " in t):
        return "config-line"
    if KEYVAL.match(t):
        return "config-key"
    if SQLPIECE.match(text):
        return "sql-piece"
    if URLPATH.search(t):
        return "url-or-path"
    if SWITCH.match(text):
        return "switch"
    if PREFIX.match(t):
        return "prefix"
    return "prose"


items = A.scan_composed()
counts = {}
for r in items:
    counts[bucket(r["text"])] = counts.get(bucket(r["text"]), 0) + 1
print("   composed total: %d" % len(items))
for k in sorted(counts, key=lambda x: -counts[x]):
    print("     %-12s %d" % (k, counts[k]))

check("59 every composed string lands in one bucket", sum(counts.values()), len(items))
technical = sum(v for k, v in counts.items() if k != "prose")
check("59 the technical share is the majority", technical > len(items) // 2, True)
check("59 and there is prose left to translate", counts.get("prose", 0) > 0, True)
print("   prose left to translate in this count: %d of %d" % (counts.get("prose", 0), len(items)))

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
