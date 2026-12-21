"""The Arabic side of a pair has to be Arabic, and has to keep English out.

Owner, 22 Dec 00:31, after the frame on zeroshell 1.21.311 showed the terminal header as
"Shell: | Shell:" and "local + root | محلي وroot":
  1. an Arabic value must contain at least one Arabic letter;
  2. an Arabic value must not carry a full English word (3+ letters) unless the word is on
     tools/i18n_arabic_latin_allow.txt, and never with the Latin run into the Arabic word.
"""
import os, sys, importlib.util
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("ia", os.path.join(ROOT, "tools", "i18n_audit.py"))
ia = importlib.util.module_from_spec(spec); spec.loader.exec_module(ia)

fails = []

def expect(text, should_fail, label):
    got = ia.arabic_side_problem(text)
    if should_fail and not got:
        fails.append("%s: %r was accepted, it should fail" % (label, text))
    if not should_fail and got:
        fails.append("%s: %r was refused (%s)" % (label, text, got))

# the two strings the frame found
expect("Shell: | Shell:", True, "both halves English")
expect("local + root | محلي وroot", True, "Latin run into the Arabic word")
# and the same two, fixed
expect("Shell: | شل:", False, "fixed shell label")
expect("local + root | محلي + روت", False, "fixed scope label")
# an English word with a space around it is still an English word
expect("ترمينال SSH | SSH terminal", False, "allowlisted technical word")
expect("رسالة Commit", False, "allowlisted git word")
expect("لوحة custom | custom panel", True, "an English word that is not on the list")
# Arabic style is not a break
expect("آخر مشاريعك، وحالة Docker و Git | your projects", False, "و + space + Latin name")
expect("آخر مشاريعك وحالة Docker وGit | your projects", True, "و attached to a Latin name")
expect("الحمولة كـ JSON", False, "كـ + space + Latin name")
# formats and samples are not pairs
expect("%s %s | %s", False, "format")
expect("geerlingguy.docker | community.general", False, "dotted sample")
expect("tar -czf out.tgz /tmp | grep -v foo", False, "shell pipe")

print("arabic_side: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
