import os,sys,tempfile,time
os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["HOME"]=tempfile.mkdtemp()
sys.path.insert(0,"src")
from PyQt5.QtWidgets import QApplication
app=QApplication([])
from zcode.dbclient import DBPanel, DBBackend, QueryTab
from PyQt5.QtTest import QTest
from PyQt5.Qt import Qt
p=DBPanel(); b=DBBackend({"type":"SQLite","path":tempfile.mkdtemp()+"/x.db"},"").connect()
b.execute("CREATE TABLE users (id INTEGER, name TEXT)"); p._backends["C"]=b
p.open_query("C"); q=p.tabs.currentWidget(); p.resize(900,600); p.show(); p.activateWindow(); q.sql.setFocus()
def pump(s=.3):
    t=time.time()
    while time.time()-t<s: app.processEvents()
pump()
for key in (Qt.Key_Tab, Qt.Key_Return):
    q.sql.setText(""); QTest.keyClicks(q.sql,"SELECT u.n"); pump()
    print("A active",q.sql.isListActive()); QTest.keyClick(q.sql,key); pump(); print(repr(q.sql.text()))
    q.sql.setText(""); QTest.keyClicks(q.sql,"SELECT u. FROM users u"); q.sql.setCursorPosition(0,9); QTest.keyClicks(q.sql,"n"); pump()
    print("B active",q.sql.isListActive()); QTest.keyClick(q.sql,key); pump(); print(repr(q.sql.text()))
q.sql.setText(""); QTest.keyClicks(q.sql,"SELECT u. FROM users u"); q.sql.setCursorPosition(0,9); QTest.keyClicks(q.sql,"n"); pump()
print("posstart",q.sql.SendScintilla(q.sql.SCI_AUTOCPOSSTART),"cur",q.sql.SendScintilla(q.sql.SCI_GETCURRENTPOS),"sel",q.sql.SendScintilla(q.sql.SCI_AUTOCGETCURRENT), "n", q.sql.SendScintilla(q.sql.SCI_AUTOCGETCOUNT) if hasattr(q.sql,'SCI_AUTOCGETCOUNT') else '')
q.sql.SendScintilla(q.sql.SCI_AUTOCCOMPLETE); pump(); print(repr(q.sql.text()))
q.sql.setText(""); QTest.keyClicks(q.sql,"SELECT * FROM us"); pump()
p.grab().save("/downloads/shots3903/sql-completion-3904.png"); print("active",q.sql.isListActive())
