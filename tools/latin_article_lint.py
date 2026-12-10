"""Arabic guard: the definite article "الـ" must never sit right before a Latin word.
The preposition forms "بالـ" and "للـ" are allowed (they carry a preposition, not just the article).
Usage: python3 tools/latin_article_lint.py [git-range]   (default HEAD~1..HEAD; --cached = staged diff)"""
import re, subprocess, sys

rng = sys.argv[1] if len(sys.argv) > 1 else "HEAD~1..HEAD"
GITARGS = ["--cached"] if rng == "--cached" else [rng]
BAD = re.compile("(?<![\u0628\u0644])\u0627\u0644\u0640 ?(?=[A-Za-z])")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

d = subprocess.run(["git", "diff", "-U0", *GITARGS, "--", "src"], capture_output=True, text=True).stdout
bad = []
fname = ""
newline = 0
for l in d.split("\n"):
    if l.startswith("+++"):
        fname = l[6:]
        continue
    m = HUNK.match(l)
    if m:
        newline = int(m.group(1))
        continue
    if l.startswith("+") and not l.startswith("+++"):
        for hit in BAD.finditer(l[1:]):
            ctx = l[1:][max(0, hit.start() - 25):hit.end() + 20]
            bad.append((fname, newline, ctx))
        newline += 1
    elif l.startswith(" "):
        newline += 1

for f, n, ctx in bad:
    print("LATIN ARTICLE %s:%d  %s" % (f, n, ctx))
print("latin_article_lint:", "FAIL" if bad else "OK", rng)
sys.exit(1 if bad else 0)
