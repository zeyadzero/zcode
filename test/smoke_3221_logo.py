import os
import sys,sys
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PyQt5.QtGui import QImage
from PyQt5.QtWidgets import QApplication
app=QApplication(sys.argv)
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f=[]
for v in("dark","light"):
  for s in(16,32,48,64,128,256,512,1024):
    im=QImage(f"{R}/assets/logo/z-code-{s}-{v}.png")
    if im.width()!=s: f.append((v,s))
    # not blank: some opaque pixels
    if not any(im.pixelColor(x,y).alpha()>200 for x in range(0,s,max(1,s//16)) for y in range(0,s,max(1,s//16))): f.append(("blank",v,s))
for n in("z-code.png","z-code-48.png","z-code.svg"):
  if not os.path.getsize(f"{R}/assets/{n}"): f.append(n)
if not os.path.isfile(f"{R}/src/zcode/logo/z-code-128-dark.png"): f.append("pkg")
print("FAILS:",f or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if f else 0)
