"""Command | الأوامر: the Zeyad DevOps Command (2.0.1) builder as a Z Code tool.

27 tools, 1,341 commands, 89 file templates. Pick a command, fill variables, tick
options, see the colored command, copy it or run it in the Z Code terminal.
All chrome text is 'EN | AR' pairs so the one-language rule is handled by apply_language.
"""
import json
import os
import re

from PyQt5.QtCore import Qt, QSettings, QTimer
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
                             QComboBox, QListWidget, QListWidgetItem, QScrollArea, QFrame, QSplitter,
                             QCheckBox, QPlainTextEdit, QTextBrowser, QGridLayout, QFileDialog,
                             QMessageBox, QApplication, QGroupBox)

from . import devcmd_engine as E
from .i18n import current_lang

_UI = None


def ui():
    global _UI
    if _UI is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "devops_command_ui.json")
        with open(p, "r", encoding="utf-8") as f:
            _UI = json.load(f)
    return _UI


def tr(key):
    """'EN | AR' pair for a UI string key."""
    d = ui()["I"]
    en, ar = d["en"].get(key, key), d["ar"].get(key, key)
    return en if en == ar else "%s | %s" % (en, ar)


def tr_half(key, lang):
    d = ui()["I"]
    return d[lang].get(key, key)


def pair(p):
    """[en, ar] -> 'en | ar' (a ' | ' inside a title would break the pair, so soften it)."""
    en = p[0].replace(" | ", " / ")
    ar = p[1].replace(" | ", " / ")
    return en if en == ar else "%s | %s" % (en, ar)


def L(p):
    return p[1] if current_lang() == "ar" else p[0]


def plabel(key):
    pd = ui()["PD"].get(key)
    return pair(pd) if pd else key.replace("_", " ")


def host_family():
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as f:
            t = f.read().lower()
        if "debian" in t or "ubuntu" in t:
            return "deb"
        if "rhel" in t or "fedora" in t or "centos" in t:
            return "rpm"
    except OSError:
        pass
    return "deb"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Store:
    def __init__(self):
        self.s = QSettings("Zeyad", "Z Code")

    def get(self, k, d):
        v = self.s.value("devcmd/" + k)
        if v is None:
            return d
        try:
            return json.loads(v)
        except (ValueError, TypeError):
            return d

    def set(self, k, v):
        self.s.setValue("devcmd/" + k, json.dumps(v, ensure_ascii=False))


class CommandPanel(QWidget):
    def __init__(self, runner=None, parent=None):
        super().__init__(parent)
        self.runner = runner or (lambda text, enter: None)
        self.store = Store()
        self.tools = E.load_tools()
        self.tby = {t["id"]: t for t in self.tools}
        self.cby = {c["id"]: c for t in self.tools for c in t["cmds"]}
        self.total = sum(len(t["cmds"]) for t in self.tools)
        self.tpls = E.templates()
        self.dist = self.store.get("dist", "all")
        self.lvl = int(self.store.get("lvl", 0))
        self.fav = list(self.store.get("fav", []))
        self.recent = list(self.store.get("recent", []))
        self.host = host_family()
        self.cs = {}
        self.view = ("home", None)
        self.confirm = None   # tests may set a callable(text)->bool instead of the dialog
        self._build()
        self.render()

    # ---------- chrome ----------
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search every command (Ctrl+K) | ابحث في كل الأوامر (Ctrl+K)")
        self.q.setClearButtonEnabled(True)
        self._qt = QTimer(self)
        self._qt.setSingleShot(True)
        self._qt.setInterval(140)
        self._qt.timeout.connect(self.render)
        self.q.textChanged.connect(lambda _t: self._qt.start())
        top.addWidget(self.q, 1)
        self.dist_btns = {}
        for key, label in (("all", tr("all")), ("deb", "Debian"), ("rpm", "RedHat")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(self.dist == key)
            b.clicked.connect(lambda _c=False, k=key: self.set_dist(k))
            self.dist_btns[key] = b
            top.addWidget(b)
        self.lvl_box = QComboBox()
        for i in range(4):
            self.lvl_box.addItem(tr("lvl%d" % i))
        self.lvl_box.setCurrentIndex(self.lvl)
        self.lvl_box.currentIndexChanged.connect(self.set_lvl)
        top.addWidget(self.lvl_box)
        lay.addLayout(top)
        sp = QSplitter(Qt.Horizontal)
        self.nav = QListWidget()
        self.nav.setMaximumWidth(280)
        self.nav.itemClicked.connect(self._nav_click)
        sp.addWidget(self.nav)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        sp.addWidget(self.scroll)
        sp.setStretchFactor(1, 1)
        lay.addWidget(sp, 1)
        self.toast = QLabel("")
        self.toast.setObjectName("hint")
        lay.addWidget(self.toast)
        self._tt = QTimer(self)
        self._tt.setSingleShot(True)
        self._tt.timeout.connect(lambda: self.toast.setText(""))

    def say(self, key_or_text, raw=False):
        self.toast.setText(key_or_text if raw else tr(key_or_text))
        from .i18n import apply_language
        apply_language(self.toast, current_lang())
        self._tt.start(2200)

    def set_dist(self, k):
        self.dist = k
        self.store.set("dist", k)
        for kk, b in self.dist_btns.items():
            b.setChecked(kk == k)
        if self.view[0] == "tool" and not self.vis_tool(self.tby[self.view[1]]):
            self.view = ("home", None)
        self.render()

    def set_lvl(self, i):
        self.lvl = i
        self.store.set("lvl", i)
        self.render()

    def vis_tool(self, t):
        return self.dist == "all" or t["distro"] == "all" or t["distro"] == self.dist

    def vis_cmd(self, c):
        return not self.lvl or c["lvl"] == self.lvl

    def go(self, kind, ident=None):
        self.view = (kind, ident)
        self.q.blockSignals(True)
        self.q.clear()
        self.q.blockSignals(False)
        self.render()

    def _nav_click(self, it):
        d = it.data(Qt.UserRole)
        if d:
            self.go(d[0], d[1])

    # ---------- nav ----------
    def render_nav(self):
        self.nav.clear()
        self.nav._i18n_items = None   # items are rebuilt: drop stale id()-keyed originals
        def add(text, data, count=None):
            it = QListWidgetItem(text + ("   %s" % count if count is not None else ""))
            if data:
                it.setData(Qt.UserRole, data)
            else:
                f = it.font()
                f.setBold(True)
                it.setFont(f)
                it.setFlags(Qt.NoItemFlags)
            self.nav.addItem(it)
            if data == self.view or (data and data[0] == self.view[0] and data[1] == self.view[1]):
                self.nav.setCurrentItem(it)
        add("🏠 " + tr("home"), ("home", None))
        add("⭐ " + tr("fav"), ("fav", None), len(self.fav) or None)
        add("🧱 " + tr("gen"), ("gen", None), len(self.tpls))
        for cid, cn in ui()["CATS"]:
            lst = [t for t in self.tools if t["cat"] == cid and self.vis_tool(t)]
            if not lst:
                continue
            add(pair(cn), None)
            for t in lst:
                cnt = ("DEB" if t["distro"] == "deb" else "RPM") if (t["distro"] != "all" and self.dist == "all") else len(t["cmds"])
                add(pair(t["name"]), ("tool", t["id"]), cnt)

    # ---------- views ----------
    def render(self):
        self.render_nav()
        q = self.q.text().strip()
        if q:
            w = self.search_view(q)
        elif self.view[0] == "tool" and self.view[1] in self.tby:
            w = self.tool_view(self.tby[self.view[1]])
        elif self.view[0] == "fav":
            w = self.fav_view()
        elif self.view[0] == "gen":
            w = self.gen_view()
        else:
            w = self.home_view()
        old = self.scroll.takeWidget()
        self.scroll.setWidget(w)
        if old is not None:
            old.deleteLater()
        from .i18n import apply_language
        apply_language(w, current_lang())
        apply_language(self.nav, current_lang())
        apply_language(self.dist_btns["all"].parent(), current_lang()) if False else None
        self.scroll.verticalScrollBar().setValue(0)

    def _title(self, text, size=1.4):
        l = QLabel(text)
        f = l.font()
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * size)
        l.setFont(f)
        l.setWordWrap(True)
        return l

    def _sec(self, text):
        l = QLabel(text)
        f = l.font()
        f.setBold(True)
        l.setFont(f)
        return l

    def home_view(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(self._title(tr("hello")))
        sub = QLabel(tr("sub"))
        sub.setWordWrap(True)
        lay.addWidget(sub)
        stats = QLabel("%d tools · %d commands · %d file templates | %d أداة · %d أمر · %d قالب ملف" % (
            len(self.tools), self.total, len(self.tpls), len(self.tools), self.total, len(self.tpls)))
        stats.setObjectName("hint")
        lay.addWidget(stats)
        if self.recent:
            lay.addWidget(self._sec("🕘 " + tr("recent")))
            for r in self.recent[:8]:
                lay.addWidget(self._cmd_line(r["text"]))
        lay.addWidget(self._sec("🧰 " + tr("tools_h")))
        lst = QListWidget()
        lst.setMinimumHeight(420)
        for t in self.tools:
            if self.vis_tool(t):
                it = QListWidgetItem("%s  (%d)" % (pair(t["name"]), len(t["cmds"])))
                it.setData(Qt.UserRole, t["id"])
                it.setToolTip(pair(t["desc"]))
                lst.addItem(it)
        lst.itemActivated.connect(lambda it: self.go("tool", it.data(Qt.UserRole)))
        lst.itemClicked.connect(lambda it: self.go("tool", it.data(Qt.UserRole)))
        lay.addWidget(lst)
        lay.addStretch(1)
        return w

    def _cmd_line(self, text):
        b = QPlainTextEdit(text)
        b.setReadOnly(True)
        b.setFixedHeight(40)
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(b, 1)
        rb = QPushButton(tr("run"))
        rb.clicked.connect(lambda: self.runner(text, True))
        h.addWidget(rb)
        return row

    def tool_view(self, t):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(self._title(pair(t["name"])))
        d = QLabel(pair(t["desc"]))
        d.setWordWrap(True)
        d.setObjectName("hint")
        lay.addWidget(d)
        ins = [i for i in t["ins"] if (self.dist != "rpm" and i["deb"]) or (self.dist != "deb" and i["rpm"])]
        if ins and not self.lvl:
            gb = QGroupBox("📥 " + tr("install"))
            gl = QVBoxLayout(gb)
            for i in ins:
                gl.addWidget(self._sec(pair([i["en"], i["ar"]])))
                for key, lab, cmd in (("deb", tr("deb"), i["deb"]), ("rpm", tr("rpm"), i["rpm"])):
                    if not cmd or (self.dist != "all" and self.dist != key):
                        continue
                    star_en = (" ★ " + tr_half("hostTag", "en")) if self.host == key else ""
                    star_ar = (" ★ " + tr_half("hostTag", "ar")) if self.host == key else ""
                    lab_en, lab_ar = tr_half(key, "en"), tr_half(key, "ar")
                    gl.addWidget(QLabel("▸ %s%s | ▸ %s%s" % (lab_en, star_en, lab_ar, star_ar) if (lab_en + star_en) != (lab_ar + star_ar)
                                        else "▸ " + lab_en))
                    row = self._cmd_line(cmd)
                    row.layout().itemAt(0).widget().setFixedHeight(60)
                    run = row.layout().itemAt(1).widget()
                    run.clicked.disconnect()
                    run.clicked.connect(lambda _c=False, c=cmd: self.execute_plain(c))
                    cp = QPushButton(tr("copy"))
                    cp.clicked.connect(lambda _c=False, c=cmd: self.copy(c))
                    row.layout().addWidget(cp)
                    gl.addWidget(row)
            lay.addWidget(gb)
        shown = 0
        for sec in t["sections"]:
            cs = [c for c in sec["cmds"] if self.vis_cmd(c)]
            if not cs:
                continue
            lay.addWidget(self._sec("%s · %d" % (pair(sec["title"]), len(cs))))
            for c in cs:
                lay.addWidget(CommandCard(self, c))
                shown += 1
        if not shown:
            lay.addWidget(QLabel(tr("noRes")))
        lay.addStretch(1)
        return w

    def search_view(self, q):
        w = QWidget()
        lay = QVBoxLayout(w)
        toks = q.lower().split()
        out = []
        for t in self.tools:
            if not self.vis_tool(t):
                continue
            for c in t["cmds"]:
                if not self.vis_cmd(c):
                    continue
                hay = (" ".join(t["name"]) + " " + c["en"] + " " + c["ar"] + " " + c["tpl"] + " " +
                       " ".join(f["text"] + " " + f["en"] + " " + f["ar"] for f in c["flags"])).lower()
                if all(tk in hay for tk in toks):
                    out.append((t, c))
        self.last_search_count = len(out)
        lay.addWidget(self._sec("🔎 %d %s" % (len(out), tr("results"))))
        if not out:
            lay.addWidget(QLabel(tr("noRes")))
        last = None
        for t, c in out[:150]:
            if last != t["id"]:
                last = t["id"]
                lay.addWidget(self._sec(pair(t["name"])))
            lay.addWidget(CommandCard(self, c))
        lay.addStretch(1)
        return w

    def fav_view(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(self._title("⭐ " + tr("favT")))
        ex = QPushButton(tr("exportFav"))
        ex.clicked.connect(self.export_fav)
        lay.addWidget(ex)
        lst = [self.cby[i] for i in self.fav if i in self.cby]
        if not lst:
            lay.addWidget(QLabel(tr("noFav")))
        for c in lst:
            lay.addWidget(CommandCard(self, c))
        lay.addStretch(1)
        return w

    def fav_script(self):
        o = "#!/bin/bash\n"
        for i in self.fav:
            c = self.cby.get(i)
            if c:
                o += "\n# " + c["en"] + "\n" + E.build(c, self.state(c))["plain"] + "\n"
        return o

    def export_fav(self):
        path, _ = QFileDialog.getSaveFileName(self, "favorites.sh", os.path.expanduser("~/favorites.sh"))
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.fav_script())
            self.say(tr("savedTo") + path, raw=True)

    # ---------- generator ----------
    def gen_view(self):
        w = GenView(self)
        return w

    # ---------- state / actions ----------
    def state(self, c):
        st = self.cs.get(c["id"])
        if st is None:
            st = self.cs[c["id"]] = {"vals": {}, "fl": set(), "sudo": False, "extra": "", "pipe": "", "redir": "", "bg": False}
        return st

    def copy(self, text):
        QApplication.clipboard().setText(text)
        self.say("copied")

    def push_recent(self, text):
        self.recent = [{"text": text}] + [r for r in self.recent if r["text"] != text]
        self.recent = self.recent[:30]
        self.store.set("recent", self.recent)

    def confirm_danger(self, text):
        if self.confirm is not None:
            return self.confirm(text)
        m = QMessageBox(self)
        m.setIcon(QMessageBox.Warning)
        m.setWindowTitle(tr("confirmT"))
        m.setText(tr("confirmM") + "\n\n" + text)
        yes = m.addButton(tr("runAnyway"), QMessageBox.AcceptRole)
        m.addButton(tr("cancel"), QMessageBox.RejectRole)
        m.exec_()
        return m.clickedButton() is yes

    def execute_plain(self, text):
        if E.is_dangerous(text) and not self.confirm_danger(text):
            return False
        self.push_recent(text)
        self.runner(text, True)
        self.say("sent")
        return True

    def execute(self, c, paste_only=False):
        b = E.build(c, self.state(c))
        if b["missing"] and not paste_only:
            self.say(tr("fill") + ", ".join(b["missing"]), raw=True)
            return {"missing": b["missing"]}
        if paste_only:
            self.runner(b["plain"], False)
            self.say("sent")
            return {"ok": True}
        if E.is_dangerous(b["plain"]) and not self.confirm_danger(b["plain"]):
            return {"cancelled": True}
        self.push_recent(b["plain"])
        self.runner(b["plain"], True)
        self.say("sent")
        return {"ok": True}

    def toggle_fav(self, cid):
        if cid in self.fav:
            self.fav.remove(cid)
        else:
            self.fav.append(cid)
        self.store.set("fav", self.fav)
        self.render_nav()
        if self.view[0] == "fav":
            self.render()


class CommandCard(QFrame):
    def __init__(self, panel, cmd):
        super().__init__()
        self.p = panel
        self.c = cmd
        self.st = panel.state(cmd)
        self.setFrameShape(QFrame.StyledPanel)
        self.lay = QVBoxLayout(self)
        head = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet("color:%s" % {1: "#3fb950", 2: "#e3a008", 3: "#e5484d"}.get(cmd["lvl"], "#888"))
        head.addWidget(dot)
        title = QLabel(pair([cmd["en"], cmd["ar"]]))
        title.setWordWrap(True)
        f = title.font()
        f.setBold(True)
        title.setFont(f)
        head.addWidget(title, 1)
        self.fav = QPushButton("★")
        self.fav.setCheckable(True)
        self.fav.setChecked(cmd["id"] in panel.fav)
        self.fav.setFixedWidth(34)
        self.fav.clicked.connect(lambda: panel.toggle_fav(cmd["id"]))
        head.addWidget(self.fav)
        self.tpl_keys = []
        for tk in cmd["tokens"]:
            if tk["t"] == "param" and tk["key"] not in self.tpl_keys:
                self.tpl_keys.append(tk["key"])
        n = len(self.tpl_keys) + len(cmd["flags"])
        self.opb = None
        if n:
            self.opb = QPushButton("⚙ %d" % n)
            self.opb.setCheckable(True)
            self.opb.clicked.connect(self.toggle_opts)
            head.addWidget(self.opb)
        cp = QPushButton(tr("copy"))
        cp.clicked.connect(lambda: panel.copy(E.build(cmd, self.st)["plain"]))
        ps = QPushButton(tr("paste"))
        ps.clicked.connect(lambda: panel.execute(cmd, paste_only=True))
        self.run_btn = QPushButton(tr("run"))
        self.run_btn.clicked.connect(self.go)
        for b in (cp, ps, self.run_btn):
            head.addWidget(b)
        self.lay.addLayout(head)
        self.pre = QTextBrowser()
        self.pre.setFixedHeight(46)
        self.pre.setOpenLinks(False)
        self.lay.addWidget(self.pre)
        self.optbox = None
        self.inputs = {}
        self.update_preview()

    def update_preview(self):
        b = E.build(self.c, self.st)
        pal = QApplication.palette()
        col = {0: pal.text().color().name(), 1: pal.link().color().name(),
               2: pal.highlight().color().name(), 3: "#e5484d"}
        html = "<pre style='margin:0;font-family:monospace'>" + "".join(
            "<span style='color:%s'>%s</span>" % (col[s["k"]], esc(s["s"])) for s in b["segs"]) + "</pre>"
        self.pre.setHtml(html)
        self.plain = b["plain"]
        return b

    def toggle_opts(self):
        if self.optbox is None:
            self.optbox = self._build_opts()
            self.lay.addWidget(self.optbox)
        self.optbox.setVisible(self.opb.isChecked() if self.opb else True)

    def open_opts(self):
        if self.opb:
            self.opb.setChecked(True)
        self.toggle_opts()
        self.optbox.setVisible(True)

    def _input(self, key):
        p = self.c["params"][key]
        cur = self.st["vals"].get(key, p["def"])
        if p["opts"]:
            w = QComboBox()
            for o in p["opts"]:
                w.addItem(o if o != "" else "—", o)
            i = w.findData(cur)
            w.setCurrentIndex(max(i, 0))
            w.currentIndexChanged.connect(lambda _i, k=key, ww=w: self._set(k, ww.currentData()))
        else:
            w = QLineEdit(cur)
            w.setPlaceholderText("…")
            w.textChanged.connect(lambda t, k=key: self._set(k, t))
        w.setProperty("devkey", key)
        self.inputs[key] = w
        box = QWidget()
        h = QVBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        lab = QLabel(plabel(key) + (" (%s)" % tr("optional") if p["optional"] else ""))
        h.addWidget(lab)
        h.addWidget(w)
        return box

    def _set(self, key, val):
        self.st["vals"][key] = val
        w = self.inputs.get(key)
        if w is not None:
            w.setStyleSheet("")
        self.update_preview()

    def _build_opts(self):
        box = QFrame()
        lay = QVBoxLayout(box)
        c = self.c
        if self.tpl_keys:
            lay.addWidget(QLabel(tr("params")))
            g = QGridLayout()
            for i, k in enumerate(self.tpl_keys):
                g.addWidget(self._input(k), i // 2, i % 2)
            lay.addLayout(g)
        if c["flags"]:
            lay.addWidget(QLabel(tr("flags")))
            for i, f in enumerate(c["flags"]):
                row = QHBoxLayout()
                cb = QCheckBox("".join(tk["v"] if tk["t"] == "text" else "‹" + tk["key"] + "›" for tk in f["tokens"]))
                cb.setChecked(i in self.st["fl"])
                cb.toggled.connect(lambda on, idx=i: self._flag(idx, on))
                row.addWidget(cb)
                row.addWidget(QLabel(pair([f["en"], f["ar"]])), 1)
                lay.addLayout(row)
                for k in dict.fromkeys(tk["key"] for tk in f["tokens"] if tk["t"] == "param"):
                    if k not in self.tpl_keys:
                        lay.addWidget(self._input(k))
        lay.addWidget(QLabel(tr("more")))
        sd = QCheckBox(tr("sudo"))
        sd.setChecked(self.st["sudo"])
        sd.toggled.connect(lambda on: self._extra("sudo", on))
        bg = QCheckBox(tr("bg"))
        bg.setChecked(self.st["bg"])
        bg.toggled.connect(lambda on: self._extra("bg", on))
        lay.addWidget(sd)
        lay.addWidget(bg)
        for key, lab, ph in (("extra", tr("extra"), tr("extraPh")), ("pipe", tr("pipe"), tr("pipePh")),
                             ("redir", tr("redir"), tr("redirPh"))):
            lay.addWidget(QLabel(lab))
            e = QLineEdit(self.st[key])
            e.setPlaceholderText(ph)
            e.textChanged.connect(lambda t, kk=key: self._extra(kk, t))
            lay.addWidget(e)
        rb = QPushButton(tr("reset"))
        rb.clicked.connect(self.reset)
        lay.addWidget(rb)
        return box

    def _flag(self, i, on):
        if on:
            self.st["fl"].add(i)
        else:
            self.st["fl"].discard(i)
        self.update_preview()

    def _extra(self, k, v):
        self.st[k] = v
        self.update_preview()

    def reset(self):
        self.p.cs.pop(self.c["id"], None)
        self.p.render()

    def go(self):
        r = self.p.execute(self.c)
        if r and r.get("missing"):
            self.open_opts()
            first = None
            for k in r["missing"]:
                w = self.inputs.get(k)
                if w is not None:
                    w.setStyleSheet("border:1px solid #e5484d")
                    first = first or w
            if first is not None:
                first.setFocus()
        return r


class GenView(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.p = panel
        self.vals = {}
        self.idx = 0
        lay = QVBoxLayout(self)
        lay.addWidget(panel._title("🧱 %s (%d)" % (tr("genT"), len(panel.tpls))))
        s = QLabel(tr("genS"))
        s.setWordWrap(True)
        lay.addWidget(s)
        self.sel = QComboBox()
        for i, t in enumerate(panel.tpls):
            self.sel.addItem("%s: %s  (%s)" % (t["c"], t["n"], t["f"]), i)
        self.sel.currentIndexChanged.connect(self.pick)
        lay.addWidget(self.sel)
        self.form = QGridLayout()
        lay.addLayout(self.form)
        self.fname = QLabel("")
        lay.addWidget(self.fname)
        bar = QHBoxLayout()
        for key, fn in (("copy", self.copy), ("saveAs", self.save_as), ("writeDir", self.save_dir)):
            b = QPushButton(tr(key))
            b.clicked.connect(fn)
            bar.addWidget(b)
        lay.addLayout(bar)
        self.out = QPlainTextEdit()
        self.out.setMinimumHeight(360)
        lay.addWidget(self.out, 1)
        self.draw()

    def tpl(self):
        return self.p.tpls[self.idx]

    def pick(self, _i):
        self.idx = self.sel.currentData()
        self.draw()

    def values(self):
        F = E.template_fields()
        return {k: self.vals.get(k, F[k][1]) for k in F}

    def draw(self):
        while self.form.count():
            it = self.form.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        F = E.template_fields()
        en = ui()["GEN_EN"]
        for i, k in enumerate(self.tpl()["k"]):
            self.form.addWidget(QLabel("%s | %s" % (en.get(k, k), F[k][0])), i // 2 * 2, i % 2)
            e = QLineEdit(self.vals.get(k, F[k][1]))
            e.textChanged.connect(lambda t, kk=k: (self.vals.__setitem__(kk, t), self.gen()))
            self.form.addWidget(e, i // 2 * 2 + 1, i % 2)
        self.gen()

    def gen(self):
        t = self.tpl()
        self.out.setPlainText(E.render_template(t, self.values()))
        self.fname.setText("📄 " + t["f"])

    def copy(self):
        QApplication.clipboard().setText(self.out.toPlainText())
        self.p.say("copied")

    def save_as(self):
        name = os.path.basename(self.tpl()["f"])
        path, _ = QFileDialog.getSaveFileName(self, name, os.path.join(os.path.expanduser("~"), name))
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            self.p.say(tr("savedTo") + path, raw=True)

    def save_dir(self):
        d = QFileDialog.getExistingDirectory(self, "", os.path.expanduser("~"))
        if d:
            path = os.path.join(d, self.tpl()["f"])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.out.toPlainText())
            self.p.say(tr("savedTo") + path, raw=True)
