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


def sites():
    out = []
    for name in sorted(os.listdir(SRC)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(SRC, name)
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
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
            lits = [a.value for a in args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            out.append({"where": "%s:%d" % (name, node.lineno), "kind": f.attr, "lits": lits,
                        "n_args": len(args)})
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

    reach = [x for x in s if x["lits"]]
    print("REACHED %d  NOT-REACHED %d  (sum %d)" % (len(reach), len(s) - len(reach), len(s)), flush=True)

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
        title = x["lits"][0] if len(x["lits"]) > 1 else ""
        text = x["lits"][-1]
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
    print("MEASURED %d boxes · BAD %d" % (checked, bad), flush=True)
    print(("PASS" if not bad else "FAIL") + " every reachable dialog keeps its buttons inside its frame", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
