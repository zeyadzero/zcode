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
expect("Root | Root", True, "both sides the same English words")
expect("Root | روت", False, "fixed root label")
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

# every word on the list carries the class that justifies it: a word with no class line is
# not a word, it is a translation (owner, 22 Dec 00:36)
import re as _re
_bare = []
for _line in open(ia.ALLOW_FILE, encoding="utf-8"):
    if _line.startswith("#") or not _line.strip():
        continue
    _bits = _line.rstrip("\n").split("\t")
    if len(_bits) != 2 or _bits[1].strip() not in ia.CLASSES:
        _bare.append(_line.rstrip("\n")[:40])
if _bare:
    fails.append("allowlist line(s) with no class: %s" % _bare[:5])
_allow = ia.load_arabic_latin_allow()
if not _allow:
    fails.append("the allowlist loaded no word at all")
# a word that is not on the list is refused, whatever it is
if ia.arabic_side_problem("زر execute | execute button", _allow) is None:
    fails.append("'execute' was accepted and it is not on the list")
if ia.arabic_side_problem("أمر docker run | docker run command", _allow) is not None:
    fails.append("'docker run' was refused and it is a command the user types")

print("arabic_side: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
