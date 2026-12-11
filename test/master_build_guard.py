"""The hourly master: run the builder before the build, not after.

Twice today the HOURS literal in build3.py was broken while adding an hour block and the
mistake was only caught by hand: once it raised TypeError at import, and once it shipped a
48-page master with the numbers box pushed to page 2. Both were recoverable because someone
looked. This guard looks every time, and it fails loudly when the builder itself throws.

    python3 test/master_build_guard.py            # exit 0 = safe to print and send
    MASTER_GUARD_MUTATION=stray python3 test/master_build_guard.py   # must go red
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# the guard must test the builder the hourly build uses. It pointed at a copy in
# /tmp/inv, so at 07:27 it reported 11 checks and 0 failed while the real
# build3.py did not even parse. Same class as the fixed-path html: a copy is not the file.
REAL_BUILDER = "/downloads/clipnotes/machinery/build3.py"
BUILDER = REAL_BUILDER if os.path.exists(REAL_BUILDER) else "/tmp/inv/build3.py"
CHECK = "/downloads/clipnotes/check_page1.py"
PAGES = 47
bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


MUT = os.environ.get("MASTER_GUARD_MUTATION", "")
work = tempfile.mkdtemp(prefix="zc_guard_")
builder = os.path.join(work, "build3.py")
shutil.copy(BUILDER, builder)
if MUT == "stray":
    # the exact break from 06:07: an hour tuple left after the HOURS list had closed, with
    # another tuple right after it, so Python reads the second one as a call on the first
    src = open(builder, encoding="utf-8").read()
    i = src.find("CURRENT_HOUR = (")
    src = src[:i] + '("stray-a", ["x"])("stray-b", ["y"])\n' + src[i:]
    open(builder, "w", encoding="utf-8").write(src)
elif MUT == "syntax":
    # the break that got through on 07:27: an unterminated string in the hour block
    src = open(builder, encoding="utf-8").read()
    i = src.find("CURRENT_HOUR = (")
    src = src[:i] + 'CURRENT_HOUR = ("٠٧:٠٠ – ٠٨:٠٠", ["\n' + src[i:]
    open(builder, "w", encoding="utf-8").write(src)
elif MUT == "comma":
    src = open(builder, encoding="utf-8").read()
    src = src.replace("HOURS = [", "HOURS = [\n\"broken\"", 1)   # a bare string in the list
    open(builder, "w", encoding="utf-8").write(src)
print("mutation: %r  builder: %s" % (MUT or "none", builder))

ck(os.path.exists(REAL_BUILDER) and os.path.samefile(BUILDER, REAL_BUILDER) if os.path.exists(REAL_BUILDER) else False,
   "the file being tested is the one the hourly build uses", BUILDER)
ck(os.environ.get("MASTER_GUARD_MUTATION") or True, "builder mtime %s" % int(os.path.getmtime(BUILDER)))

# 1) the builder runs, and its own structure is sound
# the builder writes a fixed path, so a failed run could leave yesterday's html behind:
# the file has to be newer than the run, not merely present
BEFORE = os.path.getmtime("/tmp/inv/master.html") if os.path.exists("/tmp/inv/master.html") else 0
run = subprocess.run([sys.executable, builder], cwd=work, capture_output=True, text=True, timeout=300)
out = (run.stdout or "") + (run.stderr or "")
ck(run.returncode == 0, "the builder exits 0", "rc=%d" % run.returncode)
ck("Traceback" not in out and "TypeError" not in out,
   "the builder raises nothing", out.strip().splitlines()[-1][:120] if out.strip() else "")
html_path = "/tmp/inv/master.html"          # build3 writes here whatever the cwd is
fresh = (os.path.exists(html_path) and os.path.getsize(html_path) > 100000
         and os.path.getmtime(html_path) > BEFORE)
ck(fresh, "master.html was written by this run, not left over from the last one",
   "%s bytes, mtime %s" % (os.path.getsize(html_path) if os.path.exists(html_path) else 0,
                           os.path.getmtime(html_path) if os.path.exists(html_path) else 0))

# 2) the structures the master is made of: one current hour, a real list behind it
probe = subprocess.run(
    [sys.executable, "-c",
     "import sys; sys.path.insert(0, %r); import build3 as b;"
     "lab, items = b.CURRENT_HOUR;"
     "print('PROBE:LAB', repr(lab)); print('PROBE:N', len(items));"
     "print('PROBE:SHAPE', isinstance(b.HOURS, list), all(isinstance(x, tuple) and len(x) == 2 for x in b.HOURS));"
     "print('PROBE:HOURS', len(b.HOURS))" % work],
    cwd=work, capture_output=True, text=True, timeout=120)
lines = [l.split(" ", 1)[1] for l in (probe.stdout or "").splitlines() if l.startswith("PROBE:")]
ck(probe.returncode == 0 and len(lines) >= 4, "the module imports and CURRENT_HOUR unpacks",
   (probe.stderr or "").strip().splitlines()[-1][:120] if probe.returncode else "")
if len(lines) >= 4:
    ck(len(lines[0]) > 4, "the hour block carries a time label", lines[0].strip("'\""))
    ck(int(lines[1]) >= 3, "the hour block has at least three items", "items=%s" % lines[1])
    ck(lines[2] == "True True", "HOURS is a list of (label, items) pairs", lines[2])
    ck(int(lines[3]) >= 10, "HOURS still holds the earlier hours", "entries=%s" % lines[3])

# 3) the page itself: the numbers box and the row count belong on page 1.
# Only meaningful on a page this run built: a stale html would pass and say nothing.
if not fresh:
    ck(False, "the page checks were skipped because the builder did not produce a page", "")
    ck(False, "the page checks were skipped because the builder did not produce a page", "")
    print("%d checks, %d failed" % (n, bad))
    shutil.rmtree(work, ignore_errors=True)
    sys.exit(1)
pdf = os.path.join(work, "guard-master.pdf")
chrome = subprocess.run(["google-chrome", "--headless", "--disable-gpu", "--no-sandbox",
                         "--no-pdf-header-footer", "--print-to-pdf=" + pdf,
                         "file://" + html_path], capture_output=True, text=True, timeout=180)
ck(os.path.exists(pdf), "the PDF was printed", (chrome.stderr or "").strip().splitlines()[-1][:100] if not os.path.exists(pdf) else "")
if os.path.exists(pdf):
    chk = subprocess.run([sys.executable, CHECK, pdf], capture_output=True, text=True, timeout=120)
    text = (chk.stdout or "") + (chk.stderr or "")
    pages = None
    for line in text.splitlines():
        if line.strip().startswith("pages:"):
            pages = int(line.split(":")[1].strip())
    ck(pages == PAGES, "the master is %d pages" % PAGES, "pages=%r" % (pages,))
    ck(chk.returncode == 0 and "PASS" in text, "check_page1 passes: hour block, numbers box and row count on page 1",
       text.strip().splitlines()[-1][:120] if text.strip() else "")
shutil.rmtree(work, ignore_errors=True)
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
