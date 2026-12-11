"""Row 100 -- with Docker absent the Link map shows a full container map, and the canvas says
it is sample data.

Docker is not installed on this box, so the panel builds in exactly the state the row was
opened on. The test reads the canvas: the sample label is visible and in Arabic, the map has
the six sample containers and their networks, and pressing the demo/live button switches the
label with the mode.

Run: xvfb-run -a python3 test/test_rows_100.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import i18n  # noqa: E402
from zcode import linkpanel as L  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


check("100 docker really is absent", L.shutil.which("docker"), None)

i18n._CURRENT = "ar"
p = L.LinkPanel()
p.resize(1100, 700)
p.show()
app.processEvents()

check("100 the panel starts in sample mode", p.demo, True)
check("100 the sample label is on the canvas", p.sample_tag.isVisible(), True)
txt = p.sample_tag.text()
print("   label: %s" % txt)
check("100 the label says it is not his containers", "مش حاوياتك" in txt or "ليست حاوياتك" in txt, True)
check("100 the label is Arabic", any("\u0600" <= ch <= "\u06FF" for ch in txt), True)

# the sample map itself: six containers and their networks
demo = L.demo_graph()
names = [c["name"] for c in demo["containers"]]
nets = [n["name"] for n in demo["networks"]]
check("100 the sample map has its three networks", nets, ["frontend", "backend", "monitoring"])
print("   sample containers: %s" % ", ".join(names))
check("100 the sample map has its containers", len(names) >= 6, True)
check("100 redis is in it", "redis" in names, True)
check("100 postgres is in it", "postgres" in names, True)

# the mode button switches the label with the mode
p._toggle_demo()
app.processEvents()
check("100 turning sample mode off hides the label", p.sample_tag.isVisible(), False)
p._toggle_demo()
app.processEvents()
check("100 and back on shows it again", p.sample_tag.isVisible(), True)

# in English the same line is English, never both languages
i18n._CURRENT = "en"
p.set_lang("en")
app.processEvents()
en = p.sample_tag.text()
print("   label (en): %s" % en)
check("100 the English label has no Arabic", any("\u0600" <= ch <= "\u06FF" for ch in en), False)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
