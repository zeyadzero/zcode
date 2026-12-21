"""The terminal header's two labels say something in Arabic, and nothing glued.

Found in the frame on zeroshell 1.21.311 (22 Dec 00:31, owner): the header read
"Shell: | Shell:" - both sides English - and "local + root | محلي وroot", a Latin word
run into the Arabic word with no space.
"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode", "_vendor"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QLabel
app = QApplication.instance() or QApplication([])
from zcode.terminal import TerminalTabs

AR = re.compile(r"[\u0600-\u06ff]")
GLUED = re.compile(r"[\u0600-\u06ff][A-Za-z]|[A-Za-z][\u0600-\u06ff]")

w = TerminalTabs("/tmp")
labels = [l.text() for l in w.findChildren(QLabel)]
fails = []

def arabic_side(s):
    return s.partition(" | ")[2] if " | " in s else ""

shell = [s for s in labels if s.startswith("Shell:")]
if not shell:
    fails.append("no 'Shell:' label in the terminal header")
for s in shell:
    ar = arabic_side(s)
    if not AR.search(ar):
        fails.append("Shell label has no Arabic side: %r" % (s,))
    if GLUED.search(ar):
        fails.append("Shell label glues Latin to Arabic: %r" % (ar,))

scope = [s for s in labels if s.startswith("local + root")]
if not scope:
    fails.append("no 'local + root' scope label in the terminal header")
for s in scope:
    ar = arabic_side(s)
    if not AR.search(ar):
        fails.append("scope label has no Arabic side: %r" % (s,))
    if GLUED.search(ar):
        fails.append("scope label glues Latin to Arabic: %r" % (ar,))
    if re.search(r"[A-Za-z]{3,}", ar):
        fails.append("scope label keeps an English word in the Arabic side: %r" % (ar,))

print("terminal_header_labels: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
