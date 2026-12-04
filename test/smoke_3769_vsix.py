"""smoke_3769: .vsix import (package built here from a real public theme json + a manifest that also declares
code, commands and a webview-style contribution). Proves: theme imported for real, the rest listed NOT SUPPORTED,
nothing executed, path-escape refused, remove cleans up."""
import os, sys, json, zipfile, tempfile, faulthandler
faulthandler.dump_traceback_later(60, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_"); os.environ["HOME"] = HOME; os.environ["XDG_CONFIG_HOME"] = HOME + "/.config"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
from zcode import vsix, themeimport as TI, theme as TH
real = "/tmp/real_theme2.json"
if not os.path.exists(real):
    print("SKIP no real theme file"); sys.exit(0)
pkg = os.path.join(HOME, "demo.vsix")
man = {"name": "demo-ext", "publisher": "someone", "displayName": "Demo Ext", "version": "1.2.3", "main": "./extension.js",
       "contributes": {"themes": [{"label": "Demo Night", "uiTheme": "vs-dark", "path": "./themes/n.json"}],
                       "snippets": [{"language": "python", "path": "./snippets/p.json"}],
                       "grammars": [{"language": "demo", "scopeName": "source.demo", "path": "./syntaxes/d.tmLanguage.json"}],
                       "commands": [{"command": "demo.run", "title": "Run"}], "views": {"explorer": [{"id": "x"}]},
                       "iconThemes": [{"id": "i", "path": "./i.json"}]}}
marker = os.path.join(HOME, "EXECUTED")
with zipfile.ZipFile(pkg, "w") as z:
    z.writestr("extension/package.json", json.dumps(man))
    z.write(real, "extension/themes/n.json")
    z.writestr("extension/snippets/p.json", '{"p": {"prefix": "pp", "body": "print($1)"}}')
    z.writestr("extension/syntaxes/d.tmLanguage.json", '{"scopeName":"source.demo","patterns":[]}')
    z.writestr("extension/extension.js", "require('fs').writeFileSync(%r,'x')" % marker)
use, no = vsix.analyse(man)
chk(any("colour theme" in u for u in use) and any("extension code" in n for n in no), "analyse lists usable and unsupported parts")
r = vsix.install(pkg)
chk(r["id"] == "someone.demo-ext" and r["imported_themes"] == ["Solarized (dark)"], "theme inside the package imported: %s" % r["imported_themes"])
chk(r["imported_themes"][0] in TH.THEMES and TH.is_dark(r["imported_themes"][0]), "theme usable, dark from uiTheme/background")
rep = "\n".join(r["report"])
chk("NOT SUPPORTED: extension code" in rep and "commands" in rep and "side-bar views" in rep and "icon themes" in rep, "report lists what cannot work, per part")
chk(not os.path.exists(marker), "extension.js was NOT executed")
chk(len(r["snippets"]) == 1 and os.path.exists(r["snippets"][0][1]) and len(r["grammars"]) == 1, "snippets and grammar files kept for their stage")
chk([e[0] for e in vsix.installed()] == ["someone.demo-ext"], "installed list shows it")
evil = os.path.join(HOME, "evil.vsix")
with zipfile.ZipFile(evil, "w") as z:
    z.writestr("extension/package.json", json.dumps({"name": "evil", "contributes": {"snippets": [{"language": "x", "path": "../../../../../../tmp/zc_evil.json"}]}}))
    z.writestr("tmp/zc_evil.json", "{}")
e = vsix.install(evil)
chk(not os.path.exists("/tmp/zc_evil.json") and any("skipped" in l for l in e["report"]), "path escape refused")
try:
    bad_zip = os.path.join(HOME, "no.vsix")
    with zipfile.ZipFile(bad_zip, "w") as z: z.writestr("readme.txt", "x")
    vsix.install(bad_zip); chk(False, "non-extension zip refused")
except ValueError as ex:
    chk("not a VS Code extension" in str(ex), "non-extension zip gives a readable reason")
vsix.remove("someone.demo-ext")
chk(r["imported_themes"][0] not in TH.THEMES and not vsix.installed() or [x[0] for x in vsix.installed()] == ["evil"], "remove deletes folder and its imported themes")
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
