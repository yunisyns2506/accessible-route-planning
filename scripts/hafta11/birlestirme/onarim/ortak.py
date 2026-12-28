import sys,os,ctypes;sys.path.insert(0,'C:/spirula/is/bir/content');sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))));_c=os.getcwd();os.chdir('C:/spirula/is/bir/content')
import kat_birlestir as B,numpy as np
from PIL import Image,ImageDraw,ImageFont
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
F=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',18);SC='C:/spirula/is/cikti/'
def tablo(mod,bak,ad,W=640,H=360,fov=90):
    """mod: [(etiket,P)], bak: [(etiket,göz,hedef)] -> satır: bakış, sütun: model"""
    sat=[]
    for e,g,h in bak:
        c=B.bak(g,h,W=W,H=H,fov=fov,ayna=True);r=[]
        for m,P in mod:
            im=Image.fromarray((np.clip(B.ciz(P,c)[0][...,:3],0,1)*255).astype('u1'));ImageDraw.Draw(im).text((6,4),f'{m} | {e}',fill='yellow',font=F,stroke_width=2,stroke_fill='black');r.append(np.asarray(im))
        sat.append(np.hstack(r))
    Image.fromarray(np.vstack(sat)).save(ad if ':' in ad else SC+ad,quality=88)
