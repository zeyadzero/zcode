"""Row 223 (R37g): a Markdown file from anywhere becomes a page of the library.

The title comes from the file's own frontmatter, else its first `# heading`,
else its file name. A heading used as the title is dropped from the body so the
page does not say its name twice. An import never lands on top of an existing
page. Driven through the real VaultPage, with the page opened after the import."""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zc_3994_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont, QTextLayout, QTextOption
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
from zcode.i18n import install_guards, fill, q; install_guards()

def visual_x(text, idx, rtl):
    """Where the character at `idx` really lands on screen, laid out the way the
    widget would lay it out."""
    lay = QTextLayout(text, QFont("DejaVu Sans", 12))
    o = QTextOption()
    o.setTextDirection(Qt.RightToLeft if rtl else Qt.LeftToRight)
    o.setWrapMode(QTextOption.NoWrap)
    lay.setTextOption(o)
    lay.beginLayout(); ln = lay.createLine(); ln.setLineWidth(4000); lay.endLayout()
    x = ln.cursorToX(idx)
    return x[0] if isinstance(x, tuple) else x
from zcode.vaultui import VaultPage
from zcode.mdvault import Vault
from zcode import pages

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

def put(d, name, text):
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return p

src_dir = tempfile.mkdtemp(prefix="md_src_")
root = tempfile.mkdtemp(prefix="vault3994_")
v = Vault(root)

# --- the two helpers on their own
head, body = pages.split_frontmatter("---\ntitle: X\nparent: p.md\n---\n\nنص\n")
chk("frontmatter is separated from the body", (head, body.strip()) == ("title: X\nparent: p.md", "نص"), (head, body))
chk("a file with no frontmatter is all body", pages.split_frontmatter("# T\nbody\n") == ("", "# T\nbody\n"))
chk("a value is read off the frontmatter", pages.frontmatter_value("title: X\nparent: p.md", "title") == "X")

# --- a file that names itself in its frontmatter
a = put(src_dir, "with-front.md", "---\ntitle: خطة الأسبوع\n---\n\n- أول\n- تاني\n")
rel_a = pages.import_markdown(v, a)
chk("the frontmatter title becomes the page title", rel_a == "خطة الأسبوع.md", rel_a)
txt_a = v.read(rel_a)
chk("the body is kept as it stands", "- أول\n- تاني" in txt_a, txt_a)
chk("the page carries the vault's own frontmatter", txt_a.startswith("---\ntitle: خطة الأسبوع\n"), txt_a[:40])
chk("and the source file's frontmatter is not copied twice", txt_a.count("title:") == 1, txt_a.count("title:"))

# --- a file whose first line is a heading
b = put(src_dir, "plain-name.md", "# عنوان من الهيدر\n\nفقرة\n")
rel_b = pages.import_markdown(v, b)
chk("the first heading becomes the title", rel_b == "عنوان من الهيدر.md", rel_b)
txt_b = v.read(rel_b)
chk("and that heading is not repeated in the body", "# عنوان من الهيدر" not in txt_b.split("---", 2)[2], txt_b)
chk("the body under it is kept", "فقرة" in txt_b, txt_b)

# --- a file with nothing to name it
c = put(src_dir, "ملاحظات-سريعة.md", "سطر واحد\n")
rel_c = pages.import_markdown(v, c)
chk("a file with no title uses its file name", rel_c == "ملاحظات-سريعة.md", rel_c)
chk("and its text is the body", "سطر واحد" in v.read(rel_c), v.read(rel_c))

# --- the same title twice never lands on top of the first
rel_a2 = pages.import_markdown(v, a)
chk("a second import of the same title gets a number", rel_a2 == "خطة الأسبوع-2.md", rel_a2)
chk("and the first page is untouched", v.read(rel_a).count("- أول") == 1, v.read(rel_a).count("- أول"))

# --- an empty file is still a page
d = put(src_dir, "فاضي.md", "")
rel_d = pages.import_markdown(v, d)
chk("an empty file still makes a page", rel_d == "فاضي.md", rel_d)
chk("with the page's own heading as its body", "# فاضي" in v.read(rel_d), v.read(rel_d))

# --- CRLF from a Windows editor
e = put(src_dir, "crlf.md", "---\r\ntitle: ويندوز\r\n---\r\n\r\nسطر\r\n")
rel_e = pages.import_markdown(v, e)
chk("a CRLF file imports with its title", rel_e == "ويندوز.md", rel_e)
chk("and no stray carriage return lands in the page", "\r" not in v.read(rel_e), repr(v.read(rel_e)[:40]))

# --- through the real page, which opens what it imported
p = VaultPage(root=root); p.resize(1000, 640); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); time.sleep(0.3)
p.refresh(); app.processEvents()
f = put(src_dir, "من-القرص.md", "# صفحة مستوردة\n\nالجملة اللي جوه الملف.\n")
rel = p.import_markdown_file(f)
app.processEvents(); time.sleep(0.2)
chk("the page imports through the panel", rel == "صفحة مستوردة.md", rel)
chk("and the panel opens it", p.current == rel, p.current)
chk("the editor shows the imported text", "الجملة اللي جوه الملف." in p.editor.toPlainText(), p.editor.toPlainText()[:80])
chk("the status line says what was imported",
    ("imported" in p.status.text()) or ("استوردت" in p.status.text()), p.status.text())
# --- the order of the names, measured, not just the words being there
st = p.status.text()
ia, ib = st.index("من-القرص"), st.index("صفحة مستوردة")
for rtl in (False, True):
    xa, xb = visual_x(st, ia, rtl), visual_x(st, ib, rtl)
    chk("the file name really sits before the page name (dir=%s)" % ("RTL" if rtl else "LTR"),
        xa < xb, "x(file)=%.1f x(page)=%.1f" % (xa, xb))
chk("a dynamic value is held in its own embedding", q("x")[0] == "\u202a" and q("x")[-1] == "\u202c", repr(q("x")))
chk("fill picks one language before the values go in",
    " | " not in fill("imported %s as %s | استوردت %s كصفحة %s", "أ.md", "ب.md"),
    fill("imported %s as %s | استوردت %s كصفحة %s", "أ.md", "ب.md"))
chk("the status line is in one language, not both",
    " | " not in p.status.text(), p.status.text())
chk("the library lists the new page", os.path.exists(os.path.join(root, rel)), rel)
p.grab().save("/downloads/reports/r223-md-import.png")

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
