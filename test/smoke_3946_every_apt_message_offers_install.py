"""Row 71: a debug panel message that names an apt command must offer it.

The PHP message shipped without a hint while gdb, Java, Go and C# had one,
so the one message a PHP user sees was the only dead end. This checks the
rule over the source: every self._say(...) whose text names
`sudo apt install X` must pass hint="sudo apt install X".
"""
import ast, io, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

SRC = os.path.join(ROOT, "src", "zcode", "debugpanel.py")
APT = re.compile(r"sudo apt install ([A-Za-z0-9.+_-]+(?: [A-Za-z0-9.+_-]+)*)")


def say_calls():
    tree = ast.parse(io.open(SRC, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if not (isinstance(fn, ast.Attribute) and fn.attr == "_say"):
            continue
        text = " ".join(
            s.value for s in ast.walk(node)
            if isinstance(s, ast.Constant) and isinstance(s.value, str)
        )
        hints = [k.value.value for k in node.keywords
                 if k.arg == "hint" and isinstance(k.value, ast.Constant)]
        yield node.lineno, text, hints


def main():
    fails, checked, with_apt = 0, 0, 0
    for lineno, text, hints in say_calls():
        checked += 1
        found = APT.findall(text)
        if not found:
            if hints:
                print("FAIL line %d: hint given but no apt command in the message" % lineno)
                fails += 1
            continue
        with_apt += 1
        want = "sudo apt install " + found[0]
        if not hints:
            print("FAIL line %d: message names %r but passes no hint" % (lineno, want))
            fails += 1
        elif hints[0] != want:
            print("FAIL line %d: hint %r != %r" % (lineno, hints[0], want))
            fails += 1
    if with_apt < 4:
        print("FAIL only %d messages with an apt command, expected at least 4" % with_apt)
        fails += 1
    if checked < 8:
        print("FAIL only %d _say calls found, expected at least 8" % checked)
        fails += 1
    print("%d _say calls, %d name an apt command, %d failures" % (checked, with_apt, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
