"""Tek modelleri aynı noktalardan yan yana çizer: python3 tek_kars.py <çıktı adı> <etiket=ply> <etiket=ply> ...  (işlemcide)"""
import sys,numpy as np
A=sys.argv[1:];sys.argv=['kat_tek.py','x']
import kat_tek as T,kat_birlestir as B
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
F=ImageFont.truetype(next(iter(Path('/usr/local/lib').glob('python3*/dist-packages/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf'))),34)
YER={0:'Halka, giriş kolu (ileri bakış)',1:'Halka, giriş kolu (geri bakış)',2:'Köprü 1',3:'Köprü 2',4:'Merdiven boşluğu',5:'Derslik 4 koridoru (ileri)',6:'Derslik 4 koridoru (geri)',7:'Derslik 4 koridorunun sonu',8:'Derslik 4 içi',9:'Derslik 3 koridoru',12:'Halka, doğu kolu (geri)',15:'Halka, kuzeydoğu (geri)',20:'Derslik 1 kapısından içeri',21:'Derslik 1 içi (kürsüden)',22:'Derslik 1 içi (arkadan)',23:'Derslik 1 içinden kapıya'}
import os
if os.environ.get('YER'): YER={i:YER[i] for i in map(int,os.environ['YER'].split(','))}
CAM={i:B.bak(*T.BAK[i],W=1280,H=720,fov=90,ayna=True) for i in YER};M=[]
for a in A[1:]: e,p=a.split('=',1);M.append((e,dict(zip(YER,B.cizler(B.oku(p),list(CAM.values()))))));print(e,flush=True)
sat=[]
for i,ad in YER.items():
    r=[]
    for e,P in M:
        im=(np.clip(P[i][0][...,:3],0,1)*255).astype('uint8')
        k=Image.new('RGB',(1280,770),'white');k.paste(Image.fromarray(im),(0,50));ImageDraw.Draw(k).text((12,4),f'{e}  -  {ad}',fill='black',font=F);r.append(np.asarray(k))
    sat.append(np.hstack(r))
for n in range(0,len(sat),4): Image.fromarray(np.vstack(sat[n:n+4])).save(T.C.parent/f'{A[0]}_{n//4+1}.jpg',quality=88)
print('KARS BITTI',flush=True)
