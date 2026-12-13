"""Painted commit graph for the Git panel: real lane diagram with colored
lanes, node circles, merge curves and ref badges, drawn with QPainter.
Click a commit for its diff; right-click for checkout/branch/merge/
cherry-pick/revert. Data comes from `git log --all --pretty=%H|%h|%P|%D|%s`;
lanes are computed here (one color per lane)."""
from PyQt5.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QFontMetrics
from PyQt5.QtWidgets import QWidget, QMenu, QInputDialog
from .theme import editor_colors, current
from .i18n import T

LANE_TOKENS = ("accent", "string", "func", "number", "cls", "operator")
ROW_H = 26
COL_W = 16
X0 = 14


class Commit:
    __slots__ = ("full", "short", "parents", "refs", "subject", "col", "row")

    def __init__(self, full, short, parents, refs, subject):
        self.full = full
        self.short = short
        self.parents = parents
        self.refs = refs
        self.subject = subject
        self.col = 0
        self.row = 0


def parse_log(text):
    """%H|%h|%P|%D|%s lines (newest first) -> [Commit] with lanes assigned."""
    commits = []
    for line in text.splitlines():
        parts = line.split("|", 4)
        if len(parts) < 5:
            continue
        full, short, parents, refs, subject = parts
        commits.append(Commit(full, short, parents.split() if parents else [],
                              refs, subject))
    lanes = []          # lane -> hash expected next in that lane
    row_of = {}         # full hash -> row index
    for i, c in enumerate(commits):
        c.row = i
        row_of[c.full] = i
        if c.full in lanes:
            c.col = lanes.index(c.full)
        else:
            c.col = len(lanes)
            lanes.append(c.full)
        # first parent continues this lane; extra parents open/keep lanes
        if c.parents:
            lanes[c.col] = c.parents[0]
            for extra in c.parents[1:]:
                if extra not in lanes:
                    lanes.append(extra)
        else:
            lanes[c.col] = None
        # drop duplicate expectations: if another lane already waits for the
        # same parent, keep the leftmost
        seen = {}
        for j, h in enumerate(lanes):
            if h and h in seen:
                lanes[j] = None
            elif h:
                seen[h] = j
    n = max([c.col for c in commits], default=0) + 1
    return commits, n, row_of


class CommitGraphView(QWidget):
    commit_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.commits = []
        self.nlanes = 1
        self.row_of = {}
        self.selected = -1
        self.run_git = None        # panel hook: run_git(args, on_done)
        self.current_branch = lambda: ""
        self.refresh = lambda: None

    def set_rows(self, commits, nlanes, row_of):
        self.commits = commits
        self.nlanes = max(nlanes, 1)
        self.row_of = row_of
        self.selected = -1
        h = min(len(commits), 16) * ROW_H + 8
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)
        self.setMinimumWidth(X0 + self.nlanes * COL_W + 320)
        self.update()

    def _x(self, col):
        return X0 + col * COL_W

    def _y(self, row):
        return 6 + row * ROW_H + ROW_H // 2

    def _text_x(self):
        return X0 + self.nlanes * COL_W + 12

    # ---------- interaction ----------
    def _row_at(self, y):
        r = (y - 6) // ROW_H
        return r if 0 <= r < len(self.commits) else -1

    def mousePressEvent(self, ev):
        row = self._row_at(ev.y())
        if ev.button() == Qt.RightButton and row >= 0:
            self._context_menu(self.commits[row], ev.globalPos())
            return
        if row >= 0 and self.commits[row].full:
            self.selected = row
            self.commit_selected.emit(self.commits[row].full)
            self.update()

    def _menu(self, title):
        m = QMenu(self)
        m.setTitle(title)
        return m

    def _context_menu(self, commit, pos):
        if not self.run_git:
            return
        menu = self._menu(commit.short)
        short = commit.short

        def run(args):
            self.run_git(args, lambda o, c: self.refresh())

        menu.addAction(T("Show diff | التغييرات"),
                       lambda: self.commit_selected.emit(commit.full))
        menu.addAction(T("Checkout | انتقال"),
                       lambda: run(["checkout", short]))
        menu.addAction(T("New branch here | فرع جديد من هنا"), lambda: self._branch_here(short))
        cur = self.current_branch()
        menu.addAction(T("Merge into %s | دمج" % cur),
                       lambda: run(["merge", short]))
        menu.addAction(T("Cherry-pick | التقاط"),
                       lambda: run(["cherry-pick", short]))
        menu.addAction(T("Revert | تراجع"), lambda: run(["revert", short]))
        menu.exec_(pos)

    def _branch_here(self, short):
        name, ok = QInputDialog.getText(self, "New branch | فرع جديد",
                                        "اسم الفرع | name:")
        if ok and name.strip() and self.run_git:
            self.run_git(["checkout", "-b", name.strip(), short],
                         lambda o, c: self.refresh())

    # ---------- painting ----------
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = editor_colors(current())
        p.fillRect(self.rect(), QColor(c["paper"]))
        fm = QFontMetrics(self.font())
        lanes = [QColor(c[t]) for t in LANE_TOKENS]

        def lane_col(col):
            return lanes[col % len(lanes)]

        # edges first (under nodes): child -> each known parent
        for cm in self.commits:
            for k, ph in enumerate(cm.parents):
                pr = self.row_of.get(ph)
                if pr is None:
                    continue
                par = self.commits[pr]
                x1, y1 = self._x(cm.col), self._y(cm.row)
                x2, y2 = self._x(par.col), self._y(par.row)
                pen = QPen(lane_col(cm.col if k == 0 else par.col), 2)
                p.setPen(pen)
                if x1 == x2:
                    p.drawLine(int(x1), int(y1), int(x2), int(y2))
                else:
                    path = QPainterPath(QPointF(x1, y1))
                    path.cubicTo(QPointF(x1, (y1 + y2) / 2),
                                 QPointF(x2, (y1 + y2) / 2),
                                 QPointF(x2, y2))
                    p.drawPath(path)

        head_sha = None
        for cm in self.commits:
            if "HEAD" in cm.refs:
                head_sha = cm.full
                break

        text_col = QColor(c["text"])
        hash_col = QColor(c["accent"])
        for cm in self.commits:
            cx, cy = self._x(cm.col), self._y(cm.row)
            if cm.row == self.selected:
                p.fillRect(QRectF(0, cy - ROW_H / 2, self.width(), ROW_H),
                           QColor(c["sel"]))
            # node: filled circle, ringed when HEAD points here
            p.setPen(QPen(lane_col(cm.col), 2))
            p.setBrush(lane_col(cm.col))
            p.drawEllipse(QPointF(cx, cy), 4.5, 4.5)
            if cm.full == head_sha:
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx, cy), 8, 8)
            x = float(self._text_x())
            p.setPen(hash_col)
            p.drawText(QRectF(x, cy - ROW_H / 2, 80, ROW_H),
                       Qt.AlignLeft | Qt.AlignVCenter, cm.short)
            x += fm.horizontalAdvance(cm.short) + 10
            for ref in [r.strip() for r in cm.refs.split(",") if r.strip()]:
                is_head = "HEAD" in ref
                is_tag = ref.startswith("tag:")
                bg = QColor(c["keyword"] if is_head else c["number"] if is_tag
                            else c["func"])
                label = ref.replace("HEAD -> ", "HEAD→")
                w = fm.horizontalAdvance(label) + 12
                p.setPen(Qt.NoPen)
                p.setBrush(bg)
                p.drawRoundedRect(QRectF(x, cy - 8, w, 16), 4, 4)
                p.setPen(QColor(c["paper"]))
                p.drawText(QRectF(x, cy - 8, w, 16), Qt.AlignCenter, label)
                x += w + 6
            p.setPen(text_col)
            p.drawText(QRectF(x, cy - ROW_H / 2,
                              max(self.width() - x - 6, 20), ROW_H),
                       Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(cm.subject, Qt.ElideRight,
                                     max(int(self.width() - x - 12), 20)))
        p.end()
