"""Every Arabic half of an 'EN | AR' string must have balanced () and []. AST-based, so multi-line
(implicitly concatenated) strings and f-strings are checked as one string.
Usage: python3 tools/bracket_lint.py [files...]   (default: all of src/zcode)"""
import ast, re, sys, glob
AR = re.compile("[\u0600-\u06ff]"); PAIRS = {")": "(", "]": "["}
def balanced(s):
    s = re.sub(r"(?:^|(?<=[.:؛] ))\d+\) ", "", s)   # list numbering such as '1) '
    st = []
    for ch in s:
        if ch in "([": st.append(ch)
        elif ch in PAIRS:
            if not st or st.pop() != PAIRS[ch]: return False
    return not st
def strings(tree):
    inner = set(); doc = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            inner.update(id(v) for v in n.values)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body \
           and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
            doc.add(id(n.body[0].value))
    for n in ast.walk(tree):
        if id(n) in inner or id(n) in doc: continue
        if isinstance(n, ast.JoinedStr):
            txt = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
            yield n.lineno, txt
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            yield n.lineno, n.value
files = sys.argv[1:] or sorted(glob.glob("src/zcode/*.py")); bad = []; seen = set()
for f in files:
    tree = ast.parse(open(f, encoding="utf-8").read())
    for ln, t in strings(tree):
        if not AR.search(t) or (f, ln, t) in seen or "<html" in t or "\n    " in t: continue
        seen.add((f, ln, t))
        for part in t.split(" | "):
            if AR.search(part) and not balanced(part): bad.append(("%s:%d" % (f, ln), part.strip()[:90]))
for b in bad: print("UNBALANCED", b)
print("bracket_lint:", "FAIL %d" % len(bad) if bad else "OK")
sys.exit(1 if bad else 0)
