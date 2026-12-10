"""Judgement core of the Stage F menu audit (test/audit_f_menus.py).

It lives in its own file so the audit's own judgement can be tested against
known-bad and known-good cases without a display (test/selftest_audit_core.py).

Why it was pulled out: three findings on 2026-12-06 were the tool lying, not the
app -- a stubbed dialog was read as "no visible effect" (File > Open, Save As,
Go to Line), a dialog whose whole body is one browser was read as empty
(Markdown Preview), and an action was pressed while the app was already in the
state that action moves it to (View > Theme > Z Dark, Help > Home).  Every one
of those is a rule in this file, so every one of them can now be tested.

Nothing here imports PyQt: callers hand in plain data so the self-test can run
with no X server.
"""
import re

# Visible text that is a test path, a placeholder or an unformatted template.
# "kubectl:" and "Link —" are real names and must not be flagged (Ziyad, 10:05:
# technical values stay).  "{name}" is NOT in here: it is DAP's own token, shown
# on purpose in the breakpoint dialog's label and in its example placeholder
# (src/zcode/editor.py:1127 and :1133) and handed to the adapter as the log
# message, so a dialog that prints it is documenting the syntax, not leaking an
# unformatted template.  That was the audit's fourth finding and it was the tool.
BAD = re.compile(r"(/tmp/(?!zc_audit)|/downloads|sandbox|lorem|TODO|FIXME|placeholder|xxx|\?\?\?|\bNone\b|%s|%d)", re.I)

# Widget classes that carry content by themselves.  A dialog holding one of
# these with text in it has a body, however few widgets it has in total.
CONTENT_CLASSES = {"QTextBrowser", "QTextEdit", "QPlainTextEdit", "QLabel", "QListWidget",
                   "QTableWidget", "QTreeWidget", "QWebEngineView", "QListView", "QTableView"}


AR = re.compile(r"[\u0600-\u06FF]")
LAT = re.compile(r"[A-Za-z]")


def leaked_pair(text):
    """True when one string shows an 'EN | AR' pair: Arabic and Latin on both sides of the bar.

    A code example is not a pair.  "i == 3 | x > 10" is a condition, and the app
    is right to show it in both languages; flagging it was the audit's mistake
    in the Arabic run on 2026-12-06.
    """
    if " | " not in text:
        return False
    return bool(AR.search(text)) and bool(LAT.search(text))


def judge_text(text, lang):
    """Findings for one piece of visible text: [(kind, what), ...]."""
    out = []
    if BAD.search(text):
        out.append(("placeholder/test-text", "text %r" % text[:100]))
    if lang == "ar" and leaked_pair(text):
        out.append(("both-languages", "text %r" % text[:100]))
    return out


def has_body(widgets):
    """True when a dialog has content a person can read.

    widgets: [(class_name, text), ...] for the visible widgets.
    """
    if len(widgets) >= 3:
        return True
    return any(cls in CONTENT_CLASSES and (text or "").strip() for cls, text in widgets)


def judge_dialog(cls_name, title, size, min_hint, widgets, lang, resized=False):
    """Findings about a dialog's shape: clipped, or no body. [(kind, what), ...].

    Visible text is judged by judge_text, over every child widget, by the caller.

    resized: the dialog's size was set explicitly (Qt's WA_Resized).  A dialog
    nobody resized has whatever size Qt gives it at show time, and reading that
    before the event loop lays it out says 100x30 for every dialog in the app --
    which is how the same audit blamed C# console, then nginx, then About, then
    nothing at all.  Only an explicit too-small size is clipping.
    """
    out = []
    key = "%s %r" % (cls_name, title)
    if resized and (size[0] < min_hint[0] - 2 or size[1] < min_hint[1] - 2):
        out.append(("clipped-at-default-size", "%s size %dx%d < minimum hint %dx%d"
                    % (key, size[0], size[1], min_hint[0], min_hint[1])))
    if not has_body(widgets):
        out.append(("empty-body", "%s has %d visible widgets and none of them holds text"
                    % (key, len(widgets))))
    return out


def judge_action(before, after, opened, errs_delta):
    """Findings for one triggered action.

    opened: names of dialog helpers the action called (the stub answered
    cancel).  A dialog that appeared is the visible effect the action has, so
    an opened helper settles the question on its own.
    before/after: the app state snapshot; equal snapshots mean nothing moved.
    """
    if opened:
        return []
    if after == before and errs_delta == 0:
        return [("no-visible-effect", "triggered: no dialog, tab, status text, widget, text, "
                 "theme, language or editor setting changed")]
    return []


def _has(name, *tokens):
    """Match an action by either side of its name.

    The action list is read after the app switched language, so a rule that
    matched only the English text silently stopped applying in Arabic: the
    Arabic run on 2026-12-06 called Zoom Reset and Home dead for that reason.
    """
    low = name.lower()
    return any(t.lower() in low for t in tokens)


def needs_theme_switch(name):
    """A theme action pressed while the app is already on that theme moves nothing."""
    return _has(name, "z dark", "z light", "z غامق", "z فاتح", "الثيم الغامق", "الثيم الفاتح")


def needs_home_switch(name, tab_count):
    """Home opens the Start tab; the window starts on it, so press it from another tab."""
    return _has(name, "home", "البداية") and tab_count > 1


def needs_zoom_precondition(name):
    """Zoom Reset pressed at 0% resets nothing; press it from 150%."""
    return _has(name, "zoom reset", "حجم الخط الأصلي")
