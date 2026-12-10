"""Self-test of the menu audit's judgement (test/audit_core.py).

The audit tool said "no visible effect" about actions that were working, three
times in one night: File > Open and friends (a stubbed dialog was read as
nothing), Markdown Preview (one browser full of text was read as an empty body),
and View > Theme > Z Dark / Help > Home (pressed while the app was already in
the state they move to).  A tool whose output is trusted needs known-bad cases
it must catch and known-good cases it must not flag.

  python3 test/selftest_audit_core.py            # the real core: must be green
  python3 test/selftest_audit_core.py --impl legacy   # the pre-fix rules: must be red

The legacy implementation below is the judgement as it stood at c4823cd^ ,
copied so the self-test can prove it catches the three bugs if they come back.
No display, no PyQt: every case is plain data.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MODE = "new"
if "--impl" in sys.argv:
    MODE = sys.argv[sys.argv.index("--impl") + 1]

import audit_core as AC


class Legacy(object):
    """The judgement before the fixes: no dialog exemption, body = widget count, no preconditions."""
    BAD = AC.BAD
    CONTENT_CLASSES = AC.CONTENT_CLASSES

    @staticmethod
    def judge_text(text, lang):
        return AC.judge_text(text, lang)

    @staticmethod
    def has_body(widgets):
        return len(widgets) >= 3

    @staticmethod
    def judge_dialog(cls_name, title, size, min_hint, widgets, lang, resized=True):
        out = []
        key = "%s %r" % (cls_name, title)
        if size[0] < min_hint[0] - 2 or size[1] < min_hint[1] - 2:
            out.append(("clipped-at-default-size", "%s size %dx%d < minimum hint %dx%d"
                        % (key, size[0], size[1], min_hint[0], min_hint[1])))
        if not Legacy.has_body(widgets):
            out.append(("empty-body", "%s has %d visible widgets" % (key, len(widgets))))
        return out

    @staticmethod
    def judge_action(before, after, opened, errs_delta):
        # the bug: the stub that answered "cancel" was not recorded, so a dialog
        # that did open left no trace in the snapshot and read as dead
        if after == before and errs_delta == 0:
            return [("no-visible-effect", "triggered: nothing changed")]
        return []

    @staticmethod
    def needs_theme_switch(name):
        return False

    @staticmethod
    def needs_home_switch(name, tab_count):
        return False

    @staticmethod
    def needs_zoom_precondition(name):
        return False


impl = AC if MODE == "new" else Legacy

BEFORE = (10, "", 2, 0, 5, 4, "Z Code", "Python", (0, 0), "edit", "en", False, 80, 0, 9, 0, 3, 0, (True,), 1)

# (case name, expected kinds, the call)
CASES = [
    # ---- known-bad: the tool has to catch these ----
    ("dead action is flagged", ["no-visible-effect"],
     lambda: impl.judge_action(BEFORE, BEFORE, [], 0)),
    ("empty dialog is flagged", ["empty-body"],
     lambda: impl.judge_dialog("QDialog", "About", (400, 300), (300, 200),
                               [("QWidget", ""), ("QWidget", "")], "en")),
    ("a dialog sized too small on purpose is flagged", ["clipped-at-default-size"],
     lambda: impl.judge_dialog("QDialog", "Settings", (200, 100), (400, 300),
                               [("QLabel", "a"), ("QLabel", "b"), ("QLabel", "c")], "en", True)),
    ("a dialog Qt has not sized yet is not clipped", [],
     lambda: impl.judge_dialog("QDialog", "About", (100, 30), (332, 300),
                               [("QLabel", "a"), ("QLabel", "b"), ("QLabel", "c")], "en", False)),
    ("an unformatted %s is flagged", ["placeholder/test-text"],
     lambda: impl.judge_text("Line %s could not be opened", "en")),
    ("both languages in one label is flagged", ["both-languages"],
     lambda: impl.judge_text("Open File | فتح ملف", "ar")),
    ("test path in visible text is flagged", ["placeholder/test-text"],
     lambda: impl.judge_text("/tmp/zc_other/x.py", "en")),

    # ---- known-good: the tool must not flag these ----
    ("dialog opened through a stub is not dead", [],
     lambda: impl.judge_action(BEFORE, BEFORE, ["QFileDialog.getOpenFileName"], 0)),
    ("one browser full of text is a body", [],
     lambda: impl.judge_dialog("QDialog", "Markdown Preview", (720, 640), (600, 400),
                               [("QTextBrowser", "# Title\n\nsome body text")], "en")),
    ("an editor with text is a body", [],
     lambda: impl.judge_dialog("QDialog", "Commit", (600, 400), (500, 300),
                               [("QPlainTextEdit", "fix: the thing")], "en")),
    ("three plain widgets are a body", [],
     lambda: impl.judge_dialog("QDialog", "Ask", (400, 300), (300, 200),
                               [("QLabel", "a"), ("QLineEdit", "b"), ("QPushButton", "c")], "en")),
    ("DAP's {name} token in its own label is not a placeholder", [],
     lambda: impl.judge_text("Log message: prints and keeps running, never stops (use {name} for a value)", "en")),
    ("a real name is not a placeholder", [],
     lambda: impl.judge_text("kubectl: get pods -n prod", "en")),
    ("a real em dash label is not a placeholder", [],
     lambda: impl.judge_text("Link — open in browser", "en")),
    ("a code example with a pipe is not a pair", [],
     lambda: impl.judge_text("i == 3 | x > 10", "ar")),
    ("an English label in ar mode is not a pair", [],
     lambda: impl.judge_text("kubectl: get pods | grep web", "ar")),
    ("an English label in en mode is fine", [],
     lambda: impl.judge_text("Open File", "en")),
    ("theme action needs the other theme first", [True],
     lambda: [impl.needs_theme_switch("View > Theme > Z Dark")]),
    ("a non-theme action needs no switch", [False],
     lambda: [impl.needs_theme_switch("File > New")]),
    ("Home needs another tab first", [True],
     lambda: [impl.needs_home_switch("Go > Home", 3)]),
    ("Home is found in Arabic too", [True],
     lambda: [impl.needs_home_switch("مساعدة > البداية", 3)]),
    ("Zoom Reset is found in Arabic too", [True],
     lambda: [impl.needs_zoom_precondition("عرض > العرض > حجم الخط الأصلي")]),
    ("Zoom Reset is found in English", [True],
     lambda: [impl.needs_zoom_precondition("View > Display > Zoom Reset")]),
    ("Home with one tab needs no switch", [False],
     lambda: [impl.needs_home_switch("Go > Home", 1)]),
]


def kinds_of(found):
    """Finding tuples -> their kinds; plain booleans (the precondition rules) pass through."""
    return [f[0] if isinstance(f, tuple) else f for f in found]


def main():
    print("impl:", MODE, "| cases:", len(CASES))
    bad = 0
    for name, want, call in CASES:
        got = kinds_of(call())
        ok = got == want
        if not ok:
            bad += 1
        print("%s %-46s want=%-28s got=%s" % ("PASS" if ok else "FAIL", name, want, got))
    print("SELFTEST %s: %d/%d cases" % ("GREEN" if bad == 0 else "RED", len(CASES) - bad, len(CASES)))
    if MODE == "new":
        return 0 if bad == 0 else 1
    # the legacy rules must fail: a self-test that stays green on the old code
    # proves nothing about catching the bug coming back
    return 0 if bad >= 3 else 1


if __name__ == "__main__":
    sys.exit(main())
