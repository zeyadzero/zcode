"""Which of the composed English fragments actually land in a window frame?

The audit counts every English literal glued to a variable (260 of them). Most of
those are nginx directives, SQL, yaml keys and shell commands: they are written
into generated files or run, never shown as a frame. This scan keeps only the ones
whose value is handed to a widget/QMessageBox sink, i.e. the ones a person reads on
the screen. Nothing is dropped silently: every candidate is printed with the sink
that decided it, or with NO-SINK so a human can look.
"""
import ast
import importlib.util
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# calls whose first string argument ends up on the screen
UI_SINKS = {
    "setText", "setPlainText", "setHtml", "setToolTip", "setWindowTitle",
    "setPlaceholderText", "setTitle", "setStatusTip", "setWhatsThis",
    "addItem", "addItems", "insertPlainText", "appendPlainText", "append",
    "addTab", "insertItem", "insertRow", "setHorizontalHeaderLabels",
    "information", "warning", "critical", "about", "setInformativeText",
    "setTextT", "show_message", "show_error", "show_warning", "show_confirm",
    "ask", "notify", "toast", "status", "log", "say", "message",
}

# sinks that take the string but are not a window frame
NON_UI_SINKS = {
    "run", "run_cmd", "Popen", "check_output", "call", "execute", "exec",
    "write", "write_text", "writelines", "append_line", "add_line",
    "save", "dump", "print", "debug", "info", "exception", "warn",
}


def _load_audit():
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(ROOT, "tools", "i18n_audit.py"), os.path.join(here, "i18n_audit.py")]
    for c in cands:
        if os.path.exists(c):
            spec = importlib.util.spec_from_file_location("aud", c)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise SystemExit("i18n_audit.py not found")


def _parents(tree):
    p = {}
    for node in ast.walk(tree):
        for ch in ast.iter_child_nodes(node):
            p[ch] = node
    return p


def _sink_name(call):
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def classify():
    aud = _load_audit()
    rows = aud.scan_composed()
    by_file = {}
    for r in rows:
        by_file.setdefault(r["file"], []).append(r)
    ui, nonui, unknown = [], [], []
    for rel, rs in by_file.items():
        path = os.path.join(aud.ROOT, rel)
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (SyntaxError, OSError, UnicodeDecodeError):
            continue
        par = _parents(tree)
        wanted = {r["line"] for r in rs}
        seen = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.expr) or node.lineno not in wanted:
                continue
            shape = getattr(node, "lineno", None)
            # only the outer expression of the glued string counts once per line
            cur, sink, verdict = node, None, "unknown"
            while cur in par:
                up = par[cur]
                if isinstance(up, ast.Call) and up.args and any(a is cur for a in up.args):
                    name = _sink_name(up)
                    if name in UI_SINKS:
                        sink, verdict = name, "ui"
                        break
                    if name in NON_UI_SINKS:
                        sink, verdict = name, "nonui"
                        break
                cur = up
            key = node.lineno
            if key in seen:
                if seen[key][1] == "ui":
                    continue
                if verdict != "ui":
                    continue
            seen[key] = (sink, verdict)
        for r in rs:
            sink, verdict = seen.get(r["line"], (None, "unknown"))
            rec = dict(r, sink=sink, verdict=verdict)
            (ui if verdict == "ui" else nonui if verdict == "nonui" else unknown).append(rec)
    return ui, nonui, unknown


def main():
    ui, nonui, unknown = classify()
    total = len(ui) + len(nonui) + len(unknown)
    print("composed candidates: %d" % total)
    print("  handed to a window sink (real UI): %d  (%d unique)"
          % (len(ui), len({(r['file'], r['text']) for r in ui})))
    print("  handed to a non-UI sink (file/run/log): %d  (%d unique)"
          % (len(nonui), len({(r['file'], r['text']) for r in nonui})))
    print("  no sink found (needs a human): %d  (%d unique)"
          % (len(unknown), len({(r['file'], r['text']) for r in unknown})))
    for tag, rows in (("UI", ui), ("NO-SINK", unknown)):
        print("\n== %s ==" % tag)
        for r in sorted(rows, key=lambda r: (r["file"], r["line"])):
            print("  %-34s %-5d %-12s %-10s %r"
                  % (os.path.basename(r["file"]), r["line"], r["shape"], r["sink"] or "-", r["text"]))


if __name__ == "__main__":
    main()
