"""Row 232: the C# adapter against a real `dotnet run`, in Z Code's own terminal.

DEBUG_CMD has six entries. Five are proven against a live debugger (pdb, node
inspect, gdb, dlv, bash -x). The sixth is `.cs` -> `dotnet run`, and the only
thing that kept it unproven was that dotnet was not installed. It is installed
now (SDK 8.0.428 under ~/.dotnet), so the adapter is driven for real: a console
project prints a value it computed in a loop, and the terminal has to show that
value. SKIP is not a pass here - if dotnet is missing this test fails.

Usage: QT_QPA_PLATFORM=offscreen python3 test/smoke_232_dotnet_cs.py
"""
import os, shutil, sys, tempfile, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
DOTNET = os.path.join(os.path.expanduser("~"), ".dotnet")
if os.path.isdir(DOTNET):
    os.environ["DOTNET_ROOT"] = DOTNET
    os.environ["PATH"] = DOTNET + os.pathsep + os.environ.get("PATH", "")
os.environ.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
os.environ.setdefault("DOTNET_NOLOGO", "1")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode.mainwindow import DEBUG_CMD  # noqa: E402
from zcode.terminal import PtyTerminal  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def wait_for(t, needle, seconds=120):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.2)
        if needle in t.view.toPlainText():
            return t.view.toPlainText()
    return t.view.toPlainText()


tmp = tempfile.mkdtemp(prefix="cs232-")
proj = os.path.join(tmp, "app")
os.makedirs(proj)
with open(os.path.join(proj, "app.csproj"), "w", encoding="utf-8") as f:
    f.write('<Project Sdk="Microsoft.NET.Sdk">\n'
            '  <PropertyGroup>\n'
            '    <OutputType>Exe</OutputType>\n'
            '    <TargetFramework>net8.0</TargetFramework>\n'
            '    <Nullable>disable</Nullable>\n'
            '  </PropertyGroup>\n'
            '</Project>\n')
with open(os.path.join(proj, "Program.cs"), "w", encoding="utf-8") as f:
    f.write('int total = 0;\n'
            'for (int i = 1; i <= 3; i++) { total += i; }\n'
            'System.Console.WriteLine("total=" + total);\n')
try:
    check("the app's own table gives C# a real dotnet run",
          DEBUG_CMD.get(".cs", "").strip() == "dotnet run", DEBUG_CMD.get(".cs", ""))

    t = PtyTerminal(proj)
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.8)
    app.processEvents()

    t.write((DEBUG_CMD[".cs"] + "\n").encode())
    txt = wait_for(t, "total=6")
    flat = " ".join(txt.split())
    check("dotnet run built the project and it printed its own answer", "total=6" in flat, flat[-400:])

    t.write(b"echo back\n")
    txt = wait_for(t, "back", 20)
    check("the terminal is a shell again afterwards", "back" in txt, txt[-200:])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
