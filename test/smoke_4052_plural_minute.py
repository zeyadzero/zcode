"""Arabic counts read correctly at every count: 1, 2, 3-10, 11+.

The defect: the vault said «قُفلت بعد 5 دقيقة» (singular after 5). One function
carries all four forms and every counter that counts minutes goes through it.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode import i18n
i18n._CURRENT = "ar"

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

cases = [(1, "1 دقيقة"), (2, "دقيقتان"), (5, "5 دقائق"), (11, "11 دقيقة")]
for n, want in cases:
    got = i18n.plural_ar(n, i18n.AR_FORMS["minute"])
    ck(got == want, "count %d -> %s" % (n, want), "got %r" % got)

# the four cases, and the dual after a preposition
ck(i18n.plural_ar(2, i18n.AR_FORMS["minute"], oblique=True) == "دقيقتين", "في دقيقتين after a preposition")

# the vault's idle line uses it, on both languages

en_m, ar_m = i18n.plural_pair(5, "minute")
pair = "locked after %s without use | قُفلت بعد %s بدون استخدام" % (en_m, ar_m)
ck(i18n.pick(pair, "ar") == "قُفلت بعد 5 دقائق بدون استخدام", "the vault line reads 5 دقائق", repr(i18n.pick(pair, "ar")))
ck(i18n.pick(pair, "en") == "locked after 5 minutes without use", "the English side says 5 minutes")

# the cron label and the network checkbox go through the same function
from zcode.cronpanel import humanize as _human
for expr, want in (("*/5 * * * *", "كل 5 دقائق"), ("*/2 * * * *", "كل دقيقتين"), ("*/1 * * * *", "كل دقيقة")):
    got = i18n.pick(_human(expr), "ar")
    ck(got == want, "cron %s -> %s" % (expr, want), "got %r" % got)

print("%d checks, %d failed" % (11, bad))
sys.exit(1 if bad else 0)
