#!/usr/bin/env python3
"""Rows 157 and 158: the database admin dialogs follow a language change, both ways.

Row 157 built eleven candidate windows against a live PostgreSQL and found 9 of 10 following;
seven titles still showed both languages at once because the engine name was formatted into
an 'EN | AR' pair. Row 158 finished the sweep: 10 of 10, and the two causes were the button
wrapper being collected and a label written in one language.

This builds the admin dialogs that take only a backend, against the local PostgreSQL fixture
(127.0.0.1:5511, db zprobe, role zreader - machinery/pg-fixture.sh), leaves each one OPEN,
switches en -> ar -> en and reads the title and the buttons back each time.

    xvfb-run -a python3 test/audit_157_158_admin_dialogs.py
    ZC_MUTATE_157=1 xvfb-run -a python3 test/audit_157_158_admin_dialogs.py    # must go red
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_157")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QPushButton         # noqa: E402

app = QApplication([])

from zcode import i18n, dbclient, dbadminui                    # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_157", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


cfg = {"type": "PostgreSQL", "host": "127.0.0.1", "port": "5511", "db": "zprobe",
       "user": "zreader", "password": ""}
backend = dbclient.DBBackend(cfg)
try:
    backend.connect()
except Exception as ex:                                        # noqa: BLE001
    print("SKIP: the PostgreSQL fixture is not reachable (%s)" % ex)
    print("\n0 checks, 0 failed")
    sys.exit(0)

from zcode import aipanel                                       # noqa: E402

CLASSES = [dbadminui.SessionsDialog, dbadminui.UsersDialog, dbadminui.BackupDialog,
           dbadminui.RestoreDialog, dbadminui.RoutinesDialog, dbadminui.ViewsDialog,
           dbadminui.EventsDialog, dbadminui.SequencesTypesDialog,
           # row 158(a): the AI settings box's Save/Cancel kept English because the pair was
           # stored on the wrapper QDialogButtonBox.button() hands back, and it was collected
           aipanel.AISettingsDialog]

built = []
for cls in CLASSES:
    try:
        d = cls() if cls is aipanel.AISettingsDialog else cls(backend)
        d.show()
        app.processEvents()
        built.append((cls.__name__, d))
    except Exception as ex:                                    # noqa: BLE001
        print("note: %s could not be built here (%s)" % (cls.__name__, ex))

ck(len(built) >= 8, "1 the sweep built its windows", "%d of %d: %s"
   % (len(built), len(CLASSES), ", ".join(b[0] for b in built)))

if MUT:
    def switch(lang):
        i18n._CURRENT = lang
        for _name, d in built:
            for w in d.findChildren(object):
                try:
                    i18n.retranslate_tree(w)
                except Exception:
                    pass
else:
    def switch(lang):
        i18n._CURRENT = lang
        for _name, d in built:
            i18n.apply_language(d, lang, app, walk_tops=True)


def titles():
    return {name: d.windowTitle() for name, d in built}


def buttons():
    out = {}
    for name, d in built:
        out[name] = [b.text() for b in d.findChildren(QPushButton) if b.text().strip()]
    return out


switch("en")
app.processEvents()
t_en = titles()

switch("ar")
app.processEvents()
t_ar = titles()
b_ar = buttons()

switch("en")
app.processEvents()
t_en2 = titles()

# 2. every title is Arabic after the switch, and never carries both languages at once
mixed = [k for k, v in t_ar.items() if " | " in v or not AR.search(v)]
ck(not mixed, "2 every open dialog's title is Arabic, one language only", ", ".join(mixed) or "all Arabic")

# 3. and every button inside them is Arabic
# a button that is only punctuation ("…") is not a language, and a SQL function name
# ("nextval") is a value the sequence row carries, not a label this app translates
TECH = {"nextval", "currval", "setval"}
eng = []
for name, texts in b_ar.items():
    for t in texts:
        if not AR.search(t) and re.search(r"[A-Za-z]", t) and t.strip().lower() not in TECH:
            eng.append("%s:%r" % (name, t))
ck(not eng, "3 every button in those windows is Arabic after the switch", "; ".join(eng[:6]))

# 4. and the way back: the English titles come back
back = [k for k, v in t_en2.items() if v != t_en.get(k)]
ck(not back, "4 every window returns to its English title", ", ".join(back) or "all back")

print("\n%d checks, %d failed (%d windows)" % (n, bad, len(built)))
sys.exit(1 if bad else 0)
