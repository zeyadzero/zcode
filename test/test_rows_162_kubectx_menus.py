"""Row 162 (the kubectx half) -- the context and namespace menus can be driven.

Both menus were built inline and ended in exec_ on the button's position, so a rig that went
through them waited for a click. `_build_contexts_menu()` and `_build_namespaces_menu(names)`
now return the menu; show_contexts/show_namespaces only place it.

Red on the old code: neither builder exists.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMenu, QWidget, QToolButton

app = QApplication([])
from zcode.kubectx import ContextBar as _KP

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeSelf(QWidget):
    """The state the two menus read, without a kubectl on the machine."""
    def __init__(self):
        super().__init__()
        self.ctx_btn = QToolButton(self)
        self.ns_btn = QToolButton(self)
        self.state = {"current": "prod", "contexts": [
            {"name": "prod", "cluster": "c1", "namespace": "web"},
            {"name": "dev", "cluster": "c2", "namespace": "apps"},
        ]}
        self.picked = []
        self.refresh = lambda: None
        self.current = lambda: self.state["current"]
        self.current_namespace = lambda: "web"
        self._pick_context = lambda n: self.picked.append(("ctx", n))
        self._pick_ns = lambda n: self.picked.append(("ns", n))


me = FakeSelf()
me._build_contexts_menu = _KP._build_contexts_menu.__get__(me, FakeSelf)
me._build_namespaces_menu = _KP._build_namespaces_menu.__get__(me, FakeSelf)
me.show_contexts = _KP.show_contexts.__get__(me, FakeSelf)

m = me._build_contexts_menu()
check("162 the contexts menu is a QMenu", isinstance(m, QMenu), True)
texts = [a.text() for a in m.actions()]
check("162 one action per context", len(texts), 2)
check("162 the current context is ticked", [t for t in texts if t.startswith("✓")], [t for t in texts if "prod" in t])
check("162 the label carries both languages until the walk picks one",
      all(" | " in t for t in texts), True)

dev = [a for a in m.actions() if "dev" in a.text()][0]
dev.trigger()
check("162 pressing another context picks it", me.picked, [("ctx", "dev")])

# an empty context list is an empty menu, not a crash
me.state["contexts"] = []
check("162 no contexts means an empty menu", len(me._build_contexts_menu().actions()), 0)

m = me._build_namespaces_menu(["web", "apps", "kube-system"])
ns = [a.text() for a in m.actions()]
check("162 one action per namespace", len(ns), 3)
check("162 the current namespace is ticked", [t for t in ns if t.startswith("✓")], [t for t in ns if "web" in t])
[a for a in m.actions() if "kube-system" in a.text()][0].trigger()
check("162 pressing a namespace picks it", me.picked[-1], ("ns", "kube-system"))

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
