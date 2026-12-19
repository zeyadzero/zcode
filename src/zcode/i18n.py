"""Language split: every UI string is stored as "EN | AR" (either order).
apply_language walks the widget tree and shows only the side for the
selected language. Arabic switches the app to RTL."""
import os
import re

from PyQt5.QtCore import QLibraryInfo, Qt, QTranslator
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import (QApplication, QLabel, QAbstractButton, QTabWidget, QDockWidget, QWidget,
                             QComboBox, QLineEdit, QTableWidget, QGroupBox, QAction,
                             QPlainTextEdit, QTextEdit)

AR_RE = re.compile(r"[؀-ۿ]")
_CURRENT = "en"
_QT_TR = None


def current_lang():
    return _CURRENT


# A widget built as QPushButton(T(pair)) holds only the picked side, so a later
# language switch had nothing to re-split and left the whole toolbar in the old
# language (measured 10 Dec 05:05 on the note canvas: Arabic screen, English
# buttons). T() now remembers which pair produced each picked string, and the
# language walk uses that to recover the original.
_PAIRS = {}


def T(text):
    """Pick the active-language side of an 'EN | AR' string at creation time.
    Use for strings built AFTER apply_language ran (status lines, dynamic
    items, dialogs): they must never show both languages."""
    got = pick(text, _CURRENT)
    if os.environ.get("ZC_MUTATE_59") == "1" and isinstance(text, str) and " | " in text:
        got = text.split(" | ")[0]      # the state row 59 was about: English prose in the Arabic UI
    if isinstance(text, str) and " | " in text and got != text:
        _PAIRS.setdefault(got, text)
    return got


_LTR = re.compile(r"/?[A-Za-z0-9][A-Za-z0-9_./:@%?&=+#~\\-]*")


def isolate(text):
    """Keep every Latin run in its own left-to-right island.

    Arabic reads right to left, so an absolute path inside an Arabic sentence is
    laid out as one left-to-right run and its leading slash jumps to the far end:
    "home/zeyad/envtest/.env/" instead of "/home/zeyad/envtest/.env". An LRM
    (U+200E) on each side of the run gives the shaper an explicit left-to-right
    neighbour, so the run keeps its own order. This Qt build ignores LRI/PDI, so
    LRM is the one that works. A full stop, comma, semicolon or colon right after
    the run belongs to the sentence and stays outside it.
    """
    if not re.search(r"[\u0600-\u06ff]", text or ""):
        return text

    def wrap(m):
        run, tail = m.group(0), ""
        while run and run[-1] in ".,;:":
            tail = run[-1] + tail
            run = run[:-1]
        return "\u200e" + run + "\u200e" + tail

    # never isolate inside markup: a "<code>" tag was turned into "<\u200ecode\u200e>", which
    # Qt then drew as literal characters, and a command inside a code span got invisible LRMs
    # in the middle of it so copying it produced the wrong text (found 16 Dec 17:27).
    parts = re.split(r"(<code>.*?</code>|<[^>]*>)", text, flags=re.S)
    return "".join(p if (p.startswith("<") and p.endswith(">")) else _LTR.sub(wrap, p)
                   for p in parts)


def pick(text, lang):
    """Return only the Arabic or only the English side of an 'EN | AR' string."""
    if " | " not in text:
        return text
    parts = text.split(" | ")
    ar = [p for p in parts if AR_RE.search(p)]
    en = [p for p in parts if not AR_RE.search(p)]
    if not ar or not en:
        if len(set(parts)) == 1:
            return parts[0]
        return text
    return " ".join(ar) if lang == "ar" else " ".join(en)


LRE, PDF = "\u202a", "\u202c"       # left-to-right embedding
RLE, _PDF = "\u202e", PDF            # right-to-left embedding


def q(value):
    """A dynamic value inside a sentence: a file name, a page name, a path.

    The value is given its own embedding so the words around it cannot reorder
    it. Measured on this build: FSI/PDI (U+2068/2069) is ignored - the same
    sentence still swaps in a right-to-left widget - while LRE/PDF holds in
    both directions, so q() uses the embedding that works.
    """
    return LRE + str(value) + PDF


def embed_sentence(text, lang=None):
    """Hold a whole sentence in its own base direction.

    A sentence laid out in the widget's direction is reordered when the widget's
    direction is the other one: "imported <file> as <page>" showed the page
    first inside an Arabic window. The sentence carries its own direction here,
    so the order of its parts no longer depends on where it is shown.
    """
    lang = _CURRENT if lang is None else lang
    t = text or ""
    if not t or t.startswith((LRE, RLE)):
        return t
    # Row 408, decided 16 Dec 19:07: wrap only when the text really mixes scripts. A
    # Latin-only body ("done", a sha, a command) has nothing that can be reordered by the
    # widget's direction, and the marks it used to carry travelled with every copy. Any
    # control character in text the user reads or copies is a defect, even when the
    # rendering looks better with it.
    if not AR_RE.search(t):
        return t
    if lang == "ar":
        # Measured in a right-to-left widget, three variants of the same line:
        #   plain            -> «قُفلت بعد 5 دقائق بدون استخدام», «github» left to right
        #   LRE + isolate    -> «دقائق بدون استخدام 5 قُفلت بعد»  word order scrambled
        #   RLO (old)        -> word order fine, but every Latin run reversed («buhtig»)
        # The Arabic side is laid out in an Arabic widget, so its own base
        # direction is already right; adding marks only breaks it. Leave it alone.
        return t
    return LRE + isolate(t)


def log_text(text):
    """A log line that may mix an Arabic frame with a Latin value (a path, a name).

    Measured on this build in a plain text edit, four variants of one line:
      raw                 -> "usr/local/bin/pyright-langserver/اتركب"  slash jumped to the end
      RLE ... PDF         -> "revresgnal-thgiryp/nib/lacol/rsu/"        every Latin run reversed
      isolate()           -> "/usr/local/bin/... اتركب"                 path fine, Arabic pushed left
      LRM + isolate()     -> "اتركب /usr/local/bin/pyright-langserver"  correct
    The line starts with Arabic, so the paragraph takes a right-to-left base
    direction and the path's leading slash moves to the end. A leading LRM is a
    strong left-to-right character and settles the base direction; isolate() then
    keeps the value in one piece. Pure-Latin lines are returned untouched.
    """
    t = text or ""
    if not AR_RE.search(t):
        return t
    t = isolate(t)
    return t if t.startswith("\u200e") else "\u200e" + t


def fill(pair, *values):
    """Pick the language first, then put the values in, each through q().

    Substituting before picking is the other half of the same defect: an Arabic
    file name made both halves read as Arabic and the line came out bilingual.
    """
    return T(pair) % tuple(q(v) for v in values)


def set_textT(w, text):
    """Set a fresh 'EN | AR' pair on a widget whose text changes at runtime;
    replaces the i18n seed so later language toggles re-translate it."""
    w._i18n_orig = text
    w.setText(embed_sentence(isolate(pick(text, _CURRENT))))


from PyQt5 import sip as _sip

# a role that keeps an item's original text on the item itself (see the tree-items block)
_ORIG_ROLE = int(Qt.UserRole) + 77


def _alive(w):
    """A top-level widget can outlive its C++ object: main.py closes a QSplashScreen before
    MainWindow is built, Qt keeps the Python wrapper in topLevelWidgets(), and calling into it
    raises RuntimeError and took the whole start-up down (measured 11 Dec: 2 of 6 launches).
    Every walk over that list checks this first."""
    try:
        return w is not None and not _sip.isdeleted(w)
    except Exception:
        return False

_HOLD = []    # wrappers we pinned so their C++ pointer is never recycled
_ORIGS = {}   # C++ pointer -> original "EN | AR" text


def _orig_get(obj, slot="text"):
    o = getattr(obj, "_i18n_tip_orig" if slot == "tip" else "_i18n_orig", None)
    if o is not None:
        return o
    if slot == "tip":
        # the pointer-keyed fallback below holds the widget's TEXT pair; a tooltip that
        # used it inherited the button's label (measured: a tip read "رسم")
        return None
    try:
        return _ORIGS.get(_sip.unwrapinstance(obj))
    except Exception:
        return None


def _orig_set(obj, orig, slot="text"):
    if slot == "tip":
        obj._i18n_tip_orig = orig
        return
    obj._i18n_orig = orig
    try:
        key = _sip.unwrapinstance(obj)
    except Exception:
        return
    _ORIGS[key] = orig
    _HOLD.append(obj)  # pin the wrapper: pointer stays valid, attr survives

    def _drop(*_):
        _ORIGS.pop(key, None)
    try:
        obj.destroyed.connect(_drop)
    except Exception:
        pass


def _swap(getter, setter, obj, lang, slot="text"):
    orig = _orig_get(obj, slot)
    if orig is None:
        cur = getter()
        orig = _PAIRS.get(cur, cur) if isinstance(cur, str) else cur
        _orig_set(obj, orig, slot)
    setter(isolate(pick(orig, lang)))


def retranslate_tree(widget):
    """Re-split the bilingual strings inside a subtree.

    A tool page is built the first time its tab is shown, which can be after a
    language switch; without this pass its labels keep the raw "EN | AR" text.
    """
    if widget is None:
        return
    # row 313: this subtree is the whole job; walking the other top-level windows
    # again on every tab that is shown was 60 full walks in one startup
    apply_language(widget, _CURRENT, None, walk_tops=False)


# Content that must stay left-to-right even inside a mirrored page: a mirrored
# code editor, terminal or path list is unreadable. Anything else follows the
# interface language.
_LTR_TYPES = ("CodeEditor", "QsciScintilla", "PtyTerminal", "TerminalTabs",
              "QPlainTextEdit", "QTextEdit")


def _keeps_ltr(w):
    """A widget whose content is code, a path or a terminal stays left-to-right.

    The check used to be the class NAME against a tuple, so every subclass was missed: the
    notes editor is `_NoteEditor(QPlainTextEdit)` and got mirrored in Arabic (measured 12 Dec
    10:05 in a popped-out notes window: editor direction 1 = RTL). isinstance catches the
    subclasses, and the name check stays for the ones that only carry a matching name.
    """
    if getattr(w, "_i18n_ltr", False):
        return True
    # a text widget that holds sentences rather than code says so itself
    # (textdir.follow_content(w, prose=True)): it mirrors with the language and
    # its blocks still take their direction from the text
    if getattr(w, "_i18n_prose", False):
        return False
    if isinstance(w, (QPlainTextEdit, QTextEdit)):
        return True
    return type(w).__name__ in _LTR_TYPES


def apply_direction(root, lang, app=None):
    """Arabic mirrors rows: the tool tab strip starts at the right and a table
    puts its first column there too.

    The window chrome keeps its order in both languages (menu bar, toolbar,
    docks, the editor tabs and the terminal stay where a developer expects
    them), so the mirroring is applied to the tool area and to anything
    rebuilt from a panel, not to the app as a whole.
    """
    d = Qt.RightToLeft if lang == "ar" else Qt.LeftToRight
    if app is not None:
        app.setLayoutDirection(Qt.LeftToRight)   # chrome stays put in both languages
    hosts = []
    for name in ("tool_groups", "tools_tabs"):
        w = getattr(root, name, None)
        if w is not None and all(w is not h for h in hosts):
            hosts.append(w)
    if not hosts:
        # A single page re-translated on its own - unless it is a window that must stay
        # left-to-right (a code editor, a terminal, anything flagged _i18n_ltr): the walk
        # reaches such a window as its own root, and mirroring it here is what flipped it
        # even after the top-level loop learned to skip it (row 234).
        if _keeps_ltr(root):
            return
        hosts = [root]
    for h in hosts:
        if h is None:
            continue
        h.setLayoutDirection(d)
        # Set the direction on the whole subtree, not just on its root: a page
        # that was reparented into a scroll area keeps the direction it was
        # polished with, so inheriting alone left half the tool area LTR.
        for w in h.findChildren(QWidget):
            if os.environ.get("ZC_MUTATE_234") == "1":
                w.setLayoutDirection(d)      # the state row 234 was about: code mirrored too
                continue
            if _keeps_ltr(w):
                w.setLayoutDirection(Qt.LeftToRight)
                continue
            w.setLayoutDirection(d)
            # a text widget that holds prose draws its placeholder and its empty
            # block from the document's own option, not from the widget's
            # direction, so the language has to reach the document too
            if getattr(w, "_i18n_prose", False) and hasattr(w, "document"):
                try:
                    opt = w.document().defaultTextOption()
                    opt.setTextDirection(d)
                    w.document().setDefaultTextOption(opt)
                except Exception:
                    pass
        bar = getattr(h, "tabBar", None)
        if callable(bar):
            b = bar()
            if b is not None and hasattr(b, "refit"):
                QTimer.singleShot(0, b.refit)


def install_qt_language(app, lang):
    """Give Qt's own dialogs their buttons in `lang`, and True when it loaded.

    Qt draws the buttons of QMessageBox and QInputDialog itself and takes their
    words from its own translations, which this app never installed: in an Arabic
    session every one of them read Yes / No / OK / Cancel. Loading qt_<lang>.qm
    covers all of them at once, instead of naming the buttons at each of the
    hundreds of call sites. A missing .qm is not an error - the buttons then stay
    as Qt draws them, which is exactly what the app had before.
    """
    global _QT_TR
    if app is None:
        return False
    if _QT_TR is not None:
        app.removeTranslator(_QT_TR)
        _QT_TR = None
    if lang != "ar":
        return False
    names = ["qt_%s.qm" % lang]
    dirs = [QLibraryInfo.location(QLibraryInfo.TranslationsPath)]
    try:
        import PyQt5
        dirs.append(os.path.join(os.path.dirname(PyQt5.__file__), "Qt5", "translations"))
    except Exception:
        pass
    for d in dirs:
        for n in names:
            path = os.path.join(d or "", n)
            if not os.path.isfile(path):
                continue
            tr = QTranslator()
            if tr.load(path):
                app.installTranslator(tr)
                _QT_TR = tr
                return True
    return False


def fill_tab_backgrounds(root):
    """Row 221, generalised: a tab strip must paint the region it vacates.

    When the language flips a strip to RTL the bar gets narrower and moves to the far
    side, and the space it leaves behind is never painted by a plain update(): the old
    labels stay on screen next to the new ones. Measured on the Cloud strip (commit
    b757c89) after update(), repaint(), layout().activate(), a one-pixel nudge, a
    hide/show remap and a full strip rebuild all failed - the only thing that cleared it
    was a background fill on the tab widget. The same fill is set on every tab widget
    here, so no strip in the app depends on its parent repainting that gap.
    """
    from PyQt5.QtWidgets import QTabWidget
    if os.environ.get("ZC_MUTATE_221") == "1":
        return 0          # the state row 221 was about: no strip paints the gap it vacates
    n = 0
    try:
        for tw in root.findChildren(QTabWidget):
            if not tw.autoFillBackground():
                tw.setAutoFillBackground(True)
            n += 1
    except Exception:
        pass
    return n


def relabel_dialogs(root):
    """Row 222: give every open dialog's stock buttons the app language.

    Qt draws OK / Cancel / Yes / No itself and takes their words from its own
    translations. Loading qt_ar.qm covers that on a machine that has the file, but a
    machine without it (a minimal install, a bundled build) got English buttons in an
    Arabic session, and a dialog that was already open kept the words it was drawn with.
    This walk relabels what is on screen, so the buttons follow the language either way.
    """
    from PyQt5.QtWidgets import QDialog, QMessageBox
    n = 0
    try:
        dialogs = [root] if isinstance(root, QDialog) else []
        dialogs += root.findChildren(QDialog)
    except Exception:
        return 0
    for d in dialogs:
        try:
            if isinstance(d, QMessageBox):
                relabel_std_buttons(d)
            relabel_dialog_buttons(d)
            n += 1
        except Exception:
            pass
    return n


_DEPTH = 0
_TOP_COST = 0.0
_TOP_CALLS = 0
_PASS = {}


def _tick(name, t0):
    """Row 311: seconds per pass, summed over every call, dumped once at the end."""
    import time as _t
    _PASS[name] = _PASS.get(name, 0.0) + (_t.time() - t0)


def _mark(label):
    """Row 311: a wall-clock mark between the passes of the language walk.

    The walk is 5.1s of a 10s window build and the profiler never pointed at it,
    so the same treatment the window build got: name each pass, then measure.
    """
    try:
        from . import startup
        startup.mark(label)
    except Exception:
        pass


_SOON = {"on": False, "root": None, "lang": None, "app": None, "tops": False}


def _run_soon():
    p = _SOON
    root, lang, app, tops = p["root"], p["lang"], p["app"], p["tops"]
    p["on"] = False
    p["root"] = None
    p["tops"] = False
    try:
        apply_language(root, lang, app, tops)
    except Exception:
        pass


def apply_language_soon(root, lang, app=None, walk_tops=False):
    """Translate on the next event-loop turn, once for the whole turn (row 313).

    Startup called apply_language 476 times, and most of those were the same work
    requested again inside one turn: every tab switch during construction walked
    the whole window to translate one page. A pending flag means the turn pays for
    one walk, not one per request. Nothing is on screen yet at that point, so
    arriving a turn later cannot be seen.

    Use apply_language itself where the text has to be right immediately (a dialog
    that is about to be shown); use this one from tab switches and rebuilds.
    """
    p = _SOON
    if p["root"] is None:
        p["root"] = root
    p["lang"] = lang
    p["app"] = app or p["app"]
    p["tops"] = p["tops"] or walk_tops
    if p["on"]:
        return
    p["on"] = True
    try:
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, _run_soon)
    except Exception:
        p["on"] = False
        apply_language(root, lang, app, walk_tops)


def apply_language(root, lang, app=None, walk_tops=True, force=False):
    """Translate root and, when walk_tops, every other open top-level window.

    Row 340: every tool switch asks for this again for the page it is showing, and the
    walk costs 43 ms a time (measured: retranslate_tree 0.043 s of a 0.13 s group change)
    even when the language has not changed since the last walk. A widget remembers the
    language it was last translated into, and a second ask in the same language returns
    at once. force=True is for the callers that really mean "walk it again" (a freshly
    built panel that already carries the mark, or a test that changed texts by hand).

    At construction time the only other top-level is the splash screen main.py is closing, so
    MainWindow calls with walk_tops=False and the race cannot happen at all. Later calls (a
    language switch) still walk, and every step of the walk is guarded."""
    if not force and getattr(root, "_zc_lang_done", None) == lang:
        return root
    try:
        root._zc_lang_done = lang
    except Exception:
        pass
    global _CURRENT
    _CURRENT = lang
    import time as _time
    global _DEPTH, _TOP_COST, _TOP_CALLS
    _DEPTH += 1
    _t_enter = _time.time()
    _mark("i18n: start")
    _t_q = _time.time()
    install_qt_language(app, lang)
    _tick("install_qt_language", _t_q)
    _mark("i18n: qt language")
    # The direction is part of the language, not a build-time choice: a dialog that is open when
    # the language changes has to mirror too, otherwise the words turn Arabic and the layout stays
    # left-to-right. Setting it on every top-level widget covers dialogs the walk never reaches,
    # and unpolish/polish + updateGeometry makes the style re-lay out the widgets it already drew.
    _dir = Qt.RightToLeft if lang == "ar" else Qt.LeftToRight

    def _flip(w):
        try:
            w.setLayoutDirection(_dir)
            w.style().unpolish(w)
            w.style().polish(w)
            w.updateGeometry()
            w.update()
        except Exception:
            pass

    if app is not None and walk_tops:
        for _t in list(app.topLevelWidgets()):
            if not _alive(_t):
                continue
            # A dialog is a window of its own and mirrors with the language. The main window is
            # not flipped here: apply_direction below mirrors its tool area only and deliberately
            # keeps the chrome (menu bar, toolbar, docks, editor tabs, terminal) where a developer
            # expects it in both languages.
            if _t is root and hasattr(_t, "tool_groups"):
                continue
            # A window that must keep left-to-right (a code editor, a terminal, anything
            # flagged _i18n_ltr) is not mirrored: Arabic words in a mirrored code view
            # move the code around, and the editor decision is LTR always. The flag was
            # read by apply_direction but this loop never asked, so such a window was
            # flipped anyway (row 234).
            if _keeps_ltr(_t):
                # explicit, not inherited: a parentless window takes the direction from the
                # application, and an inherited one can be flipped by anything above it.
                try:
                    _t.setLayoutDirection(Qt.LeftToRight)
                except Exception:
                    pass
                continue
            _flip(_t)
    # Row 239 (Zeyad, 01:11): a tab that shows "..." reads as a half-done tab, and a cut
    # Arabic label reads as a typo. No tab bar elides: tabs are sized to their text and the
    # bar scrolls when they do not fit. Done on the language pass so a dialog opened later
    # gets the same rule, not only the windows that existed at start-up.
    _t_b = _time.time()
    try:
        from PyQt5.QtWidgets import QTabBar
        _bars = list(root.findChildren(QTabBar))
        if isinstance(root, QTabBar):
            _bars.append(root)
        if app is not None:
            for _t in list(app.topLevelWidgets()):
                if _alive(_t):
                    _bars.extend(_t.findChildren(QTabBar))
        for _tb in _bars:
            _tb.setElideMode(Qt.ElideNone)
            _tb.setUsesScrollButtons(True)
            _tb.setExpanding(False)
    except Exception:
        pass
    _tick("tab bar elide", _t_b)
    # The tool-group strip sizes each name from the text it holds, and the font it measures
    # with follows the language: re-fit it after this pass instead of leaving widths that were
    # measured under the previous font - "الويب وواجهات API" needed 104 px and was given 76
    # (rows 242/243/245, 18 Dec). Deferred and guarded on purpose: the same re-fit run inline
    # from the font change re-entered itself and hung the window for 110 s.
    try:
        from .fitbar import FitWrapBar
        _wrap_bars = [b for b in root.findChildren(FitWrapBar) if _alive(b)]
        if _wrap_bars:
            def _refit(_bars=_wrap_bars):
                for _b in _bars:
                    if getattr(_b, "_refitting", False) or not _alive(_b):
                        continue
                    _b._refitting = True
                    try:
                        _b._relayout()
                    except Exception:
                        pass
                    finally:
                        _b._refitting = False
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(0, _refit)
    except Exception:
        pass
    # A dialog that is already open is not a child of the main window, so the widget walk
    # below never reaches it and it would keep the old language until it is closed. Anything
    # that knows how to translate itself gets the new language here.
    if app is not None and walk_tops:
        for _top in list(app.topLevelWidgets()):
            if not _alive(_top):
                continue
            try:
                if _top is root or root.isAncestorOf(_top):
                    continue
            except RuntimeError:
                continue
            _fn = getattr(_top, "set_lang", None)
            if callable(_fn):
                try:
                    _fn(lang)
                except Exception:
                    pass
            else:
                # no translator of its own: run the same generic walk on the dialog itself,
                # so every open window follows the change, not only the ones we remembered
                try:
                    apply_language(_top, lang, None)
                except Exception:
                    pass
    _mark("i18n: tab bar elide + top windows")
    _t_f = _time.time()
    fill_tab_backgrounds(root)
    _tick("fill_tab_backgrounds", _t_f)
    _mark("i18n: tab backgrounds")
    if app is not None:
        for _t in (list(app.topLevelWidgets()) if walk_tops else []):
            if _t is not root and _alive(_t):
                fill_tab_backgrounds(_t)
    _cost = _time.time() - _t_enter
    _DEPTH -= 1
    if _DEPTH == 0:
        _TOP_CALLS += 1
        _TOP_COST += _cost
        if _cost > 0.5:
            try:
                from . import startup as _st
                _top = sorted(_PASS.items(), key=lambda kv: -kv[1])[:8]
                _st.mark("i18n PASSES " + " | ".join("%s %.2fs" % (k, v) for k, v in _top))
            except Exception:
                pass
        if _cost > 0.05:
            try:
                from . import startup
                startup.mark("i18n TOP %.2fs on %s (%d widgets) - call %d, %.2fs so far"
                              % (_cost, type(root).__name__,
                                 len(root.findChildren(QWidget)), _TOP_CALLS, _TOP_COST))
            except Exception:
                pass
    lp = getattr(root, "link_panel", None)
    if lp is not None and hasattr(lp, "set_lang"):
        lp.set_lang(lang)
    dc = getattr(root, "devcmd_panel", None)
    if dc is not None and hasattr(dc, "set_lang"):
        dc.set_lang(lang)
    tl = getattr(getattr(root, "snippet_panel", None), "templates", None)
    if tl is not None and hasattr(tl, "set_lang"):
        tl.set_lang(lang)

    def _managed(w):
        """Panels that translate themselves own every string inside them."""
        if lp is not None and (w is lp or lp.isAncestorOf(w)):
            return True
        if dc is not None and (w is dc or dc.isAncestorOf(w)):
            return True
        if tl is not None and (w is tl or tl.isAncestorOf(w)):
            return True
        return False
    from PyQt5.QtWidgets import QDialog
    # Row 311: one walk, not fifteen. Each findChildren() walks the whole tree, and this
    # function did it once per widget class - fifteen passes over 760 widgets inside the
    # window build, 4.33s of a 10s build. The widgets are collected once and handed to the
    # same per-class loops in the same order, so what each loop sees is unchanged.
    from PyQt5.QtWidgets import (QPlainTextEdit as _PTE, QTextEdit as _TE,
                                 QComboBox as _CB, QTableWidget as _TB,
                                 QTreeWidget as _TREE, QListWidget as _LW)
    _all = root.findChildren(QWidget)
    _by = {}
    for _w in _all:
        for _cls in (QLabel, QAbstractButton, QGroupBox, QDockWidget, QLineEdit,
                     _PTE, _TE, _CB, QTabWidget, _TB, _TREE, _LW):
            if isinstance(_w, _cls):
                _by.setdefault(_cls, []).append(_w)
    _get = _by.get
    _t_d = _time.time()
    for _d in ([root] if isinstance(root, QDialog) else []) + root.findChildren(QDialog):
        _pair = getattr(_d, "_i18n_title", None)
        if _pair is None:
            # a title set as setWindowTitle(T(pair)) lost its pair the same way a button
            # did; recover it from the registry T() keeps (measured: the canvas dialog
            # kept "Board" on an Arabic screen while its buttons turned Arabic)
            _pair = _PAIRS.get(_d.windowTitle())
            if _pair is not None:
                _d._i18n_title = _pair
        if _pair:
            _d.setWindowTitle(pick(_pair, lang))
    _tick("dialogs", _t_d)
    _mark("i18n: dialogs + managed panels")
    from PyQt5.QtWidgets import QTreeWidget, QListWidget
    _t_p = _time.time()
    for w in _get(QLabel, ()):
        if not _managed(w):
            _swap(w.text, w.setText, w, lang)
    _tick('labels', _t_p)
    _mark("i18n: labels")
    _t_p = _time.time()
    for w in _get(QAbstractButton, ()):
        if not _managed(w):
            _swap(w.text, w.setText, w, lang)
    _tick('buttons', _t_p)
    _mark("i18n: buttons")
    _t_p = _time.time()
    for w in _get(QGroupBox, ()):
        if not _managed(w):
            _swap(w.title, w.setTitle, w, lang)
    _tick('groupboxes', _t_p)
    _mark("i18n: group boxes")
    _t_p = _time.time()
    for w in _get(QDockWidget, ()):
        if not _managed(w):
            _swap(w.windowTitle, w.setWindowTitle, w, lang)
    _tick('docks', _t_p)
    _mark("i18n: docks")
    from PyQt5.QtWidgets import QPlainTextEdit, QTextEdit, QComboBox
    _t_p = _time.time()
    for cls in (QLineEdit, QPlainTextEdit, QTextEdit, QComboBox):
        for w in _get(cls, ()):
            if not _managed(w):
                _swap(w.placeholderText, w.setPlaceholderText, w, lang)
    _tick('placeholders', _t_p)
    _mark("i18n: line edits and combos")
    _t_p = _time.time()
    for tw in _get(QTabWidget, ()):
        if getattr(tw, "_i18n_skip", False):
            continue  # editor tabs: titles are filenames/data, translated at creation
        # R56: original labels are kept per page, not per position. A tab can be removed
        # at runtime (a tool popped out into its own window, a plugin tab unloaded), and a
        # positional cache then wrote every label one tool behind: the tab labelled SSH
        # opened Remote.
        store = getattr(tw, "_i18n_tabs", None)
        if not isinstance(store, dict):
            store = {}
            tw._i18n_tabs = store
        for i in range(tw.count()):
            page = tw.widget(i)
            key = page if page is not None else ("#", i)
            o = store.get(key)
            if o is None:
                o = tw.tabText(i)
                # A tab labelled through T(pair) at build time carries ONE half; the other half
                # is in _PAIRS, which T() fills. Storing the resolved text here froze those tabs
                # in the language they were built in (row 205, measured 12 Dec: eight tabs read
                # Arabic in English mode although hub.py already had their English names).
                o = _PAIRS.get(o, o)
                store[key] = o
            tw.setTabText(i, pick(o, lang))
    _tick('tab labels', _t_p)
    _mark("i18n: tab labels")
    _t_p = _time.time()
    for cb in _get(_CB, ()):
        if _managed(cb):
            continue
        origs = getattr(cb, "_i18n_items", None)
        if origs is None:
            origs = [cb.itemText(i) for i in range(cb.count())]
            cb._i18n_items = origs
        for i, o in enumerate(origs):
            if i < cb.count():
                cb.setItemText(i, pick(o, lang))
    _tick('combo items', _t_p)
    _mark("i18n: combos")
    # Some strings do not live in widgets at all (a placeholder row inside a list, a model
    # cell). A window that owns such text exposes _i18n_retranslate(lang) and gets called here.
    _hooks = [root] + [t for t in (list(app.topLevelWidgets()) if app is not None and walk_tops else [])
                       if _alive(t)]
    _mark("i18n: hooks listed")
    _t_h = _time.time()
    for _w in _hooks:
        _fn = getattr(_w, "_i18n_retranslate", None)
        if callable(_fn):
            try:
                _fn(lang)
            except Exception:
                pass
    _t_p = _time.time()
    _tick("retranslate hooks", _t_h)
    for tb in _get(_TB, ()):
        origs = getattr(tb, "_i18n_headers", None)
        if origs is None:
            origs = [tb.horizontalHeaderItem(i).text() if tb.horizontalHeaderItem(i) else ""
                     for i in range(tb.columnCount())]
            tb._i18n_headers = origs
        for i, o in enumerate(origs):
            if tb.horizontalHeaderItem(i):
                tb.horizontalHeaderItem(i).setText(pick(o, lang))
    _tick('table headers', _t_p)
    _mark("i18n: table headers")
    # menus, toolbar actions and menu-bar titles
    _t_p = _time.time()
    for a in root.findChildren(QAction):
        _swap(a.text, a.setText, a, lang)
        _swap(a.toolTip, a.setToolTip, a, lang, slot="tip")
    _tick('actions', _t_p)
    _mark("i18n: actions")
    from PyQt5.QtWidgets import QWidget as _W
    _t_p = _time.time()
    for w in _all:
        _swap(w.toolTip, w.setToolTip, w, lang, slot="tip")
    _tick('tooltips', _t_p)
    _mark("i18n: tooltips")
    # tree and list items (library lists, schema trees)
    _t_p = _time.time()
    for tw in _get(_TREE, ()):
        # The original text is stored ON the item, column by column, not in a dict keyed by
        # id(item). PyQt hands a new item the address of a freed one, so an id-keyed cache
        # gave a freshly built row the text of the row that used to live at that address: a
        # tree that is cleared and refilled came back with the old rows' texts, swapped onto
        # the new rows (row 418 - the runbook timeline read 2,1 with the identities unmoved).
        for i in range(tw.topLevelItemCount()):
            it = tw.topLevelItem(i)
            for c in range(it.columnCount()):
                o = it.data(c, _ORIG_ROLE)
                if o is None:
                    o = it.text(c)
                    it.setData(c, _ORIG_ROLE, o)
                it.setText(c, pick(o, lang))
    _tick('tree items', _t_p)
    _mark("i18n: tree items")
    for tw in _get(_TREE, ()):
        hi = tw.headerItem()
        if hi is None:
            continue
        ho = getattr(tw, "_i18n_hdr", None)
        if ho is None:
            ho = [hi.text(c) for c in range(tw.columnCount())]
            tw._i18n_hdr = ho
        elif len(ho) < tw.columnCount():
            ho.extend(hi.text(c) for c in range(len(ho), tw.columnCount()))
        for c, o in enumerate(ho):
            if c < tw.columnCount():
                hi.setText(c, pick(o, lang))
    _tick('list items', _t_p)
    _mark("i18n: tree headers")
    _t_p = _time.time()
    for lw in _get(_LW, ()):
        # Keyed by row, not by id(item): a QListWidgetItem wrapper is not stable between calls,
        # so an id-keyed cache silently stopped matching and the row kept its old language.
        n = lw.count()
        origs = getattr(lw, "_i18n_items", None)
        if origs is None or len(origs) != n:
            origs = [lw.item(i).text() for i in range(n)]
            lw._i18n_items = origs
        for i in range(min(n, len(origs))):
            it = lw.item(i)
            # an item built from an "EN | AR" pair carries the pair; a plain data row falls back
            # to the text it had when the list was first walked
            o = _orig_get(it) or origs[i]
            it.setText(pick(o, lang))

    normalize_headers(root)

    # A language switch relayouts every tab strip (and flips its order when the direction
    # changes). Force a repaint so old pixels are never left beside new ones: a strip grabbed
    # during the switch used to come out with the old labels still on screen next to the new.
    _t_r = _time.time()
    for _tw in _get(QTabWidget, ()):
        _tw.tabBar().update()
        _tw.update()
    root.update()
    _tick("repaint loop", _t_r)
    # MEASURED 8 Dec (register row 221): the stale labels live in the popped-out window's own
    # backing store, and the only thing that clears them is a real two-step resize with an
    # event-loop turn between the two sizes. Tried as an automatic fix and reverted: in this
    # window manager every resize call on a decorated window adds a pixel of frame, so the
    # restore does not restore - the tool window went 643 -> 644 and the main window 1405 -> 1406
    # on one switch. A window that grows on every language switch is worse than the tear, so the
    # defect stays open until there is a way to reallocate the store without resizing the window.
    # MEASURED 8 Dec (register row 221): rebuilding the strip - clear() then addTab for every page -
    # does NOT clear the torn labels either, and the pages come back intact (4 tabs, one current,
    # same four page objects). That rules the tab bar's layout out as the cause: the stale pixels
    # are in the window's own backing store, and only a real resize with an event-loop turn between
    # the two sizes makes the server reallocate it. Reverted, because rebuilding every strip on
    # every switch is a behaviour change that buys nothing.

    # update() only schedules; repaint() is synchronous. MEASURED 8 Dec: neither clears the
    # torn strip described in register row 221 - after both, the popped-out tool window still
    # shows the previous labels left of the new ones (bar reports 379 px, the paint spans ~645).
    # Kept because a language switch should repaint anyway; do not read it as the fix.
    _tops = [root.window()] + [t for t in (app.topLevelWidgets() if app is not None else [])]
    for _w in _tops:
        try:
            _w.update()
            _w.repaint()
        except Exception:
            pass
    # MEASURED 8 Dec (register row 221): update() and repaint() do NOT clear the torn strip in a
    # popped-out tool window - the tab bar keeps the geometry it had before the direction flip and
    # paints the new labels into it. A one-pixel resize and back does clear it, because that sends
    # a real resize event down to the tab bar. Only unmaximised visible windows are nudged, and the
    # geometry is restored exactly, so nothing moves on screen.
    # REVERTED 8 Dec (row 221): a one-pixel resize-and-back does clear the torn strip when it is
    # driven by hand with an event-loop turn between the two resizes, but inside the switch it
    # either coalesces (nothing happens) or lands late and leaves the window one pixel wider than
    # it started (measured: 643 -> 644 on the tool window, 1400 -> 1405 on the main window). A
    # window that grows by a pixel on every language switch is worse than the tear, so this is out
    # until the tab bar is rebuilt instead of re-labelled.


    # A status-bar message written by busy.show_pair keeps its pair on the bar; re-show it so a
    # ten-second line is not left in the previous language inside a switched window.
    from PyQt5.QtWidgets import QStatusBar as _SB
    for _sb in root.findChildren(_SB):
        _p = getattr(_sb, "_zc_pair", None)
        if _p:
            try:
                _sb.showMessage(pick(_p[0], lang), _p[1])
            except Exception:
                pass

    # Row 222: a dialog that is already open keeps the words it was drawn with - the
    # stock buttons are relabelled here, so they follow the language on a machine
    # where qt_ar.qm is missing just as they do where it is installed.
    relabel_dialogs(root)
    # 3.92: Arabic mirrors the interface, not only the words (see apply_direction)
    apply_direction(root, lang, app)


# test switch: False makes a dialog keep its raw pair, so a test can prove the split
_SHOW_GUARD = True


def install_guards():
    """Dialogs, status lines and window titles are built at runtime from
    'EN | AR' pairs: show only the active language side, never both."""
    from PyQt5.QtWidgets import (QMessageBox, QInputDialog, QFileDialog,
                                 QStatusBar, QWidget)
    if getattr(QMessageBox, "_zc_guard", False):
        return

    # Row 235: the guards wrapped setText but not the constructor, so a message box built
    # directly with a pair ("Z Code - error | خطأ", main.py:136 - the box shown when the
    # app fails to start) kept the raw pair in its window title, both languages on screen.
    # Split it here and remember the pair on the dialog, so the title follows a switch too.
    _orig_msgbox_init = QMessageBox.__init__

    def _msgbox_init_bilingual(self, *a, **k):
        a = list(a)
        for i in (1, 2):                      # (icon, title, text, buttons, parent)
            if i < len(a) and isinstance(a[i], str):
                if i == 1 and " | " in a[i]:
                    self._i18n_title = a[i]
                a[i] = T(a[i])
        return _orig_msgbox_init(self, *a, **k)

    QMessageBox.__init__ = _msgbox_init_bilingual

    def wrap_static(cls, name, idx):
        orig = getattr(cls, name)
        def f(*a, **k):
            a = list(a)
            for i in idx:
                if i < len(a) and isinstance(a[i], str):
                    a[i] = T(a[i])
            return orig(*a, **k)
        setattr(cls, name, staticmethod(f))

    # The C++ statics (question/information/warning/critical) build and run
    # the box natively, bypassing every Python patch - so rebuild them in
    # Python: T() the pair text, relabel stock buttons, then exec_. (3.50 fix:
    # close-without-saving in AR showed English Yes/No through this hole.)
    _STATIC_ICONS = {"information": QMessageBox.Information, "warning": QMessageBox.Warning,
                     "critical": QMessageBox.Critical, "question": QMessageBox.Question}

    def _python_static(icon, name=""):
        # 3.56.2: question() must default to Yes|No like the Qt static it replaces.
        # It used to default to Ok here, so every "!= QMessageBox.Yes" guard in the
        # app read Ok and returned early - destructive confirms never ran.
        def f(parent, title, text, buttons=None, default=QMessageBox.NoButton, **k):
            if buttons is None:
                buttons = (QMessageBox.Yes | QMessageBox.No) if name == "question" else QMessageBox.Ok
            box = QMessageBox(icon, T(title) if isinstance(title, str) else title,
                              T(text) if isinstance(text, str) else text, buttons, parent)
            if default != QMessageBox.NoButton:
                box.setDefaultButton(default)
            relabel_std_buttons(box)
            return box.exec_()
        return staticmethod(f)

    for n, ic in _STATIC_ICONS.items():
        setattr(QMessageBox, n, _python_static(ic, n))
    for n in ("getText", "getItem", "getInt", "getDouble", "getMultiLineText"):
        wrap_static(QInputDialog, n, (1, 2))
    for n in ("getOpenFileName", "getSaveFileName", "getExistingDirectory",
              "getOpenFileNames"):
        wrap_static(QFileDialog, n, (1,))

    def wrap_method(cls, name):
        orig = getattr(cls, name)
        def f(self, text, *a, **k):
            return orig(self, T(text) if isinstance(text, str) else text, *a, **k)
        setattr(cls, name, f)
    for n in ("setText", "setInformativeText", "setDetailedText"):
        wrap_method(QMessageBox, n)

    # stock buttons (Yes/No/OK/Cancel...) come from Qt in English; relabel
    # them in the app language whenever a message box runs (3.50 sweep)
    _orig_exec = QMessageBox.exec_
    _STD_BUTTON_TABLE.clear()
    _STD_BUTTON_PAIRS = (
        (QMessageBox.Yes, "Yes | نعم"), (QMessageBox.No, "No | لا"),
        (QMessageBox.Ok, "OK | موافق"), (QMessageBox.Cancel, "Cancel | إلغاء"),
        (QMessageBox.Save, "Save | حفظ"), (QMessageBox.Open, "Open | فتح"),
        (QMessageBox.Discard, "Don't save | متتحفظش"),
        (QMessageBox.Close, "Close | إغلاق"), (QMessageBox.Retry, "Retry | إعادة المحاولة"),
        (QMessageBox.Abort, "Abort | إيقاف"), (QMessageBox.Ignore, "Ignore | تجاهل"),
    )
    _STD_BUTTON_TABLE.extend(_STD_BUTTON_PAIRS)

    def _exec_bilingual_buttons(self):
        relabel_std_buttons(self)
        return _orig_exec(self)

    QMessageBox.exec_ = _exec_bilingual_buttons
    if hasattr(QMessageBox, "exec"):
        QMessageBox.exec = _exec_bilingual_buttons

    # Late-built dialogs hold raw 'EN | AR' pairs (constructor text is not
    # split); split the whole dialog in the current language as it opens.
    from PyQt5.QtWidgets import QDialog
    _orig_qdlg_exec = QDialog.exec_

    def _qdlg_exec_bilingual(self):
        apply_language(self, _CURRENT, None, walk_tops=False)
        relabel_dialog_buttons(self)
        QTimer.singleShot(0, lambda _d=self: relabel_dialog_buttons(_d))
        return _orig_qdlg_exec(self)

    QDialog.exec_ = _qdlg_exec_bilingual

    # Row 222: exec_ was covered, show() was not - a dialog shown rather than executed
    # (a modeless dialog, a message box a test puts on screen) kept Qt's English stock
    # buttons on a machine without qt_ar.qm. Relabel as it appears, in either language.
    _orig_show_event = QDialog.showEvent

    def _show_event_bilingual(self, ev):
        try:
            relabel_dialogs(self)
        except Exception:
            pass
        return _orig_show_event(self, ev)

    QDialog.showEvent = _show_event_bilingual
    if hasattr(QDialog, "exec"):
        QDialog.exec = _qdlg_exec_bilingual

    # A dialog shown with show() never reaches exec_, so its title and labels
    # kept the raw "EN | AR" pair on screen. Split it on the way in as well, and
    # keep a switch so a test can prove the split is what does the work.
    _orig_qdlg_show = QDialog.showEvent

    def _qdlg_show_bilingual(self, ev):
        if _SHOW_GUARD:
            apply_language(self, _CURRENT, None, walk_tops=False)
        return _orig_qdlg_show(self, ev)

    QDialog.showEvent = _qdlg_show_bilingual

    # 3.93: QInputDialog's own buttons (OK / Cancel) are drawn by Qt in English
    # even in Arabic mode, and its C++ statics run their own loop, so the exec_
    # patch above never sees them. Rebuild the five statics in Python on a real
    # QInputDialog, relabel its buttons from the same table, and fall back to the
    # original static if a call does not fit the shape below.
    _INP_ORIG = {n: getattr(QInputDialog, n) for n in
                 ("getText", "getItem", "getInt", "getDouble", "getMultiLineText")}

    def _relabel_input_buttons(dlg):
        relabel_dialog_buttons(dlg)

    def _make_input(kind):
        def f(parent, title, label, *a, **k):
            try:
                from PyQt5.QtWidgets import QDialog, QLineEdit
                d = QInputDialog(parent)
                d.setWindowTitle(T(title) if isinstance(title, str) else title)
                d.setLabelText(T(label) if isinstance(label, str) else label)
                hints = k.get("inputMethodHints", k.get("input_method_hints"))
                if hints is not None:
                    d.setInputMethodHints(hints)
                flags = k.get("flags")
                if kind in ("text", "multi"):
                    text = a[1] if len(a) > 1 else k.get("text", "")
                    if kind == "text":
                        d.setTextEchoMode(a[0] if len(a) > 0 else k.get("echo", QLineEdit.Normal))
                        flags = a[2] if len(a) > 2 else flags
                    else:
                        flags = a[1] if len(a) > 1 else flags
                    d.setInputMode(QInputDialog.TextInput)
                    d.setTextValue(text)
                elif kind == "item":
                    items = list(a[0] if len(a) > 0 else k.get("items", []))
                    cur = a[1] if len(a) > 1 else k.get("current", 0)
                    editable = a[2] if len(a) > 2 else k.get("editable", True)
                    d.setInputMode(QInputDialog.TextInput)
                    d.setComboBoxItems([str(x) for x in items])
                    d.setComboBoxEditable(bool(editable))
                    try:
                        d.setTextValue(str(items[int(cur)]))
                    except Exception:
                        pass
                    flags = a[3] if len(a) > 3 else flags
                elif kind == "int":
                    d.setInputMode(QInputDialog.IntInput)
                    d.setIntRange(int(a[1] if len(a) > 1 else k.get("min", -2147483647)),
                                  int(a[2] if len(a) > 2 else k.get("max", 2147483647)))
                    d.setIntStep(int(a[3] if len(a) > 3 else k.get("step", 1)))
                    d.setIntValue(int(a[0] if len(a) > 0 else k.get("value", 0)))
                    flags = a[4] if len(a) > 4 else flags
                else:
                    d.setInputMode(QInputDialog.DoubleInput)
                    d.setDoubleRange(float(a[1] if len(a) > 1 else k.get("min", -2147483647.0)),
                                     float(a[2] if len(a) > 2 else k.get("max", 2147483647.0)))
                    d.setDoubleDecimals(int(a[3] if len(a) > 3 else k.get("decimals", 1)))
                    d.setDoubleValue(float(a[0] if len(a) > 0 else k.get("value", 0.0)))
                    flags = a[4] if len(a) > 4 else flags
                if flags is not None:
                    d.setWindowFlags(flags)
                _relabel_input_buttons(d)
                # the button box is only built when the dialog is shown, so label it
                # again from inside the nested loop that exec_ starts
                QTimer.singleShot(0, lambda _d=d: _relabel_input_buttons(_d))
                QTimer.singleShot(60, lambda _d=d: _relabel_input_buttons(_d))
                ok = d.exec_() == QDialog.Accepted
                if kind == "int":
                    return d.intValue(), ok
                if kind == "double":
                    return d.doubleValue(), ok
                return d.textValue(), ok
            except Exception:
                if os.environ.get("ZC_INPUT_DEBUG"):
                    import traceback
                    traceback.print_exc()
                return _INP_ORIG[kind](parent, title, label, *a, **k)
        return staticmethod(f)

    for _n, _k in (("getText", "text"), ("getItem", "item"), ("getInt", "int"),
                   ("getDouble", "double"), ("getMultiLineText", "multi")):
        setattr(QInputDialog, _n, _make_input(_k))
    # QFileDialog's statics run their own loop as well, so a save or open dialog
    # never goes through the exec_ patch. Catch it as it is shown instead.
    from PyQt5.QtCore import QObject, QEvent

    def _file_dialog_labels(dlg):
        """QFileDialog's own labels come from Qt in English; it has an API for them."""
        from PyQt5.QtWidgets import QFileDialog
        for lab, pair in ((QFileDialog.LookIn, "Look in: | المكان:"),
                          (QFileDialog.FileName, "File name: | اسم الملف:"),
                          (QFileDialog.FileType, "Files of type: | نوع الملف:"),
                          (QFileDialog.Accept, "Open | فتح"
                           if dlg.acceptMode() == QFileDialog.AcceptOpen else "Save | حفظ"),
                          (QFileDialog.Reject, "Cancel | إلغاء")):
            try:
                dlg.setLabelText(lab, T(pair))
            except Exception:
                pass

    class _DialogButtonRelabeler(QObject):
        def eventFilter(self, obj, ev):
            try:
                if ev.type() == QEvent.Show and isinstance(obj, QDialog):
                    from PyQt5.QtWidgets import QFileDialog
                    if isinstance(obj, QFileDialog):
                        _file_dialog_labels(obj)
                    relabel_dialog_buttons(obj)
                    QTimer.singleShot(0, lambda _d=obj: relabel_dialog_buttons(_d))
            except Exception:
                pass
            return False

    _REL = _DialogButtonRelabeler()
    _app = QApplication.instance()
    if _app is not None:
        _app.installEventFilter(_REL)
        globals()["_BUTTON_RELABELER"] = _REL

    wrap_method(QWidget, "setWindowTitle")
    wrap_method(QStatusBar, "showMessage")

    def _pair_seed(self, text, setter):
        """Runtime text holding an 'EN | AR' pair: remember the pair for later
        language toggles and show only the active side now."""
        if isinstance(text, str) and " | " in text and AR_RE.search(text):
            parts = text.split(" | ")
            ar = [x for x in parts if AR_RE.search(x)]
            en = [x for x in parts if not AR_RE.search(x)]
            if ar and en:
                _orig_set(self, text)
                return setter(pick(text, _CURRENT))
        # Row 404: a runtime message replaced the text, and the remembered original stayed
        # the one from construction - so the next language switch put the stale line back
        # ("saved: ..." became "idle" on a toggle). Whatever is set at runtime IS the text
        # now; a widget that must follow the switch passes the pair, as the codebase's own
        # convention says ("the pair, not T()").
        if isinstance(text, str) and _orig_get(self) is not None:
            _orig_set(self, text)
        return setter(text)

    from PyQt5.QtWidgets import QLabel, QAbstractButton, QGroupBox, QPlainTextEdit
    _lbl_set = QLabel.setText
    def _label_set(self, text):
        return _pair_seed(self, text, lambda t: _lbl_set(self, t))
    QLabel.setText = _label_set
    _btn_set = QAbstractButton.setText
    def _abtn_set(self, text):
        return _pair_seed(self, text, lambda t: _btn_set(self, t))
    QAbstractButton.setText = _abtn_set
    _grp_set = QGroupBox.setTitle
    def _grp_title(self, text):
        return _pair_seed(self, text, lambda t: _grp_set(self, t))
    QGroupBox.setTitle = _grp_title

    # Table cells: apply_language only re-splits headers, so pair text put in a
    # cell would show BOTH languages forever (3.27.0 Hooks "yes | نعم" bug).
    # Split at creation like every other runtime string.
    from PyQt5.QtWidgets import QTableWidgetItem
    _twi_set = QTableWidgetItem.setText
    def _twi_set_text(self, text):
        return _twi_set(self, T(text) if isinstance(text, str) else text)
    QTableWidgetItem.setText = _twi_set_text
    _twi_init = QTableWidgetItem.__init__
    def _twi_new_init(self, *a, **k):
        if a and isinstance(a[0], str):
            a = (T(a[0]),) + a[1:]
        return _twi_init(self, *a, **k)
    QTableWidgetItem.__init__ = _twi_new_init

    # Tree and list items are built at runtime too (schema nodes, "databases |
    # قواعد البيانات"): split their pairs the same way, or both languages show.
    # A widget built AFTER startup with an "EN | AR" pair in its constructor
    # kept both sides: the C++ constructor never goes through the Python
    # setText we patch below. Build empty, then set the pair through the
    # patched setter, which remembers it for the next language switch.
    from PyQt5.QtWidgets import (QLabel as _QL, QPushButton as _QPB,
                                 QToolButton as _QTB, QCheckBox as _QCB,
                                 QRadioButton as _QRB, QGroupBox as _QGB)

    def _pair_ctor(cls, setter_name):
        _o = cls.__init__

        def _new(self, *a, **k):
            text = a[0] if a and isinstance(a[0], str) else None
            rest = a[1:] if text is not None else a
            _o(self, *((("",) + tuple(rest)) if text is not None else rest), **k)
            if text is not None:
                getattr(self, setter_name)(text)
        cls.__init__ = _new

    for _c in (_QL, _QPB, _QTB, _QCB, _QRB):
        _pair_ctor(_c, "setText")
    _pair_ctor(_QGB, "setTitle")

    from PyQt5.QtWidgets import QTreeWidgetItem, QListWidgetItem

    def _pair_item_class(cls):
        _o_set = cls.setText

        def _set_text(self, a, b=None):
            if b is None:
                if isinstance(a, str):
                    return _pair_seed(self, a, lambda t: _o_set(self, t))
                return _o_set(self, a)
            return _o_set(self, a, T(b) if isinstance(b, str) else b)

        def _new_init(self, *a, **k):
            args = []
            for x in a:
                if isinstance(x, str):
                    args.append(T(x))
                elif isinstance(x, (list, tuple)):
                    args.append(type(x)(T(y) if isinstance(y, str) else y for y in x))
                else:
                    args.append(x)
            return _o_init(self, *args, **k)
        _o_init = cls.__init__
        cls.setText = _set_text
        cls.__init__ = _new_init

    for _cls in (QTreeWidgetItem, QListWidgetItem):
        _pair_item_class(_cls)
    _pte_set = QPlainTextEdit.setPlainText
    def _pte_plain(self, text):
        # multi-line blocks are data (command output, configs); leave them alone
        if isinstance(text, str) and "\n" not in text and len(text) < 300:
            return _pair_seed(self, text, lambda t: _pte_set(self, t))
        return _pte_set(self, text)
    QPlainTextEdit.setPlainText = _pte_plain
    _pte_app = QPlainTextEdit.appendPlainText
    def _pte_append(self, text):
        if isinstance(text, str) and "\n" not in text and len(text) < 300:
            parts = text.split(" | ")
            ar = [x for x in parts if AR_RE.search(x)]
            en = [x for x in parts if not AR_RE.search(x)]
            if ar and en:
                return _pte_app(self, pick(text, _CURRENT))
        return _pte_app(self, text)
    QPlainTextEdit.appendPlainText = _pte_append
    QMessageBox._zc_guard = True


def ask_yes_no(parent, title, text):
    """Yes/No question in the app's own dialog, in one language (row 254).

    The stock box's buttons come from Qt's translations and stay English inside an Arabic
    session, which is what this replaced; the dialog draws its own words instead.
    """
    from . import confirm
    dlg = confirm.AskDialog(parent, title, text)
    dlg.exec_()
    return dlg.result() == dlg.Accepted


_STD_BUTTON_TABLE = []  # filled by install_guards: [(QMessageBox.Yes, "Yes | نعم"), ...]


def relabel_std_buttons(box):
    """Give a message box's stock buttons the app language (3.50)."""
    from PyQt5.QtWidgets import QAbstractButton as _AB
    for std, pair in _STD_BUTTON_TABLE:
        b = box.button(std)
        if b is not None:
            _AB.setText(b, pick(pair, _CURRENT))


def relabel_dialog_buttons(dlg):
    """Stock buttons in a plain QDialog (Close / OK / Cancel) are drawn by Qt in
    English too; give them the app language.

    Row 222: the pair is remembered on the button, because matching only the English
    side meant a button that had already turned Arabic no longer matched anything and
    kept its words when the language switched back - the "an open dialog keeps what it
    was drawn with" half of the row.
    """
    from PyQt5.QtWidgets import QDialogButtonBox, QAbstractButton

    def _relabel(b):
        pair = getattr(b, "_zc_pair", None)
        raw = b.text().replace("&", "")
        if pair is None:
            for _std, p in _STD_BUTTON_TABLE:
                en, ar = p.split(" | ")
                if raw in (en, ar):
                    pair = p
                    break
        if pair is None:
            return False
        b._zc_pair = pair
        QAbstractButton.setText(b, pick(pair, _CURRENT))
        return True

    hit = False
    for bb in dlg.findChildren(QDialogButtonBox):
        for b in bb.buttons():
            hit = _relabel(b) or hit
    for b in dlg.findChildren(QAbstractButton):
        hit = _relabel(b) or hit
    return hit


# ---- counted nouns -------------------------------------------------------
# Arabic needs four forms: 1 -> singular, 2 -> dual (no digits), 3..10 -> plural,
# 11 and up -> accusative singular (tamyiz).  0 takes the plural.
AR_FORMS = {
    "file": ("ملف", "ملفان", "ملفات", "ملفًا", "ملفين"),
    "edit": ("تعديل", "تعديلان", "تعديلات", "تعديلًا", "تعديلين"),
    "error": ("خطأ", "خطآن", "أخطاء", "خطأً", "خطأين"),
    "line": ("سطر", "سطران", "أسطر", "سطرًا", "سطرين"),
    "server": ("خادم", "خادمان", "خوادم", "خادمًا", "خادمين"),
    "minute": ("دقيقة", "دقيقتان", "دقائق", "دقيقة", "دقيقتين"),
}


def plural_word(n, forms):
    """Just the counted noun, for a string that carries the number itself ("%d %s").

    The noun follows the last component of the number: 1 singular, 2 dual, 3-10
    plural, 11-99 singular accusative ("3 صفوف" but "11 صفًا"), and a round hundred
    or thousand takes the singular again ("100 صف", "1000 ملف"). Zero takes the
    singular too: zero speaks of absence, not of a count, and "٠ صف" reads cleaner
    than "٠ صفًا" in a status line.
    """
    one, two, few, many = forms[:4]
    n = int(n)
    if n == 0 or n % 100 == 0:
        return one
    last = n % 100
    if last == 1:
        return one
    if last == 2:
        return two
    if 3 <= last <= 10:
        return few
    return many


def rows_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("صف", "صفان", "صفوف", "صفًا"))


def items_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("عنصر", "عنصران", "عناصر", "عنصرًا"))


def files_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("ملف", "ملفان", "ملفات", "ملفًا"))


def pages_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("صفحة", "صفحتان", "صفحات", "صفحةً"))


def cols_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("عمود", "عمودان", "أعمدة", "عمودًا"))


def lines_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("سطر", "سطران", "أسطر", "سطرًا"))


def sites_ar(n):
    """Counted noun WITH its number: '3 صفوف', '11 صفًا', and the dual alone ('صفان')."""
    return plural_ar(n, ("موضع", "موضعان", "مواضع", "موضعًا"))


def plural_ar(n, forms, oblique=False):
    """The full Arabic phrase for a count: '1 ملف', 'ملفان', '3 ملفات', '11 ملفًا'.
    oblique=True gives the dual after a preposition (في ملفين)."""
    one, two, few, many = forms[:4]
    n = int(n)
    if n == 2:
        return forms[4] if oblique and len(forms) > 4 else two
    return "%d %s" % (n, plural_word(n, forms))


def plural_pair(n, key, en=None, oblique=False):
    """(english phrase, arabic phrase) for a counted noun, e.g. plural_pair(3, "file")."""
    en_one, en_many = en or (key, key + "s")
    return ("%d %s" % (n, en_one if int(n) == 1 else en_many)), plural_ar(n, AR_FORMS[key], oblique)


# A header that stays Latin because translating it would lose the meaning. Each one carries its
# reason as the header's own tooltip, so the reason is readable in the app, not only in a test.
# Optional shaddas that one panel writes and another drops: the same header read two ways in one
# window. One spelling wins, the plain one, which is how the rest of the app writes these words.
HEADER_PLAIN = {
    "\u0627\u0644\u0646\u0651\u0648\u0639": "\u0627\u0644\u0646\u0648\u0639",                      # النّوع -> النوع
    "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u062a\u0651\u0639\u062f\u064a\u0644":
        "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u062a\u0639\u062f\u064a\u0644",            # تاريخ التّعديل -> تاريخ التعديل
}

HEADER_WHY = {
    "HEAD": "\u0645\u0631\u062c\u0639 git \u2014 \u062a\u062c\u062f\u0647 \u0628\u0647\u0630\u0627 \u0627\u0644\u0627\u0633\u0645 \u0641\u064a \u0627\u0644\u0637\u0631\u0641\u064a\u0629",
    ".env": "\u0627\u0633\u0645 \u0645\u0644\u0641 \u0639\u0644\u0649 \u0627\u0644\u062f\u064a\u0633\u0643",
    "Vagrantfile": "\u0627\u0633\u0645 \u0645\u0644\u0641 \u0639\u0644\u0649 \u0627\u0644\u062f\u064a\u0633\u0643",
    "PromQL": "\u0644\u063a\u0629 \u0627\u0633\u062a\u0639\u0644\u0627\u0645 \u2014 \u0627\u0633\u0645 \u0627\u0644\u0645\u0646\u062a\u062c \u0646\u0641\u0633\u0647",
    "\u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645": "Commit",
    "ms": "\u0648\u062d\u062f\u0629 \u0632\u0645\u0646",
}


def normalize_headers(root):
    """Two header fixes that apply to every panel, in both languages.

    A single-column tree whose header was never named keeps Qt's default header text, the
    column number ("1"). That reads as a column called 1, so hide the header instead.
    And an exception header (see HEADER_WHY) gets its reason as a tooltip.
    """
    from PyQt5.QtWidgets import QTreeWidget as _T, QTableWidget as _TB
    for tw in root.findChildren(_T):
        try:
            if tw.columnCount() != 1:
                continue
            hi = tw.headerItem()
            if hi is None or tw.columnCount() == 0:
                continue
            if str(hi.text(0) or "").strip().isdigit():
                tw.setHeaderHidden(True)
        except Exception:
            continue
    for tb in root.findChildren(_TB):
        try:
            if tb.columnCount() != 1:
                continue
            hi = tb.horizontalHeaderItem(0)
            # a single-column table with no header item at all shows Qt's default column
            # number ("1") just like a tree does, so it gets the same treatment
            if hi is None or str(hi.text() or "").strip().isdigit():
                tb.setHorizontalHeaderHidden(True)
        except Exception:
            continue
    # a column narrower than its own header shows a fragment of the word ("يترجع ب" for
    # "يترجع بـ"), and the panel looks finished while the name is wrong. The width is measured
    # against the header text in the language now on, and only ever widened.
    from PyQt5.QtWidgets import QHeaderView as _HV
    for hv in root.findChildren(_HV):
        fit_header(hv)

        try:
            if hv.orientation() != 1:      # Qt.Horizontal == 1
                continue
            model = hv.model()
            if model is None:
                continue
            fm = hv.fontMetrics()
            for i in range(hv.count()):
                text = str(model.headerData(i, 1) or "")
                if not text.strip():
                    continue
                need = fm.horizontalAdvance(text) + 12
                if hv.sectionSize(i) < need:
                    hv.resizeSection(i, need)
                # the minimum holds even when the panel re-fills its rows later and a plain
                # resizeSection would be undone by the next layout pass
                # capped: a header is short, and an uncapped minimum on one wide column makes
                # a side panel grow a horizontal scrollbar, which is the defect this row is
                # fixing in the first place
                cap = min(need, 96)
                if hv.minimumSectionSize() < cap:
                    hv.setMinimumSectionSize(cap)
        except Exception:
            continue
    from PyQt5.QtWidgets import QTableWidget as _TW, QTreeWidget as _TR
    for w in list(root.findChildren(_TW)) + list(root.findChildren(_TR)):
        for i in range(w.columnCount()):
            try:
                _tip_one(w, i)
            except Exception:
                continue
        continue
    return


def _tip_one(w, i):
    """Put the reason for a Latin header on the header itself, in Arabic."""
    from PyQt5.QtWidgets import QTableWidget as _TW
    it = w.horizontalHeaderItem(i) if isinstance(w, _TW) else w.headerItem()
    if it is None:
        return
    try:
        label = it.text()           # QTableWidgetItem
    except TypeError:
        label = it.text(i) if isinstance(w, _TW) else it.text(i)   # QTreeWidgetItem wants its column
    text_now = str(label or "").strip()
    plain = HEADER_PLAIN.get(text_now)
    if plain:
        if isinstance(w, _TW):
            it.setText(plain)
        else:
            it.setText(i, plain)
        text_now = plain
    why = HEADER_WHY.get(text_now)
    if not why:
        return
    if isinstance(w, _TW):
        if not it.toolTip():
            it.setToolTip(why)
    elif not it.toolTip(i):
        it.setToolTip(i, why)


def fit_header(hv):
    """Widen a header view's sections so no header text is cut.

    A panel that sets its labels after the language pass (the undo tab does) calls this itself:
    setHeaderLabels resets the section sizes, so fitting once at language time is not enough.
    """
    try:
        if hv.orientation() != 1:          # Qt.Horizontal
            return
        model = hv.model()
        if model is None:
            return
        fm = hv.fontMetrics()
        needs = {}
        for i in range(hv.count()):
            text = str(model.headerData(i, 1) or "")
            if text.strip():
                needs[i] = fm.horizontalAdvance(text) + 12
        # a side panel can be narrower than the sum of its headers. Widening every column
        # anyway gives a cut header AND a scrollbar; instead the widths share what the panel
        # has, so each header keeps as much of its word as the panel allows and the rest is
        # elided by the view rather than pushed off the edge
        view = None
        parent = hv.parentWidget()
        if parent is not None and hasattr(parent, "viewport"):
            view = parent.viewport().width()
        total = sum(needs.values())
        scale = 1.0
        if view and total > view and total:
            scale = max(0.45, float(view) / total)
        for i, need in needs.items():
            want = int(need * scale)
            if hv.sectionSize(i) < want:
                hv.resizeSection(i, want)
            cap = min(want, 96)
            if hv.minimumSectionSize() < cap:
                hv.setMinimumSectionSize(cap)
    except Exception:
        return
