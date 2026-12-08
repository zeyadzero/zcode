"""Row 71: every apt line in the source is either wired to a button or exempt on purpose.

The rule a person had to keep re-counting by hand, as a check: for each file under
src/zcode, every line that names an apt install is either
  - passed to clangd-style wiring (install_button(...) or a hint=... argument) as that
    same package list, or
  - listed in test/apt_exempt.txt with a reason.
Docstrings, comments and exception messages are not on screen, so they are skipped:
a button cannot be attached to a RuntimeError.

Exemption file format, one per line, tab separated:
    file<TAB>package list<TAB>reason
A line without a reason is a failure, so the file cannot become a place to hide work.
"""
import ast, io, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXEMPT = os.path.join(ROOT, "test", "apt_exempt.txt")
APT = re.compile(r"apt(?:-get)? install (?:-[A-Za-z-]+ )*([A-Za-z0-9.+_-]+(?: [A-Za-z0-9.+_-]+)*)")


def package_list(line):
    m = APT.search(line)
    if not m:
        return None
    pkgs = [t for t in m.group(1).split() if not t.startswith("-")]
    return " ".join(pkgs) if pkgs else None


def doc_and_raise_lines(tree):
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
               and isinstance(body[0].value.value, str):
                skip.update(range(body[0].lineno, (body[0].end_lineno or body[0].lineno) + 1))
        if isinstance(node, ast.Raise):
            skip.update(range(node.lineno, (getattr(node, "end_lineno", None) or node.lineno) + 1))
    return skip


def wired_literals(tree):
    """Package lists the file hands to install_button(...) or a hint= argument."""
    out = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        vals = []
        fn = node.func
        name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
        if name == "install_button" and node.args and isinstance(node.args[0], ast.Constant):
            vals.append(node.args[0].value)
        for kw in node.keywords:
            if kw.arg in ("hint", "apt") and isinstance(kw.value, ast.Constant):
                vals.append(kw.value.value)
        for v in vals:
            if isinstance(v, str):
                p = package_list(v)
                if p:
                    out.add(p)
    return out


NOT_WIRED = "not wired yet"


def ratchet_baseline():
    """The number of "not wired yet" entries the last commit allowed."""
    for line in io.open(EXEMPT, encoding="utf-8"):
        if line.startswith("# ratchet:"):
            return int(line.split("=", 1)[1].strip())
    return 0


def load_exempt():
    out = {}
    if not os.path.exists(EXEMPT):
        return out
    for line in io.open(EXEMPT, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3 or not parts[2].strip():
            print("FAIL exemption without a reason: %r" % line)
            out[("", "")] = ""
            continue
        out[(parts[0].strip(), parts[1].strip())] = parts[2].strip()
    return out


def main():
    exempt = load_exempt()
    fails, wired, skipped, exempt_lines = 0, 0, 0, 0
    seen = set()
    for name in sorted(os.listdir(os.path.join(ROOT, "src", "zcode"))):
        if not name.endswith(".py"):
            continue
        rel = "src/zcode/" + name
        src = io.open(os.path.join(ROOT, rel), encoding="utf-8").read()
        tree = ast.parse(src)
        skip = doc_and_raise_lines(tree)
        good = wired_literals(tree)
        for i, line in enumerate(src.splitlines(), 1):
            if "apt install" not in line and "apt-get install" not in line:
                continue
            if i in skip or line.strip().startswith("#"):
                skipped += 1
                continue
            pkgs = package_list(line)
            if not pkgs:
                skipped += 1
                continue
            seen.add((rel, pkgs))
            if pkgs in good:
                wired += 1
            elif (rel, pkgs) not in exempt:
                print("FAIL %s:%d names %r: no button and no exemption" % (rel, i, pkgs))
                fails += 1
            else:
                exempt_lines += 1
    used = exempt_lines   # lines, the same unit as wired: a bilingual pair is two lines
    for key in exempt:
        if key not in seen:
            print("STALE exemption %s %s: no such apt line any more" % key)
            fails += 1
    not_wired = len([1 for k, why in exempt.items() if why.strip().lower() == NOT_WIRED])
    base = ratchet_baseline()
    if not_wired > base:
        print("FAIL the list grew: %d entries say %r, the last commit allowed %d" % (not_wired, NOT_WIRED, base))
        fails += 1
    print("%d wired, %d exempt, %d not on screen, %d not wired yet (ratchet %d), %d failures"
          % (wired, used, skipped, not_wired, base, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
