"""smoke_3907b: a tab opened while the runbook records must get a real pty size (prompt at the top, not displaced)."""
import os,sys,time,tempfile
sys.path.insert(0,"src"); os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["HOME"]=tempfile.mkdtemp()
from PyQt5.QtWidgets import QApplication
app=QApplication([])
from zcode.terminal import TerminalTabs
def pump(s):
    t=time.time()
    while time.time()-t<s: app.processEvents(); time.sleep(.02)
tt=TerminalTabs(cwd=os.getcwd()); tt.resize(900,300); tt.show(); pump(2)
Z=os.path.abspath("vendor/tree/usr/lib/zeroshell/zeroshell.py"); os.chmod(Z,0o755)
tt.shell_box.addItem("zeroshell",Z); tt.shell_box.setCurrentIndex(tt.shell_box.count()-1)
tt.close_tab(0) if False else None
tt.new_tab(); pump(3); tt.tabs.removeTab(0)
print("shell", tt.shell_box.currentText())
def dump(label):
    v=tt.view; scr=v.screen
    rows=[(i,l.rstrip()) for i,l in enumerate(scr.display) if l.strip()]
    print("==",label,"cursor",scr.cursor.y,scr.cursor.x,"rows",v.rows,"cols",v.cols); 
    for r in rows[:12]: print("  ",r)
dump("first tab, no recording")
if True:
    log=os.path.join(os.environ["HOME"],"rb.jsonl"); open(log+".active","w").close()
    tt.set_runbook_hook("PS1='$ '\n",{"ZR_LOG":log})
    tt.new_tab(); pump(3); dump("NEW TAB while recording")
else:
    tt.new_tab(); pump(3); dump("NEW TAB no recording")
pump(3); dump("later")
scr=tt.view.screen
print("hist", len(getattr(scr,"history",getattr(scr,"history_top",[]))) if hasattr(scr,"history") else "n/a")
import fcntl,termios,struct
t=tt.tabs.currentWidget()
print("PTY SIZE (rows,cols):", struct.unpack("HHHH", fcntl.ioctl(t.master_fd, termios.TIOCGWINSZ, b"\0"*8))[:2], "view", t.view.rows, t.view.cols, "last_size", t._last_size)

rows=[l.rstrip() for l in tt.view.screen.display]
ok=(struct.unpack("HHHH", fcntl.ioctl(t.master_fd, termios.TIOCGWINSZ, b"\0"*8))[:2]==(t.view.rows,t.view.cols)) and any("sandbox@" in r for r in rows[:6])
print("ALL CHECKS PASSED" if ok else "FAIL: new tab while recording has wrong pty size or prompt displaced")
sys.exit(0 if ok else 1)
