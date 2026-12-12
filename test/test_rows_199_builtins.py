"""Row 199 -- a shell builtin gets an explanation instead of "not found".

cd, alias, export and the rest have no binary, no man page and no --help, so the explainer used
to answer "not found" and explain nothing. The shell can explain its own builtins, so the third
source is `help <name>`, asked only when the first two said nothing.

Run: python3 test/test_rows_199_builtins.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


from zcode import manflags  # noqa: E402

t = manflags.doc_texts("cd")
srcs = [s for _x, s in t]
print("   cd sources: %s" % srcs)
check("199 cd has a source now", bool(t), True)
check("199 and it is the shell's own help", srcs[:1], ["help cd"])
check("199 the text explains what cd does", "Change the shell working directory" in t[0][0], True)

al = manflags.doc_texts("alias")
check("199 alias is explained too", [s for _x, s in al][:1], ["help alias"])

# a real binary still comes from its own documentation, not from help
tar_srcs = [s for _x, s in manflags.doc_texts("tar")]
print("   tar sources: %s" % tar_srcs[:2])
check("199 a real command is not sent to help", "help tar" in tar_srcs, False)
check("199 and tar still has its own text", bool(tar_srcs), True)

# an unknown name stays unknown: nothing is invented
check("199 a name that is not a command stays empty", manflags.doc_texts("nosuchcmd-zz"), [])

# a path is still refused before any of this
check("199 a path is not a command", manflags.doc_texts("/tmp/nodoc.sh"), [])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
