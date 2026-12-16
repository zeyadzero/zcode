"""ML suite panel (3.84.0): Notebooks + Data, in one tab with flat sub-tabs.

Notebooks: open/edit/save .ipynb, run code cells in a REAL persistent
Python subprocess (state survives between cells; text output only, and the
panel says plainly it is not a Jupyter kernel). Data: CSV table + per-column
stats, stdlib only. Kernel runs off the UI thread.
"""
import os
import threading

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import (QMessageBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPlainTextEdit, QPushButton, QTabWidget,
                             QFileDialog, QTreeWidget, QTreeWidgetItem,
                             QComboBox)

from . import mltools
from .i18n import T, set_textT


class _Bridge(QObject):
    done = pyqtSignal(int, dict)  # cell index, result


class _Cell(QWidget):
    def __init__(self, panel, index, cell):
        super().__init__()
        self.panel = panel
        self.index = index
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 4)
        head = QHBoxLayout()
        self.kind = QLabel("code" if cell["type"] == "code" else "markdown")
        self.kind.setObjectName("hint")
        head.addWidget(self.kind)
        head.addStretch(1)
        if cell["type"] == "code":
            self.run_btn = QPushButton("Run | تشغيل")
            self.run_btn.clicked.connect(lambda: panel.run_cell(self.index))
            head.addWidget(self.run_btn)
        self.del_btn = QPushButton("Delete | حذف")
        self.del_btn.clicked.connect(lambda: panel.delete_cell(self.index))
        head.addWidget(self.del_btn)
        lay.addLayout(head)
        self.src = QPlainTextEdit(cell["source"])
        self.src.setMaximumHeight(110)
        lay.addWidget(self.src)
        if cell["type"] == "code":
            self.out = QLabel("")
            self.out.setObjectName("hint")
            self.out.setWordWrap(True)
            self.out.setTextInteractionFlags(self.out.textInteractionFlags()
                                             | self.out.textInteractionFlags())
            lay.addWidget(self.out)
            if cell.get("outputs"):
                self.out.setText("".join(cell["outputs"])[-2000:])


class NotebooksPage(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.open_btn = QPushButton("Open .ipynb | فتح دفتر")
        self.open_btn.clicked.connect(self.open_nb)
        self.new_btn = QPushButton("New | جديد")
        self.new_btn.clicked.connect(self.new_nb)
        self.save_btn = QPushButton("Save | حفظ")
        self.save_btn.clicked.connect(self.save_nb)
        self.add_code = QPushButton("+ Code | + كود")
        self.add_code.clicked.connect(lambda: self.add_cell("code"))
        self.add_md = QPushButton("+ Markdown | + ماركداون")
        self.add_md.clicked.connect(lambda: self.add_cell("markdown"))
        # deleting a cell used to be final; the cell that was removed is kept here
        # until another notebook is opened or another cell is deleted
        self._deleted = None
        self.undo_btn = QPushButton("Undo delete | تراجع عن الحذف")
        self.undo_btn.clicked.connect(self.undo_delete_cell)
        self.undo_btn.setEnabled(False)
        for b in (self.open_btn, self.new_btn, self.save_btn,
                  self.add_code, self.add_md, self.undo_btn):
            bar.addWidget(b)
        lay.addLayout(bar)
        self.status = QLabel("No notebook open | لا يوجد دفتر مفتوح")
        self.status.setObjectName("hint")
        lay.addWidget(self.status)
        self.cells_box = QVBoxLayout()
        self.cells_box.setSpacing(4)
        lay.addLayout(self.cells_box)
        lay.addStretch(1)
        self.nb = None

    def _clear(self):
        while self.cells_box.count():
            it = self.cells_box.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _render(self):
        self._clear()
        if self.nb is None:
            return
        for i, c in enumerate(self.nb["cells"]):
            self.cells_box.addWidget(_Cell(self, i, c))
        name = os.path.basename(self.nb.get("path") or T("untitled | بدون اسم"))
        kstate = T("kernel on | Kernel يعمل") if self.panel.kernel.alive() \
            else T("kernel off | الكيرنل مقفول")
        set_textT(self.status, "%s - %d %s - %s" % (
            name, len(self.nb["cells"]),
            T("cells | خلية"), kstate))
        self._sync_undo()

    def new_nb(self):
        self.nb = mltools.new_notebook()
        self.nb["cells"] = [{"type": "code", "source": "", "outputs": []}]
        self._render()

    def open_nb(self, path=None):
        p = path or QFileDialog.getOpenFileName(
            self, T("Open notebook | فتح دفتر"), "",
            "Notebooks (*.ipynb)")[0]
        if not p:
            return
        nb, err = mltools.load_notebook(p)
        if nb is None:
            set_textT(self.status, T("Error: | خطأ: ") + err)
            return
        self.nb = nb
        self._render()

    def save_nb(self):
        if self.nb is None:
            return
        self.sync_sources()
        p = self.nb.get("path")
        if not p:
            p = QFileDialog.getSaveFileName(
                self, T("Save notebook | احفظ الدفتر"), "notebook.ipynb",
                "Notebooks (*.ipynb)")[0]
            if not p:
                return
        err = mltools.save_notebook(self.nb, p)
        if err:
            set_textT(self.status, T("Error: | خطأ: ") + err)
        else:
            from .savefeedback import saved
            saved(self, p, status=self.status)

    def sync_sources(self):
        for i in range(self.cells_box.count()):
            w = self.cells_box.itemAt(i).widget()
            if w is not None and self.nb and i < len(self.nb["cells"]):
                self.nb["cells"][i]["source"] = w.src.toPlainText()

    def add_cell(self, kind):
        if self.nb is None:
            self.new_nb()
        self.sync_sources()
        self.nb["cells"].append({"type": kind, "source": "", "outputs": []})
        self._render()

    def delete_cell(self, index):
        if self.nb is None:
            return
        self.sync_sources()
        if 0 <= index < len(self.nb["cells"]):
            kind = self.nb["cells"][index].get("cell_type", "code")
            from .danger import ask
            if not ask(self, "delete cell | حذف خلية",
                       "Cell %d (%s) will be deleted from the notebook. «Undo delete» brings it "
                       "back right after. | "
                       "ستُحذف الخلية %d (%s) من الدفتر، وزرار «رجّع آخر حذف» بيرجّعها بعدها."
                       % (index + 1, kind, index + 1, kind)):
                return
            import copy
            self._deleted = (index, copy.deepcopy(self.nb["cells"][index]), self.nb.get("path"))
            del self.nb["cells"][index]
        self._render()

    def _sync_undo(self):
        """The undo button is live only while there is a removed cell to put back."""
        self.undo_btn.setEnabled(self._deleted is not None)

    def undo_delete_cell(self):
        """Put the last removed cell back at the index it had."""
        if self._deleted is None or self.nb is None:
            return
        index, cell, path = self._deleted
        if path != self.nb.get("path"):
            self._deleted = None  # another notebook is open: that cell is not ours
            self._sync_undo()
            return
        self.sync_sources()
        index = max(0, min(index, len(self.nb["cells"])))
        self.nb["cells"].insert(index, cell)
        self._deleted = None
        self._render()


class DataPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.open_btn = QPushButton("Open CSV | فتح CSV")
        self.open_btn.clicked.connect(self.open_csv)
        bar.addWidget(self.open_btn)
        bar.addStretch(1)
        lay.addLayout(bar)
        self.status = QLabel("No file | لا يوجد ملف")
        self.status.setObjectName("hint")
        lay.addWidget(self.status)
        self.table = QTreeWidget()
        self.table.setAlternatingRowColors(True)
        lay.addWidget(self.table, 2)
        self.stats = QPlainTextEdit()
        self.stats.setReadOnly(True)
        lay.addWidget(self.stats, 1)

    def open_csv(self, path=None):
        import csv
        p = path or QFileDialog.getOpenFileName(
            self, T("Open CSV | فتح CSV"), "", "CSV (*.csv *.tsv);;All (*)")[0]
        if not p:
            return
        cols, n, stats, err = mltools.csv_stats(p)
        if err:
            set_textT(self.status, T("Error: | خطأ: ") + err)
            return
        set_textT(self.status, "%s - %d %s" % (
            os.path.basename(p), n, T("rows | صفوف")))
        self.table.clear()
        self.table.setHeaderLabels(cols)
        try:
            with open(p, "r", encoding="utf-8", errors="replace", newline="") as f:
                rd = csv.reader(f)
                next(rd, None)
                for i, row in enumerate(rd):
                    if i >= 200:
                        break
                    QTreeWidgetItem(self.table,
                                    [c for c in row[:len(cols)]])
        except Exception:
            pass
        lines = []
        for c in cols:
            s = stats[c]
            if s["numeric"]:
                lines.append("%s: n=%d min=%s max=%s mean=%.4g empty=%d" % (
                    c, s["n"], s["min"], s["max"], s["mean"] or 0, s["empty"]))
            else:
                lines.append("%s: n=%d (text) empty=%d" % (c, s["n"], s["empty"]))
        self.stats.setPlainText("\n".join(lines))


class MLPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.kernel = mltools.PyKernel()
        self._bridge = _Bridge()
        self._bridge.done.connect(self._cell_done)
        self.notebooks = NotebooksPage(self)
        self.data = DataPage()
        self.tabs.addTab(self.notebooks, T("Notebooks | دفاتر"))
        self.tabs.addTab(self.data, T("Data | بيانات"))
        lay.addWidget(self.tabs)
        note = QLabel(
            "Cells run in your real Python (state kept between cells) - not a "
            "Jupyter kernel; text output only. | الخلايا تعمل بـ Python حقيقي "
            "(الحالة محفوظة بين الخلايا) - ليست نواة Jupyter؛ الناتج نص فقط.")
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)

    def run_cell(self, index):
        nb = self.notebooks.nb
        if nb is None or not (0 <= index < len(nb["cells"])):
            return
        self.notebooks.sync_sources()
        code = nb["cells"][index]["source"]
        if not code.strip():
            return

        def work():
            r = self.kernel.exec_cell(code)
            self._bridge.done.emit(index, r)

        threading.Thread(target=work, daemon=True).start()
        w = self.notebooks.cells_box.itemAt(index)
        w = w.widget() if w else None
        if w is not None and hasattr(w, "out"):
            w.out.setText("…")

    def _cell_done(self, index, result):
        nb = self.notebooks.nb
        w = self.notebooks.cells_box.itemAt(index)
        w = w.widget() if w else None
        if w is None or not hasattr(w, "out"):
            return
        if result["error"]:
            w.out.setText(T("Error: | خطأ: ") + result["error"])
            return
        text = result["stdout"] + (("\n" + result["stderr"])
                                   if result["stderr"] else "")
        w.out.setText(text[-2000:] if text else T("(no output) | (لا يوجد ناتج)"))
        if nb is not None and index < len(nb["cells"]):
            nb["cells"][index]["outputs"] = [text]

    def shutdown(self):
        self.kernel.stop()
