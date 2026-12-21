"""The shell's language comes from Z Code's UI language, not from the desktop's LANG.

Owner, 22 Dec 00:25: "Z Code يبعت للشل متغير صريح ZEROSHELL_LANG=ar|en متاخد من إعداد
لغة واجهة Z Code نفسه، وzeroshell يفضّله على LANG."
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode", "_vendor"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from zcode import i18n
from zcode.terminal import PtyTerminal

def env_for(lang):
    old = i18n._CURRENT
    i18n._CURRENT = lang
    try:
        t = PtyTerminal.__new__(PtyTerminal)      # _argv_env only reads attributes
        t.shell, t.shell_path, t.argv_override = "bash", "/bin/bash", None
        argv, env = t._argv_env()
        return argv, env
    finally:
        i18n._CURRENT = old

fails = []
argv, env = env_for("ar")
if env.get("ZEROSHELL_LANG") != "ar":
    fails.append("UI language ar -> ZEROSHELL_LANG is %r, not 'ar'" % (env.get("ZEROSHELL_LANG"),))
argv2, env2 = env_for("en")
if env2.get("ZEROSHELL_LANG") != "en":
    fails.append("UI language en -> ZEROSHELL_LANG is %r, not 'en'" % (env2.get("ZEROSHELL_LANG"),))
# the language must not be pinned to one side: the two answers have to differ
if env.get("ZEROSHELL_LANG") == env2.get("ZEROSHELL_LANG"):
    fails.append("both UI languages give the same ZEROSHELL_LANG (%r)" % (env.get("ZEROSHELL_LANG"),))
# and the rest of the contract is unchanged
if env.get("TERM") != "xterm-256color": fails.append("TERM is %r" % (env.get("TERM"),))
if env.get("COLORTERM") != "truecolor": fails.append("COLORTERM is %r" % (env.get("COLORTERM"),))
if "SSH_ASKPASS" in env: fails.append("SSH_ASKPASS leaked into the tab")
if env.get("SSH_ASKPASS_REQUIRE") != "never": fails.append("SSH_ASKPASS_REQUIRE is %r" % (env.get("SSH_ASKPASS_REQUIRE"),))
if argv != ["/bin/bash", "-i"]: fails.append("argv is %r" % (argv,))
# LANG itself must still be inherited untouched
if "LANG" in os.environ and env.get("LANG") != os.environ["LANG"]:
    fails.append("LANG was rewritten: %r -> %r" % (os.environ["LANG"], env.get("LANG")))

print("zeroshell_lang: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
