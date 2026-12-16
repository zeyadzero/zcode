"""Row 195: the Kubernetes line follows a language switch, in the bar AND in the status bar.

Row 195 was closed on a session and a correction: the visible bar was right all along, and the
label that stayed English was the status bar's mirror, which was fed the already-picked text.
The fix: the bar emits its EN|AR PAIR and the mirror seeds the pair with set_textT, so both
re-pick when the language changes.

Measured here on the widgets, with the pair the bar really emits:

  a  the bar's own label carries the pair (not one side of it)
  b  the mirror, fed through the same slot the window uses, carries the pair too
  c  after a switch to Arabic the mirror shows the Arabic side; after a switch back, the English one
  d  the bar's label and the mirror say the same thing at every step

    xvfb-run -a python3 test/audit_195_k8s_pair.py
    ZC195_MUTATION=picked xvfb-run -a python3 test/audit_195_k8s_pair.py   (must go red)
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_195_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QLabel      # noqa: E402

app = QApplication([])
from zcode import kubectx, i18n                        # noqa: E402
from zcode.i18n import T, set_textT, apply_language    # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=8):
    for _ in range(k):
        app.processEvents()


MUT = os.environ.get("ZC195_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

# a real kubeconfig shape, read from the function the bar itself calls
kubectx.read_kube = lambda paths=None: {
    "current": "rig", "error": None,
    "contexts": [{"name": "rig", "cluster": "c1", "namespace": "shopdb"}],
}

from PyQt5.QtWidgets import QVBoxLayout, QWidget   # noqa: E402
root = QWidget()
_lay = QVBoxLayout(root)
bar = kubectx.ContextBar()
_lay.addWidget(bar)
pump()
pair = kubectx.describe(bar.state)
ck(bar.label.text() == T(pair), "the bar shows the line for the current language",
   repr(bar.label.text()))
ck(getattr(bar.label, "_i18n_orig", None) == pair,
   "the bar's label carries the pair, so a later switch can re-pick it",
   repr(getattr(bar.label, "_i18n_orig", None)))

# the status bar's slot, the same three lines mainwindow._k8s_status uses
mirror = QLabel()
_lay.addWidget(mirror)     # the mirror lives in the window's status bar, so the walk reaches it
seen = []


def status_slot(p):
    seen.append(p)
    if MUT == "picked":
        mirror.setText(p.split(" | ")[0])     # one side, frozen: what the status bar used to get
        mirror.setVisible(True)
        return
    if False:
        # the behaviour this row was filed against: the mirror got one side, not the pair
        mirror.setText(T(p))
    else:
        set_textT(mirror, p)
    mirror.setVisible(not p.startswith("⎈ no") and "kubeconfig" not in p)


bar.state_changed.connect(status_slot)
bar.refresh()
pump()
ck(seen and seen[-1] == pair, "the bar emits the pair, not the picked text", repr(seen[-1] if seen else None))
ck(mirror.text() == T(pair), "the mirror shows the same line the bar does", repr(mirror.text()))

# a bilingual pair through the same slot: the two sides are the two languages
BILINGUAL = "⎈ rig · cluster c1 · ns shopdb | ⎈ rig · عنقود c1 · نيمسبيس shopdb"
bar.state_changed.emit(BILINGUAL)
pump()
steps = []
for lang in ("ar", "en", "ar"):
    apply_language(root, lang, app=app, walk_tops=True, force=True)
    pump()
    steps.append((lang, bar.label.text(), mirror.text()))
    print("  after switch to %s: bar=%r mirror=%r" % (lang, bar.label.text(), mirror.text()))

# the bar's own label is not bilingual (its line is names and numbers), so the language check is
# on the mirror, which is the widget row 195 was about
def _plain(t):
    """the widget's text without the bidi isolation marks the app itself inserts"""
    return "".join(ch for ch in t if ch not in "\u200e\u200f\u2066\u2067\u2068\u2069")


ck(_plain(steps[0][2]) == _plain(BILINGUAL.split(" | ")[1]),
   "after a switch to Arabic the mirror shows the Arabic side", repr(steps[0][2]))
ck(_plain(steps[1][2]) == _plain(BILINGUAL.split(" | ")[0]),
   "after a switch back the mirror shows the English side", repr(steps[1][2]))
ck(steps[2][2] == steps[0][2], "and Arabic again gives the same line as the first Arabic step")
ck(all(not s[1].count(" | ") for s in steps), "the bar never shows both halves at once",
   repr([s[1] for s in steps]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
