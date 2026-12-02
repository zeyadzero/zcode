import os, sys, json, tempfile, stat, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import packagespanel as P
fails = []
def check(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)

check("pip list parse", P.parse_pip_list('[{"name":"a","version":"1"}]') == [("a","1","")])
check("pip bad json", P.parse_pip_list("oops") == [])
check("pip outdated", P.parse_pip_outdated('[{"name":"A","latest_version":"2"}]') == {"a":"2"})
check("npm list", P.parse_npm_list('{"dependencies":{"b":{"version":"2"},"a":{"version":"1"}}}')[0][0] == "a")
check("npm outdated", P.parse_npm_outdated('{"x":{"latest":"9"}}') == {"x":"9"})
ct = '[package]\nname="z"\n[dependencies]\nserde = "1.0"\ntokio = { version = "1.2", features=["full"] }\n[dev-dependencies]\nrand = "0.8" # c\n'
check("cargo parse", P.parse_cargo_toml(ct) == [("serde","1.0",""),("tokio","1.2",""),("rand","0.8","")])
check("go list", P.parse_go_list("example.com/m\ngithub.com/x/y v1.2.3\n") == [("github.com/x/y","v1.2.3","")])
check("go outdated", P.parse_go_outdated("github.com/x/y v1.0.0 [v1.1.0]\n") == {"github.com/x/y":"v1.1.0"})
check("spec validation", P.valid_spec("requests==2.0") and not P.valid_spec("-e x") and not P.valid_spec("a b") and not P.valid_spec(""))

tmp = tempfile.mkdtemp()
for f, eco in (("requirements.txt","pip"),("package.json","npm"),("Cargo.toml","cargo"),("go.mod","go")):
    d = os.path.join(tmp, eco); os.makedirs(d); open(os.path.join(d, f), "w").write("x")
    check("detect " + eco, eco in P.detect_ecosystems(d))
vd = os.path.join(tmp, "v"); os.makedirs(os.path.join(vd, ".venv", "bin"))
vp = os.path.join(vd, ".venv", "bin", "python"); open(vp, "w").write("#!/bin/sh\n"); os.chmod(vp, 0o755)
check("venv found", P.find_venv_python(vd) == vp)
prog, a = P.install_cmd("pip", vd, "requests")
check("venv install has no --user", prog == vp and "--user" not in a)
prog, a = P.install_cmd("pip", tmp, "requests")
check("system install uses --user", "--user" in a)
check("cmds", P.install_cmd("npm", tmp, "x") == ("npm", ["install","x"]) and
      P.upgrade_cmd("go", tmp, "m") == ("go", ["get","m@latest"]) and
      P.uninstall_cmd("cargo", tmp, "m") == ("cargo", ["remove","m"]))

# panel with stub npm on PATH, real event loop
stub = os.path.join(tmp, "bin"); os.makedirs(stub)
open(os.path.join(stub, "npm"), "w").write('#!/bin/sh\nif [ "$1" = ls ]; then echo \'{"dependencies":{"lodash":{"version":"4.0.0"}}}\'; elif [ "$1" = outdated ]; then echo \'{"lodash":{"latest":"4.17.21"}}\'; exit 1; else echo "stub $@"; fi\n')
os.chmod(os.path.join(stub, "npm"), 0o755)
os.environ["PATH"] = stub + ":" + os.environ["PATH"]
proj = os.path.join(tmp, "npm")
panel = P.PackagesPanel(lambda: proj); panel.show()
def wait(cond, ms=8000):
    import time
    t = time.time()
    while time.time() - t < ms/1000 and not cond():
        app.processEvents(); time.sleep(0.01)
    return cond()
panel.set_project(proj)
check("eco auto npm", panel.eco.currentText() == "npm")
check("npm rows loaded (async)", wait(lambda: panel.tree.topLevelItemCount() == 1))
panel.check_outdated()
check("outdated shown", wait(lambda: panel.tree.topLevelItemCount() == 1 and panel.tree.topLevelItem(0).text(2) == "4.17.21"))
check("buttons enabled again", wait(lambda: panel.install_btn.isEnabled()))
panel.tree.topLevelItem(0).setSelected(True)
panel.upgrade()
check("busy disables buttons", not panel.install_btn.isEnabled() or panel.proc is None)
check("live output", wait(lambda: "stub install lodash@latest" in panel.out.toPlainText()))
check("exit line", wait(lambda: "[exit 0]" in panel.out.toPlainText()))
# missing tool is honest
panel.eco.setCurrentText("cargo"); wait(lambda: panel.proc is None); app.processEvents()
print("STATUS:", panel.status.text()); check("cargo missing message", "not installed" in panel.status.text() or "Cargo.toml" in panel.status.text())
# real pip list, real go list
real = tempfile.mkdtemp()
panel2 = P.PackagesPanel(lambda: real); panel2.eco.setCurrentText("pip"); panel2.refresh()
check("REAL pip list", wait(lambda: panel2.tree.topLevelItemCount() > 0, 20000))
if shutil.which("go"):
    open(os.path.join(real, "go.mod"), "w").write("module ex.com/m\n\ngo 1.20\n")
    panel2.eco.setCurrentText("go"); wait(lambda: panel2.proc is None)
    check("REAL go list runs", wait(lambda: "package" in panel2.status.text()))
print("FAILS:", fails or "none")
sys.stdout.flush(); os._exit(1 if fails else 0)
