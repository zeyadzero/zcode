"""Image and PDF viewer (0.9.24): local files and SFTP/FTP files (the
panel downloads to a private temp file first). Images: fit / 100% / zoom /
rotate / next-previous in the folder. PDF: pages rendered with pdftoppm,
next / previous / zoom.
Developed by Eng. Zeyad Hossam"""
import os
import shutil
import subprocess
import tempfile
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf, Gdk, GLib

IMG_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".tif",
            ".tiff", ".ico")
PDF_EXTS = (".pdf",)


def is_viewable(name):
    n = (name or "").lower()
    return n.endswith(IMG_EXTS) or n.endswith(PDF_EXTS)


def pdf_pages(path):
    """Page count via pdfinfo, 0 when unknown."""
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=15).stdout
        for ln in out.splitlines():
            if ln.startswith("Pages:"):
                return int(ln.split()[1])
    except Exception:
        pass
    return 0


class Viewer(Gtk.Window):
    def __init__(self, parent, files, index=0, cleanup=None, title_names=None):
        super().__init__(title="Viewer")
        self.set_transient_for(parent)
        self.set_default_size(900, 680)
        self.files = list(files)
        self.names = list(title_names or [os.path.basename(f) for f in files])
        self.i = index
        self.cleanup = cleanup or []
        self.zoom = None          # None = fit
        self.angle = 0
        self.page = 1
        self.pages = 0
        self.pix = None
        self._tmp = tempfile.mkdtemp(prefix="zt-view-")
        os.chmod(self._tmp, 0o700)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        bar = Gtk.Box(spacing=4, margin=4)
        self.btns = {}
        for key, lbl, fn in (("prev", "< Prev", lambda *_: self.step(-1)),
                             ("next", "Next >", lambda *_: self.step(1)),
                             ("fit", "Fit", lambda *_: self.set_zoom(None)),
                             ("one", "100%", lambda *_: self.set_zoom(1.0)),
                             ("in", "+", lambda *_: self.zoom_by(1.25)),
                             ("out", "-", lambda *_: self.zoom_by(0.8)),
                             ("rot", "Rotate", lambda *_: self.rotate())):
            b = Gtk.Button(label=lbl)
            b.connect("clicked", fn)
            bar.pack_start(b, False, False, 0)
            self.btns[key] = b
        self.info = Gtk.Label(label="", xalign=0, margin_start=10)
        bar.pack_start(self.info, True, True, 0)
        v.pack_start(bar, False, False, 0)
        self.sc = Gtk.ScrolledWindow()
        self.img = Gtk.Image()
        self.sc.add(self.img)
        v.pack_start(self.sc, True, True, 0)
        self.sc.connect("size-allocate", lambda *_: self._redraw() if self.zoom is None else None)
        self.connect("key-press-event", self._key)
        self.connect("destroy", self._bye)
        self.show_all()
        self.load()

    def _bye(self, *_):
        shutil.rmtree(self._tmp, ignore_errors=True)
        for p in self.cleanup:
            try:
                os.unlink(p)
            except OSError:
                pass

    def _key(self, w, ev):
        k = Gdk.keyval_name(ev.keyval)
        if k in ("Right", "Next", "space"):
            self.step(1)
        elif k in ("Left", "Prior", "BackSpace"):
            self.step(-1)
        elif k in ("plus", "equal"):
            self.zoom_by(1.25)
        elif k == "minus":
            self.zoom_by(0.8)
        elif k == "0":
            self.set_zoom(None)
        elif k == "1":
            self.set_zoom(1.0)
        elif k in ("r", "R"):
            self.rotate()
        elif k == "Escape":
            self.destroy()
        else:
            return False
        return True

    @property
    def path(self):
        return self.files[self.i]

    def is_pdf(self):
        return self.path.lower().endswith(PDF_EXTS)

    def load(self):
        self.angle = 0
        self.page = 1
        self.pages = pdf_pages(self.path) if self.is_pdf() else 0
        self.set_title("Viewer - " + self.names[self.i])
        self._render()

    def _render(self):
        try:
            if self.is_pdf():
                out = os.path.join(self._tmp, "p")
                for f in os.listdir(self._tmp):
                    os.unlink(os.path.join(self._tmp, f))
                subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", str(self.page),
                                "-l", str(self.page), self.path, out],
                               check=True, capture_output=True, timeout=60)
                png = [f for f in os.listdir(self._tmp) if f.endswith(".png")]
                self.pix = GdkPixbuf.Pixbuf.new_from_file(os.path.join(self._tmp, png[0]))
            else:
                self.pix = GdkPixbuf.Pixbuf.new_from_file(self.path)
                # honour EXIF orientation
                try:
                    fixed = self.pix.apply_embedded_orientation()
                    if fixed is not None:
                        self.pix = fixed
                except Exception:
                    pass
            err = ""
        except Exception as e:
            self.pix = None
            err = "cannot open: %s" % (str(e)[:120])
        self._redraw(err)

    def _redraw(self, err=""):
        if self.pix is None:
            self.img.clear()
            self.info.set_text(err or "")
            return
        pb = self.pix
        if self.angle:
            pb = pb.rotate_simple({90: GdkPixbuf.PixbufRotation.CLOCKWISE,
                                   180: GdkPixbuf.PixbufRotation.UPSIDEDOWN,
                                   270: GdkPixbuf.PixbufRotation.COUNTERCLOCKWISE}[self.angle])
        w, h = pb.get_width(), pb.get_height()
        if self.zoom is None:
            al = self.sc.get_allocation()
            sw, sh = max(al.width - 4, 50), max(al.height - 4, 50)
            f = min(sw / w, sh / h, 1.0 if not self.is_pdf() else 4.0)
        else:
            f = self.zoom
        nw, nh = max(1, int(w * f)), max(1, int(h * f))
        if (nw, nh) != (w, h):
            pb = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
        self.img.set_from_pixbuf(pb)
        lab = "%s  |  %dx%d" % (self.names[self.i], self.pix.get_width(), self.pix.get_height())
        if self.is_pdf() and self.pages:
            lab += "  |  page %d / %d" % (self.page, self.pages)
        if len(self.files) > 1:
            lab += "  |  file %d / %d" % (self.i + 1, len(self.files))
        lab += "  |  %s" % ("fit" if self.zoom is None else "%d%%" % int(self.zoom * 100))
        self.info.set_text(lab)

    def step(self, d):
        if self.is_pdf() and self.pages > 1:
            np_ = self.page + d
            if 1 <= np_ <= self.pages:
                self.page = np_
                self._render()
                return
        if len(self.files) > 1:
            self.i = (self.i + d) % len(self.files)
            self.load()

    def set_zoom(self, z):
        self.zoom = z
        self._redraw()

    def zoom_by(self, m):
        cur = self.zoom
        if cur is None and self.pix is not None:
            al = self.sc.get_allocation()
            cur = min(max(al.width - 4, 50) / self.pix.get_width(), max(al.height - 4, 50) / self.pix.get_height(), 1.0)
        self.set_zoom(max(0.05, min(8.0, (cur or 1.0) * m)))

    def rotate(self):
        self.angle = (self.angle + 90) % 360
        self._redraw()
