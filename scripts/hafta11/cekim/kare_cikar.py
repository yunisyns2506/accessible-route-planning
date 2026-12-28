"""Seçilen kareleri videodan çıkarır (ffmpeg 7.1, 2560x1440 lanczos): python kare_cikar.py <video> <kareler.json> <klasör> [kazanc.json]
kareler.json: [kare numarası...]; dosya adı = 6 haneli kare numarası. kazanc.json verilirse {ad: [b,g,r]} renk kazancı doğrusal ışıkta uygulanır."""
import json,shutil,subprocess,sys
from pathlib import Path
import cv2,numpy as np,imageio_ffmpeg
def uygula(im,k):
    # doğrusal ışıkta kazanç; parlayan yerler (>0.85) beyazda kalsın diye kazanç yumuşakça 1'e döner
    x=np.arange(256)/255.;l=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);o=[]
    for c in range(3):
        g=float(k[c]);y=l*g
        if g<1: w=np.clip((x-.8)/.2,0,1)**2;y=y*(1-w)+l*w
        else: y=np.where(y>.6,.6+.4*(1-np.exp(-(y-.6)/.4)),y)
        o.append(np.clip(np.where(y<=.0031308,y*12.92,1.055*np.clip(y,1e-9,None)**(1/2.4)-.055)*255+.5,0,255))
    return cv2.LUT(im,np.stack(o,-1).astype(np.uint8)[None])
def cikar(video,kareler,cik,kaz=None,ip=4):
    cik=Path(cik);t=cik.with_name(cik.name+'_tmp');shutil.rmtree(t,ignore_errors=True);t.mkdir(parents=True);R=sorted(set(map(int,kareler)))
    f=t/'s.txt';f.write_text("[0:v]select='"+'+'.join(f'eq(n,{i})' for i in R)+"',scale=2560:1440:flags=lanczos[c]")
    subprocess.check_call([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-threads',str(ip),'-i',str(video),'-filter_complex_script',str(f),'-map','[c]','-fps_mode','passthrough','-frames:v',str(len(R)),'-q:v','2',str(t/'%06d.jpg')])
    p=sorted(t.glob('*.jpg'));assert len(p)==len(R),f'HATA: {len(R)} kare istendi, {len(p)} çıktı ({video})'
    f.unlink();cik.mkdir(parents=True,exist_ok=True)
    for a,i in zip(p,R):
        if kaz is None: a.replace(cik/f'{i:06d}.jpg')
        else: assert cv2.imwrite(str(cik/f'{i:06d}.jpg'),uygula(cv2.imread(str(a)),kaz[f'{i:06d}']),[1,96])
    shutil.rmtree(t);print('çıkan kare',len(R),cik,flush=True)
if __name__=='__main__': cikar(sys.argv[1],json.load(open(sys.argv[2])),sys.argv[3],json.load(open(sys.argv[4])) if len(sys.argv)>4 else None)
