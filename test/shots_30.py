import sys, os, time
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QTabWidget, QPlainTextEdit
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

CPP = '''#include <iostream>
#include <vector>
#include <string>

// Z Code C++ demo | مثال سي++
template <typename T>
T add(T a, T b) { return a + b; }

int main() {
    std::vector<std::string> names = {"zeyad", "code"};
    for (const auto& n : names)
        std::cout << n << std::endl;
    std::cout << add(40, 2) << std::endl;
    return 0;
}
'''

BAD_PY = '''import os

def deploy(target:
    print("deploying", target)
    result = subprocess.run(["docker", "restart", target])
    return result
'''

def pump(sec):
    for _ in range(int(sec / 0.2)):
        time.sleep(0.2); app.processEvents()

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"test/shots/{name}.png")
    print("shot:", name)

w = MainWindow(); w.resize(1350, 850); w.show()
os.makedirs("/tmp/zcode-demo", exist_ok=True)

# 1. live lint: bad python with squiggle + problems
ed = w.new_tab("/tmp/zcode-demo/deploy.py", content=BAD_PY)
ed.file_path = "/tmp/zcode-demo/deploy.py"; ed.lang = "python"; ed.set_lexer_for_lang()
w._lint_editor(ed)
pump(2.0)
w._show_problems([("deploy.py", 3, "invalid syntax")], reveal=True)
pump(0.4)
shot("41-live-lint")

# 2. quick tools: JWT decode
import base64, json
def b64(o): return base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip("=")
tok = b64({"alg": "HS256", "typ": "JWT"}) + "." + b64({"sub": "zeyad", "role": "admin", "exp": 2000000000}) + ".sig"
w.tools_dock.setVisible(True)
w.tools_tabs.setCurrentWidget(w.quick_tools)
inner = w.quick_tools.findChild(QTabWidget)
inner.setCurrentIndex(0)
jwt_page = inner.widget(0)
edits = jwt_page.findChildren(QPlainTextEdit)
edits[0].setPlainText(tok)
from PyQt5.QtWidgets import QPushButton
jwt_page.findChild(QPushButton).click()
pump(0.4)
shot("42-quick-tools-jwt")

# 3. ports & processes
w.tools_tabs.setCurrentWidget(w.ports_panel)
w.ports_panel.refresh_ports(); w.ports_panel.refresh_procs()
pump(0.5)
shot("43-ports-procs")

# 4. C++ editor: lexer colors + padded line numbers + new file templates visible
ed2 = w.new_tab("/tmp/zcode-demo/main.cpp", content=CPP)
ed2.file_path = "/tmp/zcode-demo/main.cpp"; ed2.lang = "cpp"; ed2.set_lexer_for_lang()
w._update_tab_title(ed2)
w.problems.clear()
pump(0.5)
shot("44-cpp-editor")
print("done")
