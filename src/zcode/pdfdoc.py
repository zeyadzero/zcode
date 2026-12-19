"""A document as source: the note is the document, the PDF is rendered from it.

The source carries its own page setup in the frontmatter, so the same file that
is edited as code here is the file that prints the page:

    ---
    title: Zeyad Hossameldeen
    author: Zeyad Hossameldeen
    paper: A4
    margin: 20
    font: 11
    dir: auto
    ---

`export_pdf` draws it with Qt's own renderer, the same one the note export uses.
`import_pdf` brings an existing PDF in as source once, and says exactly what the
import kept and what it could not keep.
"""
import re

import os
import shutil
import subprocess

from .i18n import T

DEFAULTS = {
    "title": "",
    "author": "",
    "paper": "A4",
    "margin": 20,
    "font": 11,
    "dir": "auto",
}

PAPER_NAMES = ("A4", "A5", "Letter", "Legal")

# the paper in points, at 72 to the inch: what the live page view lays the source out on
PAPER_POINTS = {"A4": (595.0, 842.0), "A5": (420.0, 595.0),
                "Letter": (612.0, 792.0), "Legal": (612.0, 1008.0)}


def paper_points(name):
    return PAPER_POINTS.get(name, PAPER_POINTS["A4"])


def _number(value, fallback, low, high):
    try:
        n = float(str(value).strip())
    except (TypeError, ValueError):
        return fallback
    if n < low or n > high:
        return fallback
    return n


def setup_from_frontmatter(meta):
    """The page setup a source asks for, with anything missing or unusable filled
    from the defaults. A wrong value never stops a render: it falls back."""
    meta = meta or {}
    import os
    if os.environ.get("ZC_MUTATE_27") == "1":
        return dict(DEFAULTS)   # the state row 27 was about: the source's page setup was not read
    out = dict(DEFAULTS)
    for key in ("title", "author"):
        v = meta.get(key)
        if v not in (None, ""):
            out[key] = str(v).strip()
    paper = str(meta.get("paper") or DEFAULTS["paper"]).strip()
    for name in PAPER_NAMES:
        if paper.lower() == name.lower():
            paper = name
            break
    else:
        paper = DEFAULTS["paper"]
    out["paper"] = paper
    out["margin"] = _number(meta.get("margin"), DEFAULTS["margin"], 0, 60)
    out["font"] = _number(meta.get("font"), DEFAULTS["font"], 6, 30)
    d = str(meta.get("dir") or DEFAULTS["dir"]).strip().lower()
    out["dir"] = d if d in ("auto", "rtl", "ltr") else "auto"
    return out


def _page_size(name):
    from PyQt5.QtGui import QPageSize
    return QPageSize({"A4": QPageSize.A4, "A5": QPageSize.A5,
                      "Letter": QPageSize.Letter,
                      "Legal": QPageSize.Legal}.get(name, QPageSize.A4))


def document(source, setup=None):
    """The source as a laid-out document, with the page setup applied."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont, QTextDocument
    setup = setup or setup_from_frontmatter({})
    d = QTextDocument()
    f = QFont()
    f.setPointSizeF(float(setup["font"]))
    d.setDefaultFont(f)
    d.setMarkdown(source)
    d.setIndentWidth(16)
    # ink on paper, whatever colour the app is wearing: the page view draws this
    # document onto a white sheet and the PDF prints it. A stylesheet is not
    # enough here - inside the app the document takes its text colour from the
    # app palette, so the page came out pale grey on white. The colour is set on
    # the text itself instead.
    from PyQt5.QtGui import QColor, QTextCharFormat, QTextCursor
    cur = QTextCursor(d)
    cur.select(QTextCursor.Document)
    ink = QTextCharFormat()
    ink.setForeground(QColor("#111111"))
    cur.mergeCharFormat(ink)
    if setup["dir"] == "rtl":
        source = _isolate_latin(source)
        d.setMarkdown(source)
        d.setDefaultTextOption(_rtl_option())
        _code_left_to_right(d, source)
    elif setup["dir"] == "ltr":
        d.setDefaultTextOption(_ltr_option())
    return d


_LATIN_RUN = re.compile(r"[A-Za-z0-9/][A-Za-z0-9_./:@%?&=+#~\\-]*")


def _isolate_latin(source):
    """Every Latin run in a PARAGRAPH on a right-to-left page is isolated.

    Row 392: a path inside an Arabic sentence was split on the page - "/srv/shop/app.py"
    put its first slash against the neighbouring Arabic word, so the path read as two
    things. Each run gets its own direction island (U+2066 ... U+2069), the same rule the
    master report uses for its own lines.

    Headings and code fences are left alone: a heading is a bilingual pair the generator
    builds ("2. Edit file `path` / تعديل ملف `path`"), and isolating its runs one by one
    pulled the step number out of place; the generator isolates each half itself.
    """
    out = []
    inside = False
    for line in (source or "").split("\n"):
        st = line.lstrip()
        if st.startswith("```"):
            inside = not inside
            out.append(line)
            continue
        if inside or not st or st.startswith("#"):
            out.append(line)
            continue

        def _wrap(m):
            run = m.group(0)
            if not re.search(r"[A-Za-z0-9]", run):     # a lone "/" between Arabic words
                return run
            return "\u2066" + run + "\u2069"

        # a bilingual line is "english / عربي": split only where the right side starts with
        # Arabic, so a stats pair like "+2 / -1" is not mistaken for the pair separator (that
        # split is what broke the line the first time this was tried). Inside each half every
        # Latin run keeps its own island, so a path stays one piece.
        _m = re.search(r" / (?=[\u0600-\u06ff])", line)
        if _m:
            left, right = line[:_m.start()], line[_m.end():]
            def _half(t):
                t = t.strip()
                # an English half is one island: isolating it word by word is what let the
                # words find their own places and read backwards ("changed line one")
                if re.search(r"[\u0600-\u06ff]", t):
                    return "\u2066" + _LATIN_RUN.sub(_wrap, t) + "\u2069"
                return "\u2066" + t + "\u2069"
            out.append(_half(left) + " / " + _half(right))
            continue
        out.append(_LATIN_RUN.sub(_wrap, line))
    return "\n".join(out)


def _code_left_to_right(d, source):
    """Code reads left to right even on a right-to-left page.

    Row 392: the first runbook PDF drew its diff right-aligned, so the markers moved to the
    end of the line ("a/app.py ---", "print(2)+") - a diff whose sign is on the wrong side is
    a different diff. Qt's Markdown importer gives a code block no marker of its own (same
    font family, same block format as the paragraphs), so the code lines are taken from the
    source itself: the lines between ``` fences, matched in order against the document's
    blocks. Only those blocks are turned around; the page keeps its RTL paragraphs.
    """
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QTextCharFormat, QTextCursor
    code = []
    inside = False
    for line in (source or "").splitlines():
        if line.strip().startswith("```"):
            inside = not inside
            continue
        if inside:
            code.append(line)
    if not code:
        return
    i = 0
    b = d.begin()
    while b.isValid() and i < len(code):
        if b.text() == code[i]:
            cur = QTextCursor(b)
            bf = b.blockFormat()
            bf.setLayoutDirection(Qt.LeftToRight)
            cur.setBlockFormat(bf)
            # the run's own direction is what decides where a leading '-' or '+' lands
            cf = QTextCharFormat()
            cf.setLayoutDirection(Qt.LeftToRight)
            cur.select(QTextCursor.BlockUnderCursor)
            cur.mergeCharFormat(cf)
            i += 1
        b = b.next()


def _rtl_option():
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QTextOption
    o = QTextOption()
    o.setTextDirection(Qt.RightToLeft)
    return o


def _ltr_option():
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QTextOption
    o = QTextOption()
    o.setTextDirection(Qt.LeftToRight)
    return o


def export_pdf(source, dest, setup=None):
    """Render `source` to a PDF at `dest` and return what was used to draw it."""
    from PyQt5.QtPrintSupport import QPrinter
    setup = setup or setup_from_frontmatter({})
    d = document(source, setup)
    pr = QPrinter(QPrinter.HighResolution)
    pr.setOutputFormat(QPrinter.PdfFormat)
    pr.setOutputFileName(dest)
    pr.setPageSize(_page_size(setup["paper"]))
    pr.setResolution(72)
    m = float(setup["margin"])
    pr.setPageMargins(m, max(m - 2, 0), m, m + 6, QPrinter.Millimeter)
    d.print_(pr)
    return {"path": dest, "paper": setup["paper"], "margin": m,
            "font": setup["font"], "dir": setup["dir"],
            "bytes": os.path.getsize(dest) if os.path.exists(dest) else 0}


# -- bringing an existing PDF in as source ----------------------------------

PDFTOTEXT = "pdftotext"

KEPT = ("text in reading order",
        "paragraph breaks",
        "page breaks (marked with a horizontal rule)")

DROPPED = ("columns and tables become running text",
           "fonts, sizes and colours",
           "images and drawings",
           "exact spacing and positions",
           "links, form fields and signatures")


def importer_available():
    """Whether this machine has the tool the import reads a PDF with."""
    return bool(shutil.which(PDFTOTEXT))


def import_pdf(pdf_path, title=None, layout=True):
    """Read a PDF into source text.

    Returns (markdown, report). The report says what was kept and what was not,
    so nobody is told a PDF came back as the document it was laid out as.
    """
    report = {"available": importer_available(), "pages": 0, "chars": 0,
              "kept": list(KEPT), "dropped": list(DROPPED), "source": pdf_path}
    if not report["available"]:
        report["reason"] = T("the PDF reader (pdftotext) is not installed on this machine | "
                             "قارئ PDF (pdftotext) غير مثبّت على هذا الجهاز")
        return "", report
    cmd = [PDFTOTEXT, "-enc", "UTF-8"]
    if layout:
        cmd.append("-layout")
    cmd += [pdf_path, "-"]
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        report["reason"] = T("could not read the PDF: %s | تعذّرت قراءة ملف PDF: %s" % (e, e))
        report["available"] = False
        return "", report
    if out.returncode != 0:
        report["reason"] = T("the PDF reader refused this file: %s | قارئ PDF رفض الملف: %s"
                             % (out.stderr.decode("utf-8", "replace").strip(),
                                out.stderr.decode("utf-8", "replace").strip()))
        report["available"] = False
        return "", report
    raw = out.stdout.decode("utf-8", "replace")
    pages = [p for p in raw.split("\f")]
    if pages and not pages[-1].strip():
        pages.pop()
    report["pages"] = len(pages)
    stem = title or os.path.splitext(os.path.basename(pdf_path))[0]
    body = []
    for i, page in enumerate(pages):
        if i:
            body.append("\n---\n")
        body.append(_tidy(page))
    text = "\n".join(body).strip()
    report["chars"] = len(text)
    head = ["---",
            "title: %s" % stem,
            "author: ",
            "paper: A4",
            "margin: 20",
            "font: 11",
            "dir: auto",
            "imported_from: %s" % os.path.basename(pdf_path),
            "---", "",
            "# %s" % stem, ""]
    return "\n".join(head) + text + "\n", report


def _tidy(page):
    """Text out of a PDF arrives with hard line ends and runs of blank lines."""
    lines = [ln.rstrip() for ln in page.replace("\r\n", "\n").split("\n")]
    out, blank = [], 0
    for ln in lines:
        if not ln.strip():
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        out.append(ln)
    return "\n".join(out).strip()
