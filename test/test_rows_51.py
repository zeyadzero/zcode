"""Row 51 -- the window language equals the saved language before any panel is built.

mainwindow.py:207-216 reads QSettings("Zeyad", "Z Code").value("lang") and sets
i18n._CURRENT before the first panel exists. This measures that through the app:

  * every read of i18n.current_lang() during MainWindow construction is recorded, so the
    first consumer (the first panel that asks what language it is) is checked, not the
    final state of the window;
  * three startup orders, each in its own process with its own settings file:
      1. saved "ar", fresh config
      2. saved "ar" while the i18n module still holds "en" (a second window in a process)
      3. saved "en" while the i18n module still holds "ar" (the window must follow the
         saved value, not leftover state) -- the negative, so "ar" is not hardcoded.

Run: python3 test/test_rows_51.py        (offscreen; no display needed)
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHILD = os.path.join(HERE, "_row51_child.py")


def child(saved, stale, home):
    """One startup: write the settings, poison the module state, build the window."""
    from PyQt5.QtCore import QSettings
    s = QSettings("Zeyad", "Z Code")
    s.setValue("lang", saved)
    s.sync()
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from zcode import i18n
    i18n._CURRENT = stale

    seen = []
    real = i18n.current_lang

    def spy():
        v = real()
        seen.append(v)
        return v

    i18n.current_lang = spy
    # every module that did "from .i18n import current_lang" holds its own reference;
    # patch those too so no panel can bypass the recorder
    import zcode.devcmd as devcmd
    if hasattr(devcmd, "current_lang"):
        devcmd.current_lang = spy
    if os.environ.get("ROW51_MUTATION") == "no-read":
        # red proof: the code that reads the saved language is gone, so the window starts
        # on the module's leftover value -- exactly the defect the row describes
        import zcode.mainwindow as _mw

        class _NoRead(object):
            def __init__(self, *a, **k):
                pass

            def value(self, key, default=None):
                return default

            def setValue(self, *a, **k):
                pass

            def sync(self):
                pass

        _mw.QSettings = _NoRead
    from zcode.mainwindow import MainWindow
    w = MainWindow()
    out = {"lang_attr": w.lang, "first_read": seen[0] if seen else None,
           "reads": len(seen), "distinct": sorted(set(seen))}
    print("ROW51JSON " + json.dumps(out))


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    sys.path.insert(0, os.path.join(ROOT, "src"))
    child(sys.argv[2], sys.argv[3], os.environ["XDG_CONFIG_HOME"])
    sys.exit(0)

orders = [
    ("saved ar, fresh config", "ar", "en", "ar"),
    ("saved ar, module still en", "ar", "en", "ar"),
    ("saved en, module still ar", "en", "ar", "en"),
]
fails = []
for name, saved, stale, want in orders:
    home = tempfile.mkdtemp(prefix="row51-")
    env = dict(os.environ, XDG_CONFIG_HOME=home, QT_QPA_PLATFORM="offscreen")
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", saved, stale],
                       env=env, capture_output=True, text=True, timeout=240)
    line = [l for l in p.stdout.splitlines() if l.startswith("ROW51JSON ")]
    if not line:
        print("FAIL %-28s no output; stderr tail: %s" % (name, (p.stderr or "").strip()[-300:]))
        fails.append(name)
        continue
    d = json.loads(line[0][len("ROW51JSON "):])
    ok = d["first_read"] == want and d["distinct"] == [want] and d["lang_attr"] == want and d["reads"] > 0
    print("%s %-28s first read at panel build=%s  all reads=%s  w.lang=%s  (%d reads)"
          % ("OK  " if ok else "FAIL", name, d["first_read"], d["distinct"], d["lang_attr"], d["reads"]))
    if not ok:
        fails.append(name)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
