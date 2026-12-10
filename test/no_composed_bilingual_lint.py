"""A bilingual pair glued to a variable never reaches the screen whole again.

"خطأ | error: " + msg printed both languages, because nothing split it. The audit
finds that shape; this gate stops a new one from being committed.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import i18n_audit

AR = re.compile(u"[\u0600-\u06ff]")

leaks = [r for r in i18n_audit.scan_composed()
         if " | " in r["text"] and AR.search(r["text"])
         and not AR.search(" | ".join(p for p in r["text"].split(" | ") if not AR.search(p)))]
if leaks:
    print("composed bilingual pairs that reach the screen whole: %d" % len(leaks))
    for r in leaks[:20]:
        print("  %s:%d  %r" % (r["file"], r["line"], r["text"][:70]))
    print("wrap the literal in T(...) so one language is picked at creation time")
    sys.exit(1)
print("no_composed_bilingual_lint: OK (0)")
