#!/usr/bin/env python3
"""0.9.268: no English text reaches the interface through a widget setter.

The older guard (label_language_test.py) only looks at the label table and at
Gtk.Label/Gtk.Button text, so a string the app composes itself and pushes into
the path bar, the status line, a window title or a tooltip walked straight
past it: "find: 1 match(es) in /home/..." shipped in an Arabic window.

This test reads the source and checks every literal handed *directly* to a
text sink - set_text, set_markup, set_title, set_tooltip_text, Label(label=...),
Button(label=...), _show_note, _show_err - plus every literal that ar_num()
is asked to format. A literal that carries a Latin word and no Arabic has to
be on the short list below, which holds only commands, protocol names, keys,
symbols and file paths that must stay English.
"""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                   "zterminal.py")

ALLOWED = {
    "", " ", "%s", "%d", "%s %s", "%s %s %s", "-", "/", "~",
    "UTF-8", "SSH", "SFTP", "FTP", "FTPS", "ZMODEM", "VTE", "GTK", "AR",
    "TERM", "PATH", "HOME", "root", "bash", "zsh", "fish", "sh", "csh",
    "cd", "ls", "F4", "F7", "hex", "A-z", "c>", "Z Dark", "Z Light",
    "true", "false",
    # the command the app prints for the user to run
    "INSERT",
    "sudo update-alternatives --set x-terminal-emulator /usr/bin/zterminal",
    "zterminal", "zterminal - ", "zterminal -", "zterminal %s",
}

SINKS = [
    r"\.set_text\(\s*\"([^\"]*)\"",
    r"\.set_markup\(\s*\"([^\"]*)\"",
    r"\.set_title\(\s*\"([^\"]*)\"",
    r"\.set_tooltip_text\(\s*\"([^\"]*)\"",
    r"Gtk\.Label\(\s*label=\"([^\"]*)\"",
    r"Gtk\.Button\(\s*label=\"([^\"]*)\"",
    r"\._show_note\(\s*\"([^\"]*)\"",
    r"\._show_err\(\s*\"([^\"]*)\"",
    r"ar_num\(\s*self\.app,\s*\"([^\"]*)\"",
    r"ar_num\(\s*app,\s*\"([^\"]*)\"",
]

ARABIC = re.compile(r"[\u0600-\u06FF]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def shadowed_translator():
    """0.9.274: a local variable named t hides the t() string function for the
    whole function. The SSH dialog and the shell settings page both did it, so
    every t(self.app, ...) in them raised UnboundLocalError and the dialog
    never opened. Nothing caught it because the code parses fine."""
    import ast
    tree = ast.parse(open(SRC, encoding="utf-8").read())
    bad = []
    for fn in [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        assigns = {n.id for n in ast.walk(fn)
                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        if "t" not in assigns:
            continue
        if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
               and n.func.id == "t" for n in ast.walk(fn)):
            bad.append((fn.name, fn.lineno))
    for name, line in bad:
        print("SHADOW %d: %s assigns a local t and calls t()" % (line, name))
    return bad


def main():
    lines = open(SRC, encoding="utf-8").read().splitlines()
    leaks = []
    scanned = 0           # every literal found in a label/button/message sink
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("#"):
            continue
        for pat in SINKS:
            for m in re.finditer(pat, line):
                lit = m.group(1)
                scanned += 1
                # markup is not visible text: <b>zterminal %s</b> is the app
                # name in bold, not an English sentence
                lit_plain = re.sub(r"<[^>]+>", "", lit).strip()
                if lit_plain in ALLOWED or ARABIC.search(lit_plain):
                    continue
                if not LATIN_WORD.search(lit_plain):
                    continue
                leaks.append((i, lit))
    seen = set()
    for i, lit in leaks:
        if (i, lit) in seen:
            continue
        seen.add((i, lit))
        print("LEAK %d: %r" % (i, lit))
    shadow = shadowed_translator()
    print("%d sink literal(s) scanned, %d leak(s), %d function(s) shadow the "
          "t() translator" % (scanned, len(seen), len(shadow)))
    return _gate.finish("ui_strings_test", scanned + len(shadow),
                        len(seen) + len(shadow))


if __name__ == "__main__":
    sys.exit(main())
