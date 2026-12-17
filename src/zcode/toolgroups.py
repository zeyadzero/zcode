"""Tools dock grouping (3.90.7).

The real tab widget stays exactly as it was (every tool is still a page in it, so the Hub, menus,
shortcuts, pinning, detach/re-dock and plugins keep working). A group bar sits above it; the real
tab bar shows only the tools of the selected group.

The arrangement is a small model: an ordered list of entries {id, label, tools:[tool keys]}. The
defaults below are only the starting arrangement. The user can drag any tool tab onto any group,
drag it out to become its own top-level tab, or drag a top-level tab onto a group to make it a
sub-tab. The arrangement is saved and restored exactly.

A tool can never be lost: every move removes the key from one list and adds it to another in one
step, the set of all keys is compared before and after, and the move is undone if it differs.
Pages that no entry mentions (plugins, new tools) are appended to "More | المزيد"."""
import json
from PyQt5.QtCore import Qt, QSettings, QObject, QEvent, QMimeData, QPoint, QByteArray
from PyQt5.QtGui import QDrag
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTabBar, QToolButton, QApplication
from .i18n import T

SET_GROUP = "toolgroups/group"
SET_LAST = "toolgroups/last/"
SET_LAYOUT = "toolgroups/layout"
MIME = "application/x-zcode-toolgroup"

# (id, label or None = take the tool's own tab title, [panel attribute names])
DEFAULTS = [
    ("command", None, ["devcmd_panel"]),
    ("git", None, ["git_panel"]),
    ("remote", "Remote | عن بعد", ["ssh_panel", "remote_panel", "remote_ws", "multi_server"]),
    ("containers", "Containers | الحاويات", ["docker_panel", "docker_builders", "compose_panel", "vagrant_panel", "k8s_panel"]),
    ("servers", "Servers & IaC | خوادم و IaC", ["iac_panel", "cloud_panel", "server_features_panel"]),
    ("ops", "Linux & Ops | لينكس والعمليات", ["sysadmin_panel", "log_panel", "ports_panel", "monitor_panel", "cron_panel", "packages_panel", "security_panel"]),
    ("web", "Web & API | الويب وواجهات API", ["web_servers", "api_panel", "browser_panel", "npm_panel", "mermaid_panel"]),
    ("data", "Data & AI | البيانات", ["data_panel", "metrics_panel", "charts_panel", "ml_panel", "ai_panel"]),
    ("code", "Code | الكود", ["diff_panel", "outline_panel", "snippet_panel", "todo_panel", "runbook_panel", "dotnet_panel"]),
    ("conv", "Converters | المحولات", ["json_tool", "env_manager", "crypto_panel", "quick_tools", "toolbox_panel", "utils_panel", "link_panel"]),
    ("lab", "Draw & Lab | الرسم", ["draw_panel", "netlab_panel", "shell_trace"]),
]
MORE_ID, MORE_LABEL = "more", "More | المزيد"
# The name each group shows when the full one does not fit the strip. Short enough
# to keep twelve groups on one row, still the same word, and the full label stays
# in the tab's tooltip.
SHORT = {
    "command": "Cmd | أوامر",
    "git": "Git | Git",
    "remote": "Remote | عن بعد",
    "containers": "Boxes | حاويات",
    "servers": "Servers | خوادم",
    "ops": "Linux | لينكس",
    "web": "Web | ويب",
    "data": "Data | بيانات",
    "code": "Code | كود",
    "conv": "Convert | تحويل",
    "lab": "Draw | رسم",
    "more": "More | المزيد",
}
GROUPS = [(g[0], g[1], g[2], len(g[2]) == 1) for g in DEFAULTS]   # kept for tests/back-compat



def _mark(label):
    """Row 312: where the two and a half seconds of ToolGroups go.

    Measured: _load 0.00s, the bar rebuild 0.00s, _order 0.00s, retip 0.00s,
    and the setTabVisible loop inside _apply_visibility 1.51s. Turning widget
    updates off around that loop, and skipping tabs whose state is already
    right, both left it at 1.50s: the cost is inside setTabVisible itself, about
    27ms a call over 56 tabs, so the fix is not to call it 56 times at build.
    """
    try:
        from . import startup
        startup.mark(label)
    except Exception:
        pass

class _Drag(QObject):
    """Event filter that turns a tab bar into a drag source and a drop target."""
    def __init__(self, ctl, bar, kind):
        super().__init__(bar)
        self.ctl, self.bar, self.kind = ctl, bar, kind
        self.press = None
        self.idx = -1
        bar.setAcceptDrops(True)
        bar.installEventFilter(self)

    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
            self.press, self.idx = e.pos(), self.bar.tabAt(e.pos())
        elif t == QEvent.MouseMove and self.press is not None and (e.buttons() & Qt.LeftButton):
            if self.idx >= 0 and (e.pos() - self.press).manhattanLength() >= QApplication.startDragDistance():
                self.press = None
                self.start(self.idx)
                return True
        elif t == QEvent.MouseButtonRelease:
            self.press = None
        elif t in (QEvent.DragEnter, QEvent.DragMove):
            if e.mimeData().hasFormat(MIME):
                e.acceptProposedAction()
                return True
        elif t == QEvent.Drop and e.mimeData().hasFormat(MIME):
            try:
                data = json.loads(bytes(e.mimeData().data(MIME)).decode("utf-8"))
                self.ctl.drop(self.kind, data, e.pos())
            except Exception as ex:
                self.ctl.last_error = "drop: %s" % ex
            e.acceptProposedAction()
            return True
        return False

    def start(self, idx):
        data = self.ctl.payload(self.kind, idx)
        if not data:
            return
        m = QMimeData()
        m.setData(MIME, QByteArray(json.dumps(data).encode("utf-8")))
        d = QDrag(self.bar)
        d.setMimeData(m)
        d.exec_(Qt.MoveAction)


class _BodyDrop(QObject):
    """Dropping a tab on the tool area (not on a bar) makes it its own top-level tab."""
    def __init__(self, ctl, tabs):
        super().__init__(tabs)
        self.ctl = ctl
        tabs.setAcceptDrops(True)
        tabs.installEventFilter(self)

    def eventFilter(self, o, e):
        t = e.type()
        if t in (QEvent.DragEnter, QEvent.DragMove) and e.mimeData().hasFormat(MIME):
            e.acceptProposedAction(); return True
        if t == QEvent.Drop and e.mimeData().hasFormat(MIME):
            try:
                self.ctl.drop("body", json.loads(bytes(e.mimeData().data(MIME)).decode("utf-8")), e.pos())
            except Exception:
                pass
            e.acceptProposedAction(); return True
        return False


class ToolGroups(QWidget):
    def __init__(self, win, tabs, parent=None):
        super().__init__(parent)
        self.win, self.tabs = win, tabs
        self._busy = False
        self.entries = []        # model: [{"id","label","tools":[key]}]
        self.pages = {}          # key -> page widget (only those currently docked)
        self.shown = []          # bar index -> entry id
        self.last_error = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        from .fitbar import FitWrapBar as FitLabelsTabBar
        # 3.92.x (Zeyad's screen): every group on one row, no arrows. The name has
        # three sizes and refit() picks the widest that fits (see fitbar.py).
        self.bar = FitLabelsTabBar()
        self.bar.full_provider = self._full_label
        self.bar.short_provider = self._short_label
        self.tabs.tabBar().allow = self._allowed      # row 213: paging must respect the group filter
        self.bar.setObjectName("toolGroups")
        self.bar.setExpanding(False)
        # 3.92.0: scroll buttons off + our own hidden tabs meant every group after
        # Converter (including More, which holds PDF and Notes) was unreachable.
        # 3.92.x: the bar pages itself now (FitTabBar hides the tabs that do not fit and
        # keeps whole readable labels). Qt's own scroll buttons left the tabs at natural
        # width outside the bar, where nothing scrolled them: seven groups were unreachable.
        self.bar.setUsesScrollButtons(False)
        # 3.92.x: never cut a group name to 'Se... Li... We...'. A group keeps its whole
        # label and the strip scrolls (Qt's own arrows here reach every group).
        self.bar.setElideMode(Qt.ElideNone)
        self.bar.setDrawBase(False)
        self.bar.setToolTip(T("Drag a tab onto another group to move it in, or drop it on the tool area to make it its own tab | اسحب التاب على جروب تاني"))
        self.gprev = self._gbtn("‹", "Previous group | الجروب السابق", -1)
        self.gnext = self._gbtn("›", "Next group | الجروب التالي", +1)
        row.addWidget(self.gprev)
        row.addWidget(self.bar, 1)
        row.addWidget(self.gnext)
        self.btn_prev = self._btn("◀", "Previous tool | الأداة السابقة", -1)
        self.btn_next = self._btn("▶", "Next tool | الأداة التالية", +1)
        self.btn_reset = QToolButton()
        self.btn_reset.setText("⟲")
        self.btn_reset.setObjectName("tabStep")   # 3.90.12: same rule as the two arrows
        self.btn_reset.setAutoRaise(True)
        self.btn_reset.setFocusPolicy(Qt.NoFocus)
        self.btn_reset.setToolTip(T("Reset layout | إعادة ضبط التخطيط"))
        self.btn_reset.clicked.connect(self.reset_layout)
        row.addWidget(self.btn_reset)
        row.addWidget(self.btn_prev)
        row.addWidget(self.btn_next)
        lay.addLayout(row)
        lay.addWidget(tabs, 1)
        self._gdrag = _Drag(self, self.bar, "group")
        self._tdrag = _Drag(self, tabs.tabBar(), "tool")
        self._body = _BodyDrop(self, tabs)
        _mark("groups: before _load")
        self._load()
        _mark("groups: after _load")
        self.bar.currentChanged.connect(self._group_changed)
        tabs.currentChanged.connect(self._tool_changed)
        tabs.structure_changed.connect(self._restructure)
        self._restructure()
        _mark("groups: after _restructure")
        want = QSettings("Zeyad", "Z Code").value(SET_GROUP, "")
        if want in self.shown:
            self.bar.setCurrentIndex(self.shown.index(want))
        self._group_changed(self.bar.currentIndex())

    # ------------------------------------------------------------ keys / model
    def _btn(self, text, tip, step):
        b = QToolButton()
        b.setObjectName("tabStep")   # 3.90.12: the strip arrows carry their own theme rule
        b.setText(text)
        b.setAutoRaise(True)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(lambda: self.step(step))
        return b

    def _gbtn(self, text, tip, step):
        b = QToolButton()
        b.setObjectName("tabStep")
        b.setText(text)
        b.setAutoRaise(True)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(lambda: self.step_group(step))
        b.hide()
        return b

    def step_group(self, d):
        j = self.bar.currentIndex() + d
        if 0 <= j < self.bar.count():
            self.bar.setCurrentIndex(j)

    def update_overflow(self):
        """No arrows on the group strip: every group is on the row (full, short or tiny
        name), and when even that does not fit the wheel walks the strip. A tab hidden
        behind a ‹ › was Zeyad's complaint, so the buttons stay hidden for good."""
        over = False
        self.gprev.setVisible(over)
        self.gnext.setVisible(over)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        try:
            self.bar.refit()
        except Exception:
            pass
        self.update_overflow()

    def _attr_map(self):
        """id(page) -> attribute name, without building a page that is not built.

        Row 313: this used to call getattr on every name in DEFAULTS, which built
        all 56 tool panels at the exact moment the deferred ones were meant to
        wait. Reading __dict__ sees the pages that exist and nothing else; the
        key for every page still comes from the same attribute names, so a saved
        layout keeps matching and no migration is needed.
        """
        m = {}
        built = getattr(self.win, "__dict__", None) or {}
        for _id, _l, names in DEFAULTS:
            for n in names:
                w = built.get(n)
                if w is not None:
                    m[id(w)] = n
        return m

    def key_of(self, w):
        i = self.tabs.indexOf(w)
        # the page carries its own tool name: tabs are reordered here, so an
        # index-based key would hand a page another tool's key (row 313)
        k = getattr(w, "zc_tool_name", None)
        if k:
            return k
        k = self._attr_map().get(id(w))
        if k:
            return k
        # The label can be blank while the strip is in its icon mode, and "t:" alone gave four
        # different pages the same key (row 328): the group then listed keys no page answered to
        # and their tabs stayed hidden. The bar's own full label is the name the key was made
        # from in the first place, so the same page always lands on the same key.
        name = ""
        if i >= 0:
            bar = self.tabs.tabBar()
            full = bar.full_text(i) if hasattr(bar, "full_text") else ""
            painted = self.tabs.tabText(i)
            # The painted label is not a name: it is elided with an ellipsis when the strip is
            # narrow (row 329) and it used to be blank in the icon fallback. The bar's own full
            # label is the name the key has to be built from, so it never depends on the width.
            name = full or painted or self.tabs.tabToolTip(i) or ""
        if not name:
            name = (w.objectName() if hasattr(w, "objectName") else "") or type(w).__name__
        return "t:" + name

    def _default_entries(self):
        return [{"id": i, "label": l, "tools": list(n)} for i, l, n in DEFAULTS]

    def _load(self):
        raw = QSettings("Zeyad", "Z Code").value(SET_LAYOUT, "")
        ents = None
        try:
            ents = json.loads(raw) if raw else None
            if not (isinstance(ents, list) and all(isinstance(x, dict) and isinstance(x.get("tools"), list) and x.get("id") for x in ents)):
                ents = None
        except Exception:
            ents = None
        if ents:
            # A saved layout is a file on disk, and a key in it that names no tool
            # was drawn as an empty tab: the drop handler writes "t:" + the tab
            # text, so a tab whose text was empty at save time came back as a tool
            # with no tool behind it (seen 13 Dec 13:25 in group 'conv'). The known
            # keys are the ones DEFAULTS names; anything else is dropped and said
            # out loud, not drawn.
            known = set()
            for _i, _l, _names in DEFAULTS:
                known.update(_names)
            # and the keys the live pages actually answer to: a page that is not in
            # DEFAULTS is keyed "t:" + its tab text, and those keys are real
            for _i in range(self.tabs.count()):
                _w = self.tabs.widget(_i)
                if _w is not None:
                    known.add(self.key_of(_w))
            dropped = []
            for _e in ents:
                keep = []
                for _k in _e["tools"]:
                    if _k in known:
                        keep.append(_k)
                    else:
                        dropped.append(_k)
                _e["tools"] = keep
            if dropped:
                self.last_error = "unknown tool keys dropped: %s" % ", ".join(sorted(set(dropped)))
                print("[toolgroups] %s" % self.last_error)
        self.entries = ents or self._default_entries()

    def save(self):
        QSettings("Zeyad", "Z Code").setValue(SET_LAYOUT, json.dumps(self.entries, ensure_ascii=False))

    def reset_layout(self):
        self.entries = self._default_entries()
        self.save()
        self._restructure()

    def all_keys(self):
        out = []
        for e in self.entries:
            out += e["tools"]
        return out

    def _heal_keys(self):
        """Give an entry back the page that its dead key was made from (row 328).

        An older key scheme fell back to the tab's label, and a label can change (a language
        switch, or the strip blanking it in icon mode). The entry then held a key no page
        answers to, and the tool stayed hidden in its group with nothing on the strip to click.
        Only keys that already have no page are touched, and only when a page's title matches
        the label the key was built from.
        """
        by_title = {}
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            t = self.tabs.tabText(i)
            if not t:
                bar = self.tabs.tabBar()
                t = bar.full_text(i) if hasattr(bar, "full_text") else ""
            if t and w is not None:
                # the stored label may be the "English | العربية" pair or just one side, and
                # the key was made from whichever was on the tab at the time
                for part in [t] + t.split(" | "):
                    if part.strip():
                        by_title.setdefault(part.strip(), self.key_of(w))
        taken = set(self.all_keys())
        for e in self.entries:
            for j, k in enumerate(list(e["tools"])):
                if k in self.pages or not k.startswith("t:"):
                    continue
                label = k[2:]
                for part in [label] + label.split(" | "):
                    new = by_title.get(part.strip())
                    if new and new in self.pages and new not in taken:
                        e["tools"][j] = new
                        taken.add(new)
                        break

    def _scan(self):
        self.pages = {}
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            self.pages[self.key_of(w)] = w
        self._heal_keys()
        # pages nobody mentions go to More (never lost, never duplicated)
        known = set(self.all_keys())
        extra = [k for k in self.pages if k not in known]
        if extra:
            more = next((e for e in self.entries if e["id"] == MORE_ID), None)
            if more is None:
                more = {"id": MORE_ID, "label": MORE_LABEL, "tools": []}
                self.entries.append(more)
            more["tools"] += extra
        seen = set()
        for e in self.entries:                     # a key may appear once only
            e["tools"] = [k for k in e["tools"] if not (k in seen or seen.add(k))]

    def entry(self, eid):
        return next((e for e in self.entries if e["id"] == eid), None)

    def present(self, e):
        return [k for k in e["tools"] if k in self.pages]

    def _full_label(self, i):
        if not (0 <= i < len(self.shown)):
            return self.bar.tabText(i)
        e = next((x for x in self.entries if x["id"] == self.shown[i]), None)
        return (self.label_of(e) if e else self.bar.tabText(i)).replace("&", "&&")

    def _short_label(self, i, full):
        gid = self.shown[i] if 0 <= i < len(self.shown) else ""
        s = SHORT.get(gid)
        return T(s).replace("&", "&&") if s else full

    def label_of(self, e):
        if e.get("label"):
            from .i18n import T
            return T(e["label"])        # one language at a time, like every other label
        for k in self.present(e) or e["tools"]:
            w = self.pages.get(k)
            if w is not None:
                return self.tabs.tabText(self.tabs.indexOf(w))
        return e["id"]

    def is_alone(self, e):
        return len(self.present(e)) == 1

    # ------------------------------------------------------------ structure
    def _restructure(self):
        if self._busy:
            return
        self._busy = True
        try:
            self._scan()
            self.entries = [e for e in self.entries if e["tools"]]
            keep = self.shown[self.bar.currentIndex()] if 0 <= self.bar.currentIndex() < len(self.shown) else None
            while self.bar.count():
                self.bar.removeTab(0)
            self.shown = []
            for e in self.entries:
                if self.present(e):
                    label = self.label_of(e)
                    idx = self.bar.addTab(label.replace("&", "&&"))   # '&' would be read as a mnemonic and underline the next letter
                    # the strip shortens a tab's name once many groups are open, and a shortened
                    # name is all the user gets: the tooltip carries the whole one back
                    self.bar.setTabToolTip(idx, label.replace("&", ""))
                    self.shown.append(e["id"])
            if keep in self.shown:
                self.bar.setCurrentIndex(self.shown.index(keep))
            self._order()
            self.retip()
            self._apply_visibility()
            self.bar.refit()
        finally:
            self._busy = False
        self.update_overflow()

    def retip(self):
        """Keep every tab's tooltip equal to its own label, after a rename or a reorder."""
        for i in range(self.bar.count()):
            self.bar.setTabToolTip(i, self.bar.tabText(i).replace("&&", "&"))

    def _order(self):
        want = []
        for e in self.entries:
            want += [self.pages[k] for k in self.present(e)]
        bar = self.tabs.tabBar()
        for target, w in enumerate(want):
            cur = self.tabs.indexOf(w)
            if cur >= 0 and cur != target:
                bar.moveTab(cur, target)

    @property
    def keys(self):            # group ids as shown on the bar
        return list(self.shown)

    def current_key(self):
        i = self.bar.currentIndex()
        return self.shown[i] if 0 <= i < len(self.shown) else ""

    def current_entry(self):
        return self.entry(self.current_key())

    def _allowed(self, i):
        """Row 213: may tab i be shown at all, in the group that is selected now? The fit bar
        asks this before it re-shows a tab it hid earlier, so its paging and the group filter
        cannot fight over the same tab."""
        e = self.current_entry()
        if not e:
            return False
        if self.is_alone(e):
            return False
        show = set(self.present(e))
        return self.key_of(self.tabs.widget(i)) in show

    def _apply_visibility(self):
        _mark("vis: start")
        e = self.current_entry()
        # By key, not by page identity (row 328): a lazily built tool swaps its placeholder for
        # the real panel on first show, and a set of page ids still holding the placeholder
        # treated the real page as a stranger and hid its tab - the bar said "More" while three
        # of its tools were not on the strip and could not be reached.
        show = set(self.present(e)) if e else set()
        alone = bool(e) and self.is_alone(e)
        bar = self.tabs.tabBar()
        # Row 310: ask before telling. Each setTabVisible() makes the bar lay itself
        # out again, and this loop ran for every tab on every group change - 392
        # calls while the window was being built, 1.33s of it. Setting a tab to the
        # state it already has is the same answer with no work.
        can_ask = hasattr(bar, "isTabVisible")
        for i in range(self.tabs.count()):
            want = (self.key_of(self.tabs.widget(i)) in show) and not alone
            if can_ask and bar.isTabVisible(i) == want:
                continue
            bar.setTabVisible(i, want)
        _mark("vis: setTabVisible loop done")
        bar.setVisible(not alone)
        self.gprev.setEnabled(self.bar.currentIndex() > 0)
        self.gnext.setEnabled(self.bar.currentIndex() < self.bar.count() - 1)
        self.tabs.setTabPosition(self.tabs.tabPosition())   # forces QTabWidget to lay the bar out again
        bar.updateGeometry()
        # which tabs are on the strip just changed: pick the name size for the new set
        if hasattr(bar, "refit"):
            bar.refit()
        self.retip()          # a language switch renames the tabs; the tooltips follow
        _mark("vis: done")
        self.btn_prev.setEnabled(not alone)
        self.btn_next.setEnabled(not alone)

    # ------------------------------------------------------------ navigation
    def name_of(self, w):
        return self.key_of(w)

    @property
    def members(self):
        return {e["id"]: [self.pages[k] for k in self.present(e)] for e in self.entries}

    def group_of(self, page):
        k = self.key_of(page)
        for e in self.entries:
            if k in e["tools"]:
                return e["id"]
        return None

    def _group_changed(self, idx):
        if self._busy or idx < 0 or idx >= len(self.shown):
            return
        gid = self.shown[idx]
        st = QSettings("Zeyad", "Z Code")
        st.setValue(SET_GROUP, gid)
        cur = self.tabs.currentWidget()          # taken before hiding: Qt moves the selection
        self._busy = True
        try:
            self._apply_visibility()
        finally:
            self._busy = False
        e = self.entry(gid)
        pages = [self.pages[k] for k in self.present(e)]
        if not pages or cur in pages:
            return
        last = st.value(SET_LAST + gid, "")
        pick = next((w for w in pages if self.key_of(w) == last), pages[0])
        self._select(pick)
        st.setValue(SET_LAST + gid, self.key_of(pick))

    def _select(self, w):
        self._busy = True
        try:
            self.tabs.setCurrentWidget(w)
        finally:
            self._busy = False

    def _tool_changed(self, _i):
        if self._busy:
            return
        w = self.tabs.currentWidget()
        gid = self.group_of(w)
        if gid is None:
            return
        QSettings("Zeyad", "Z Code").setValue(SET_LAST + gid, self.key_of(w))
        if gid != self.current_key() and gid in self.shown:
            self._busy = True
            try:
                self.bar.setCurrentIndex(self.shown.index(gid))
                QSettings("Zeyad", "Z Code").setValue(SET_GROUP, gid)
                self._apply_visibility()
            finally:
                self._busy = False

    def step(self, d):
        """Previous / next tool inside the current group (the arrow buttons)."""
        e = self.current_entry()
        if not e:
            return
        pages = [self.pages[k] for k in self.present(e)]
        cur = self.tabs.currentWidget()
        if cur not in pages:
            return
        j = pages.index(cur) + d
        if 0 <= j < len(pages):
            self.tabs.setCurrentWidget(pages[j])

    # ------------------------------------------------------------ drag and drop
    def payload(self, kind, idx):
        if kind == "group":
            if not (0 <= idx < len(self.shown)):
                return None
            e = self.entry(self.shown[idx])
            pk = self.present(e)
            if len(pk) == 1:
                return {"kind": "tool", "key": pk[0], "from": e["id"]}
            return {"kind": "group", "id": e["id"]}
        w = self.tabs.widget(self._real_index(idx))
        return {"kind": "tool", "key": self.key_of(w), "from": self.group_of(w)} if w is not None else None

    def _real_index(self, i):
        return i

    def drop(self, target, data, pos):
        try:
            if data.get("kind") == "group":
                if target == "group":
                    self._drop_group_on_group(data["id"], pos)
                return
            key = data["key"]
            if key not in self.all_keys():
                return
            if target == "group":
                j = self.bar.tabAt(pos)
                if j < 0:
                    self.make_standalone(key)
                    return
                dest = self.shown[j]
                r = self.bar.tabRect(j)
                src_entry = next((e for e in self.entries if key in e["tools"]), None)
                edge = r.width() // 4
                if src_entry is not None and src_entry["id"] != dest and len(src_entry["tools"]) == 1 and (pos.x() < r.left() + edge or pos.x() > r.right() - edge):
                    self.reorder_group(src_entry["id"], dest, pos.x() > r.center().x())
                else:
                    self.move_tool(key, dest)
            elif target == "tool":
                j = self.tabs.tabBar().tabAt(pos)
                e = self.current_entry()
                if e is None:
                    return
                before = None
                if j >= 0:
                    before = self.key_of(self.tabs.widget(j))
                self.move_tool(key, e["id"], before)
            elif target == "body":
                self.make_standalone(key)
        except Exception as ex:
            self.last_error = str(ex)

    def _guarded(self, fn):
        """Run a model change; undo it unless exactly the same set of tools exists afterwards."""
        snap = json.dumps(self.entries)
        before = sorted(self.all_keys())
        try:
            fn()
            ok = sorted(self.all_keys()) == before
        except Exception as ex:
            self.last_error, ok = str(ex), False
        if not ok:
            self.entries = json.loads(snap)
            self.last_error = self.last_error or "move undone: it would have lost a tool"
            return False
        self.entries = [e for e in self.entries if e["tools"]]
        return True

    def _commit(self, focus_key=None):
        self.save()
        self._restructure()
        if focus_key and focus_key in self.pages:
            gid = self.group_of(self.pages[focus_key])
            if gid in self.shown:
                self._busy = True
                try:
                    self.bar.setCurrentIndex(self.shown.index(gid))
                finally:
                    self._busy = False
                st = QSettings("Zeyad", "Z Code")
                st.setValue(SET_GROUP, gid)
                st.setValue(SET_LAST + gid, focus_key)
                self._apply_visibility()
                self._select(self.pages[focus_key])

    def move_tool(self, key, dest_id, before_key=None):
        def f():
            dest = self.entry(dest_id)
            for e in self.entries:
                if key in e["tools"]:
                    e["tools"].remove(key)
            lst = dest["tools"]
            if before_key in lst:
                lst.insert(lst.index(before_key), key)
            else:
                lst.append(key)
        if self._guarded(f):
            self._commit(key)
            return True
        return False

    def make_standalone(self, key, before_id=None):
        def f():
            for e in self.entries:
                if key in e["tools"]:
                    e["tools"].remove(key)
            ne = {"id": "s:" + key, "label": None, "tools": [key]}
            ids = [e["id"] for e in self.entries]
            if before_id in ids:
                self.entries.insert(ids.index(before_id), ne)
            else:
                self.entries.append(ne)
        if self._guarded(f):
            self._commit(key)
            return True
        return False

    def reorder_group(self, gid, target_id, after):
        def f():
            e = self.entry(gid)
            self.entries.remove(e)
            ids = [x["id"] for x in self.entries]
            i = ids.index(target_id) + (1 if after else 0)
            self.entries.insert(i, e)
        if self._guarded(f):
            self.save()
            self._restructure()
            return True
        return False

    def _drop_group_on_group(self, gid, pos):
        j = self.bar.tabAt(pos)
        if j < 0 or self.shown[j] == gid:
            return
        r = self.bar.tabRect(j)
        self.reorder_group(gid, self.shown[j], pos.x() > r.center().x())
