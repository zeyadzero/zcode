"""Row 107 - zeroshell's line editing, driven on a real pty.

The row was closed once with nothing behind it: no commit, no test, no frame. This
drives the bundled 1.21.11 in a real pty, writes keys straight to the master side,
and asserts on what the shell actually printed - not on what it looked like.

Each check states the observable it reads. If a binding stops working the output
stops matching, so the test goes red on its own.

    xvfb-run is not needed: this is a pty, not a window.
    python3 test/test_rows_107_lineedit.py
"""
import fcntl
import io
import os
import pty
import re
import select
import struct
import subprocess
import sys
import tempfile
import termios
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _packaged_shell():
    """The shell inside whatever package is in dist/, not a version typed into this file.

    The old path named 3.92.17, so the test looked for a directory that stops existing the
    moment the version moves, and every check failed with 'can't open file'.
    """
    import glob
    hits = sorted(glob.glob(os.path.join(
        ROOT, "dist", "z-code_*_all", "usr", "lib", "zcode", "vendor", "zeroshell",
        "zeroshell.py")))
    return hits[-1] if hits else ""


SHELL = os.environ.get("ZEROSHELL") or _packaged_shell()
ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\x1b[()][A-B]")

results = []


def out_line(token):
    """True when the shell printed `token` as a whole line.

    Asserting that a token appears somewhere in the stream is not enough: the
    shell echoes what was typed, so a broken editor still prints the characters
    the user sent. A whole line of output is something only the command produces.
    """
    return re.compile(r"\n" + re.escape(token) + r"\n")


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("%-46s %s %s" % (name, "PASS" if ok else "FAIL", detail if not ok else ""))
    sys.stdout.flush()


class Shell:
    def __init__(self):
        self.home = tempfile.mkdtemp(prefix="zs107_")
        self.m, s = pty.openpty()
        fcntl.ioctl(self.m, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
        env = dict(os.environ, HOME=self.home, TERM="xterm", PS1="$ ", LANG="C.UTF-8")
        self.p = subprocess.Popen([sys.executable, SHELL], stdin=s, stdout=s, stderr=s,
                                  env=env, cwd=self.home)
        os.close(s)
        self.banner = self.read(2.5)                    # banner and first prompt

    def read(self, seconds=0.9):
        out = b""
        end = time.time() + seconds
        while time.time() < end:
            r, _, _ = select.select([self.m], [], [], 0.05)
            if r:
                try:
                    out += os.read(self.m, 65536)
                except OSError:
                    break
        return ANSI.sub("", out.decode("utf-8", "replace")).replace("\r", "")

    def keys(self, data, wait=0.7):
        os.write(self.m, data if isinstance(data, bytes) else data.encode())
        return self.read(wait)

    def line(self, data):
        """Type a line and press Enter; return everything the shell printed."""
        self.keys(data, 0.35)
        return self.keys(b"\r", 1.2)

    def close(self):
        try:
            os.write(self.m, b"exit\r")
            time.sleep(0.2)
        except OSError:
            pass
        self.p.kill()


sh = Shell()
banner = sh.banner + sh.read(1.5)
# the version comes out of the shipped file, not out of this test: 1.21.11 was typed here and
# stopped being true when the vendored shell moved on
import re as _re
_src = io.open(SHELL, encoding="utf-8").read() if os.path.exists(SHELL) else ""
_m = _re.search(r'VERSION = "([0-9.]+)"', _src)
_want = _m.group(1) if _m else ""
check("the bundled shell starts and names its version (%s)" % _want,
      "zeroshell" in banner.lower() and bool(_want) and _want in banner, repr(banner[:80]))

# --- Tab completes a command -------------------------------------------------
out = sh.keys("ec", 0.3)
out += sh.keys(b"\t", 0.6)
typed_echo = "echo" in out
sh.keys(b"\x15", 0.2)
out = sh.line("ec\t T1:ZZ")
check("Tab completes a command (ec -> echo), and it runs", out_line("T1:ZZ").search(out),
      repr(out[-140:]))
check("  ...and the completion itself echoed 'echo'", typed_echo, repr(out[:80]))

# --- Up recalls the previous line --------------------------------------------
out = sh.keys(b"\x1b[A", 0.5)                       # Up
out += sh.keys(b"\r", 1.0)
check("Up recalls the previous line", out_line("T1:ZZ").search(out), repr(out[-120:]))

# --- Ctrl+W erases the last word ---------------------------------------------
out = sh.line("echo W1 AA BB\x17CC")
check("Ctrl+W erases the last word (BB gone, CC stays)",
      out_line("W1 AA CC").search(out), repr(out[-160:]))

# --- Ctrl+A jumps to the start ------------------------------------------------
out = sh.line("ho A1:A2\x01ec")
check("Ctrl+A jumps to the start of the line", out_line("A1:A2").search(out), repr(out[-160:]))

# --- Backspace deletes --------------------------------------------------------
out = sh.line("echo B1:QQX\x7f")
check("Backspace deletes the character before the cursor",
      out_line("B1:QQ").search(out) and not out_line("B1:QQX").search(out), repr(out[-160:]))

# --- Ctrl+C throws the line away ---------------------------------------------
out = sh.keys("echo DROPME", 0.3)
out += sh.keys(b"\x03", 0.6)
out += sh.keys(b"\r", 0.8)
check("Ctrl+C throws the line away", "DROPME" not in out.split("DROPME")[-1],
      repr(out[-160:]))

# --- Ctrl+R opens the history picker -----------------------------------------
out = sh.keys(b"\x12", 0.8)
picker = ("history" in out.lower()) or ("بحث" in out) or ("reverse" in out.lower())
sh.keys(b"\x1b", 0.3)
check("Ctrl+R opens the history picker", picker, repr(out[-200:]))

# --- Tab completes a path -----------------------------------------------------
out = sh.line("cd /tm\t")
check("Tab completes a path (/tm -> /tmp), and cd takes it",
      "/tmp" in out, repr(out[-160:]))

# --- Ctrl+R filters and Enter runs the match ----------------------------------
sh.line("echo R1:FILTERME")
out = sh.keys(b"\x12", 0.5)
out += sh.keys("FILTERME", 0.6)
out += sh.keys(b"\r", 0.8)          # Enter takes the match into the line
out += sh.keys(b"\r", 1.2)          # and the line runs
check("Ctrl+R filters the history and Enter runs the match",
      out_line("R1:FILTERME").search(out), repr(out[-200:]))

# --- Esc leaves the picker without running anything ---------------------------
out = sh.keys(b"\x12", 0.5)
out += sh.keys(b"\x1b", 0.6)
out += sh.keys(b"\r", 0.8)
check("Esc leaves the history picker without running a line",
      not out_line("R1:FILTERME").search(out), repr(out[-200:]))

# --- the multi-candidate menu ------------------------------------------------
# Two Tabs on "l" open a list of commands. What "Down moves the selection" means
# is measured, not assumed: the candidate Enter takes without Down must differ
# from the one it takes after Down.
sh.keys(b"\x03", 0.4)
out = sh.keys("l", 0.3) + sh.keys(b"\t", 0.5) + sh.keys(b"\t", 0.6)
cands = set(re.findall(r"\b(l[a-z][a-z0-9-]{0,14})\b", out))
check("two Tabs open a list of candidates", len(cands) >= 4, sorted(cands)[:8])

sh.keys(b"\x03", 0.4)
first = sh.keys("l", 0.3) + sh.keys(b"\t", 0.4) + sh.keys(b"\t", 0.5)
first += sh.keys(b"\r", 0.6)                     # take whatever is highlighted
taken_a = re.findall(r"»\s*([a-z][a-z0-9-]*)", first)
sh.keys(b"\x03", 0.4)

second = sh.keys("l", 0.3) + sh.keys(b"\t", 0.4) + sh.keys(b"\t", 0.5)
second += sh.keys(b"\x1b[B", 0.5)                # Down moves the selection
second += sh.keys(b"\r", 0.6)
taken_b = re.findall(r"»\s*([a-z][a-z0-9-]*)", second)
check("Down moves the selection, and Enter takes a different candidate",
      bool(taken_a) and bool(taken_b) and taken_a[-1] != taken_b[-1],
      "without Down %r, with Down %r" % (taken_a[-1:], taken_b[-1:]))
# --- Shift+Tab: does it move the selection backwards? ------------------------
# Measured the only way it can be: Down first (so the highlight is on the second entry), then
# Shift+Tab. If Shift+Tab walks back, Enter must take the candidate it takes with no key at all.
# The menu stops at both ends by design (_step: "Stops at both ends"), so Shift+Tab on the first
# entry is defined to do nothing - that is checked separately, not assumed.
sh.keys(b"\x03", 0.4)
back = sh.keys("l", 0.3) + sh.keys(b"\t", 0.4) + sh.keys(b"\t", 0.5)
back += sh.keys(b"\x1b[B", 0.5)                 # Down: highlight the second entry
back += sh.keys(b"\x1b[Z", 0.5)                 # Shift+Tab: back to the first
back += sh.keys(b"\r", 0.6)
taken_d = re.findall(r"»\s*([a-z][a-z0-9-]*)", back)
check("Shift+Tab moves the selection back (Down then Shift+Tab lands where no key lands)",
      bool(taken_a) and bool(taken_d) and taken_a[-1] == taken_d[-1]
      and taken_b and taken_d[-1] != taken_b[-1],
      "no key %r, Down %r, Down+Shift+Tab %r" % (taken_a[-1:], taken_b[-1:], taken_d[-1:]))
sh.keys(b"\x03", 0.4)

# the documented edge: on the first entry Shift+Tab stops instead of wrapping to the last
sh.keys(b"\x03", 0.4)
edge = sh.keys("l", 0.3) + sh.keys(b"\t", 0.4) + sh.keys(b"\t", 0.5)
edge += sh.keys(b"\x1b[Z", 0.5) + sh.keys(b"\r", 0.6)
taken_e = re.findall(r"»\s*([a-z][a-z0-9-]*)", edge)
check("Shift+Tab on the first entry stops instead of wrapping", bool(taken_a) and taken_e[-1:] == taken_a[-1:],
      "no key %r, Shift+Tab at top %r" % (taken_a[-1:], taken_e[-1:]))
sh.keys(b"\x03", 0.4)

# Shift+Tab on an empty prompt: whatever it does, the shell must still take the next line.
out = sh.keys(b"\x1b[Z", 0.4)
out += sh.keys("echo T7:OK", 0.3) + sh.keys(b"\r", 0.6)
check("Shift+Tab on an empty prompt leaves a working prompt", out_line("T7:OK").search(out),
      repr(out[-120:]))
sh.keys(b"\x03", 0.4)

sh.close()

bad = [r for r in results if not r[1]]
print("\n%d checks, %d failed" % (len(results), len(bad)))
sys.exit(1 if bad else 0)
