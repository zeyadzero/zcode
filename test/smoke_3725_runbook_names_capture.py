#!/usr/bin/env python3
"""smoke_3725: runbook names stay distinct after a full quit/relaunch, and the
recorder captures ALL tabs - every editor tab, and every terminal tab
(including ones opened mid-recording, like SSH tabs) - not just the focused one."""
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
# pages here include WebEngine; offscreen cannot render those, so use a real display when given
if not os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb3725-")

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication([])

from zcode import zrunbook  # noqa: E402
from zcode.runbookpanel import RunbookPanel  # noqa: E402
from zcode import terminal  # noqa: E402
from zcode.mainwindow import MainWindow  # noqa: E402
import zcode.runbookpanel as _rp  # noqa: E402
_rp.QMessageBox.information = lambda *a, **k: None
# a warning() here is a modal dialog the test never answers: the recording failed to start and
# the panel says so in a box. Record it so the reason lands as a red line instead of a hang.
WARNINGS = []
_rp.QMessageBox.warning = lambda *a, **k: (WARNINGS.append(str(a[2]) if len(a) > 2 else ""), None)[1]

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


class _Tabs:
    def count(self):
        return 1     # one idle terminal tab, so the panel does not refuse to record


class FakeTerm:
    def __init__(self):
        self.calls = []
        self.tabs = _Tabs()

    def set_runbook_hook(self, rc, env):
        self.calls.append(("hook", env["ZR_LOG"]))
        return []   # the real terminal returns the tabs it had to skip; none are skipped here

    def clear_runbook_hook(self):
        self.calls.append(("clear",))


def make_panel():
    ft = FakeTerm()
    panel = RunbookPanel(lambda: ft, lambda p: None)
    panel._ft = ft
    return panel


def session(panel, title):
    panel.title.setText(title)
    panel.start()
    log = panel._log
    zrunbook.append_edit(log, "/tmp/x-" + title + ".py", "+line\n", 1, 0,
                         explain={"new_file": True, "en": "e", "ar": "a", "points": []})
    panel.stop()
    return log


# ---- 1. three differently titled sessions, then a "relaunch" (new panel) ----
p1 = make_panel()
logs = [session(p1, t) for t in ("Alpha", "Beta", "Gamma")]
stamps = [os.path.basename(l)[:-6] for l in logs]
check("three sessions recorded with distinct stamps", len(set(stamps)) == 3)
check("hook set and cleared on the terminal per session",
      p1._ft.calls[0][0] == "hook" and p1._ft.calls[-1] == ("clear",))

p2 = make_panel()   # same data dir, fresh widget = app relaunch
rows = [p2.list.item(i) for i in range(p2.list.count())]
labels = [r.text() for r in rows]
check("relaunched panel lists all three sessions", len(rows) == 3)
check("all row labels distinct after relaunch", len(set(labels)) == 3)
check("every title visible in its row after relaunch",
      all(any(t in l for l in labels) for t in ("Alpha", "Beta", "Gamma")))
check("row data carries the real stamp for open/preview/rebuild",
      {r.data(0x0100) for r in rows} == set(stamps))  # 0x0100 = Qt.UserRole

# rapid same-second starts must still not collide
p3 = make_panel()
import zcode.runbookpanel as rp  # noqa: E402
rp.QMessageBox.information = lambda *a, **k: None
s1 = rp.datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
open(os.path.join(zrunbook.SESSIONS, s1 + ".jsonl"), "w").write("{}\n")
p3.title.setText("Delta")
p3.start()
check("same-second start picks a non-colliding stamp",
      p3._log is not None and os.path.basename(p3._log) != s1 + ".jsonl")
p3.stop()

# ---- 2. editor capture across ALL tabs (type in two background tabs) ----
import types
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

mw_like = type("Stub", (), {})()
for _m in ("_rb_editors", "_rb_label", "_rb_log_change"):
    setattr(mw_like, _m, types.MethodType(getattr(MainWindow, _m), mw_like))
eds = []
for name, path in (("e1", "/tmp/rb-a.py"), ("e2", "/tmp/rb-b.py"), ("e3", "/tmp/rb-c.py")):
    e = type("Ed", (), {})()
    e.file_path = path
    e._t = "base\n"
    e.text = lambda e=e: e._t
    eds.append(e)


class Tabs:
    def count(self):
        return len(eds)

    def widget(self, i):
        return eds[i]


mw_like.tabs = Tabs()
mw_like._rb_seen = {}
mw_like._rb_timer = type("T", (), {"isActive": lambda s: False, "start": lambda s: None, "stop": lambda s: None})()
panel = type("P", (), {})()
log2 = os.path.join(zrunbook.SESSIONS, "capture-test.jsonl")
panel.recording = lambda: log2
mw_like.runbook_panel = panel

MainWindow._runbook_begin(mw_like)
check("baseline taken for all three open editors", len(mw_like._rb_seen) == 3)
eds[1]._t = "base\nnew line in background tab 2\n"
eds[2]._t = "base\nanother line in background tab 3\n"
MainWindow._runbook_tick(mw_like, force=True)
rows = [json.loads(l) for l in open(log2)]
paths = {r["path"] for r in rows}
check("background tab 2 edit recorded", "/tmp/rb-b.py" in paths)
check("background tab 3 edit recorded", "/tmp/rb-c.py" in paths)
check("untouched tab 1 logged nothing", "/tmp/rb-a.py" not in paths)

# ---- 3. terminal hook covers every tab WITHOUT restarting it (3.74.0) ----
tmp = tempfile.mkdtemp(prefix="zc-rb3725t-")
spawned = []


def fake_spawn(self, rc_content=None, env_extra=None, force=False):
    spawned.append((id(self), bool(rc_content), (env_extra or {}).get("ZR_LOG")))
    self._spawned = True


orig = terminal.PtyTerminal.spawn_shell
orig_children = terminal.PtyTerminal.shell_children
orig_tail = terminal.PtyTerminal.prompt_tail
terminal.PtyTerminal.spawn_shell = fake_spawn
terminal.PtyTerminal.shell_children = lambda self: []
terminal.PtyTerminal.prompt_tail = lambda self: "zeyad@box:~$ "
try:
    tt = terminal.TerminalTabs(cwd="/tmp")
    tt.new_tab()
    check("two terminal tabs open, none hooked yet",
          tt.tabs.count() == 2 and all(not s[1] for s in spawned))
    log_x = os.path.join(tmp, "log-x")
    open(log_x + ".active", "w").close()
    skipped = tt.set_runbook_hook("RC", {"ZR_LOG": log_x, "ZR_PY": "/tmp/z.py"})
    tabs_now = [tt.tabs.widget(i) for i in range(tt.tabs.count())]
    check("no tab was respawned (live shells survive)", all(not s[1] for s in spawned))
    check("every idle tab hooked in place", all(getattr(t, "_rb_recording", False) for t in tabs_now))
    check("nothing skipped when all tabs idle", skipped == [])
    spawned.clear()
    t3 = tt.new_tab()   # e.g. an SSH Connect tab opened while recording
    check("tab opened mid-recording spawns hooked",
          any(s[0] == id(t3) and s[1] and s[2] == log_x for s in spawned))
    # a busy tab and a tab with unsent input are skipped untouched
    terminal.PtyTerminal.shell_children = lambda self: [999] if self is t3 else []
    terminal.PtyTerminal.prompt_tail = lambda self: "git sta" if self is tabs_now[0] else "zeyad@box:~$ "
    tabs_now[0]._rb_recording = False
    t3._rb_recording = False
    skipped = tt.set_runbook_hook("RC", {"ZR_LOG": log_x, "ZR_PY": "/tmp/z.py"})
    check("busy tab + unsent-input tab skipped, not restarted",
          len(skipped) == 2 and not tabs_now[0]._rb_recording and not t3._rb_recording)
    terminal.PtyTerminal.shell_children = lambda self: []
    terminal.PtyTerminal.prompt_tail = lambda self: "zeyad@box:~$ "
    tt.clear_runbook_hook()
    check("clear removes the .active gate file", not os.path.exists(log_x + ".active"))
    check("clear detaches idle hooked tabs (no respawn)",
          all(not getattr(t, "_rb_recording", False) for t in tabs_now))
finally:
    terminal.PtyTerminal.spawn_shell = orig
    terminal.PtyTerminal.shell_children = orig_children
    terminal.PtyTerminal.prompt_tail = orig_tail

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
check("no start-recording warning was raised", not WARNINGS)
if WARNINGS:
    for w in WARNINGS[:3]:
        print("   warning text:", w.replace("\n", " | ")[:300])
print("ALL CHECKS PASSED")
