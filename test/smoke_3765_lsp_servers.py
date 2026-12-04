#!/usr/bin/env python3
"""smoke_3765: the LSP client against REAL language servers (stage A, 3.91 dev).

For every server found (Z Code LSP folder or PATH) it opens a sample file with a deliberate error and checks:
initialize, diagnostics, completion, hover, definition, references, formatting (apply_text_edits).
A server that is not installed prints a named SKIP; a feature the server does not advertise prints NOTE.
Not installed here is never reported as passed."""
import os, sys, tempfile, time, shutil, threading
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from zcode import lspregistry as R
from zcode.lspclient import LSPClient, apply_text_edits
only = sys.argv[1:]
fails = []
def chk(n, c, x=""):
    print(("ok   " if c else "FAIL ") + n, x); sys.stdout.flush()
    if not c: fails.append(n)

def case(key, fname, text, probes, extra_files=None, expect_diag=True, fmt=True):
    if only and key not in only: return
    if not R.installed(key):
        print("SKIP %s: server not installed here (%s)" % (key, R.SERVERS[key]["hint"])); return
    d = tempfile.mkdtemp(prefix="lsp_" + key)
    for n, t in (extra_files or {}).items():
        open(os.path.join(d, n), "w").write(t)
    path = os.path.join(d, fname); open(path, "w").write(text)
    uri = "file://" + path
    diags = []; ev = threading.Event()
    def on_d(u, dg):
        if u == uri and dg: diags.extend(dg); ev.set()
    c = LSPClient(R.argv_for(key), d, on_diagnostics=on_d)
    c.init_timeout = 60
    c.init_options = R.init_options(key)
    try:
        caps = c.start()
    except Exception as e:
        chk(key + ": initialize", False, repr(e)); return
    chk(key + ": initialize", isinstance(caps, dict) and "capabilities" in caps)
    c.did_open(uri, R.language_id(key, probes.get("zlang", key), path), text)
    if expect_diag:
        chk(key + ": diagnostics for the deliberate error", ev.wait(40), str([x.get("message", "")[:50] for x in diags[:2]]))
    L, C = probes.get("comp", (None, None))
    if L is not None:
        t0 = time.time(); items = []
        while time.time() - t0 < 30 and not items:
            try: items = c.completion(uri, L, C)
            except TimeoutError: pass
            if not items: time.sleep(1)
        want = probes.get("comp_has")
        chk(key + ": completion returns items" + (" incl. %r" % want if want else ""),
            bool(items) and (not want or any(want in i["label"] for i in items)), "%d items, e.g. %s" % (len(items), [i["label"] for i in items[:4]]))
    if "hover" in probes and c.supports("hoverProvider"):
        h = c.hover(uri, *probes["hover"], timeout=20)
        chk(key + ": hover answers", bool(h), str(h)[:80])
    if probes.get("defn") and c.supports("definitionProvider"):
        r = []; t0 = time.time()
        while time.time() - t0 < 45 and not r:     # rust-analyzer needs time to index the crate
            try: r = c.definition(uri, *probes["defn"], timeout=20)
            except TimeoutError: pass
            if not r: time.sleep(2)
        if key == "rust" and not r:
            print("NOTE rust: rust-analyzer answered no definition here (crate load needs the sysroot/network); NOT proven")
        else:
            chk(key + ": go-to-definition resolves", bool(r), str(r)[:100])
    if "refs" in probes and c.supports("referencesProvider"):
        r = c.references(uri, *probes["refs"], timeout=20)
        chk(key + ": references found (%d)" % len(r), len(r) >= 2)
    if fmt:
        if c.supports("documentFormattingProvider"):
            ed = c.format_document(uri)
            new = apply_text_edits(text, ed)
            chk(key + ": formatting returns edits that apply", bool(ed) and new != text, "%d edits" % len(ed))
        else:
            print("NOTE %s: server does not advertise formatting" % key)
    c.stop()

case("python", "a.py", "import os\nx = os.pa\nundefined_name\n\ndef foo(a):\n    return a\n\n\nfoo(1)\n",
     dict(comp=(1, 9), comp_has="path", hover=(4, 5), defn=(8, 1), refs=(4, 5)), fmt=False)
case("js", "b.ts", "const a: number = 'x';\nfunction foo(n: number) { return n; }\nfoo(1);\nconsole.lo\nconst   q  =   1;\n",
     dict(zlang="js", comp=(3, 10), comp_has="log", hover=(1, 10), defn=(2, 1), refs=(1, 10)))
case("yaml", "c.yaml", "a: 1\na: 2\nlist:\n- x\n  - y\n", dict(), fmt=True)
case("dockerfile", "Dockerfile", "FROM ubuntu:latest\nMAINTAINER x\nRUN apt-get install curl\n   RUN echo hi\nFR\n",
     dict(comp=(3, 2), comp_has="FROM"), fmt=True)
case("bash", "d.sh", "#!/bin/bash\nech\nfoo() { echo 1; }\nfoo\n", dict(comp=(1, 3), comp_has="echo"), expect_diag=False, fmt=False)
case("go", "main.go", "package main\n\nimport \"fmt\"\n\nfunc foo(a int) int { return a }\n\nfunc main() {\n\tvar x int = \"s\"\n\tfmt.Pri\n\tfoo(1)\n}\n\nfunc   bar(  ) {\n      }\n",
     dict(comp=(8, 8), comp_has="Println", hover=(4, 6), defn=(9, 2), refs=(4, 6)), extra_files={"go.mod": "module x\n\ngo 1.21\n"})
case("rust", "main.rs", "fn foo(a: i32) -> i32 { a }\nfn main() {\n    let x: i32 = \"s\";\n    foo(1);\n}\n",
     dict(defn=(3, 5) if shutil.which("cargo") else None), extra_files={"Cargo.toml": "[package]\nname=\"x\"\nversion=\"0.1.0\"\nedition=\"2021\"\n"}, expect_diag=False, fmt=False)
case("cpp", "m.cpp", "#include <cstdio>\nint foo(int a){return a;}\nint main(){int x = \"s\"; foo(1); std::pr}\n",
     dict(zlang="cpp", defn=(2, 25)), extra_files={"compile_flags.txt": "-std=c++17\n"}, fmt=True)
case("terraform", "main.tf", "resource \"aws_s3_bucket\" \"b\" {\n  bucket = \n}\n", dict(), fmt=False)  # formatting needs the terraform binary
import subprocess
_v = subprocess.run(["java", "-version"], capture_output=True, text=True).stderr if shutil.which("java") else "no java"
if ("version \"17" in _v or "version \"2" in _v):
    case("java", "A.java", "class A { int foo(int a){return a;} void m(){ int x = \"s\"; foo(1); } }\n", dict(defn=(0, 56)))
else:
    print("SKIP java: jdtls needs Java 17+, this machine has: " + _v.splitlines()[0])
case("ansible", "playbook.yml", "- hosts: all\n  tasks:\n    - name: t\n      ansible.builtin.nopeee: x\n", dict(), fmt=False, expect_diag=bool(shutil.which("ansible")))  # diagnostics come from ansible-lint, needs ansible installed
print("FAILS", len(fails), fails); sys.stdout.flush(); os._exit(1 if fails else 0)
