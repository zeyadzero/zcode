"""Rows 42-45 / 91: the AI assistant against the real provider, not a stand-in.

The key is the one the app already holds in its own settings (ai/api_key, the
plain-text entry the app writes when Save is pressed). Nothing here prints it.
If the settings hold no key, the test says so and claims nothing: an unrun check
is «مفيش», not «covered».
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtCore import QSettings
from zcode import ai

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


st = QSettings("Zeyad", "Z Code")
key = ai.saved_api_key(st)
if not key:
    print("مفيش مفتاح محفوظ في إعدادات التطبيق — الفحص مش متغطي على الجهاز ده")
    print("checks: 1 | green: 0 | red: 0 | مفيش: 1")
    sys.exit(0)

ai.set_api_key(key)
ck(ai.has_api_key() is True, "the app finds a saved key (value never printed)")
ck(ai.get_provider(st) in ai.PROVIDERS, "the saved provider is one the app knows: %r" % (ai.get_provider(st),))
ck(bool(ai.get_base_url(st)), "the base URL is saved: %r" % (ai.get_base_url(st),))

reply, err = "", None
for model in [ai.get_model(st)] + [m for m in ai.free_models() if m != ai.get_model(st)][:3]:
    try:
        ai.set_model(st, model)
        reply = ai.ask("Reply with exactly: ZCODE OK", st, timeout=90)
        if reply and "ZCODE" in reply.upper():
            break
        err = "reply without ZCODE: %r" % (reply[:120],)
    except Exception as e:
        err = "%s: %s" % (type(e).__name__, str(e)[:160])
        reply = ""
ck(bool(reply) and "ZCODE" in reply.upper(),
   "a real call to the provider came back with the asked words (got %r, last error %r)" % (reply[:80], err))

print("checks: %d | green: %d | red: %d" % (len(checks), len(checks) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
