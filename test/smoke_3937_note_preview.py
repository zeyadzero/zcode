"""Row 39: a note drawn as a page, with the notes and images it embeds."""
import os, re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import notepreview  # noqa: E402
from zcode.mdvault import Vault  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="note-preview-")
try:
    v = Vault(root)
    v.write("plan.md", "---\ntitle: الخطة\n---\n# الخطة\n\n- بند أول\n- بند تاني\n\n**مهم** و`كود`\n\n"
                       "```\nprint(1)\n```\n\n> اقتباس\n")
    v.write("other.md", "# الملاحظة التانية\n\nنص جوه التانية\n")
    v.write("host.md", "# المضيفة\n\n![[other]]\n\nوبعدها كلام\n")
    v.write("loop-a.md", "# أ\n\n![[loop-b]]\n")
    v.write("loop-b.md", "# ب\n\n![[loop-a]]\n")
    v.write("lost.md", "# فيها إمبيد ضايع\n\n![[مش موجودة]]\n")
    open(os.path.join(root, "shot.png"), "wb").write(b"\x89PNG\r\n\x1a\n")
    v.write("pic.md", "# صورة\n\n![[shot.png]]\n\n![](shot.png)\n")
    v.write("noimg.md", "# صورة ضايعة\n\n![[lost.png]]\n")

    body = notepreview.render(v, "plan.md")
    check("a heading becomes a heading", re.search(r"<h1[^>]*>الخطة</h1>", body) is not None, body[:80])
    items = body.count("<li>") + len(re.findall(r'<p class="li"', body))
    check("a list becomes a list", items == 2 and ("<ul>" in body or 'class="li"' in body), body[:200])
    check("bold and inline code survive", "<b>مهم</b>" in body and "<code>كود</code>" in body, body[:300])
    check("a fence becomes a code block", "<pre><code>print(1)</code></pre>" in body, body[:400])
    check("a quote becomes a quote", re.search(r"<blockquote[^>]*>اقتباس</blockquote>", body) is not None, body[-200:])
    check("the frontmatter is not drawn", "title: الخطة" not in body, body[:60])

    host = notepreview.render(v, "host.md")
    check("an embed draws the note it names", "نص جوه التانية" in host, host[:300])
    check("and it is boxed with the name it was asked for", 'class="embed"' in host and "other" in host, host[:200])
    check("the text after the embed is still there", "وبعدها كلام" in host, host[-120:])

    loop = notepreview.render(v, "loop-a.md")
    check("a loop stops instead of recursing", loop.count("<h1>") <= 2, str(loop.count("<h1>")))
    check("and says the note is already above", "معروضة فوق" in loop or "already shown above" in loop, loop[:400])

    lost = notepreview.render(v, "lost.md")
    check("a missing note is a visible box, not a blank",
          "مش موجودة" in lost and 'class="embed missing"' in lost, lost[:300])

    pic = notepreview.render(v, "pic.md")
    check("an embedded image points at the real file",
          pic.count("<img") == 2 and "file://" in pic and "shot.png" in pic, pic[:400])
    noimg = notepreview.render(v, "noimg.md")
    check("a missing image says so",
          "الصورة مش موجودة" in noimg or "image not found" in noimg, noimg[:300])

    check("the stylesheet carries the theme colours",
          "#1e1e1e" in notepreview.stylesheet(True) and "#ffffff" in notepreview.stylesheet(False))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
