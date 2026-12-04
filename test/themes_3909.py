"""themes_3909: contrast on all themes (UI tokens + ANSI16 on terminal bg), Rider/VS present, per-theme override persists and resets."""
import os, sys, json, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import theme as th
def L(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    c=[x/12.92 if x<=.03928 else ((x+.055)/1.055)**2.4 for x in c]; return .2126*c[0]+.7152*c[1]+.0722*c[2]
def cr(a,b):
    x,y=sorted((L(a),L(b)),reverse=True); return (x+.05)/(y+.05)
pairs=[("text","bg",4.5),("text","panel",4.5),("text","editor_bg",4.5),("dim","bg",3),("dim","panel",3),("accent","bg",3),("text","sel",4.5),
 ("term_fg","term_bg",4.5),("ghost","term_bg",3),("keyword","editor_bg",4.5),("string","editor_bg",4.5),("comment","editor_bg",3),
 ("number","editor_bg",4.5),("func","editor_bg",4.5),("cls","editor_bg",4.5),("operator","editor_bg",4.5)]
res={"themes":list(th.THEMES),"fail":{}}
for n,c in th.THEMES.items():
    f=[(a,b,round(cr(c[a],c[b]),2)) for a,b,m in pairs if cr(c[a],c[b])<m]
    an=th.ansi16(n)
    idx=[1,2,3,4,5,6,9,10,11,12,13,14,7,15]  # black/bright-black are allowed to blend into the bg
    f+=[("ansi%d"%i,"term_bg",round(cr(an[i],c["term_bg"]),2)) for i in idx if cr(an[i],c["term_bg"])<3]
    if f: res["fail"][n]=f
print(json.dumps(res,ensure_ascii=False))
# override persistence + reset (real QSettings file)
t="Rider Darcula"; base=th.THEMES[t]["text"]
th.set_override(t,"text","#FF00AA"); assert th.THEMES[t]["text"]=="#FF00AA"
th.THEMES[t]["text"]="#000000"; th.apply_overrides(); assert th.THEMES[t]["text"]=="#FF00AA", "persist"
th.reset_overrides(t,"text"); assert th.THEMES[t]["text"]==base, "reset"
print("override persist+reset OK")
sys.stdout.flush(); os._exit(0)
