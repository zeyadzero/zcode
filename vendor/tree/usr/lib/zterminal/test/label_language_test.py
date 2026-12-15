"""Fail if a label or button text can only ever be English.

Every visible string has to reach the screen in the interface language. A
literal handed straight to Gtk.Label(label=...) or Gtk.Button(label=...) is
only safe when it is Arabic already, when the text table translates it
(zterminal.TEXT / DIALOG_TEXT), or when it is on the approved list below:
brand, commands, paths, key names and data values stay as they are.

Run: python3 test/label_language_test.py
"""
import ast
import os
import re
import sys

sys.path.insert(0, "/usr/lib/zterminal")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import zterminal as Z  # noqa: E402

AR = re.compile("[\u0600-\u06ff]")

ALLOWED = {
    "zterminal", "Monospace Regular", "Developed by Eng. Zeyad Hossam",
    "AR", "EN", "Ctrl", "Esc", "Tab", "Home", "End", "PgUp", "PgDn",
    "Z Dark", "SSH", "A-z", "cd", "hex", "loaded", "saved", "running",
    "Close", "OK", "Cancel", "|||", "c>", "~", "-", "|",
}
ALLOWED_PREFIX = ("gsettings ", "sudo ", "ssh ", "virsh ", "vmrun ",
                  "vagrant ", "bash ", "xdg-", "file://", "http://", "https://")


def is_allowed(s):
    s = s.strip()
    if not s or len(s) == 1:
        return True
    if AR.search(s):
        return True
    if s in ALLOWED or s.startswith(ALLOWED_PREFIX):
        return True
    # numbers, percentages and paths are values, not sentences
    if re.fullmatch(r"[0-9%.,:/ -]+", s):
        return True
    if s.startswith(("~/", "/")):
        return True
    # vim modes and the key legend are key names, which stay English
    if s.startswith(("INSERT", "NORMAL", "Esc: NORMAL")):
        return True
    if s in Z.TEXT or s in getattr(Z, "DIALOG_TEXT", {}):
        return True
    if s in getattr(Z, "SHORTCUT_LABELS", {}).values():
        return True
    if "<" in s and ">" in s:
        return True
    return False


def literal_args(tree):
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else (
            f.id if isinstance(f, ast.Name) else "")
        if isinstance(f, ast.Attribute) and name in (
                "Label", "Button", "CheckButton", "MenuItem"):
            for kw in node.keywords:
                if kw.arg == "label" and isinstance(kw.value, ast.Constant) \
                        and isinstance(kw.value.value, str):
                    out.append((node.lineno, kw.value.value))
            if node.args and isinstance(node.args[0], ast.Constant) and \
                    isinstance(node.args[0].value, str) and not node.keywords:
                out.append((node.lineno, node.args[0].value))
        if name == "set_text" and node.args and \
                isinstance(node.args[0], ast.Constant) and \
                isinstance(node.args[0].value, str):
            out.append((node.lineno, node.args[0].value))
        if name == "set_placeholder_text" and node.args and \
                isinstance(node.args[0], ast.Constant) and \
                isinstance(node.args[0].value, str):
            out.append((node.lineno, node.args[0].value))
    return out


def main():
    src = open("/usr/lib/zterminal/zterminal.py", encoding="utf-8").read()
    tree = ast.parse(src)
    ok = bad = 0
    for line, text in literal_args(tree):
        if is_allowed(text):
            ok += 1
        else:
            bad += 1
            print("FAIL line %d: %r is English and nothing translates it"
                  % (line, text[:70]))
    print("%d allowed, %d leaks" % (ok, bad))
    return _gate.finish("label_language_test", ok + bad, bad)


if __name__ == "__main__":
    sys.exit(main())
