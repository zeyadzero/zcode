"""zargs in the bundled shell, measured against the documented zsh syntax.

The usage comes from zshcontrib(1), the man page of zsh 5.8.1 in this box:
`zargs [option ... --] [input ...] [-- command [arg ...]]` - the first `--` ends zargs'
options, the second separates the input list from the command. Without a command the default
is `echo`, so `zargs -- echo hi` runs `echo echo hi` and prints `echo hi`; that is documented
behaviour, not a defect.

What the page also documents and this shell does not carry: -e (end-of-input marker), -I
(replacement string), -L, -P (parallel) and -x (exit on overflow). Those checks are expected
to fail until the builtin implements them, and the row stays open on them.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL = os.path.join(ROOT, "vendor", "tree", "usr", "lib", "zeroshell", "zeroshell.py")
checks, fails = [], []


def ck(name, ok, detail=""):
    checks.append((name, ok))
    print("%-64s %s %s" % (name, "OK " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


def run(cmd, cwd):
    r = subprocess.run([sys.executable, SHELL, "-c", cmd], cwd=cwd,
                       capture_output=True, text=True, timeout=120)
    return (r.stdout or "") + (r.stderr or "")


def lines(out):
    return [l.strip() for l in out.replace("\r", "").split("\n") if l.strip()]


d = tempfile.mkdtemp()

ck("documented: inputs then -- then the command",
   lines(run("zargs -- a b c -- echo", d)) == ["a b c"],
   str(lines(run("zargs -- a b c -- echo", d))[:2]))

ck("documented: no command means echo (so 'zargs -- echo hi' prints 'echo hi')",
   lines(run("zargs -- echo hi", d)) == ["echo hi"],
   str(lines(run("zargs -- echo hi", d))[:2]))

ck("documented: -n 1 runs the command once per input",
   lines(run("zargs -n 1 -- a b -- echo", d)) == ["a", "b"],
   str(lines(run("zargs -n 1 -- a b -- echo", d))[:3]))

ck("documented: -n 2 groups two inputs per run",
   lines(run("zargs -n 2 -- a b c -- echo", d)) == ["a b", "c"],
   str(lines(run("zargs -n 2 -- a b c -- echo", d))[:3]))

ck("documented: -i substitutes each input into the command",
   lines(run("zargs -i -- a b -- echo pre{}post", d)) == ["preapost", "prebpost"],
   str(lines(run("zargs -i -- a b -- echo pre{}post", d))[:3]))

for opt, why in (("-e", "end-of-input marker"), ("-I", "replacement string"),
                 ("-P", "parallel"), ("-L", "lines per run"), ("-x", "exit on overflow")):
    out = run("zargs %s 1 -- a -- echo" % opt, d)
    ck("documented option %s (%s) is implemented" % (opt, why), "unknown option" not in out,
       out.strip()[:60])

hard = [n for n, ok in checks if not ok]
print("\n%d checks, %d failed" % (len(checks), len(hard)))
for f in hard:
    print("FAIL", f)
print("smoke_zargs", "OK" if not hard else "RED")
sys.exit(1 if hard else 0)
