"""Hub: one launcher for every tool panel in Z Code.

Grid/list of all tools with icons, live search filter, keyboard first
(type to filter, arrows, Enter to open, Ctrl+D to detach). Any tool can
be detached into its own external window and re-docked back; detached
state and window geometry persist via QSettings. Bilingual EN | AR.
"""
from PyQt5.QtCore import Qt, QSettings, QByteArray
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QTabWidget,
                             QListWidget, QListWidgetItem, QPushButton,
                             QMainWindow, QToolBar, QLabel, QShortcut,
                             QApplication)
from PyQt5.QtGui import QKeySequence

from . import icons
from .i18n import T, pick, current_lang, set_textT
from .theme import THEMES, DEFAULT_THEME
from .fileicons import _badge
from PyQt5.QtGui import QIcon

SET_DETACHED = "hub_detached"   # list of tab titles currently detached
SET_GEO = "hubgeo/"             # + title -> window geometry


def _accent(win):
    return THEMES.get(getattr(win, "mode", DEFAULT_THEME),
                      THEMES[DEFAULT_THEME])["accent"]


# tools with an official, redistributable logo in the bundled packs
# (devicon MIT / simple-icons CC0 - see assets/icons/*/LICENSE-*).
# AWS/Azure/GCP consoles are NOT here: their brand terms disallow
# redistribution, so those panels keep the generic badge (see
# assets/icons/TRADEMARKS.txt).
_OFFICIAL = {
    "Git": "git", "Docker": "docker", "Compose": "docker",
    "Docker build": "docker", "K8s": "kubernetes",
    "SysAdmin | نظام": "linux", "Linux | لينكس": "linux", "Linux": "linux", "JSON⇄YAML": "json", "IaC": "terraform",
    "Web | ويب": "nodejs", "DotNet | دوت نت": "dotnet", "ShTrace | تتبع": "bash",
    "Terminal | الطرفية": "bash", "Vagrant": "vagrant",
    "nginx": "nginx", "Apache": "apache", "Helm": "helm", "Trivy": "trivy", "SonarQube": "sonarqube", "Vault": "vault",
    "pip": "python", "npm": "npm", "cargo": "rust", "go": "go", "Web preview | معاينة الويب": "html5",
}


# tools with no official logo get an original drawn glyph that says what
# the tool does (never a lookalike of any company's mark)
_GLYPHS = {
    "AWS": "cloud", "Cloud": "cloud", "SSH": "sshkey", "Link": "link", "Cron": "clock",
        "Runbook": "book", "Perms": "lock", "Quick": "bolt", "Logs": "doc",
    "Ports": "plug", "Network": "net", "Monitor": "pulse", "Servers": "servers",
    "SecScan": "shield", "Crypto": "lock", ".env": "tag", "DB": "db", "Data": "db", "HTTP": "globe", "API": "globe",
    "Mermaid": "flow", "Z Draw": "pen", "Net Lab": "net",
    "TODO": "checklist", "Outline": "outline", "Snippets": "snippet",
    "Tools": "tools", "Tasks": "run", "Debug": "debug", "ShTrace": "terminal", "Search": "search", "Problems": "warn",
        "Toolbox": "tools", "Diff": "split", "Metrics": "pulse",
    "Errors": "errorx", "Files": "files", "Plugins": "puzzle",
    "Browser": "compass", "Packages": "box", "Remote": "monitor", "Workspace": "servers", "Web Servers": "servers", "Charts": "tag", "Kustomize": "puzzle", "Releases": "tag", "Repos": "box", "Chart": "doc", "Sec Tools": "shield", "Security": "shield",
    "Disk check": "pulse", "فحص القرص": "pulse", "Machines": "servers", "Sites": "globe", "Generator": "tools", "Modules": "puzzle", "Boxes": "box", "Vagrantfile": "doc",
}


# Arabic half of each tool title -> English key, so the icon is the same
# whichever language a tab is currently showing.
AR_EN = {"نظام": "SysAdmin", "لينكس": "Linux", "صلاحيات": "Perms", "سريعة": "Quick", "أدوات سريعة": "Quick",
         "لوجات": "Logs", "بورتات": "Ports", "شبكة": "Network", "مراقبة": "Monitor",
         "سيرفرات": "Servers", "فحص": "SecScan", "قواعد": "DB", "بيانات": "Data",
         "ويب": "Web", "رسم": "Z Draw", "شبكات": "Net Lab",
         "الرموز": "Outline", "مخطط الرموز": "Outline", "قوالب": "Snippets", "تتبع": "ShTrace",
         "متصفح": "Browser", "مهام": "Tasks", "ديبجر": "Debug", "سحابة": "Cloud", "دوت نت": "DotNet", "حزم": "Packages", "أمان": "Security",
         "أدوات": "Tools", "صندوق": "Toolbox", "مقارنة": "Diff", "مقاييس": "Metrics", "تشفير": "Crypto", "عداد": "Tools", "إضافات": "Plugins",
         "الطرفية": "Terminal", "بحث": "Search", "مشاكل": "Problems",
         "أخطاء": "Errors", "الملفات": "Files", "معاينة الويب": "Web preview",
         "ريموت": "Remote", "سيرفرات الويب": "Web Servers", "شارتات": "Charts", "الإصدارات": "Releases", "الريبوهات": "Repos", "شارت": "Chart", "المواقع": "Sites", "مولّد": "Generator", "اللوجات": "Logs", "الموديولز": "Modules", "الأجهزة": "Machines", "الصناديق": "Boxes",
         "الأوامر": "Command", "مساحة عن بعد": "Workspace", "تعلم آلي": "ML", "الذكاء": "AI", "عينة": "Hello Sample",
         # 3.90.9 corrected Arabic (MSA, definite article)
         "الأوامر": "Command", "عن بعد": "Remote", "مساحة العمل": "Workspace", "السيرفرات": "Servers", "الخوادم": "Servers", "خوادم الويب": "Web Servers", "السحابة": "Cloud", "السجلات": "Logs", "الشبكة": "Network", "المراقبة": "Monitor", "الحزم": "Packages", "الأمان": "Security", "المتصفح": "Browser", "الويب": "Web", "البيانات": "Data", "المقاييس": "Metrics", "الرسوم البيانية": "Charts", "التعلم الآلي": "ML", "الذكاء الاصطناعي": "AI", "الفروقات": "Diff", "المخطط": "Outline", "المقتطفات": "Snippets", "التشفير": "Crypto", "صندوق الأدوات": "Toolbox", "الأدوات": "Tools", "معمل الشبكات": "Net Lab", "مثال": "Hello Sample", "الإضافات": "Plugins", "البحث": "Search", "المشاكل": "Problems", "الأخطاء": "Errors", "التنقيح": "Debug", "المهام": "Tasks"}

AR_EN.update({"مثبّت الأدوات": "Tool Installer"})
AR_EN.update({"المشكلات": "Problems", "التنقيح (Debug)": "Debug", "التنقيح": "Debug"})  # 3.90.10 sweep names


def _canon(title):
    for part in title.split(" | "):
        if part.strip() in AR_EN:
            return AR_EN[part.strip()]
    return title


def _match(mapping, title):
    for t in (title, _canon(title)):
        if t in mapping:
            return mapping[t]
        short = t.split(" | ")[0]
        if short in mapping:
            return mapping[short]
        for key, val in mapping.items():
            if key.split(" | ")[0] in (t, short):
                return val
    return None


def _tool_icon_raw(title, color, icon=None):
    """Official logo where one exists and may ship; otherwise an original
    themed glyph; a neutral letter badge only as a last resort."""
    from .fileicons import _render_svg
    from . import logos as _logos
    from . import toolicons as _tg
    _named = _tg.glyph_named(icon)
    if _named:
        return icons.icon(_named, color)
    # row 353: the icon tables are keyed by the English tool name, and the title here is whatever
    # the language picked - so in Arabic every tab fell through to a letter badge. Match on the
    # pair's English side, which is the name the tables know.
    try:
        from .i18n import _PAIRS, pick as _pick
        _pair = _PAIRS.get(title, title)
        title = _pick(_pair, "en") or title
    except Exception:
        pass
    _lg = _match(_logos.TOOL, title)
    if _lg:
        _pm = _logos.render(_lg, "#FFFFFF", 32)
        if _pm is not None:
            return QIcon(_pm)
    from .toolicons import glyph_for          # one drawn motif per tool tab (row 75):
    _g = glyph_for(title)                     # the tool tabs come before the older
    if _g:                                    # shorthand map, so a stale key cannot
        return icons.icon(_g, color)          # hand a tool the wrong glyph
    name = _match(_OFFICIAL, title)
    if name:
        pm = _render_svg(name, "#FFFFFF", 32)
        if pm is not None:
            return QIcon(pm)
    glyph = _match(_GLYPHS, title)
    if glyph:
        return icons.icon(glyph, color)
    palette = ["#1F6F8B", "#6B3FA0", "#8B3A1F", "#3D6B1F", "#2F4B7C",
               "#A80030", "#7A5C00", "#4F5B93", "#1E6B3C", "#B05C00"]
    key = _canon(title).split(" | ")[0]     # same badge in EN and AR
    letters = "".join(ch for ch in key if ch.isalnum())[:2].upper() or "Z"
    import zlib
    return QIcon(_badge(letters, palette[zlib.crc32(key.encode("utf-8")) % len(palette)], 32))


class DetachedWindow(QMainWindow):
    """External window hosting one detached tool panel. The page sits in a
    resizable scroll area: without it a tall tool (e.g. Data) forced the
    window's minimum size past the screen, so the WM disabled Maximize and
    only part of the tool showed."""

    def __init__(self, hub_host, title, widget):
        super().__init__()
        self._host = hub_host
        self.title = title
        self._page = widget
        self.setWindowTitle("Z Code - " + title)
        from PyQt5.QtWidgets import QScrollArea, QFrame
        sa = QScrollArea(self)
        sa.setObjectName("detachedScroll")
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(widget)
        sa._page = widget
        self.setCentralWidget(sa)
        widget.show()
        tb = QToolBar("dock", self)
        tb.setMovable(False)
        back = tb.addAction("⤺ " + T("Re-dock | إرجاع"))
        back.triggered.connect(self.redock)
        self.addToolBar(tb)
        st = QSettings("Zeyad", "Z Code")
        geo = st.value(SET_GEO + title)
        if geo:
            self.restoreGeometry(QByteArray(geo) if isinstance(geo, (bytes, QByteArray)) else geo)
        else:
            self.resize(720, 520)

    def redock(self):
        self._host.redock(self.title)

    def closeEvent(self, ev):
        st = QSettings("Zeyad", "Z Code")
        st.setValue(SET_GEO + self.title, self.saveGeometry())
        self._host.on_detached_closed(self.title)
        super().closeEvent(ev)


class PageWindow(QMainWindow):
    """One tool page in its own real window: its own title, resizable, and it
    keeps the theme because apply_theme restyles every visible top-level. Used
    by the Database Studio, whose page needs the whole screen instead of a
    470 px dock. Closing the window puts the page back in the tab it came from."""

    def __init__(self, host, page, src_tabs, src_index, src_title,
                 win_title=None, maximize=False, owner=None):
        super().__init__()
        self._host = host
        self._page = page
        self._owner = owner
        self._src, self._idx, self._src_title = src_tabs, src_index, src_title
        from PyQt5.QtWidgets import QScrollArea, QFrame
        if isinstance(page, QScrollArea):
            self.setCentralWidget(page)          # already scrollable, do not nest
        else:
            sa = QScrollArea(self)
            sa.setObjectName("detachedScroll")
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.NoFrame)
            sa.setWidget(page)
            sa._page = page
            self.setCentralWidget(sa)
        page.show()
        self.setWindowTitle("Z Code - " + pick(win_title or src_title or "",
                                               current_lang()))
        tb = QToolBar("pagewin", self)
        tb.setMovable(False)
        back = tb.addAction("\u2934 " + T("Back to its tab | رجوع إلى تبويبه"))
        back.triggered.connect(self.close)
        self.addToolBar(tb)
        if maximize:
            self.setMinimumSize(1000, 620)
            self.resize(1280, 860)
        else:
            self.resize(900, 650)

    def closeEvent(self, ev):
        reg = getattr(self._host, "_popouts", None)
        if isinstance(reg, dict):
            reg.pop(id(self._page), None)
        cw = self.centralWidget()
        if hasattr(cw, "takeWidget") and cw.widget() is self._page:
            cw.takeWidget()
        if self._src is not None:
            try:
                self._src.insertTab(min(self._idx, self._src.count()),
                                    self._page, self._src_title)
                self._src.setCurrentWidget(self._page)
            except RuntimeError:
                pass
        self._page.show()
        cb = getattr(self._owner, "_on_returned", None)
        if callable(cb):
            try:
                cb()
            except RuntimeError:
                pass
        super().closeEvent(ev)
        self.deleteLater()


def pop_out_page(host, page, win_title=None, maximize=True):
    """Give the tool page that contains `page` its own real window (own title,
    resizable, maximised by default). The page goes back to its tab when the
    window closes. Returns the window, or None when the page is not in a tab."""
    from PyQt5.QtWidgets import QTabWidget
    reg = getattr(host, "_popouts", None)
    if not isinstance(reg, dict):
        reg = host._popouts = {}
    win = reg.get(id(page))
    if win is not None:
        win.showNormal()
        win.raise_()
        win.activateWindow()
        return win
    tw = page.parentWidget()
    while tw is not None and not isinstance(tw, QTabWidget):
        tw = tw.parentWidget()
    if tw is None:
        return None
    idx, target = -1, None
    for i in range(tw.count()):
        w = tw.widget(i)
        if w is page or (w is not None and w.isAncestorOf(page)):
            idx, target = i, w
            break
    if target is None:
        return None
    title = tw.tabText(idx)
    tw.removeTab(idx)
    win = PageWindow(host, target, tw, idx, title, win_title, maximize, owner=page)
    # Row 337: a popped window could be dragged narrower than the page inside it needs,
    # so the page's own layout collapsed (the Data panel's empty state became a 104 px
    # column of single letters). The window now carries the page's minimum width, capped
    # at 640 px so a page that asks for more cannot make its window unshrinkable.
    _hint = target.minimumSizeHint().width()
    if _hint > 0:
        win.setMinimumWidth(max(win.minimumWidth(), min(_hint, 640)))
    reg[id(page)] = win
    # Row 221: the popped window owns its strips from the first paint, so it fills their
    # background the same way apply_language does for the strips inside the main window.
    try:
        from .i18n import fill_tab_backgrounds as _fillbg
        _fillbg(win)
    except Exception:
        pass
    win.show()
    if maximize:
        win.showMaximized()
    return win


class HubHost:
    """Owns detach/re-dock state. Mixed into use from MainWindow."""

    def _tab_title(self, tabs, i):
        """The stable name of tab i.

        The label is not stable: the fit bar blanks it when the strip is in its icon mode, and a
        tool with a blank label vanished from the Hub - open_tool could not find it, so it could
        not be brought forward. The full label the bar keeps for itself is the real name, and the
        page's own zc_tool_name is the last resort.
        """
        w = tabs.widget(i)
        bar = tabs.tabBar()
        full = bar.full_text(i) if hasattr(bar, "full_text") else ""
        # the bar's own full label first: the painted label is now elided with an ellipsis
        # when the strip is narrow (row 329), and "E…" is not a name anything can be found by
        return (full or tabs.tabText(i)
                or getattr(w, "zc_tool_name", "") or getattr(w, "zc_lazy_name", ""))

    def _tab_index_of_title(self, tabs, title):
        for i in range(tabs.count()):
            if self._tab_title(tabs, i) == title:
                return i
        return -1

    def hub_collect(self):
        """[(title, tabwidget, widget, dock)] for every tool tab."""
        out = []
        pairs = [(self.tools_tabs, self.tools_dock),
                 (self.bottom_tabs, self.terminal_dock)]
        for tabs, dock in pairs:
            for i in range(tabs.count()):
                out.append((self._tab_title(tabs, i), tabs, tabs.widget(i), dock))
        out.append(("Files | الملفات", None, self.explorer, self.explorer_dock))
        out.append(("Web preview | معاينة الويب", None, self.preview,
                    self.preview_dock))
        # a detached tool stays in the Hub so it can be found and re-docked
        have = {t[0] for t in out}
        for title, win in getattr(self, "_detached", {}).items():
            if title in have:
                continue
            tabs, dock, _i = getattr(self, "_detached_src", {}).get(title, (None, None, 0))
            out.append((title, tabs, getattr(win, "_page", None), dock or self.tools_dock))
        return out

    def _tabs_holding(self, widget):
        """The tab widget that holds `widget` right now (kept for callers outside open_tool)."""
        p = widget.parentWidget()
        while p is not None:
            if isinstance(p, QTabWidget) and p.indexOf(widget) >= 0:
                return p
            p = p.parentWidget()
        for tw in self.findChildren(QTabWidget):
            if tw.indexOf(widget) >= 0:
                return tw
        return None

    def open_tool(self, title):
        """Bring a tool forward and return the page that is now current (None when it cannot).

        Three things had to be fixed here (row 328, measured 15 Dec 03:44):
        1. The group has to be selected FIRST. While another group is selected this page's tab
           is hidden, and setCurrentWidget() on a hidden tab does nothing at all - no error, no
           change - so Git/SSH/Remote/Workspace never came forward while the group bar already
           said they were selected.
        2. A lazily built tool replaces its placeholder page the first time its tab is shown, so
           the widget hub_collect() handed out is gone by then. The page is found by its title,
           not by that object.
        3. Nothing may fail silently: a tool that cannot be brought forward says so, and the
           return value tells the caller whether it worked.
        """
        if title in getattr(self, "_detached", {}):
            w = self._detached[title]
            w.show()
            w.raise_()
            w.activateWindow()
            return getattr(w, "_page", None)
        for t, tabs, widget, dock in self.hub_collect():
            if t == title:
                dock.show()
                dock.raise_()
                tg = getattr(self, "tool_groups", None)
                gid = tg.group_of(widget) if (tg is not None and widget is not None) else None
                if gid and gid in tg.keys and gid != tg.current_key():
                    tg.bar.setCurrentIndex(tg.keys.index(gid))
                if tabs is None:
                    return widget            # Files / Web preview: the dock is the whole answer
                idx = self._tab_index_of_title(tabs, title)
                if idx < 0:
                    print("open_tool: %r has no tab, it cannot be brought forward" % title,
                          flush=True)
                    return None
                tabs.setCurrentIndex(idx)
                if tabs.currentIndex() != idx:
                    print("open_tool: %r stayed behind in %s" % (title, type(tabs).__name__),
                          flush=True)
                    return None
                return tabs.currentWidget()
        print("open_tool: %r is not in the Hub at all" % title, flush=True)
        return None

    def detach_tool(self, title):
        if not hasattr(self, "_detached"):
            self._detached = {}
        if title in self._detached:
            return
        for t, tabs, widget, dock in self.hub_collect():
            if t != title:
                continue
            if not hasattr(self, "_detached_src"):
                self._detached_src = {}
            if tabs is not None:
                idx = tabs.indexOf(widget)
                self._detached_src[title] = (tabs, None, idx)
                tabs.removeTab(idx)
            else:
                self._detached_src[title] = (None, dock, 0)
                dock.setWidget(None)
                dock.hide()
            win = DetachedWindow(self, title, widget)
            self._detached[title] = win
            win.show()
            # R56: a window that never appears (or loses its page) must not leave the
            # tool invisible. Check shortly after showing and dock it back if so.
            # The timer used to carry the title only, so when the tool was detached again
            # within 1.5 s it woke up and found the NEW window under that title, judged it
            # (still not visible) and redocked - killing a window it was never armed for.
            # Measured 15 Dec 04:05: smoke_3671_tools_reopen, 98 restyles then a segfault in
            # eventFilter on a window whose C++ side was already gone.
            from PyQt5.QtCore import QTimer
            tmr = QTimer(self)
            tmr.setSingleShot(True)
            tmr.timeout.connect(lambda t=title, w=win: self._verify_detached(t, w))
            win._verify_timer = tmr
            tmr.start(1500)
            st = QSettings("Zeyad", "Z Code")
            cur = list(st.value(SET_DETACHED, []) or [])
            if title not in cur:
                cur.append(title)
            st.setValue(SET_DETACHED, cur)
            return

    def redock(self, title):
        win = getattr(self, "_detached", {}).pop(title, None)
        if not win:
            return
        widget = getattr(win, "_page", None) or win.centralWidget()
        # take the page out of the scroll area before the window is deleted
        cw = win.centralWidget()
        if hasattr(cw, "takeWidget") and cw.widget() is widget:
            cw.takeWidget()
        st = QSettings("Zeyad", "Z Code")
        st.setValue(SET_GEO + title, win.saveGeometry())
        cur = list(st.value(SET_DETACHED, []) or [])
        if title in cur:
            cur.remove(title)
        st.setValue(SET_DETACHED, cur)
        # put the widget back where it came from
        tabs, dock, idx = getattr(self, "_detached_src", {}).pop(
            title, (None, None, 0))
        if widget is None:
            win.hide()
            win.deleteLater()
            return
        if tabs is not None:
            # Never a silent fallback here (row 324): the old `if indexOf < 0: addTab(...)` added
            # a SECOND tab for the same page 26 times in smoke_3671_tools_reopen - the strip
            # grew from 58 to 83 and Qt finally segfaulted inside setCurrentIndex. The page is
            # taken out of any tab that already holds it, put back at its saved index, and if
            # that still leaves it out of the strip the run stops and says which tool it was.
            _idx_of = getattr(tabs, "page_index", None) or tabs.indexOf
            already = _idx_of(widget)
            if already >= 0:
                tabs.removeTab(already)
            tabs.insertTab(min(idx, tabs.count()), widget, title)
            tabs.setCurrentWidget(widget)
            if _idx_of(widget) < 0:
                # The placeholder is swapped for the real panel the moment its tab is shown
                # (mainwindow._materialize_tool_tab), so the object we handed in can be gone by
                # now while the tool itself is right there - measured 15 Dec 05:09: the tab held
                # [QScrollArea, QScrollArea, SSHPanel] and `widget` was the placeholder that
                # SSHPanel replaced. What has to hold is that the tab has a page at the index we
                # put it in; an empty one is a real failure and says which tool it was.
                at = min(idx, tabs.count() - 1)
                if at < 0 or tabs.widget(at) is None:
                    raise RuntimeError(
                        "redock(%r): the tool strip has no page at index %d after insertTab "
                        "(%d tabs)" % (title, at, tabs.count()))
        elif dock is not None:
            dock.setWidget(widget)
            dock.show()
            dock.raise_()
        else:
            self.tools_tabs.addTab(widget, title)   # R56: no known source, give it a tab
        # Stop the pending "did it open?" check before the window goes: a timer that fires
        # after deleteLater() is a Show event on a dead window, which is the segfault.
        tmr = getattr(win, "_verify_timer", None)
        if tmr is not None:
            try:
                tmr.stop()
            except RuntimeError:
                pass
        try:
            win.removeEventFilter(self)
        except (RuntimeError, TypeError):
            pass
        win.hide()
        win.deleteLater()

    def _dock_targets(self):
        return self.hub_collect()

    def on_detached_closed(self, title):
        """The window's X was pressed. 3.67.1: the tool goes back to its tab or
        dock (it used to be dropped, so the tool vanished from the list and
        could not be reopened). While the whole app is closing, the detached
        state is kept so the window comes back next start."""
        if getattr(self, "_closing_app", False):
            getattr(self, "_detached", {}).pop(title, None)
            return
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(0, lambda: self.redock(title))

    def _verify_detached(self, title, win=None):
        """R56: dock a popped-out tool back in place if its window did not really open.

        `win` is the window this check was armed for. A title alone is not enough: detach,
        close and detach again inside 1.5 s leaves a different window under the same title,
        and the old check then redocked (and deleted) the new one.
        """
        cur = getattr(self, "_detached", {}).get(title)
        if cur is None:
            return
        if win is not None and cur is not win:
            return
        win = cur
        try:
            if not win.isVisible():      # not shown yet is not the same as broken
                return
        except RuntimeError:
            return
        page = getattr(win, "_page", None)
        try:
            ok = win.isVisible() and page is not None and page.window() is win
        except RuntimeError:          # the window's C++ side is already gone
            ok = False
        if ok:
            return
        self.redock(title)
        try:
            self.statusBar().showMessage(
                T("could not open in its own window, the tool is back in its tab | "
                  "تعذّر فتح النافذة، أُعيدت الأداة إلى تبويبها"), 6000)
        except Exception:
            pass

    def restore_tools(self):
        """Bring every tool back: re-dock detached windows, return pinned
        windows, and re-attach any orphaned tool page. Returns how many moved."""
        n = 0
        for title in list(getattr(self, "_detached", {})):
            self.redock(title)
            n += 1
        pm = getattr(self, "pin_mgr", None)
        if pm is not None:
            for w in list(pm.windows.values()):
                w.close()
                n += 1
        # orphans: a source we remember but whose widget is in no tab or dock
        src = getattr(self, "_detached_src", {})
        for title in list(src):
            tabs, dock, idx = src.pop(title)
            n += 1
        QSettings("Zeyad", "Z Code").setValue(SET_DETACHED, [])
        for dock in (self.tools_dock, self.terminal_dock, self.explorer_dock, self.preview_dock):
            dock.show()
        return n

    def restore_detached(self):
        st = QSettings("Zeyad", "Z Code")
        have = {t[0] for t in self.hub_collect()}
        for title in list(st.value(SET_DETACHED, []) or []):
            if title not in have:
                # saved under an older Arabic label (3.90.9 renamed some): same tool, new title
                alt = [h for h in have if _canon(h) == _canon(title)]
                if alt:
                    title = alt[0]
            self.detach_tool(title)

    def show_hub(self):
        dlg = HubDialog(self)
        dlg.exec_()


def _lum(c):
    v = [x / 255 for x in (c.red(), c.green(), c.blue())]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def _tool_icon(title, color, icon=None):
    """The icon, guaranteed visible on the current theme: a logo whose pixels
    blend into the panel (white tile on a light theme, dark logo on a dark one)
    is set on a small tile of the opposite tone."""
    from PyQt5.QtGui import QPixmap, QPainter, QColor
    from . import theme as _t
    ic = _tool_icon_raw(title, color, icon)
    pm = ic.pixmap(32, 32)
    img = pm.toImage()
    n, tot = 0, 0.0
    for y in range(0, 32):
        for x in range(0, 32):
            c = img.pixelColor(x, y)
            if c.alpha() > 200:
                n += 1
                tot += _lum(c)
    if n < 20:
        return ic
    bg = QColor(_t.ui()["panel"])
    a, b = sorted((tot / n, _lum(bg)), reverse=True)
    if (a + .05) / (b + .05) >= 2.0:
        return ic
    tile = QColor("#2B3040") if _lum(bg) > .4 else QColor("#F2F4F8")
    out = QPixmap(32, 32)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(tile)
    p.drawRoundedRect(0, 0, 32, 32, 7, 7)
    p.drawPixmap(4, 4, pm.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    p.end()
    return QIcon(out)


from .i18n import T


def _disp(title):
    """Label shown in the Hub: one language; a Latin-only name keeps its own
    direction inside the Arabic layout (".env" must not turn into "env.")."""
    t = T(title)
    return "\u2066" + t + "\u2069" if t.isascii() else t


class HubDialog(QDialog):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self._i18n_title = "Hub | المركز"
        self.setWindowTitle(T(self._i18n_title))
        from .i18n import current_lang as _cl
        if _cl() == "ar":
            self.setLayoutDirection(Qt.RightToLeft)   # whole dialog follows the language
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type to filter... | اكتب للتصفية...")
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setIconSize(self.list.iconSize().__class__(40, 40))
        self.list.setGridSize(self.list.gridSize().__class__(120, 84))
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setWordWrap(True)
        self.list.itemActivated.connect(self._open)
        # right-click a tile: open it as a page, or in its own window
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._tile_menu)
        lay.addWidget(self.list, 1)
        self.count = QLabel("")
        self.count.setObjectName("hint")
        lay.addWidget(self.count)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.hint = QLabel()
        set_textT(self.hint, "Enter: open, Ctrl+D: detach or re-dock, Esc: close | ⁦Enter⁩ للفتح، ⁦Ctrl+D⁩ للفصل أو الإرجاع، ⁦Esc⁩ للإغلاق")
        self.hint.setAlignment(Qt.AlignLeading | Qt.AlignVCenter)
        row.addWidget(self.hint, 1)
        self.btn_detach = QPushButton()
        set_textT(self.btn_detach, "Detach / Re-dock | فصل / إرجاع")
        self.btn_detach.clicked.connect(self._detach)
        row.addWidget(self.btn_detach)
        lay.addLayout(row)
        self._all = host.hub_collect()
        self._detached = getattr(host, "_detached", {})
        color = _accent(host)
        for title, _t, _w, _d in self._all:
            it = QListWidgetItem(_tool_icon(title, color),
                                 _disp(title) + ("  ⧉" if title in self._detached else ""))
            it.setData(Qt.UserRole, title)
            it.setToolTip(T(title))
            self.list.addItem(it)
        QShortcut(QKeySequence("Ctrl+D"), self, activated=self._detach)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.list.currentItemChanged.connect(lambda *_: self._clear_status())
        self._update_count()
        self.search.setFocus()
        # the dialog is built with raw "EN | AR" strings in places (the filter hint above), so
        # split them once here instead of waiting for the first language change
        from .i18n import apply_language as _apply
        _apply(self, current_lang())

    def _clear_status(self):
        self.status.setText("")

    def _update_count(self):
        total = self.list.count()
        shown = sum(0 if self.list.item(i).isHidden() else 1 for i in range(total))
        _pair = "%d tools in the Hub, %d shown | أدوات المركز: %d، الظاهر: %d"
        _en, _ar = _pair.split(" | ", 1)
        set_textT(self.count, (_en % (total, shown)) + " | " + (_ar % (total, shown)))
        if shown == 0:
            set_textT(self.status, "Nothing matches that search. Clear the box to see every tool. | "
                       "لا يوجد ما يطابق البحث. امسح الحقل لعرض كل الأدوات.")
        else:
            self._clear_status()

    def _filter(self, text):
        text = text.strip().lower()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(text) and text not in
                         it.data(Qt.UserRole).lower())
        first = next((i for i in range(self.list.count()) if not self.list.item(i).isHidden()), None)
        if first is not None and (self.list.currentItem() is None or self.list.currentItem().isHidden()):
            self.list.setCurrentRow(first)
        self._update_count()

    def _current_title(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _open(self, *_):
        title = self._current_title()
        if title:
            self.host.open_tool(title)
            self.accept()

    def _tile_menu(self, pos):
        """Right-click on a tool tile: open it as a page in its panel, or in its own window."""
        it = self.list.itemAt(pos)
        if it is None:
            return
        self.list.setCurrentItem(it)
        m = self._build_tile_menu(it.data(Qt.UserRole))
        self._last_menu = m          # keep the popup alive while it is open
        m.exec_(self.list.viewport().mapToGlobal(pos))
        self._last_menu = None

    def _build_tile_menu(self, title):
        """Row 162: built here, shown by _tile_menu, so a rig can press the real actions."""
        from PyQt5.QtWidgets import QMenu
        m = QMenu(self.list)
        a_page = m.addAction(T("Open as page | فتح كصفحة"))
        detached = title in getattr(self.host, "_detached", {})
        a_win = m.addAction(T("Re-dock | إرجاع") if detached
                            else T("Open in its own window | فتح في نافذة خارجية"))
        a_page.triggered.connect(lambda: self._open())
        a_win.triggered.connect(lambda: self._detach())
        return m

    def _detach(self):
        title = self._current_title()
        if not title:
            self.status.setText(T("Pick a tool first. | اختر أداة أولًا."))
            return
        if title in getattr(self.host, "_detached", {}):
            self.host.redock(title)       # Ctrl+D on a detached tool puts it back
        else:
            self.host.detach_tool(title)
        self.accept()

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._open()
            return
        if ev.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
            # move selection in the grid while typing in the search box
            self.list.keyPressEvent(ev)
            return
        super().keyPressEvent(ev)
