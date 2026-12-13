"""PDF export of a runbook (0.9.24). Pango + cairo: Arabic is shaped and
laid out right to left, code stays left to right, text is selectable.
Developed by Eng. Zeyad Hossam"""
import os
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
import cairo

# 0.9.44: one language per document. The PDF used to print every heading and
# every explanation twice, English then Arabic, so a reader in one language
# got the other one as well. L() picks the half that matches the interface.
_LANG = None


def set_lang(code):
    global _LANG
    _LANG = "ar" if str(code).strip().lower() == "ar" else "en"


def lang():
    if _LANG:
        return _LANG
    # a per-process ZS_LANG wins over the saved interface language
    v = (os.environ.get("ZS_LANG") or "").strip().lower()
    if v in ("ar", "en"):
        return v
    try:
        with open(os.path.join(os.path.expanduser("~"),
                               ".config/zeroshell/language"),
                  encoding="utf-8") as f:
            v = f.read().strip().lower()
        if v in ("ar", "en"):
            return v
    except OSError:
        pass
    return "en"


def L(en, ar):
    """The English half or the Arabic half, never both."""
    return ar if lang() == "ar" else en

W, H = 595.0, 842.0          # A4 in points
M = 42.0
BG = (1, 1, 1)
INK = (0.1, 0.12, 0.15)
BLUE = (0.05, 0.4, 0.62)
GREEN = (0.2, 0.45, 0.15)
WARN = (0.75, 0.3, 0.1)
GREY = (0.4, 0.45, 0.5)
CODE_BG = (0.95, 0.96, 0.97)


class _Doc:
    def __init__(self, path):
        self.surf = cairo.PDFSurface(path, W, H)
        self.cr = cairo.Context(self.surf)
        self.y = M
        self.page = 1
        self.footer = ""

    def _layout(self, text, font, width, markup=False, rtl=None):
        lay = PangoCairo.create_layout(self.cr)
        lay.set_font_description(Pango.FontDescription(font))
        lay.set_width(int(width * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        if rtl is True:
            lay.set_auto_dir(False)
            lay.get_context().set_base_dir(Pango.Direction.RTL)
            lay.set_alignment(Pango.Alignment.RIGHT)
        if markup:
            lay.set_markup(text, -1)
        else:
            lay.set_text(text, -1)
        return lay

    def _new_page(self):
        self._foot()
        self.cr.show_page()
        self.page += 1
        self.y = M

    def _foot(self):
        lay = self._layout("%s    %d" % (self.footer, self.page), "Sans 8", W - 2 * M)
        lay.set_alignment(Pango.Alignment.CENTER)
        self.cr.set_source_rgb(*GREY)
        self.cr.move_to(M, H - M + 14)
        PangoCairo.show_layout(self.cr, lay)

    def block(self, text, font="Sans 10", color=INK, bg=None, indent=0.0,
              gap=4.0, rtl=None, bold=False):
        """One paragraph; split across pages by line when it is long."""
        if not text:
            return
        pad = 4.0 if bg else 0.0
        width = W - 2 * M - indent - 2 * pad
        if bold:
            fam, _, size = font.rpartition(" ")
            font = "%s Bold %s" % (fam, size)
        text = text.replace("`", "")
        lay = self._layout(text, font, width, rtl=rtl)
        n = lay.get_line_count()
        i = 0
        while i < n:
            avail = H - M - self.y - 2 * pad
            top = i
            h = 0.0
            while i < n:
                _ink, log = lay.get_line_readonly(i).get_extents()
                lh = log.height / Pango.SCALE
                if h + lh > avail and i > top:
                    break
                if h + lh > avail and i == top and self.y > M + 1:
                    break
                h += lh
                i += 1
            if i == top:
                self._new_page()
                continue
            if bg:
                self.cr.set_source_rgb(*bg)
                self.cr.rectangle(M + indent, self.y, W - 2 * M - indent, h + 2 * pad)
                self.cr.fill()
            self.cr.set_source_rgb(*color)
            # draw only lines top..i by clipping
            self.cr.save()
            self.cr.rectangle(M + indent, self.y + pad, width + 2 * pad, h)
            self.cr.clip()
            off = 0.0
            for k in range(top):
                off += lay.get_line_readonly(k).get_extents()[1].height / Pango.SCALE
            self.cr.move_to(M + indent + pad, self.y + pad - off)
            PangoCairo.show_layout(self.cr, lay)
            self.cr.restore()
            self.y += h + 2 * pad
            if i < n:
                self._new_page()
        self.y += gap

    def finish(self):
        self._foot()
        self.cr.show_page()
        self.surf.finish()


def _trim_code(t, maxlines=60):
    ls = (t or "").split("\n")
    if len(ls) > maxlines:
        ls = ls[:maxlines] + ["... (%d more lines)" % (len(ls) - maxlines)]
    return "\n".join(ls).replace("\t", "    ")


def write_pdf(path, title, date, steps, banner, version, labels):
    """steps: RB.annotated_steps(...) output. labels: callable(step)->
    explanation label. Returns path."""
    d = _Doc(path)
    d.footer = "%s  |  Zeyad Runbook v%s" % (banner, version)
    d.block(title, "Sans 20", BLUE, bold=True, gap=2)
    d.block("%s  |  Zeyad Runbook v%s" % (date, version), "Sans 9", GREY, gap=10)
    n = 0
    for r in steps:
        n += 1
        ty = r.get("type")
        if ty == "tui":
            what = "SSH session" if r.get("prog") in ("ssh", "zssh", "mosh", "telnet", "sftp") else "Editor session"
            what_ar = "جلسة SSH" if what == "SSH session" else "جلسة محرر"
            if r.get("remote"):
                what, what_ar = "REMOTE full-screen program", "برنامج بملء الشاشة على جهاز بعيد"
            argv = " ".join(r.get("argv", []))
            head, head_ar = "%d. %s: %s %s" % (n, what, r.get("prog", ""), argv), "%d. %s: %s %s" % (n, what_ar, r.get("prog", ""), argv)
        elif ty == "edit":
            nf = (r.get("explain") or {}).get("new_file")
            head = "%d. %s %s" % (n, "Create file" if nf else "Edit file", r.get("path", ""))
            head_ar = "%d. %s %s" % (n, "إنشاء ملف" if nf else "تعديل ملف", r.get("path", ""))
        elif ty == "remote":
            hz = r.get("host") or "(unknown host)"
            head, head_ar = "%d. REMOTE command on %s" % (n, hz), "%d. أمر على جهاز بعيد %s" % (n, hz)
        else:
            from_gen = r["gen"]
            head, head_ar = "%d. %s" % (n, from_gen["en"]), "%d. %s" % (n, from_gen["ar"])
        if H - M - d.y < 110:
            d._new_page()
        d.block(L(head, head_ar), "Sans 12", INK, bold=True, gap=3,
                rtl=(lang() == "ar"))
        meta = []
        if r.get("tab"):
            meta.append("%s: %s" % (L("Tab", "التبويب"), r["tab"]))
        if ty in ("remote",) or (ty == "tui" and r.get("remote")):
            meta.append("%s: %s" % (L("Host", "المضيف"), (r.get("host") or "?")))
        if ty == "tui" and r.get("prog") in ("ssh", "zssh", "mosh", "telnet", "sftp") and r.get("argv"):
            for a in r["argv"]:
                if "@" in a:
                    meta.append("%s: %s" % (L("Host", "المضيف"), a))
                    break
        if ty == "remote":
            meta.append("%s: %s" % (L("Exit code", "كود الخروج"),
                                     L("unknown", "غير معروف")))
        elif ty not in ("tui", "edit") and r.get("exit") is not None:
            meta.append("%s: %s" % (L("Exit code", "كود الخروج"), r.get("exit")))
        if ty in ("tui",) and r.get("dur") is not None:
            meta.append("%s: %ss" % (L("Duration", "المدة"), r.get("dur")))
        if ty == "edit":
            meta.append("%s: +%s / -%s" % (L("Lines", "أسطر"),
                                            r.get("added", 0), r.get("removed", 0)))
        if meta:
            d.block("   |   ".join(meta), "Sans 8", GREY, gap=3)
        if ty in ("remote",) or (ty not in ("tui", "edit")):
            d.block(r.get("cmd", ""), "Monospace 9", INK, CODE_BG, gap=3)
        sh = r.get("shown") or {}
        lab = labels(r)
        d.block(lab, "Sans 8", GREY, gap=0, bold=True)
        d.block(L(sh.get("en", ""), sh.get("ar", "")), "Sans 10", INK,
                gap=3, rtl=(lang() == "ar"))
        if r.get("keys"):
            d.block(L("Keys", "المفاتيح") + ": " + r["keys"][:1500], "Monospace 8", INK, CODE_BG, gap=3)
        if r.get("output"):
            d.block(L("Output", "الناتج") + ":", "Sans 8", GREY, gap=0, bold=True)
            d.block(_trim_code(r["output"]), "Monospace 8", INK, CODE_BG, gap=3)
        if r.get("diff"):
            d.block(_trim_code(r["diff"]), "Monospace 8", INK, CODE_BG, gap=3)
        d.y += 8
    if n == 0:
        d.block(L("No steps.", "لا توجد خطوات."), "Sans 10", GREY)
    d.finish()
    os.chmod(path, 0o600)
    return path
