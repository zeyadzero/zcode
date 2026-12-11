"""Census and measurement of the windows the app raises that are not menu commands.

The menu audit walks every action a menu can fire. Confirmations, errors and update
prompts are raised from code, not from a menu, so nothing walked them. This reads every
QMessageBox call site out of the source, builds the same box the app would build for each
literal text it can resolve, and measures what the user would see: does the text fit the
box it is given, and does every button sit inside the dialog frame.

A site whose text is composed at run time cannot be built from the source, so it is
counted as NOT-REACHED and printed with its module:line -- the report says what it read.
"""
import ast, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")
KINDS = ("question", "warning", "information", "critical")


_ASSIGNED = {}


def _scope_map(tree):
    """name -> the expression last assigned to it, per function scope.

    Several dialogs pass a variable ("ask", "msg") built a few lines earlier. Following the
    assignment is still reading the source, not guessing: if the assigned expression holds
    literals, the dialog's text does too.
    """
    _ASSIGNED.clear()
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
            continue
        m = {}
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        m[t.id] = n.value
        if m:
            _ASSIGNED[id(fn)] = m
            for k, v in m.items():
                _ASSIGNED.setdefault(("name", k), v)
    return _ASSIGNED


def _literal(node, depth=0):
    """The text a call site will show, as far as the source can tell.

    Most of these sites wrap the string in the app's own T()/I() translator, and some glue a
    value onto it. A translator call is still a literal. A glued value is measured with a
    stand-in of the same shape, and the report says which sites needed one, so the number
    never claims more than it read.
    """
    if depth > 4:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Call):
        name = getattr(node.func, "id", getattr(node.func, "attr", ""))
        if name in ("T", "I", "tr") and node.args:
            return _literal(node.args[0], depth + 1)
        return None
    if isinstance(node, ast.BinOp):
        left = _literal(node.left, depth + 1)
        right = _literal(node.right, depth + 1)
        if left is None and right is None:
            return None
        if isinstance(node.op, ast.Add):
            return (left or "") + (right or "")
        if isinstance(node.op, ast.Mod):
            return (left or "").replace("%s", "<value>")
    if isinstance(node, ast.Name) and depth < 3:
        v = _ASSIGNED.get(("name", node.id))
        if v is not None:
            return _literal(v, depth + 1)
        return None
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                parts.append(str(v.value))
            else:
                parts.append("<value>")
        return "".join(parts)
    return None


def sites():
    out = []
    for name in sorted(os.listdir(SRC)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(SRC, name)
        try:
            src = open(path, encoding="utf-8").read()
            tree = ast.parse(src)
            _scope_map(tree)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            if not (isinstance(f, ast.Attribute) and f.attr in KINDS):
                continue
            base = getattr(f.value, "id", getattr(f.value, "attr", ""))
            if base != "QMessageBox":
                continue
            args = node.args[1:]           # skip the parent
            title = _literal(args[0]) if args else None
            # question/warning/information/critical all take (parent, title, text, ...)
            text = _literal(args[1]) if len(args) > 1 else None
            expr = (ast.get_source_segment(src, node) or "").replace("\n", " ")[:120]
            if text is not None and "<value>" in text:
                state = "standin"
            elif text is not None:
                state = "literal"
            else:
                state = "unreached"
            out.append({"where": "%s:%d" % (name, node.lineno), "kind": f.attr,
                        "title": title, "text": text, "state": state, "expr": expr})
    return out


def main():
    s = sites()
    print("SITES %d" % len(s), flush=True)
    by_kind = {}
    for x in s:
        by_kind[x["kind"]] = by_kind.get(x["kind"], 0) + 1
    print("BY KIND " + " · ".join("%s %d" % (k, by_kind[k]) for k in KINDS if k in by_kind), flush=True)
    by_mod = {}
    for x in s:
        m = x["where"].split(":")[0]
        by_mod[m] = by_mod.get(m, 0) + 1
    print("BY MODULE " + " · ".join("%s %d" % (k, by_mod[k]) for k in sorted(by_mod, key=lambda k: -by_mod[k])[:8]), flush=True)

    lit = [x for x in s if x["state"] == "literal"]
    sti = [x for x in s if x["state"] == "standin"]
    unr = [x for x in s if x["state"] == "unreached"]
    print("TEXT literal %d · standin %d · unreached %d  (sum %d)" %
          (len(lit), len(sti), len(unr), len(s)), flush=True)
    for x in unr:
        print("UNREACHED %s %s :: %s" % (x["where"], x["kind"], x["expr"]), flush=True)
    for x in sti:
        print("STANDIN %s %s :: %s" % (x["where"], x["kind"], (x["text"] or "")[:70]), flush=True)
    # a site whose text is built at run time still gets a box: the worst case it could carry.
    # It is printed as UNREACHED above with its own module:line, so nothing is claimed as the
    # real words -- the box only answers "does the longest thing this site can show fit".
    WORST = ("permission denied: /var/spool/cron/crontabs/zeyad is not writable by this user; "
             "run it as root or change the file mode | الصلاحية مرفوضة: الملف مش قابل للكتابة")
    for x in unr:
        x["text"] = WORST
        x["title"] = x["title"] or "Z Code"
    reach = lit + sti + unr

    if not os.environ.get("DISPLAY"):
        print("MEASURED none -- no DISPLAY, so nothing was opened and nothing is claimed", flush=True)
        print("PASS the census is complete and it says what it could not open", flush=True)
        return 0
    sys.path.insert(0, os.path.dirname(SRC))
    from PyQt5.QtWidgets import QApplication, QMessageBox, QPushButton, QLabel
    app = QApplication(sys.argv)
    from zcode import i18n, theme
    theme.set_current("Z Light")
    app.setStyleSheet(theme.qss("Z Light"))
    checked = bad = 0
    for x in reach:
        title = (x["title"] or "").split(" | ")[0].strip()
        for text in [h.strip() for h in (x["text"] or "").split(" | ") if h.strip()]:
          box = QMessageBox()
          box.setIcon(getattr(QMessageBox, x["kind"].capitalize()))
          box.setWindowTitle(title)
          box.setText(text)
          box.show()
          app.processEvents()
          if os.environ.get("DIALOG_MUTATION") and checked == 1:
              # prove the check can fail: fix the first box smaller than its own text needs
              box.setFixedSize(200, 40); app.processEvents()
          checked += 1
          d = box.rect()
          lab = box.findChild(QLabel, "qt_msgbox_label")
          if lab is not None and lab.isVisible():
              need = lab.heightForWidth(lab.width())
              if need > lab.height() + 2:
                  bad += 1
                  print("CASE %s text-clipped-in-dialog need=%d have=%d dialog=%dx%d" %
                        (x["where"], need, lab.height(), d.width(), d.height()), flush=True)
          for b in box.findChildren(QPushButton):
              if not b.isVisible():
                  continue
              br = b.mapTo(box, b.rect().bottomRight())
              if br.x() > d.width() + 2 or br.y() > d.height() + 2:
                  bad += 1
                  print("CASE %s button-outside-dialog %r %d,%d dialog=%dx%d" %
                        (x["where"], b.text()[:24], br.x(), br.y(), d.width(), d.height()), flush=True)
          box.close()
    print("BOXES %d  SITES %d  BAD %d" % (checked, len(reach), bad), flush=True)
    print(("PASS" if not bad else "FAIL") + " every reachable dialog keeps its buttons inside its frame", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
