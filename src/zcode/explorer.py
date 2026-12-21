"""File explorer dock."""
import os
import shutil
import stat
import time
from PyQt5.QtCore import Qt, QDir, QTimer, pyqtSignal, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTreeView,
                             QLineEdit, QToolButton, QFileSystemModel,
                             QAbstractItemView, QMenu, QInputDialog,
                             QApplication, QDialog, QFormLayout, QLabel,
                             QDialogButtonBox, QMessageBox)
from .fileicons import ZFileSystemModelMixin
from .i18n import T
from .ztrash import TRASH_ROOT
from . import confirm


def short_home(path):
    """Show the home directory as `~` (row 429).

    `/home/<account>/projects/demo` names the machine's account and reads like nobody's
    editor; `~/projects/demo` says the same thing to the user. A path outside the home
    directory is returned unchanged.
    """
    if not path:
        return path
    home = os.path.expanduser("~")
    if home and home != "/" and (path == home or path.startswith(home + os.sep)):
        rest = path[len(home):]
        # a bare "~" in a wide box reads as an empty field (measured 17 Dec 14:13: the widget
        # holds "~" and the frame shows a single small glyph) - show it as the folder it is
        return "~" + (rest if rest else "/")
    return path


class _PathEdit(QLineEdit):
    """The path box: the head of a long path is never cut without a mark (row 263).

    A plain QLineEdit holding a path wider than itself scrolls to the end and clips the
    head, so ~/projects/shop-api was drawn as "ojects/shop-api" and read as a typo. While
    the box is not being edited it shows the path elided in the middle, so the tail (the
    project name) stays readable and the cut is marked with an ellipsis. Clicking into it
    swaps in the whole path, so typing and Enter work on what the user can see."""

    def __init__(self, text="", parent=None):
        super().__init__("", parent)
        self._full = text or ""
        self.setText(self._full)

    def full_path(self):
        return self._full

    def setText(self, text):
        self._full = text or ""
        if self.hasFocus():
            super().setText(self._full)
        else:
            self._apply()

    def _apply(self):
        # Row 429: the box shows the home directory as `~` before eliding, so a project under
        # home reads "~/projects/demo" instead of a clipped "ome/sandbox/projects/demo".
        fm = self.fontMetrics()
        shown = short_home(self._full)
        super().setText(fm.elidedText(shown, Qt.ElideMiddle, max(40, self.width())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.hasFocus():
            self._apply()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        super().setText(self._full)
        self.setCursorPosition(len(self._full))

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self._apply()


class ZFileSystemModel(ZFileSystemModelMixin, QFileSystemModel):
    pass

class FileExplorer(QWidget):
    file_open = pyqtSignal(str)
    cwd_changed = pyqtSignal(str)
    terminal_here = pyqtSignal(str)
    path_renamed = pyqtSignal(str, str)
    path_deleted = pyqtSignal(str)
    connection_activated = pyqtSignal(str)

    def __init__(self, start=None, parent=None):
        super().__init__(parent)
        self.root_path = start or os.path.expanduser("~")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)
        top = QHBoxLayout()
        self.path_edit = _PathEdit(self.root_path)
        self.path_edit.returnPressed.connect(self._goto_edit)
        up = QToolButton(text="↑")
        up.clicked.connect(self._go_up)
        top.addWidget(up)
        top.addWidget(self.path_edit, 1)
        lay.addLayout(top)
        # Row 313: which of the two costs the 3.47s on Windows - making the model,
        # or pointing it at the folder. The deferral showed that moving setRootPath
        # moves the cost, so the next question is whether the model itself pays it.
        import time as _t
        _t_m = _t.time()
        self.model = ZFileSystemModel(self)
        _z313 = {"model": _t.time() - _t_m}
        _t_r = _t.time()
        self.model.setRootPath(self.root_path)
        _z313["setRootPath"] = _t.time() - _t_r
        try:
            from . import startup as _st
            _st.mark("EXPLORER model %.2fs | setRootPath %.2fs"
                     % (_z313["model"], _z313["setRootPath"]))
        except Exception:
            pass
        self.model.setFilter(QDir.AllEntries | QDir.NoDotAndDotDot)
        self.model.setReadOnly(False)
        self.tree = QTreeView(self)
        self.tree.setModel(self.model)
        # Row 313: the model and setRootPath are ~0.02s, so the 2.96s attributed to
        # "explorer" is neither of them. setRootIndex is the line that makes the model
        # read the folder, so it is measured on its own.
        import time as _t2
        _t_r2 = _t2.time()
        self.tree.setRootIndex(self.model.index(self.root_path))
        try:
            from . import startup as _st2
            _st2.mark("EXPLORER setRootIndex %.2fs" % (_t2.time() - _t_r2))
        except Exception:
            pass
        self.tree.setHeaderHidden(True)
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setAnimated(False)
        self.tree.setIndentation(16)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        # one click opens a file / toggles a folder (VS Code style)
        self.tree.clicked.connect(self._double)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.tree, 1)
        self._show_hidden = False

    # ------------------------------------------------------- databases side
    def set_connections(self, cfgs):
        """The studio's connections, listed beside the projects (own section)."""
        from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem
        from .i18n import T
        from . import icons
        from .theme import ui as _ui
        if getattr(self, "conns", None) is None:
            self.conns = QTreeWidget(self)
            self.conns.setHeaderHidden(True)
            self.conns.setObjectName("connsTree")
            self.conns.setMaximumHeight(170)
            self.conns.setIndentation(12)
            self.conns.itemDoubleClicked.connect(self._conn_open)
            lay = self.layout()
            lay.insertWidget(1, self.conns)
            head = QTreeWidgetItem([T("Databases | قواعد البيانات")])
            self.conns.addTopLevelItem(head)
            head.setExpanded(True)
            self.conns.setItemDelegate
        head = self.conns.topLevelItem(0)
        head.takeChildren()
        colour = _ui().get("text", "#ddd")
        for c in cfgs or []:
            name = c.get("name") or "?"
            it = QTreeWidgetItem(["%s  (%s)" % (name, c.get("type") or "")])
            it.setData(0, Qt.UserRole, name)
            it.setToolTip(0, "%s@%s:%s" % (name, c.get("host") or c.get("path") or "",
                                           c.get("port") or ""))
            try:
                ic = icons.icon("db", colour, 16)
                if ic is not None:
                    it.setIcon(0, ic)
            except Exception:
                pass
            head.addChild(it)
        if not (cfgs or []):
            empty = QTreeWidgetItem([T("no connections yet | لا توجد اتصالات بعد")])
            head.addChild(empty)

    def _conn_open(self, item, _col=0):
        name = item.data(0, Qt.UserRole)
        if name:
            self.connection_activated.emit(name)

    def _double(self, idx):
        p = self.model.filePath(idx)
        if os.path.isdir(p):
            if self.tree.isExpanded(idx):
                self.tree.collapse(idx)
            else:
                self.tree.expand(idx)
        elif os.path.isfile(p):
            self.file_open.emit(p)

    def _goto_edit(self):
        p = os.path.abspath(os.path.expanduser(self.path_edit.full_path().strip()))
        if os.path.isdir(p):
            self.set_root(p)
        elif os.path.isfile(p):
            self.file_open.emit(p)

    def _go_up(self):
        parent = os.path.dirname(self.root_path)
        if parent and parent != self.root_path:
            self.set_root(parent)

    def set_root(self, path):
        # PROJ-OPEN-TILDE-1 (21 Dec 16:06): the same string the terminal choked on. A project
        # handed over as "~/proj" was stored with the tilde in it, so the tree had no root to
        # show and the TODO panel said "open a project first" while the path was right there.
        path = os.path.expanduser(path)
        self.root_path = path
        self.tree.setRootIndex(self.model.index(path))
        self.path_edit.setText(path)
        self.cwd_changed.emit(path)

    def toggle_hidden(self):
        self._show_hidden = not self._show_hidden
        f = QDir.AllEntries | QDir.NoDotAndDotDot
        if self._show_hidden:
            f |= QDir.Hidden
        self.model.setFilter(f)

    def focus_tree(self):
        self.tree.setFocus()

    # ---------------- right-click menu (3.55) ----------------
    def _target_dir(self, p):
        if p and os.path.isdir(p):
            return p
        return os.path.dirname(p) if p else self.root_path

    def _menu(self, pos):
        idx = self.tree.indexAt(pos)
        p = self.model.filePath(idx) if idx.isValid() else None
        self._build_menu(p).exec_(self.tree.viewport().mapToGlobal(pos))

    def _build_menu(self, p):
        """Row 162: the menu is built here and shown by _menu, so a rig can press the real
        QActions instead of hanging inside exec_ waiting for a click nobody makes."""
        from .i18n import T
        m = QMenu(self)
        if p and os.path.isfile(p):
            m.addAction(T("Open | فتح"), lambda: self.file_open.emit(p))
        m.addAction(T("New file... | ملف جديد…"), lambda: self.new_file(self._target_dir(p)))
        m.addAction(T("New folder... | مجلد جديد…"), lambda: self.new_folder(self._target_dir(p)))
        if p:
            m.addSeparator()
            m.addAction(T("Rename... | إعادة تسمية…"), lambda: self.rename(p))
            m.addAction(T("Undo last delete | رجّع آخر حذف"), self.undo_last_delete)
            m.addSeparator()
            m.addAction(T("Delete... | حذف…"), lambda: self.delete(p))
            m.addSeparator()
            m.addAction(T("Copy path | نسخ المسار"), lambda: QApplication.clipboard().setText(p))
            m.addAction(T("Copy relative path | نسخ المسار النسبي"),
                        lambda: QApplication.clipboard().setText(os.path.relpath(p, self.root_path)))
            m.addAction(T("Reveal in file manager | عرض في مدير الملفات"),
                        lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self._target_dir(p))))
            m.addAction(T("Open terminal here | فتح طرفية هنا"),
                        lambda: self.terminal_here.emit(self._target_dir(p)))
            m.addSeparator()
            m.addAction(T("Properties | خصائص"), lambda: self.properties(p))
        else:
            m.addAction(T("Refresh | تحديث"), lambda: self.set_root(self.root_path))
        for a in m.actions():
            if a.text():
                a.setText(T(a.text()))
        return m

    def _ask_name(self, title, label, text=""):
        from .i18n import T
        name, ok = QInputDialog.getText(self, T(title), T(label), text=text)
        name = name.strip()
        if not ok or not name or "/" in name or name in (".", ".."):
            return None
        return name

    def refresh(self, path=None):
        """Re-read the tree from disk after a change we made ourselves.

        QFileSystemModel does not reliably notice our own os.remove / os.rename,
        so the deleted row or the old name can stay on screen. The root path is
        reset to force a re-scan, then the folders that were open are opened
        again so the tree looks untouched."""
        m, t = self.model, self.tree
        open_dirs = []
        stack = [t.rootIndex()]
        while stack:
            idx = stack.pop()
            if not idx.isValid():
                continue
            if t.isExpanded(idx):
                open_dirs.append(m.filePath(idx))
            for r in range(m.rowCount(idx)):
                stack.append(m.index(r, 0, idx))
        cur = m.rootPath() or self.root_path
        m.setRootPath("")
        m.setRootPath(cur)
        t.setRootIndex(m.index(self.root_path))

        def _reopen():
            for d in open_dirs:
                i = m.index(d)
                if i.isValid():
                    t.expand(i)
            if path:
                i = m.index(path)
                if i.isValid():
                    t.scrollTo(i)
        QTimer.singleShot(120, _reopen)

    def _name_taken(self, path):
        """Say why nothing happened, instead of returning silently."""
        from .i18n import T, isolate
        confirm.notice(
            self, T("name already used | هذا الاسم مستخدم"),
            T("There is already something with this name:\n%s"
              " | يوجد عنصر بهذا الاسم بالفعل:\n%s" % (isolate(path), isolate(path))))

    def new_file(self, folder):
        n = self._ask_name("New file | ملف جديد", "Name | الاسم:")
        if not n:
            return None
        path = os.path.join(folder, n)
        if os.path.exists(path):
            self._name_taken(path)
            return None
        open(path, "w").close()
        self.refresh(path)
        self.file_open.emit(path)
        return path

    def new_folder(self, folder):
        n = self._ask_name("New folder | مجلد جديد", "Name | الاسم:")
        if not n:
            return None
        path = os.path.join(folder, n)
        if os.path.exists(path):
            self._name_taken(path)
            return None
        os.makedirs(path, exist_ok=True)
        self.refresh(path)
        return path

    def rename(self, p, new_name=None):
        n = new_name or self._ask_name("Rename | إعادة تسمية", "New name | الاسم الجديد:", os.path.basename(p))
        if not n or n == os.path.basename(p):
            return None
        dest = os.path.join(os.path.dirname(p), n)
        if os.path.exists(dest):
            self._name_taken(dest)
            return None
        os.rename(p, dest)
        self.refresh(dest)
        self.path_renamed.emit(p, dest)
        return dest

    TRASH = TRASH_ROOT   # one trash for the whole app (ztrash); the notes page writes there too

    def delete(self, p, confirmed=None):
        """Move to the app's own trash with a manifest, so a delete can be undone."""
        from .i18n import ask_yes_no, T
        if confirmed is None:
            kind = T("folder and everything in it | المجلد وكل ما يحتويه") if os.path.isdir(p) else T("file | الملف")
            # Pick the language BEFORE filling the sentence in: an Arabic word
            # inside the English half makes both halves look Arabic, and then
            # the split cannot tell them apart and the dialog shows both.
            tmpl = T("Move this %s to the trash?\n%s\n\nYou can put it back from the "
                     "tree menu: undo last delete. | هيتنقل %s إلى سلة المهملات؟\n%s\n\n"
                     "يمكن استعادته من قائمة الشجرة: رجّع آخر حذف.")
            confirmed = ask_yes_no(self, T("Delete | حذف"), tmpl % (kind, p))
        if not confirmed:
            return False
        when = time.strftime("%Y%m%d-%H%M%S")
        bdir = os.path.join(self.TRASH, when)
        n = 1
        while os.path.isdir(bdir):
            n += 1
            bdir = os.path.join(self.TRASH, "%s-%d" % (when, n))
        try:
            os.makedirs(bdir, exist_ok=True)
            dest = os.path.join(bdir, "001__" + (os.path.basename(p.rstrip("/")) or "item"))
            shutil.move(p, dest)
        except OSError:
            return False
        _mut118 = os.environ.get("ZC_MUTATE_118") == "1"   # outside the try (owner, 20 Dec 02:07)
        try:
            import json
            if _mut118:
                # the state row 118 was about: the manifest does not name the path it moved
                json.dump({"when": when, "items": []}, open(os.path.join(bdir, "manifest.json"), "w"), indent=2)
                return True
            with open(os.path.join(bdir, "manifest.json"), "w") as fh:
                json.dump({"when": when,
                           "items": [{"path": os.path.abspath(p), "trash": dest}]}, fh, indent=2)
        except OSError:
            pass
        self.refresh(os.path.dirname(p) or None)
        self.path_deleted.emit(p)
        return True

    def undo_last_delete(self):
        """Put the newest trash entry back where it came from. Returns how many came back."""
        from .i18n import ask_yes_no, T
        import json
        root = self.TRASH
        if not os.path.isdir(root):
            return 0
        dirs = sorted((d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))), reverse=True)
        for d in dirs:
            mpath = os.path.join(root, d, "manifest.json")
            if not os.path.exists(mpath):
                continue
            try:
                with open(mpath) as fh:
                    man = json.load(fh)
            except (OSError, ValueError):
                continue
            items = man.get("items") or []
            if not items:
                continue
            names = "\n".join(str(i.get("path") or "") for i in items)
            if not ask_yes_no(self, T("Undo delete | تراجع عن الحذف"),
                              T("These go back where they came from:\n%s\n\nNothing at those "
                                "paths is overwritten. | هذه العناصر تعود إلى مواضعها:\n%s\n\nولا يُستبدل أي شيء "
                                "موجود في تلك المسارات." % (names, names))):
                return 0
            back = 0
            for it in items:
                src, dst = it.get("trash"), it.get("path")
                if not src or not dst or not os.path.exists(src) or os.path.exists(dst):
                    continue
                try:
                    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
                    shutil.move(src, dst)
                    back += 1
                except OSError:
                    pass
            try:
                os.rename(mpath, os.path.join(root, d, "manifest.undone.json"))
            except OSError:
                pass
            self.refresh(os.path.dirname(str(items[0].get("path") or "")) or None)
            return back
        return 0

    def file_info(self, p):
        st = os.lstat(p)
        info = {
            "name": os.path.basename(p), "path": p,
            "type": "folder" if os.path.isdir(p) else ("link" if os.path.islink(p) else "file"),
            "size": st.st_size, "mode": stat.filemode(st.st_mode),
            "modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)),
        }
        try:
            import pwd
            info["owner"] = pwd.getpwuid(st.st_uid).pw_name
        except Exception:
            info["owner"] = str(st.st_uid)
        if os.path.isdir(p):
            try:
                info["items"] = len(os.listdir(p))
            except OSError:
                info["items"] = 0
        else:
            try:
                with open(p, "rb") as fh:
                    data = fh.read(4_000_000)
                if b"\0" not in data:
                    info["lines"] = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
            except OSError:
                pass
        return info

    def properties(self, p):
        from .i18n import T
        info = self.file_info(p)
        dlg = QDialog(self)
        dlg.setWindowTitle(T("Properties | خصائص"))
        form = QFormLayout(dlg)
        rows = [("Name | الاسم", info["name"]), ("Path | المسار", info["path"]),
                ("Type | النوع", info["type"]), ("Size | الحجم", "%d bytes" % info["size"]),
                ("Permissions | الصلاحيات", info["mode"]), ("Owner | المالك", info["owner"]),
                ("Modified | آخر تعديل", info["modified"])]
        if "items" in info:
            rows.append(("Items | العناصر", str(info["items"])))
        if "lines" in info:
            rows.append(("Lines | الأسطر", str(info["lines"])))
        for k, v in rows:
            val = QLabel(v)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setWordWrap(True)
            form.addRow(T(k), val)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        bb.button(QDialogButtonBox.Close).setText(T("Close | إغلاق"))
        form.addRow(bb)
        dlg.exec_()
