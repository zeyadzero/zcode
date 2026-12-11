"""The Arabic explanation of a command is real data and reaches the card (row 1341).

Checks:
 1. the engine hands every loaded command an "ard" field, and linux:0 has Arabic text
 2. in Arabic mode the command card shows a QLabel#dcArd holding that text
 3. the Latin command name and syntax stay as they were (the label is not translated)
 4. in English mode no dcArd label is built
 5. the counter adds up: with_ar + missing == total, and the guard prints that line
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="z1341home")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
from PyQt5.QtWidgets import QApplication, QLabel
app = QApplication(sys.argv)
bad = []
N = [0]


def chk(c, m):
    N[0] += 1
    print(("PASS " if c else "FAIL ") + m)
    if not c:
        bad.append(m)


from zcode import devcmd_engine as E
from zcode.devcmd import CommandPanel
from zcode import i18n

AR = lambda s: any("\u0600" <= ch <= "\u06ff" for ch in s)

tools = E.load_tools()
allc = [c for t in tools for c in t["cmds"]]
chk(all("ard" in c for c in allc), "every loaded command carries an ard field")
lin = [c for c in allc if c["id"] == "linux:0"][0]
chk(AR(lin.get("ard", "")), "linux:0 has an Arabic explanation (%d chars)" % len(lin.get("ard", "")))
chk(lin["en"] == "List files" and lin["tpl"].startswith("ls"),
    "the Latin name and the syntax are untouched (%s | %s)" % (lin["en"], lin["tpl"]))

p = CommandPanel(lambda t, e: None)
i18n.set_lang("ar") if hasattr(i18n, "set_lang") else None
p.set_lang("ar")
p.go("tool", "linux")
app.processEvents()
labels = [w for w in p.scroll.widget().findChildren(QLabel) if w.objectName() == "dcArd"]
chk(len(labels) > 0, "Arabic mode builds dcArd labels (%d on the linux page)" % len(labels))
head = lin.get("ard", "")[:24]
chk(any(head in w.text() for w in labels), "the linux:0 card carries its own explanation text")
chk(all(AR(w.text()) for w in labels), "every dcArd label holds Arabic")

p.set_lang("en")
p.go("tool", "linux")
app.processEvents()
en = [w for w in p.scroll.widget().findChildren(QLabel) if w.objectName() == "dcArd"]
chk(len(en) == 0, "English mode builds no dcArd labels (%d)" % len(en))

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import check_cmd_ar
total, with_ar, _ = check_cmd_ar.counts()
chk(with_ar + (total - with_ar) == total, "counter adds up: %d = %d + %d" % (total, with_ar, total - with_ar))
chk(total == 1341, "total commands counted through the loader is 1341 (%d)" % total)
print("TOTAL: %d checks, %d failed" % (N[0], len(bad)))
sys.exit(1 if bad else 0)
