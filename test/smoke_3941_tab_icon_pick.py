# -*- coding: utf-8 -*-
"""Row 276: the user picks a tool tab's icon from a real screen.

tabicons already stored and applied a choice; the row's gap was that no screen existed. This
drives the screen: the tab's right-click menu names the action, the picker offers every motif
the icons are drawn from, a pick is stored and shows on the tab, and «رجّع الأوتوماتيك»
puts the automatic icon back. The user's real settings are saved and restored.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from PyQt5.QtWidgets import QApplication, QMenu
app = QApplication(sys.argv[:1])
from zcode.mainwindow import MainWindow
from zcode.i18n import apply_language
from zcode import tabicons, toolicons
from zcode.tabiconpick import TabIconPicker


def clean(t):
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c"):
        t = t.replace(m, "")
    return t


# never leave the owner's real choices touched
from PyQt5.QtCore import QSettings
_st = QSettings("Zeyad", "Z Code")
_before = _st.value(tabicons.SETTINGS_KEY)

w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()
w.set_language("ar")          # the menu and the picker must read Arabic in Arabic mode
app.processEvents()

idx = 0
label = w.tools_tabs.tabText(idx)
bar = w.tools_tabs.tabBar()

# the menu the right-click builds, without showing it
seen_actions = []
_orig = QMenu.exec_
QMenu.exec_ = lambda self, *a, **k: [seen_actions.append(x.text()) for x in self.actions()]
w._tool_tab_menu(bar.tabRect(idx).center())
QMenu.exec_ = _orig
print("   menu -> %r" % seen_actions)
check("the tab's menu offers the picker",
      any("اختيار أيقونة التاب" in clean(a) for a in seen_actions), seen_actions)

icon_before = bar.tabIcon(idx).pixmap(32, 32).toImage()

# the picker offers every motif and returns the pick
dlg = TabIconPicker(label, w)
print("   picker -> %d motif buttons, title %r" % (len(dlg.buttons), clean(dlg.windowTitle())))
check("the picker offers every motif the icons are drawn from",
      sorted(dlg.buttons) == sorted(toolicons.MOTIFS), len(dlg.buttons))
pick = toolicons.MOTIFS[0]
dlg._pick(pick)
check("choosing a motif is what the dialog returns", dlg.motif == pick, dlg.motif)

# stored, applied, and visible on the tab
tabicons.set_choice(label, pick)
w._apply_tool_tab_icons()
app.processEvents()
check("the choice is stored for this tab", tabicons.get_choice(label) == pick, tabicons.get_choice(label))
icon_after = bar.tabIcon(idx).pixmap(32, 32).toImage()
check("the tab's icon changed on screen", icon_after != icon_before)

# and the way back
dlg._auto()
check("«رجّع الأوتوماتيك» clears the pick in the dialog", dlg.motif == "")
tabicons.set_choice(label, "")
w._apply_tool_tab_icons()
app.processEvents()
check("clearing the choice returns the automatic icon", tabicons.get_choice(label) == "")
icon_back = bar.tabIcon(idx).pixmap(32, 32).toImage()
check("the tab is back to the icon it had before", icon_back == icon_before)

# the picker refuses a motif it does not know rather than storing a broken choice
tabicons.set_choice(label, "not-a-motif")
check("an unknown motif is refused, not stored", tabicons.get_choice(label) == "",
      tabicons.get_choice(label))

if _before is None:
    _st.remove(tabicons.SETTINGS_KEY)
else:
    _st.setValue(tabicons.SETTINGS_KEY, _before)
w.close()
print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
