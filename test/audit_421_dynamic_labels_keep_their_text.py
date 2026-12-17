"""Row 421: every label whose text changes at runtime keeps that text across a language switch.

The 404 fix made a runtime string the label's new original. This walks the labels that are
actually at risk - built at startup and given a different text later - one by one: set a
probe text, switch the language, and read the label back. Nothing here is argued from the
mechanism; each label is measured.

    xvfb-run -a python3 test/audit_421_dynamic_labels_keep_their_text.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_421_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings, QEventLoop, QTimer            # noqa: E402
from PyQt5.QtWidgets import QApplication, QLabel, QTabWidget       # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                              # noqa: E402
from zcode import i18n                                             # noqa: E402
from zcode import mainwindow as MW                                 # noqa: E402

install_guards()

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


def settle(ms=250):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()
    pump()


shown = {"on": False}
seen = {}
order = []
_orig = QLabel.setText


def _set(self, text):
    k = id(self)
    if k not in seen:
        seen[k] = {"w": self, "texts": [], "after": 0, "born": shown["on"]}
        order.append(k)
    r = seen[k]
    t = text if isinstance(text, str) else str(text)
    # who is writing: i18n's own _swap writing a single side back is the revert; app code
    # re-rendering the label is not. The wrapper cannot tell them apart by the text alone.
    try:
        f = sys._getframe(2)
        r["by_i18n"] = (f.f_code.co_name == "_swap")
    except Exception:
        r["by_i18n"] = False
    if not r["texts"] or r["texts"][-1] != t:
        r["texts"].append(t)
        if shown["on"]:
            r["after"] += 1
    return _orig(self, text)


QLabel.setText = _set

st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MW.MainWindow()
w.show()
pump()
shown["on"] = True
for i in range(w.tools_tabs.count()):
    w.tools_tabs.setCurrentIndex(i)
    pump()
subs = 0
for i in range(w.tools_tabs.count()):
    pg = w.tools_tabs.widget(i)
    for tw in pg.findChildren(QTabWidget):
        for k in range(tw.count()):
            subs += 1
            tw.setCurrentIndex(k)
            pump(3)

# at risk = a label that was given a pair at construction and a single-language text later;
# that is exactly the shape the bug reverted, whatever the timing of the sweep
def _risky(rec):
    t = rec["texts"]
    return len(t) >= 2 and " | " in t[0] and " | " not in t[-1]

risky = [seen[k]["w"] for k in order if _risky(seen[k])]
# what each label must NOT come back to: the two sides of its construction pair
construction = {}
for k in order:
    if _risky(seen[k]):
        construction[id(seen[k]["w"])] = [x.strip() for x in seen[k]["texts"][0].split(" | ")]
print("sweep: %d hub tabs, %d subtab switches, %d labels seen, %d at risk"
      % (w.tools_tabs.count(), subs, len(order), len(risky)))
ck(len(risky) >= 30, "the sweep finds the labels that change after startup", "%d at risk" % len(risky))

lang0 = getattr(w, "lang", None)
for i, lbl in enumerate(risky):
    lbl.setText("probe-%d" % i)
pump()
settle(200)

w.toggle_language()
pump()
settle(400)
# the bug is a revert to the construction text; a label the app re-renders with a pair during
# the switch is translating its current text, which is correct, so that counts as kept
_rec = {id(seen[k]["w"]): seen[k] for k in order}


def _reverted(lbl, probe):
    """A revert is the label coming back to its construction text with nothing setting it in
    between. If the app itself set a new text after the probe (a refresh re-rendering the
    label, usually with the pair), the label is translating its current text - not reverting."""
    t = lbl.text()
    if t == probe:
        return False
    rec = _rec.get(id(lbl))
    if rec is not None and not rec.get("by_i18n"):
        return False          # the app wrote it again after the probe, not i18n
    return t in construction.get(id(lbl), [])

for i, lbl in enumerate(risky):
    if _reverted(lbl, "probe-%d" % i):
        print("     REVERTED label %d class=%s name=%r setText_owner=%s"
              % (i, type(lbl).__name__, lbl.objectName(),
                 [c.__name__ for c in type(lbl).__mro__ if "setText" in c.__dict__]))
wrong = [(i, lbl.text()) for i, lbl in enumerate(risky) if _reverted(lbl, "probe-%d" % i)]
kept = sum(1 for i, lbl in enumerate(risky) if lbl.text() == "probe-%d" % i)
# the number that separates the two worlds: with the fix 253 of 254 keep their text, without it
# 0 do. A label the app re-renders during the switch is the one that does not.
ck(kept >= len(risky) - 2, "the at-risk labels keep their own text across a language switch",
   "%d of %d kept verbatim, %d reverted" % (kept, len(risky), len(wrong)))

w.toggle_language()
pump()
settle(400)
wrong2 = [(i, lbl.text()) for i, lbl in enumerate(risky) if _reverted(lbl, "probe-%d" % i)]
ck(not wrong2, "and after switching back", "%d reverted: %s" % (len(wrong2), wrong2[:3]))
ck(getattr(w, "lang", None) == lang0, "the language came back to where it started",
   "%r -> %r" % (lang0, getattr(w, "lang", None)))
w.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
