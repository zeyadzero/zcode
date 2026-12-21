"""Row 523: a fenced block is coloured by the language its fence names, and nothing is guessed."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import notepreview, syntax

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def has(html, cls, word):
    """A token is coloured when its span carries that class and the word is inside it."""
    return re.search(r'<span class="%s"[^>]*>%s</span>' % (cls, re.escape(word)), html) is not None


def block(lang, body):
    fence = "```" + lang
    return notepreview.render(None, "x.md", text=fence + "\n" + body + "\n```\n")


py = block("python", "def read(p):\n    # comment\n    return open(p).read()")
check("a python fence carries its language on the element", 'class="language-python"' in py)
check("python keywords are coloured", has(py, "k", "def") and has(py, "k", "return"))
check("a python comment is coloured", has(py, "c", "# comment"))
check("a called name is coloured as a call", has(py, "f", "read"))

js = block("js", "// note\nconst x = 'a';\nfunction go() {}")
check("a js fence is coloured as javascript", has(js, "c", "// note"), js[:80])
check("a js string is coloured", has(js, "s", "'a'"))
check("a js reserved word is coloured", has(js, "k", "const"))

sql = block("sql", "select id from users where id = 3")
check("sql words are coloured", has(sql, "k", "select") and has(sql, "k", "from"))
check("a number in sql is coloured", has(sql, "n", "3"))

plain = block("", "def read(p):\n    return p")
check("a fence with no language stays plain", "<span" not in plain, plain[:60])
unknown = block("brainfuck", "+++[>+<-]")
check("an unknown language is not guessed at", "<span" not in unknown, unknown[:60])

esc = block("python", "x = '<b>' + \"</code>\"")
check("code is escaped, never markup", "&lt;b&gt;" in esc and "<b>" not in esc)
check("a closing tag inside code cannot end the block", esc.count("</code>") == 1)

ar = block("python", "s = 'الملف اتقرا'")
check("Arabic inside a code string survives", "الملف اتقرا" in ar)

body = "def read(p):\n    # c\n    return 12"
coloured = block("python", body)
stripped = re.sub(r"<[^>]+>", "", re.search(r"<pre><code[^>]*>(.*)</code></pre>", coloured, re.S).group(1))
import html as _html
check("colouring never changes the text", _html.unescape(stripped) == body, repr(_html.unescape(stripped)))

sheet = notepreview.stylesheet(True)
check("the stylesheet carries the token colours",
      all(("." + c) in sheet for c in ("k", "s", "c", "n", "f")), sheet[-80:])
check("the light theme has its own colours", syntax.css(False) != syntax.css(True))
check("an alias is understood", syntax.language("py3") == "python" and syntax.language("yml") == "yaml")


# the colour has to be visible, not only present in the markup: the same block is rendered twice,
# once with its language and once without, and the two images must differ inside the block
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QTextBrowser
_app = QApplication.instance() or QApplication([])


def pixels(lang):
    br = QTextBrowser()
    br.resize(640, 200)
    br.setHtml(notepreview.render(None, "x.md",
                                  text="```" + lang + "\ndef read(p):\n    # comment\n    return open(p).read()\n```\n"))
    br.show()
    for _ in range(8):
        _app.processEvents()
    return br.viewport().grab().toImage()


def changed(a, b):
    n = 0
    for y in range(min(a.height(), b.height())):
        for x in range(min(a.width(), b.width())):
            if a.pixel(x, y) != b.pixel(x, y):
                n += 1
    return n


for lang in ("python", "sql"):
    plain_img = pixels("")
    col_img = pixels(lang)
    px = changed(plain_img, col_img)
    check("the colour is visible on screen for %s" % lang, px > 500, "changed_px %d" % px)

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
