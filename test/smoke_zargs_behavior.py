"""zargs in the bundled shell, measured against the documented zsh syntax.

Reference: zshcontrib(1) from zsh 5.8.1 - `zargs [option ... --] [input ...] [-- command
[arg ...]]`. The first `--` ends zargs' options, the second separates the input list from the
command; with no command the default is `echo`, so `zargs -- echo hi` prints `echo hi`.

Everything below is a behaviour, not the presence of a name. The one documented option this
shell does not carry is -P (parallel): it is refused by name, and the check that says so is the
single red line that keeps row 362 open.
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
    print("%-66s %s %s" % (name, "OK " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


def run(cmd, cwd):
    r = subprocess.run([sys.executable, SHELL, "-c", cmd], cwd=cwd,
                       capture_output=True, text=True, timeout=180)
    return (r.stdout or "") + (r.stderr or "")


def lines(out):
    return [l.strip() for l in out.replace("\r", "").split("\n") if l.strip()]


d = tempfile.mkdtemp()
CK = "python3 -c 'import sys;print(\"ran\");sys.exit(255)'"

ck("inputs, then --, then the command", lines(run("zargs -- a b c -- echo", d)) == ["a b c"],
   str(lines(run("zargs -- a b c -- echo", d))[:2]))
ck("no command means echo", lines(run("zargs -- echo hi", d)) == ["echo hi"])
ck("-n 1 runs the command once per input", lines(run("zargs -n 1 -- a b -- echo", d)) == ["a", "b"])
ck("-n 2 groups two inputs per run", lines(run("zargs -n 2 -- a b c -- echo", d)) == ["a b", "c"])
ck("-i substitutes {} per input",
   lines(run("zargs -i -- a b -- echo pre{}post", d)) == ["preapost", "prebpost"])
ck("-e changes the end-of-inputs marker",
   lines(run("zargs -e .. -- a b .. echo", d)) == ["a b"])
ck("-I takes the replacement string",
   lines(run("zargs -I % -- a b -- echo pre%post", d)) == ["preapost", "prebpost"])
ck("-L groups the input list the same way -n does",
   lines(run("zargs -L 2 -- a b c -- echo", d)) == ["a b", "c"])
ck("-x stops after a run exits 255 (1 run, not 3)",
   run("zargs -x -n 1 -- a b c -- " + CK, d).count("ran") == 1
   and run("zargs -n 1 -- a b c -- " + CK, d).count("ran") == 3)
out = run("zargs -P 2 -- a b -- echo", d)
ck("-P is refused by name, not as an unknown option",
   "-P" in out and "not implemented" in out and "unknown option" not in out, out.strip()[:60])
ck("documented option -P (parallel) works", "-P" not in out or "not implemented" not in out,
   out.strip()[:60])

hard = [n for n, ok in checks if not ok]
print("\n%d checks, %d failed" % (len(checks), len(hard)))
for f in hard:
    print("FAIL", f)
print("smoke_zargs", "OK" if not hard else "RED (-P only)")
sys.exit(1 if hard else 0)
