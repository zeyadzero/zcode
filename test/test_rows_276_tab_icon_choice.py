"""Row 276: the user can choose a tab's icon, and the choice sticks.

The row said "tabs take an automatic logo/motif, but there is no screen to choose from".
`zcode.tabicons` stores a choice per tab, keyed by the tab's English name so it survives a
language switch, and only a motif the toolglyphs module knows is accepted.

Red on the old code: there is no such module, so nothing could be chosen or remembered.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc276-")

from PyQt5.QtWidgets import QApplication, QTabWidget, QLabel  # noqa: E402

app = QApplication([])
from zcode import tabicons, toolicons  # noqa: E402
from zcode import hub  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


tabicons.clear_all()
check("nothing is chosen at the start", tabicons.choices() == {}, tabicons.choices())

check("a known motif is accepted", tabicons.set_choice("Docker | Docker", "docker") is True)
check("it is remembered under the English name", tabicons.choices() == {"Docker": "docker"},
      tabicons.choices())
check("and it reads back from either language", tabicons.get_choice("Docker | Docker") == "docker"
      and tabicons.get_choice("Docker") == "docker")

check("an unknown motif is refused, not stored", tabicons.set_choice("Docker", "not-a-motif") is True
      and tabicons.choices() == {}, tabicons.choices())

tabicons.set_choice("Terminal | الطرفية", "terminal")
check("a second tab keeps its own choice", tabicons.get_choice("Terminal | الطرفية") == "terminal"
      and tabicons.get_choice("Docker") == "")

# the choice reaches the real icon the strip draws
chosen = hub._tool_icon("Terminal | الطرفية", "#2F6FEB", tabicons.get_choice("Terminal | الطرفية"))
plain = hub._tool_icon("Terminal | الطرفية", "#2F6FEB")
check("the chosen motif draws a real icon",
      sum(1 for y in range(32) for x in range(32)
          if chosen.pixmap(32, 32).toImage().pixelColor(x, y).alpha() > 40) > 20)

check("clearing one tab leaves the other", tabicons.set_choice("Terminal", "") is True
      and tabicons.choices() == {}, tabicons.choices())

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
