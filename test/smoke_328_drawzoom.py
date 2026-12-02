import os,sys,tempfile,time
os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["HOME"]=tempfile.mkdtemp()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","src"))
from PyQt5.QtWidgets import QApplication
app=QApplication([])
from zcode.i18n import install_guards; install_guards()
import zcode.zdraw as z
p=z.DrawPanel(); p.resize(1000,700); p.show(); app.processEvents()
cv=p.canvas
t=time.time()
for i in range(200): cv.scale(1/1.15,1/1.15)
app.processEvents(); cv.viewport().repaint()
print("zoom-out x200 clamp m11=%.3f in %.0f ms"%(cv.transform().m11(),(time.time()-t)*1000))
for i in range(200): cv.scale(1.15,1.15)
print("zoom-in clamp m11=%.2f"%cv.transform().m11())
assert 0.099<=cv.transform().m11()<=8.01
print("PASS zoom clamped")
