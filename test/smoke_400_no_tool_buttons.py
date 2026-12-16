#!/usr/bin/env python3
"""smoke_400 (row 400): a panel whose tool is missing still draws its buttons, disabled.

Seven panels returned before building their button row, so on a machine without the tool the
user saw one sentence and no sign of what the panel does: Compose (panels.py), Docker, K8s,
and the four security pages gitleaks / syft / trivy / hadolint (secpanel.py). The fix is one
helper, panels.no_tool_row(), called at all seven sites.

What is measured, per panel, with the tool reported missing:
  * the button row exists, and it holds the panel's FULL set of command buttons, by label;
  * every one of them is disabled;
  * every one of them carries its reason (a non-empty tooltip);
  * one visible line says where the tool comes from.

How each widget is found: the helper marks its buttons with objectName "noToolBtn", and the
test walks QPushButton.findChildren from the panel object it constructed itself. It prints the
count and the labels it actually found, so an empty row can never pass as a green.

A panel that cannot be constructed is a HARNESS ERROR (exit 2), not a failed check: a crash
in the harness must never be reported as a measurement.
"""
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
os.environ.setdefault("DISPLAY", ":99")

from PyQt5.QtWidgets import QApplication, QPushButton, QLabel

app = QApplication([])

import zcode.panels as panels
from zcode.i18n import T
from zcode.secpanel import SecretsPage, SBOMPage, TrivyPage, HadolintPage

# the tool is missing everywhere: this is the state the row is about
panels._which = lambda name: False
NO_TOOL = lambda name: False  # noqa: E731

CWD = lambda: tempfile.mkdtemp()  # noqa: E731

# label -> panel. The labels are what the panel draws when the tool IS there, so the missing
# state has to draw the same ones (row 400's lock condition).
CASES = [
    ("Compose", lambda: panels.ComposePanel(CWD), [
        "Up -d | تشغيل", "Down | إيقاف", "ps", "Logs | السجلات", "Restart | إعادة تشغيل",
        "Build | بناء", "Check .env | فحص .env",
        "Create .env from .env.example | إنشاء .env من .env.example"]),
    ("Docker", lambda: panels.DockerPanel(), [
        "ps", "Start | تشغيل", "Stop | إيقاف", "Logs | السجلات", "Remove | إزالة",
        "Refresh | تحديث", "Remove | إزالة", "Prune | تنظيف"]),
    ("K8s", lambda: panels.K8sPanel(CWD), [
        "Pods", "Services", "Deployments", "Nodes", "Events",
        "Apply current folder yaml | تطبيق YAML المجلد الحالي", "kind: create", "kind: delete"]),
    ("gitleaks", lambda: SecretsPage(CWD, which=NO_TOOL), ["Scan | فحص"]),
    ("syft", lambda: SBOMPage(CWD, which=NO_TOOL), ["Generate SBOM | إنشاء SBOM"]),
    ("trivy", lambda: TrivyPage(CWD, which=NO_TOOL), ["Scan | فحص"]),
    ("hadolint", lambda: HadolintPage(CWD, which=NO_TOOL), ["…", "Lint | فحص"]),
]

fails = 0
checked = 0
total_buttons = 0


def check(ok, what, got, want):
    global fails, checked
    checked += 1
    print("  %-52s %-30s %s" % (what, got, "OK" if ok else "FAIL (want %s)" % want))
    if not ok:
        fails += 1


for name, build, labels in CASES:
    print("[%s]" % name)
    try:
        panel = build()
        panel.resize(900, 600)
        panel.show()
        app.processEvents()
        app.processEvents()
    except Exception:
        print("HARNESS ERROR: could not build the %s panel" % name)
        traceback.print_exc()
        sys.stdout.flush()
        sys.exit(2)

    # found by objectName, walking the panel object this test constructed itself
    buttons = [b for b in panel.findChildren(QPushButton) if b.objectName() == "noToolBtn"]
    found = [b.text() for b in buttons]
    total_buttons += len(buttons)
    print("  found %d button(s) with objectName 'noToolBtn' under %s: %s"
          % (len(buttons), type(panel).__name__, found))

    check(len(buttons) == len(labels), "the row holds every command button",
          len(buttons), len(labels))
    check(sorted(found) == sorted(T(l) for l in labels), "the labels are the panel's own",
          "%d label(s)" % len(found), "the same %d" % len(labels))
    off = [b for b in buttons if not b.isEnabled()]
    check(len(off) == len(buttons), "every button is disabled", len(off), len(buttons))
    tipped = [b for b in buttons if (b.toolTip() or "").strip()]
    check(len(tipped) == len(buttons), "every button carries its reason", len(tipped), len(buttons))

    # one visible line saying where the tool comes from
    hints = [l for l in panel.findChildren(QLabel)
             if l.objectName() == "hint" and (l.text() or "").strip()
             and ("ثبّت" in l.text() or "Install" in l.text())]
    check(bool(hints), "a visible line says how to get the tool", len(hints), ">= 1")
    panel.close()

print("checked %d measurements over %d panels, %d buttons drawn" % (checked, len(CASES), total_buttons))
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.stdout.flush()
sys.exit(0 if not fails else 1)
