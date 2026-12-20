"""Zeyad Runbook inside Z Code: record terminal -> bilingual runbook.
Secret masking is the vendored engine (zrunbook, 1.0.1)."""
import datetime
import itertools
import json
import os
import sys
import time
from PyQt5.QtCore import Qt, QUrl, QSettings, QObject, QTimer, QEvent
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
                             QPushButton, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QFileDialog,
                             QApplication, QTreeWidget, QTreeWidgetItem, QSplitter, QPlainTextEdit)
from . import zrunbook
from .hint import need, say
from .i18n import T
from . import confirm
from .explorer import short_home


def count_steps(records):
    """(steps, recorded_commands) for one session log (row 109).

    The list and the status counted steps, but a session log holds more rows than that: a
    full-screen program is logged twice (a tui row by the program and a shell row by the
    shell) and the two coalesce into one step. So "(1 steps)" over two logged commands is
    correct arithmetic that reads like a bug. Return both numbers, and let the status say
    both whenever they differ.
    """
    recs = list(records or [])
    try:
        steps = len(zrunbook.clean_steps(recs, keep_failed=True))
    except Exception:
        steps = 0
    cmds = 0
    for r in recs:
        if isinstance(r, dict) and r.get("type") in ("cmd", "command", "tui", "edit"):
            cmds += 1
    return steps, cmds


def steps_status(steps, cmds):
    """The tail of the saved line: the step count, plus the command count when they differ."""
    if cmds and cmds != steps:
        return " · %d أمر مسجّل | %d recorded commands" % (cmds, cmds)
    return ""


# row 391: the recorder hooks a POSIX shell script, so a zeroshell tab cannot take it and was
# counted as "skipped". The refusal then said "busy or has unsent input" - a lie about a tab that
# was empty. The message now names the real reason and the shell that is running.
_HOOK_SHELLS = ("bash", "sh", "dash", "zsh", "fish")


def refusal_reason(shells):
    """The honest reason nothing can be recorded, given the shells the tabs are running."""
    bad = sorted({s for s in shells if s and s not in _HOOK_SHELLS})
    if bad:
        return ("recording supports sh/bash/zsh/fish - this tab runs %s; switch the shell or open "
                "a bash tab | التسجيل بيدعم sh/bash/zsh/fish — التاب شغّال %s؛ بدّل الشِل أو افتح تاب bash"
                % ("/".join(bad), "/".join(bad)))
    return ("every terminal tab is busy or holds unsent input | كل تابات الطرفية مشغولة ببرنامج أو بها كتابة غير مرسلة")


_ITEM_SEQ = itertools.count(1)   # row 418: monotonic for the process, never reset


class _PaintOnce(QObject):
    """Row 418: the guard has to look after the first paint, not after singleShot(0).

    The guide's event table put the flip at the first Paint event on the tree, after ten events
    that all still showed the right order - so a check queued with singleShot(0) ran before the
    thing that moves the rows and always found the order correct. This waits for the paint, then
    checks once and removes itself.
    """

    def __init__(self, tree, fn):
        super().__init__(tree)
        self._tree = tree
        self._fn = fn
        tree.viewport().installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Paint:
            self._tree.viewport().removeEventFilter(self)
            try:
                self._fn()
            except Exception:
                pass
        return False


class _OrderSpy(QObject):
    """Row 418: what Qt does to the tree between the end of a fill and the flip.

    The flip happens inside the first event-loop turn after a fill, moves the same two items,
    and fires neither rowsMoved nor layoutChanged. Every probe put inside show_timeline stopped
    it, so this one sits outside: it filters the tree's own events and prints the event type and
    the order at that moment. ZC_RB_EVENTS=1 turns it on for the 400ms after each fill.
    """

    def __init__(self, tree, order_fn):
        super().__init__(tree)
        self._tree = tree
        self._order_fn = order_fn
        self.armed = False
        tree.installEventFilter(self)

    def arm(self, ms=400):
        self.armed = True
        QTimer.singleShot(ms, self.disarm)

    def disarm(self):
        self.armed = False

    def eventFilter(self, obj, ev):
        if self.armed and obj is self._tree:
            try:
                print("ZC_RB_TRACE event", ev.type(), self._order_fn(), file=sys.stderr)
            except Exception:
                pass
        return False


class _OrderedTree(QTreeWidget):
    """A tree filled in a logical order that no click and no stale indicator can re-sort (417).

    The runbook timeline numbers each row by its position, so any sort makes the number
    disagree with the list: step 2 shows above step 1 while the player says "step 2 of 2".
    Qt keeps a header's sort indicator across a disable, and a tree sorted once stays sorted,
    so the guard lives here rather than at every call site.
    """

    def sortItems(self, *a, **k):
        return

    def sortByColumn(self, *a, **k):
        return

    def watch_order(self, why):
        # Row 418: the order was measured flipping AFTER show_timeline returned, inside the
        # next event-loop turn, with sorting off and the indicator at -1 - so something moves
        # the rows and it is not a sort this widget asked for.
        # ZC_RB_TRACE selects what to watch, because the hook itself was measured changing the
        # behaviour: a name (rowsMoved, rowsRemoved, rowsInserted, layoutChanged, modelReset),
        # a comma list, or 1/all for every one. Each watched change prints the order and the
        # stack that caused it, so the signal whose hook alone stops the flip names the culprit.
        spec = (os.environ.get("ZC_RB_TRACE") or "").strip()
        if not spec or spec in ("0", "off", "no"):
            return
        import traceback
        wanted = None if spec in ("1", "on", "all", "yes") else set(
            x.strip() for x in spec.split(",") if x.strip())
        self._trace_wanted = wanted

        def dump(sig):
            # identity and text together: a rewritten text and a moved row look the same in a
            # list of text(0) values, and they are two different bugs with two different fixes
            order = [(self.topLevelItem(k).data(0, Qt.UserRole + 1), self.topLevelItem(k).text(0),
                      self.topLevelItem(k).data(0, Qt.UserRole + 2))
                     for k in range(self.topLevelItemCount())]
            sys.stderr.write("ZC_RB_TRACE %s from %s -> %s\n%s\n"
                             % (why, sig, order, "".join(traceback.format_stack()[-6:])))
        m = self.model()
        attached = []
        for sig, name in ((m.rowsMoved, "rowsMoved"), (m.rowsRemoved, "rowsRemoved"),
                          (m.rowsInserted, "rowsInserted"), (m.layoutChanged, "layoutChanged"),
                          (m.modelReset, "modelReset"), (m.dataChanged, "dataChanged")):
            if wanted is not None and name not in wanted:
                continue
            try:
                sig.connect(lambda *a, _n=name: dump(_n))
                attached.append(name)
            except Exception:
                pass
        if not attached:
            sys.stderr.write("ZC_RB_TRACE hook attached to nothing\n")


class RunbookPanel(QWidget):
    def __init__(self, get_terminal, open_file, focus_terminal=None, show_preview=None, parent=None):
        super().__init__(parent)
        self.get_terminal = get_terminal
        self.open_file = open_file
        self.focus_terminal = focus_terminal
        self.show_preview = show_preview
        self._log = None
        lay = QVBoxLayout(self)
        self.setMinimumHeight(560)   # in a short dock the page scrolls; the actions stay on top
        self.state = QLabel("idle | خامل")
        # the sentence that explains a refusal is the most important line on the page: it
        # wraps, and the page scrolls back to it, so it is never half cut above the viewport
        self.state.setWordWrap(True)
        self.state.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.state)
        how = QLabel(
            "How it works: press Start, then work normally: type code in ANY file (saving is not needed) and run commands in the built-in terminal. "
            "Every edit and every command is recorded as a numbered step with an explanation. Press Stop + Build to get a bilingual step-by-step runbook "
            "(Markdown + HTML) with secrets masked. Example: Start → run 'ls -la', 'docker ps', 'df -h' → "
            "Stop + Build → the runbook opens in the editor. | "
            "طريقة العمل: انقر زر ● تسجيل ثم اعمل بشكل عادي: اكتب كودًا في أي ملف (دون حفظ) ونفّذ أوامر في الطرفية. "
            "كل تعديل وكل أمر يُسجَّل كخطوة مرقّمة مع شرحها. انقر زر ■ إيقاف وبناء ليظهر لك runbook خطوة بخطوة بالعربية والإنجليزية "
            "(Markdown + HTML) والأسرار متخبية. مثال: تسجيل ← نفّذ 'ls -la' و'docker ps' و'df -h' ← "
            "وقف وابني ← يفتح runbook في المحرر.")
        how.setWordWrap(True)
        how.setObjectName("hint")
        lay.addWidget(how)
        row = QHBoxLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText("عنوان الجلسة | session title")
        row.addWidget(self.title, 1)
        self.start_btn = QPushButton("● Start | بدء التسجيل")
        self.start_btn.clicked.connect(self.start)
        self.stop_btn = QPushButton("■ Stop + Build | إيقاف وبناء")
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.setEnabled(False)
        row.addWidget(self.start_btn)
        row.addWidget(self.stop_btn)
        lay.addLayout(row)
        orow = QHBoxLayout()
        # row 432: the save folder is shown the way the rest of the window shows a path
        # (row 429): the home directory as `~`, so a frame or a shared runbook never
        # carries the author's absolute home path
        self.out_edit = QLineEdit(short_home(self._out_dir()))
        self.out_edit.setReadOnly(True)
        self.out_edit.setPlaceholderText("save folder | مجلد الحفظ")
        pick = QPushButton("Save folder… | مجلد الحفظ…")
        pick.clicked.connect(self.choose_out_dir)
        orow.addWidget(self.out_edit, 1)
        orow.addWidget(pick)
        lay.addLayout(orow)
        # the actions sit above the timeline so they never scroll out of reach
        row2 = QHBoxLayout()
        rb = QPushButton("Rebuild | إعادة بناء")
        rb.clicked.connect(self.rebuild)
        rf = QPushButton("Refresh | تحديث")
        rf.clicked.connect(self.refresh)
        ob = QPushButton("Open in IDE | فتح في المحرر")
        ob.clicked.connect(self.open_selected)
        pv = QPushButton("Preview | معاينة")
        pv.clicked.connect(self.preview_selected)
        ex = QPushButton("External | متصفح خارجي")
        ex.clicked.connect(self.open_external)
        # row 392: the runbook leaves the app as a document - PDF or Markdown
        xp = QPushButton(T("Export… | تصدير…"))
        xp.setObjectName("rbExport")
        xp.setToolTip(T("Save this runbook as a PDF or as Markdown | "
                        "احفظ هذا الرونبوك بصيغة PDF أو Markdown"))
        xp.clicked.connect(self.export_selected)
        # row 393: walk the recorded steps in the panel. It replays what was recorded -
        # nothing here runs a command again on the user's machine.
        self.play_btn = QPushButton(T("▶ Play | تشغيل"))
        self.play_btn.setObjectName("rbPlay")
        self.play_btn.setToolTip(T("Walk the recorded steps, in order | امشي الخطوات المسجّلة بالترتيب"))
        self.play_btn.clicked.connect(self.play_selected)
        self.next_btn = QPushButton(T("Next step | الخطوة التالية"))
        self.next_btn.clicked.connect(self.next_step)
        self.next_btn.setEnabled(False)
        self.restart_btn = QPushButton(T("↺ From the top | من الأول"))
        self.restart_btn.clicked.connect(self.restart_play)
        self.restart_btn.setEnabled(False)
        dl = QPushButton("Delete session | حذف الجلسة")
        dl.setObjectName("rbDelete")
        dl.clicked.connect(self.delete_session)
        row2.addWidget(ob)
        row2.addWidget(pv)
        row2.addWidget(ex)
        row2.addWidget(xp)
        row2.addWidget(self.play_btn)
        row2.addWidget(self.next_btn)
        row2.addWidget(self.restart_btn)
        row2.addWidget(rb)
        row2.addWidget(rf)
        row2.addWidget(dl)
        # ten action buttons in one row added their widths into this page's floor: the page asked
        # for 1007px inside a 606px dock and could not be scrolled sideways to the last button.
        # The row scrolls instead of the page, and the buttons keep the font-sized width they had.
        _row2w = QWidget()
        _row2w.setLayout(row2)
        _row2sa = QScrollArea()
        _row2sa.setWidgetResizable(True)
        _row2sa.setFrameShape(QScrollArea.NoFrame)
        _row2sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        _row2sa.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        _row2sa.setWidget(_row2w)
        _row2sa.setFixedHeight(_row2w.sizeHint().height() + _row2sa.horizontalScrollBar().sizeHint().height())
        lay.addWidget(_row2sa)
        split = QSplitter(Qt.Vertical)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _i: self.open_selected())
        self.list.currentItemChanged.connect(lambda *_: self.show_timeline())
        split.addWidget(self.list)
        # the timeline: every recorded step, in order, with what it did
        self.timeline = _OrderedTree()
        # before anything is inserted: no sorting, and no stale indicator for a first fill to
        # honour (row 417 - the first fill came out 2,1 while a later refresh came out 1,2)
        self.timeline.setSortingEnabled(False)
        self.timeline.header().setSortIndicator(-1, Qt.AscendingOrder)
        self.timeline.setColumnCount(3)
        # itemChanged is QTreeWidget's own signal (not the model's) and the handler lives on the
        # panel, so it is wired here: it names whoever writes the text of a row already in the tree
        _spec = (os.environ.get("ZC_RB_TRACE") or "").strip()
        if _spec and (_spec in ("1", "on", "all", "yes") or "itemChanged" in _spec):
            self.timeline.itemChanged.connect(self._on_item_changed)
        self.timeline.watch_order("build")
        # the pair, not T(): the header must follow a later language switch
        self.timeline.setHeaderLabels(["#", "step | الخطوة", "what it did | ما فعلته"])
        self.timeline.setColumnWidth(0, 44)
        self.timeline.setColumnWidth(1, 300)
        self.timeline.setAlternatingRowColors(True)
        split.addWidget(self.timeline)
        split.setSizes([120, 460])
        split.setMinimumHeight(260)   # the buttons below stay visible; the page scrolls instead
        self.tl_note = QLabel("الخط الزمني يعرض كل خطوة مسجّلة، بما فيها أوامر التنقل والمحاولات المتكررة | "
                              "the timeline shows every recorded step, including navigation commands and retries")
        self.tl_note.setObjectName("hint")
        # row 389: no wrap made this one line set the page's floor at 511 px inside a
        # 606 px dock; wrapping keeps the same sentence readable and lets the page fit
        self.tl_note.setWordWrap(True)
        lay.addWidget(split, 1)
        lay.addWidget(self.tl_note)
        # what the walk shows: the step it is on, and what that step recorded
        self.play_lbl = QLabel("")
        self.play_lbl.setObjectName("rbPlayLbl")
        self.play_lbl.setWordWrap(True)
        lay.addWidget(self.play_lbl)
        self.play_view = QPlainTextEdit()
        self.play_view.setObjectName("rbPlayView")
        self.play_view.setReadOnly(True)
        self.play_view.setMinimumHeight(120)
        self.play_view.setVisible(False)
        lay.addWidget(self.play_view)
        self.empty = QLabel(
            "No recorded sessions yet. Press ● Start above, run commands in the terminal, "
            "then ■ Stop + Build - your runbooks will be listed here. | "
            "لا توجد جلسات مسجّلة بعد. انقر زر ● تسجيل بالأعلى، نفّذ أوامر في الطرفية، "
            "وبعدين ■ وقف وابني - ستظهر runbooks هنا.")
        self.empty.setWordWrap(True)
        self.empty.setObjectName("hint")
        lay.addWidget(self.empty)
        self.refresh()

    def _set_state(self, html):
        """Set the status line and bring it into view.

        The panel sits in a scrolling page; with the timeline selected the page can be
        scrolled down, and a message that explains why nothing happened was arriving
        clipped at the top edge. Every status goes through here."""
        self.state.setText(html)
        w = self.parentWidget()
        while w is not None and not isinstance(w, QScrollArea):
            w = w.parentWidget()
        if w is not None:
            w.verticalScrollBar().setValue(0)

    def recording(self):
        """Path of the active session log while recording, else None."""
        return self._log if (self._log and self.stop_btn.isEnabled()) else None

    def _paths_for(self, stamp):
        """(md, html) for a session stamp, building from the session log when needed."""
        md = os.path.join(self._out_dir(), stamp + ".md")
        phtml = os.path.join(self._out_dir(), stamp + ".html")
        if not os.path.exists(md):
            log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
            if os.path.exists(log):
                paths = zrunbook.build(log, out_dir=self._out_dir())
                md, phtml = paths[0], paths[1]
        return md, phtml

    def preview_selected(self):
        it = self.list.currentItem()
        if not need(self, it, "Pick a runbook entry first. | اختر سطرًا من runbook أولًا."):
            return
        if not self.show_preview:
            say(self, "Preview needs a file or browser view here. | المعاينة تتطلب ملفًا أو متصفحًا هنا.")
            return
        _md, phtml = self._paths_for(self._stamp_of(it))
        if os.path.exists(phtml):
            self.show_preview(phtml)

    def open_external(self):
        it = self.list.currentItem()
        if not need(self, it, "Pick a runbook entry first. | اختر سطرًا من runbook أولًا."):
            return
        _md, phtml = self._paths_for(self._stamp_of(it))
        if os.path.exists(phtml):
            QDesktopServices.openUrl(QUrl.fromLocalFile(phtml))

    def _out_dir(self):
        d = QSettings("Zeyad", "Z Code").value("runbook/out_dir", "", type=str)
        return d if d else zrunbook.OUT

    def choose_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Save folder | مجلد الحفظ", self._out_dir())
        if d:
            QSettings("Zeyad", "Z Code").setValue("runbook/out_dir", d)
            self.out_edit.setText(short_home(d))

    def open_selected(self):
        """Open the built runbook (.md) from the chosen save folder inside the IDE."""
        it = self.list.currentItem()
        if not need(self, it, "Pick a runbook entry first. | اختر سطرًا من runbook أولًا."):
            return
        md, _phtml = self._paths_for(self._stamp_of(it))
        if os.path.exists(md):
            self.open_file(md)

    def export_selected(self):
        """Row 392: the selected session as a PDF or as Markdown, where the user says.

        The format comes from the dialog's own filter and from the extension the user
        typed, so a name typed without an extension still lands in a format they chose.
        """
        it = self.list.currentItem()
        if not need(self, it, "Pick a runbook entry first. | اختر سطرًا من runbook أولًا."):
            return
        stamp = self._stamp_of(it)
        log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
        if not os.path.exists(log):
            self._set_state(T("this session's log is gone | سجل هذه الجلسة غير موجود"))
            return
        start = os.path.join(os.path.expanduser("~"), stamp)
        dest, chosen = QFileDialog.getSaveFileName(
            self, T("Export runbook | تصدير الرونبوك"), start,
            "PDF (*.pdf);;Markdown (*.md)")
        if not dest:
            return
        ext = os.path.splitext(dest)[1].lower()
        if ext not in (".pdf", ".md"):
            dest += ".pdf" if "PDF" in (chosen or "") else ".md"
        title = self.title.text().strip() or None
        try:
            if dest.lower().endswith(".pdf"):
                zrunbook.export_pdf(log, dest, title=title)
            else:
                zrunbook.export_markdown(log, dest, title=title)
        except Exception as e:                      # a failed export says why, it never goes quiet
            self._set_state(T("could not write %s: %s | تعذّرت الكتابة إلى %s: %s"
                              % (dest, e, dest, e)))
            return
        from .savefeedback import saved
        saved(self, dest, status=None,
              what=T("the runbook was exported | اتصدّر الرونبوك"))

    # ---------- row 393: walking the recorded steps ----------
    def _steps_of_selected(self):
        it = self.list.currentItem()
        if it is None:
            return []
        log = os.path.join(zrunbook.SESSIONS, self._stamp_of(it) + ".jsonl")
        if not os.path.exists(log):
            return []
        return zrunbook.clean_steps(zrunbook.load(log))

    def play_selected(self):
        """Start the walk at the first recorded step."""
        self._walk = self._steps_of_selected()
        self._walk_i = 0
        if not self._walk:
            self._set_state(T("this session has no steps to walk | هذه الجلسة ليس فيها خطوات للسير عليها"))
            return
        self._render_walk()

    def next_step(self):
        """The next recorded step. At the end it stays put and says so."""
        if not getattr(self, "_walk", None):
            return
        if self._walk_i + 1 >= len(self._walk):
            self._set_state(T("that was the last step | كانت هذه آخر خطوة"))
            return
        self._walk_i += 1
        self._render_walk()

    def restart_play(self):
        """Back to the first recorded step."""
        if not getattr(self, "_walk", None):
            return
        self._walk_i = 0
        self._render_walk()

    def _render_walk(self):
        """Draw the step the walk is on: what was recorded, and nothing that runs again."""
        steps = self._walk
        i = self._walk_i
        r = steps[i]
        total = len(steps)
        head = T("step %d of %d | الخطوة %d من %d" % (i + 1, total, i + 1, total))
        body = []
        if r.get("type") == "edit":
            body.append(T("edit | تعديل") + ": " + str(r.get("path") or ""))
            ex = r.get("explain") or {}
            if ex.get("en"):
                body.append(T("why | ليه") + ": " + str(ex.get("en")) + " / " + str(ex.get("ar") or ""))
            if r.get("diff"):
                body.append(str(r.get("diff")))
        else:
            body.append(T("command | الأمر") + ": " + str(r.get("cmd") or ""))
            if r.get("cwd"):
                body.append(T("folder | المجلد") + ": " + str(r.get("cwd")))
            if r.get("exit") is not None:
                body.append(T("exit code | كود الخروج") + ": " + str(r.get("exit")))
            if r.get("out"):
                body.append(T("recorded output | المخرجات المسجّلة") + ":\n" + str(r.get("out")))
        self.play_lbl.setText(head)
        self.play_view.setPlainText("\n".join(body))
        self.play_view.setVisible(True)
        self.next_btn.setEnabled(total > 1)
        self.restart_btn.setEnabled(True)

    # ---------- the step timeline ----------
    def show_timeline(self):
        """Every step of the selected session, in order, each with the explanation
        the recorder can give for it: what the command does, its flags, its warnings."""
        # Row 418: the guide's sampler showed the same two items moved, with no rowsMoved and
        # no layoutChanged, inside the first event-loop turn after a fill that started from
        # showEvent -> refresh -> setCurrentRow -> currentItemChanged. This counts how deep
        # show_timeline is when it runs and prints the stack when it is already inside one, so
        # the nesting is either shown or ruled out by a run instead of by argument.
        depth = getattr(self, "_fill_depth", 0)
        if os.environ.get("ZC_RB_TRACE"):
            import traceback
            print("ZC_RB_TRACE fill depth", depth, file=sys.stderr)
            if depth:
                sys.stderr.write("".join(traceback.format_stack()[-10:]))
        self._fill_depth = depth + 1
        try:
            self._show_timeline_body()
        finally:
            self._fill_depth = depth

    def _on_item_changed(self, item, column):
        """Row 418: names whoever writes the text of a row that is already in the tree."""
        import traceback
        try:
            dt = (time.monotonic_ns() - getattr(self, "_fill_end_ns", 0)) / 1000000.0
        except Exception:
            dt = -1.0
        try:
            print("ZC_RB_TRACE itemChanged", item.data(0, Qt.UserRole + 1), column,
                  repr(item.text(column))[:40], round(dt, 1), file=sys.stderr)
        except Exception:
            pass
        sys.stderr.write("".join(traceback.format_stack()[-8:]))

    def _assert_order(self):
        """Row 418: after the fill returns, the view is checked on the next event-loop turn.
        If the rows came out in another order they are put back, and the repair is printed -
        a silent re-order would hide the cause instead of naming it."""
        want = getattr(self, "_want_order", None)
        if not want:
            return
        cur = [self.timeline.topLevelItem(i).text(0) for i in range(self.timeline.topLevelItemCount())]
        if cur == want:
            return
        print("ZC_RB_TRACE order repaired", cur, "->", want, file=sys.stderr)
        rows = [self.timeline.takeTopLevelItem(0) for _ in range(self.timeline.topLevelItemCount())]
        by = {it.text(0): it for it in rows if it is not None}
        self.timeline.clear()
        self.timeline.addTopLevelItems([by[k] for k in want if k in by])

    def _show_timeline_body(self):
        self.timeline.clear()
        # the reset has to be before the insert loop as well: a stale indicator is what a first
        # fill sorts by, and the reset at the end of this method is already too late for it
        try:
            self.timeline.setSortingEnabled(False)
            self.timeline.header().setSortIndicator(-1, Qt.AscendingOrder)
        except Exception:
            pass
        it = self.list.currentItem()
        if it is None:
            return
        stamp = self._stamp_of(it)
        log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
        if not os.path.exists(log):
            return
        try:
            # keep_failed: the timeline is the record of what happened, so it keeps the
            # navigation commands and the retries the built runbook leaves out
            steps = zrunbook.clean_steps(zrunbook.load(log), keep_failed=True)
        except Exception as e:
            top = QTreeWidgetItem(["", "-- %s" % e, ""])
            self.timeline.addTopLevelItem(top)
            return
        fix = bool(os.environ.get("ZC_RB_ORDER_FIX"))
        tops = []
        for i, r in enumerate(steps, 1):
            kind = r.get("type") or "cmd"
            if kind == "edit":
                head = "✎ " + str(r.get("path", ""))
                what = T("تعديل ملف | edit: +%s / -%s" % (r.get("added", 0), r.get("removed", 0)))
            elif kind == "tui":
                head = "▣ " + str(r.get("prog") or r.get("cmd") or "")
                what = T("برنامج بشاشة كاملة | full-screen program")
            else:
                head = "● " + str(r.get("cmd", ""))
                en, ar = zrunbook.describe(str(r.get("cmd", "")))
                what = T("%s | %s" % (en, ar))
            top = QTreeWidgetItem([str(i), head, what])
            # a per-creation identity and creation time, so a run can tell a moved row from a
            # rewritten one: the counter is monotonic for the whole process, not per fill
            top.setData(0, Qt.UserRole + 1, next(_ITEM_SEQ))
            top.setData(0, Qt.UserRole + 2, time.monotonic_ns())
            top.setToolTip(1, str(r.get("cmd") or r.get("path") or ""))
            if fix:
                tops.append(top)
            else:
                self.timeline.addTopLevelItem(top)
            if kind == "cmd":
                for en, ar in zrunbook.command_details(str(r.get("cmd", ""))):
                    top.addChild(QTreeWidgetItem(["", "", T("%s | %s" % (en, ar))]))
                for en, ar in zrunbook.warnings(str(r.get("cmd", ""))):
                    w = QTreeWidgetItem(["", "", "⚠ " + T("%s | %s" % (en, ar))])
                    top.addChild(w)
                ec = r.get("exit")
                if ec not in (None, 0):
                    top.addChild(QTreeWidgetItem(["", "", T("خرج بكود %s | exited with %s" % (ec, ec))]))
            elif kind == "edit":
                exp = r.get("explain")
                if isinstance(exp, dict):
                    top.addChild(QTreeWidgetItem(["", "", T("%s | %s" % (exp.get("en", ""), exp.get("ar", "")))]))
                    for en, ar in exp.get("points", []):
                        top.addChild(QTreeWidgetItem(["", "", "• " + T("%s | %s" % (en, ar))]))
                elif exp:
                    top.addChild(QTreeWidgetItem(["", "", str(exp)]))
                diff = str(r.get("diff") or "")
                for line in diff.splitlines()[:40]:
                    if line.startswith("+") or line.startswith("-"):
                        top.addChild(QTreeWidgetItem(["", "", line[:160]]))
            if r.get("cwd"):
                # row 432: a runbook gets shared, so the step shows `~/projects/demo/MyApp`
                # instead of the machine-specific absolute home path
                # ... and isolated, because in an Arabic sentence bidi puts the
                # neutral `~/` on the wrong side and the row read `MyApp/~/` in the frame
                # (17 Dec 19:12). This Qt build ignores LRI/PDI, so the mark is LRM (i18n.py).
                _cwd = "\u200e" + short_home(str(r.get("cwd"))) + "\u200e"
                top.addChild(QTreeWidgetItem(["", "", T("في %s | in %s" % (_cwd, _cwd))]))
        if fix:
            # the fix, behind ZC_RB_ORDER_FIX=1 so the same build can be run with it off and on:
            # build the rows apart, put them in once, and keep the wanted order to check against
            self._want_order = [it.text(0) for it in tops]
            self.timeline.clear()
            self.timeline.addTopLevelItems(tops)
            self._paint_guard = _PaintOnce(self.timeline, self._assert_order)
        # a stale Descending indicator on the # column is what row 417 was filed from: the
        # order is insertion order, so the arrow must not claim anything else.
        # Row 418: QHeaderView::sortIndicatorChanged is wired to QTreeModel::sort, which defers
        # the sort to a 0ms timer - so calling this AFTER the rows exist schedules a sort that
        # runs on the first event-loop turn, which is exactly where the guide measured the flip.
        # ZC_RB_NO_TAIL_IND skips this call, ZC_RB_NO_EXPAND skips the expand, so one build can
        # tell which of the two schedules it.
        if not os.environ.get("ZC_RB_NO_TAIL_IND"):
            try:
                self.timeline.header().setSortIndicator(-1, Qt.AscendingOrder)
            except Exception:
                pass
        if not os.environ.get("ZC_RB_NO_EXPAND"):
            self.timeline.expandToDepth(0)
        self._fill_end_ns = time.monotonic_ns()
        if os.environ.get("ZC_RB_EVENTS"):
            if getattr(self, "_order_spy", None) is None:
                self._order_spy = _OrderSpy(
                    self.timeline,
                    lambda: [self.timeline.topLevelItem(k).text(0) for k in range(self.timeline.topLevelItemCount())])
            self._order_spy.arm()

    def showEvent(self, ev):
        super().showEvent(ev)
        try:
            self.refresh()          # labels are built with the language of the moment
        except Exception:
            pass

    @staticmethod
    def _mark_empty(log):
        if not log:
            return
        meta = log[:-len(".jsonl")] + ".meta.json"
        try:
            with open(meta, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d["empty"] = True
        try:
            with zrunbook._private_open(meta, "w") as f:
                json.dump(d, f, ensure_ascii=False)
        except Exception:
            pass

    def delete_session(self):
        """Remove the selected recording from the list and from disk.

        Row 32: the panel could record a session and never drop one, so a wrong or empty
        recording stayed in the list for good. The question names the session and says the
        two files it deletes; nothing else in the folder is touched.
        """
        it = self.list.currentItem()
        if it is None:
            return
        stamp = self._stamp_of(it)
        title = it.text()
        if not confirm.ask(self, "Delete session | حذف الجلسة",
                           "Delete this recording? | أتريد حذف هذا التسجيل؟\n%s\n%s.jsonl · %s.meta.json"
                           % (title, stamp, stamp)):
            return
        gone = 0
        for ext in (".jsonl", ".meta.json"):
            f = os.path.join(zrunbook.SESSIONS, stamp + ext)
            try:
                if os.path.exists(f):
                    os.remove(f)
                    gone += 1
            except OSError as e:
                self._set_state("could not delete | تعذّر الحذف: %s" % e)
                return
        self._log = None
        self.refresh()
        self._set_state("deleted: %s | تم الحذف: %s  (%d)" % (stamp, stamp, gone))

    def refresh(self):
        self.list.clear()
        for s in zrunbook.list_sessions():
            title = s
            meta = os.path.join(zrunbook.SESSIONS, s + ".meta.json")
            try:
                with open(meta, encoding="utf-8") as f:
                    title = json.load(f).get("title") or s
            except (OSError, ValueError):
                pass
            lg = os.path.join(zrunbook.SESSIONS, s + ".jsonl")
            try:
                raw = zrunbook.load(lg)
                # count what the timeline will show: it keeps the failed attempts and the
                # navigation commands, so a plain clean_steps() here reads one short
                nsteps = len(zrunbook.clean_steps(raw, keep_failed=True))
            except Exception:
                raw, nsteps = [], 0
            _empty = False
            try:
                with open(meta, encoding="utf-8") as f:
                    _empty = bool(json.load(f).get("empty"))
            except (OSError, ValueError):
                pass
            if not raw and lg != self._log and not _empty:
                continue                      # an empty session is not a recording: do not list it
            if _empty and not raw:
                label = (title if title == s else "%s (%s)" % (title, s)) + \
                        "  -  " + T("nothing was captured | لم يُسجَّل أي شيء")
            else:
                label = (title if title == s else "%s (%s)" % (title, s)) + "  -  %d %s" % (nsteps, T("steps | خطوات"))
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, s)   # the stamp is the real key; the title is what he sees
            self.list.addItem(it)
        self.empty.setVisible(self.list.count() == 0)
        self.list.setVisible(self.list.count() > 0)
        # a rebuilt list had no current row, so the timeline under it stayed blank
        # right after Stop + Build while the page promised a step table. Select the
        # newest entry so its steps show immediately.
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)

    @staticmethod
    def _stamp_of(it):
        return it.data(Qt.UserRole) or it.text()

    def start(self):
        self.start_btn.setEnabled(False)
        self._set_state(T("بجهز التسجيل… | starting the recording…"))
        try:
            QApplication.processEvents()
        except Exception:
            pass
        try:
            self._start_impl()
        except Exception as e:
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self._set_state(T('<span style="color:#E5484D">فشل بدء التسجيل | could not start recording: %s</span>' % e))
            confirm.notice(self, "Runbook", "فشل بدء التسجيل | could not start recording:\n%s" % e)

    def _start_impl(self):
        if os.environ.get("ZC_MUTATE_403") == "1":
            # the state row 403 was about: the recording writes the language itself.
            # window() here is the panel's scroll area, not the main window (measured 20 Dec 02:04).
            from PyQt5.QtWidgets import QApplication as _QApp
            _w = _QApp.activeWindow()
            if _w is None or not hasattr(_w, "toggle_language"):
                _w = next((c for c in _QApp.topLevelWidgets() if hasattr(c, "toggle_language")), None)
            _w.toggle_language()
        zrunbook._private_dir(zrunbook.DATA)
        zrunbook._private_dir(zrunbook.SESSIONS)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        n = 2
        while os.path.exists(os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")):
            stamp = "%s-%d" % (datetime.datetime.now().strftime("%Y%m%d-%H%M%S"), n)
            n += 1
        self._log = os.path.join(zrunbook.SESSIONS, stamp + ".jsonl")
        meta = os.path.join(zrunbook.SESSIONS, stamp + ".meta.json")
        title = self.title.text().strip() or f"Session {stamp}"
        with zrunbook._private_open(meta, "w") as f:
            json.dump({"title": zrunbook.mask(title), "started": time.time()}, f, ensure_ascii=False)
        if self.focus_terminal:
            self.focus_terminal()
        term = self.get_terminal()
        open(self._log + ".active", "w").close()   # hook gate: recording is on
        # hook every terminal tab WITHOUT restarting it (3.74.0); tabs running a
        # program or holding unsent input are skipped untouched and reported
        skipped = term.set_runbook_hook(zrunbook.HOOK,
                                        {"ZR_LOG": self._log,
                                         "ZR_PY": os.path.abspath(zrunbook.__file__)})
        if len(skipped) >= term.tabs.count():
            # Nothing would be written: the panel must not put up a red ● and claim a
            # recording that cannot happen. Refuse, say why, and leave no empty session.
            term.clear_runbook_hook()
            for _p in (self._log, self._log + ".active", meta):
                try:
                    os.unlink(_p)
                except OSError:
                    pass
            self._log = None
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            self._set_state(T("<span style=\"color:#E5484D\">✕</span> " + refusal_reason(
                [getattr(term.tabs.widget(_i), "shell", "") for _i in range(term.tabs.count())])))
            return
        msg = ('<span style="color:#E5484D">●</span> '
               + T("recording terminal + editor | يسجّل الطرفية والمحرر…"))
        if skipped:
            msg += ('<br><span style="color:#E5A50A">'
                    + T("not recorded (busy or has unsent input): %s | تبويبات لن تُسجَّل (بها برنامج يعمل أو كتابة غير مرسلة): %s"
                        % (", ".join(skipped), ", ".join(skipped)))
                    + '</span>')
        self._set_state(msg)
        if getattr(self, 'on_start', None): self.on_start()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def stop(self):
        if getattr(self, 'on_stop', None):
            try: self.on_stop()  # flush the last unsaved editor changes into the log
            except Exception: pass
        term = self.get_terminal()
        term.clear_runbook_hook()  # back to normal shells everywhere
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if not self._log or not os.path.exists(self._log) or not os.path.getsize(self._log):
            # the session stays visible in the list, labelled empty, instead of vanishing
            self._mark_empty(self._log)
            self._set_state(T("لم يُسجَّل شيء | nothing recorded"))
            self.refresh()
            return
        paths = zrunbook.build(self._log, out_dir=self._out_dir())
        from .savefeedback import saved
        saved(self, (paths[0] if paths else self._out_dir()))
        # count the same way the list does, so the status and the entry cannot disagree
        # about how many steps this session has -- and say the command count too when the
        # two differ, so "(1 steps)" over two logged commands stops reading like a bug
        try:
            ns, nc = count_steps(zrunbook.load(self._log))
        except Exception:
            ns, nc = 0, 0
        tail = steps_status(ns, nc)
        self._set_state(T("saved: %s  (%d steps) | تم الحفظ: %s  (%d خطوة)" % (os.path.basename(paths[0]), ns, os.path.basename(paths[0]), ns)) + tail)
        self.refresh()
        self.open_file(paths[0])
        confirm.notice(self, "Runbook",
                                T("runbook created | تم إنشاء runbook:") + "\n" + "\n".join(paths))

    def rebuild(self):
        it = self.list.currentItem()
        if not need(self, it, "Pick a runbook entry first. | اختر سطرًا من runbook أولًا."):
            return
        log = os.path.join(zrunbook.SESSIONS, self._stamp_of(it) + ".jsonl")
        if os.path.exists(log):
            paths = zrunbook.build(log, out_dir=self._out_dir())
            self.open_file(paths[0])
