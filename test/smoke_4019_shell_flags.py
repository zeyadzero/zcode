"""Row 71 / shell completion: a flag being typed is completed from the command's
own man page or --help, and a plain word never waits on one.

The parser is fed a page it did not have to fetch, so the test is about the rule,
not about this machine's man pages; then one real command is asked for its flags
to prove the real path answers and answers fast.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode import completion, manflags

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


FAKE = {
    "--create": {"text": "create an archive", "line": 1, "src": "man"},
    "--extract": {"text": "extract files", "line": 2, "src": "man"},
    "--list": {"text": "list the contents of an archive", "line": 3, "src": "man"},
    "-z": {"text": "filter through gzip", "line": 4, "src": "man"},
    "-v": {"text": "verbose", "line": 5, "src": "help"},
    "-zv": {"text": "filter through gzip, verbose", "line": 6, "src": "man"},
}
asked = []
real_options = manflags.options


def fake_options(cmd):
    asked.append(cmd)
    return dict(FAKE)


manflags.options = fake_options

out = completion.shell_flag_suggestions("tar --")
labels = [s.label for s in out]
ck(len(out) == 3, "typing -- offers the three long flags (%d)" % len(out))
ck(all(l.startswith("--") for l in labels), "every suggestion is a long flag")
ck(asked == ["tar"], "the command name is what gets looked up: %r" % (asked,))

out = completion.shell_flag_suggestions("tar --e")
ck([s.label.split("  ")[0] for s in out] == ["--extract"], "a prefix narrows to the one flag")
ck(out and out[0].insert == "xtract", "the inserted text is only what is missing")

out = completion.shell_flag_suggestions("tar --create")
ck(out == [] or all(s.label.split("  ")[0] != "--create" for s in out),
   "a flag already typed in full is not offered again")

out = completion.shell_flag_suggestions("tar -z")
ck([s.label.split("  ")[0] for s in out] == ["-zv"], "short flags complete too: -z offers -zv")
ck(out and "filter through gzip, verbose" in out[0].label, "the description travels with the flag")
out = completion.shell_flag_suggestions("tar -z")
ck(all(s.label.split("  ")[0] != "-z" for s in out), "a flag typed in full is not offered back")

out = completion.shell_flag_suggestions("tar ")
ck(out == [], "a plain word does not ask for flags")
out = completion.shell_flag_suggestions("tar -")
ck(out == [], "one dash alone does not ask either")

asked.clear()
out = completion.shell_flag_suggestions("cd /srv/shop\ntar --e")
ck([s.label.split("  ")[0] for s in out] == ["--extract"],
   "a command on a new line completes too (a shell line is not always the first one)")
ck(asked == ["tar"], "and it is tar that gets looked up: %r" % (asked,))

asked.clear()
out = completion.shell_flag_suggestions("ls | grep --c")
ck(asked == ["grep"], "after a pipe the command after it is the one looked up: %r" % (asked,))

out = completion.shell_flag_suggestions("tar --", limit=1)
ck(len(out) == 1, "the limit is honoured")

long_desc = "x" * 300
manflags.options = lambda cmd: {"--long": {"text": long_desc, "line": 1, "src": "man"}}
out = completion.shell_flag_suggestions("tool --lo")
ck(out and out[0].label == "--long  " + long_desc, "a long description is kept whole in the label, not cut")

manflags.options = real_options
t0 = time.time()
real = completion.shell_flag_suggestions("tar --")
secs = time.time() - t0
ck(isinstance(real, list), "the real path returns a list")
ck(secs < 20.0, "the real lookup answers in %.2fs" % secs)
print("real tar flags offered: %d, first three: %r"
      % (len(real), [s.label.split("  ")[0] for s in real[:3]]))

manflags.options = lambda cmd: (_ for _ in ()).throw(RuntimeError("no man"))
out = completion.shell_flag_suggestions("tar --")
ck(out == [], "a command whose page cannot be read offers nothing instead of raising")
manflags.options = real_options

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
