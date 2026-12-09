import sys, os, time, glob
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

SAMPLE = '''#!/bin/bash
# deploy script | سكريبت نشر
for svc in api worker web; do
    if docker ps | grep -q "$svc"; then
        echo "restarting $svc..."
        docker restart "$svc" && echo "done ✓"
    fi
done
'''

def shot(name):
    app.processEvents()
    scr = QGuiApplication.primaryScreen()
    pm = scr.grabWindow(w.winId())
    pm.save(f"test/shots/{name}.png")
    print("shot:", name)

w = MainWindow(); w.resize(1350, 850); w.show()
ed = w.new_tab("/tmp/zcode-demo/deploy.sh", content=SAMPLE)
os.makedirs("/tmp/zcode-demo", exist_ok=True)
ed.file_path = "/tmp/zcode-demo/deploy.sh"
w._update_tab_title(ed); w._update_crumbs(ed)
app.processEvents(); time.sleep(0.3)

# theme gallery
for i, theme in enumerate(["Z Dark", "Dracula", "Monokai", "Z Light", "High Contrast"]):
    w.apply_theme(theme)
    app.processEvents(); time.sleep(0.25)
    shot(f"30-theme-{theme.lower().replace(' ', '-')}")
w.apply_theme("Z Dark")

# terminal tabs with lively prompt
w.terminal.new_tab()
w.terminal.run_command("echo '⚡ Z Code terminal جاهز' && ls /tmp | head -3")
time.sleep(0.9); app.processEvents()
shot("31-terminal-tabs")

# command palette
from zcode.palette import CommandPalette
pal = CommandPalette(w, [
    ("Run current file | تشغيل", "F5", lambda: None),
    ("Quick Open | فتح سريع", "Ctrl+P", lambda: None),
    ("Toggle Terminal | الطرفية", "Ctrl+`", lambda: None),
    ("Next Theme | الثيم التالي", "Ctrl+Shift+T", lambda: None),
])
app.processEvents(); time.sleep(0.3)
scr = QGuiApplication.primaryScreen()
scr.grabWindow(w.winId()).save("test/shots/32-command-palette.png")
print("shot: 32-command-palette")
pal.reject()

# split editor
w.split_editor(); app.processEvents(); time.sleep(0.3)
shot("33-split-editor")
w.unsplit_editor()

# search panel
w.search_panel.query.setText("docker")
w.show_search_panel()
w.search_panel.search()
time.sleep(1.2); app.processEvents()
shot("34-search-in-files")

# close the window properly: closeEvent stops the search worker (searchpanel.shutdown).
# Without it the QThread outlives the interpreter and the process aborts at teardown
# (exit 134, "QThread: Destroyed while thread is still running") after the last shot.
w.close()
app.processEvents()

# cheat sheet
# cheat sheet shot separately
