"""Row 202 (the tokenizer half) -- the digest's token number is a count, not chars/4.

It used to be `len(text) // 4`, which is a guess wearing a number's clothes. `count_tokens`
now uses a real tokenizer when one is installed and falls back to the old arithmetic when it
is not - and in that case the status line says "estimate", so a guess never reads as a count.

Red on the old code: `count_tokens` and `tokenizer_name` do not exist, and the digest's number
is chars/4 for every text (check 3 picks a text where the two differ).
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode import repodigest as R

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


have = R.tokenizer_name()
print("   tokenizer in this environment:", have)
check("202 a real tokenizer is in use", have.startswith("tiktoken/"), True)
check("202 it is the cl100k_base encoder", have, "tiktoken/cl100k_base")
check("202 a known short string counts 2 tokens", R.count_tokens("hello world"), 2)

# a text where a real count and chars/4 disagree: code with punctuation and an Arabic line
sample = "def f(x):\n    return {'a': [1,2,3]}\n" + "مركز أوامر DevOps\n" * 3
real = R.count_tokens(sample)
guess = len(sample) // 4
print("   sample: real=%d guess=%d" % (real, guess))
check("202 the number is not the chars/4 guess", real != guess, True)
check("202 and it is the tokenizer's own count", real, len(R._encoder().encode(sample, disallowed_special=())))

# the digest carries that number and names where it came from
root = tempfile.mkdtemp(prefix="r202t-")
open(os.path.join(root, "a.py"), "w").write("print('hello')\n")
open(os.path.join(root, "README.md"), "w").write("# demo\n\nsome words here\n")
text, stats = R.build_digest(root)
check("202 the digest reports the same count for its own text", stats["tokens"], R.count_tokens(text))
check("202 and it is not the chars/4 guess", stats["tokens"] != len(text) // 4, True)
check("202 and it names the counter it used", stats["tokenizer"], have)

# without a tokenizer the fallback runs and says it is an estimate
keep_enc, keep_name = R._ENC, R._TOKENIZER
try:
    R._ENC, R._TOKENIZER = None, "estimate"
    check("202 with no tokenizer it falls back to chars/4", R.count_tokens(sample), guess)
    _t, stats2 = R.build_digest(root)
    check("202 and the digest says the number is an estimate", stats2["tokenizer"], "estimate")
    check("202 and the number is the fallback's", stats2["tokens"], len(_t) // 4)
finally:
    R._ENC, R._TOKENIZER = keep_enc, keep_name
check("202 the real tokenizer is back", R.tokenizer_name(), have)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
