"""3.15.0: syntax highlighting must be RICH per language in every theme -
count distinct token colors actually used on sample files; each must be >=
the per-language minimum, on top of smoke_316's WCAG contrast audit."""
import sys
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.editor import CodeEditor  # noqa: E402
from zcode.theme import THEMES  # noqa: E402

SAMPLES = {
    "python": ('import sys\n\n\n# greet\ndef main(name: str) -> int:\n'
               '    msg = f"hi {name}"  # note\n    for i in range(3):\n'
               '        print(msg, i, None, True)\n    return 42 if name else -1\n', 6),
    "yaml": ('# app config\nservices:\n  web:\n    image: nginx:latest\n'
             '    ports:\n      - "8080:80"\n    replicas: 3\n    enabled: true\n'
             '    env: &env\n      KEY: value\n', 5),
    "bash": ('#!/bin/bash\n# deploy\nNAME="z code"\nCOUNT=3\necho "$NAME" | grep -i z\n'
             'if [ $COUNT -gt 1 ]; then\n  tar -czf out.tgz `ls`\nfi\n', 5),
    "json": ('{\n  "name": "zcode",\n  "version": 3.15,\n  "stable": true,\n'
             '  "authors": ["zeyad"],\n  "meta": null\n}', 4),
    "markdown": ('# Title\n\n**Bold** and *italic* with `code`.\n\n- one\n- two\n\n'
                 '> quote\n\n[a link](https://x.y)\n\n```py\nprint(1)\n```\n', 6),
    "sql": ("-- report\nSELECT u.name, COUNT(*) AS n FROM users u\n"
            "WHERE u.age > 18 AND u.city = 'Giza'\nGROUP BY u.name ORDER BY n;\n", 5),
    "html": ("<html>\n<!-- page -->\n<body>\n  <p class=\"intro\" id=\"x\">hi 42</p>\n"
             "  <script>let n = 1; // js\n</script>\n</body>\n</html>\n", 5),
    "css": ("/* theme */\na.btn:hover { color: #fff; margin: 10px; }\n"
            "#main { font-size: 14px; content: \"x\"; }\n@media print { a { color: black; } }\n", 6),
    "js": ("// app\nimport x from \"y\";\nconst re = /ab+c/gi;\nclass App {\n"
           "  run(n = 42) { return `v${n}`; }\n}\nconsole.log(new App().run());\n", 5),
}

fails = []
for theme in THEMES:
    for lang, (sample, minimum) in SAMPLES.items():
        ed = CodeEditor()
        ed.lang = lang
        ed.apply_mode(theme)
        ed.setText(sample)
        ed.SendScintilla(ed.SCI_COLOURISE, 0, -1)  # force styling offscreen
        lex = ed.lexer()
        colors = set()
        data = sample.encode("utf-8")
        for pos in range(0, len(data)):
            style = ed.SendScintilla(ed.SCI_GETSTYLEAT, pos)
            colors.add(lex.color(style).name())
        n = len(colors)
        ok = n >= minimum
        print(("ok  " if ok else "FAIL") + " - %-14s %-8s %d distinct token colors (min %d)"
              % (theme, lang, n, minimum))
        if not ok:
            fails.append((theme, lang, n))
        ed.deleteLater()

print("FAILS: " + (str(fails) if fails else "none"))
sys.exit(1 if fails else 0)
