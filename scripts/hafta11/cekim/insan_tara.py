"""python3 insan_tara.py <video> <cikti.json> <ornek.jpg>: her 10. kareyi YOLO ile tarar, bulguları olaylara toplar.
Kapı simgesi / cam yansıması gibi küçük ve zayıf bulgular kendiliğinden atılmaz: resimde numarasıyla görünür, onay dosyasıyla düzeltilir.
python3 insan_tara.py onay <cikti.json> <onay.json>: onay = {"insan": [olay no], "insan_degil": [olay no]}"""
import json,subprocess,sys
from pathlib import Path
import numpy as np
ADIM,W,H=10,1280,720
def olaylastir(B,ara=45):
    """B: [(kare, güven, kutu xyxy)] kare sırasıyla. 1,5 sn'den yakın bulgular tek olay. Varsayılan insan: güven >= .5 ya da en az 3 taranan karede ve kare boyunun %15'inden uzun."""
    O=[]
    for i,c,k in B:
        if not O or i-O[-1]['kareler'][-1]>ara: O.append(dict(kareler=[],guven=0.,boy=0.,en=None))
        o=O[-1];b=(k[3]-k[1])/H
        if i not in o['kareler']: o['kareler'].append(i)
        o['boy']=max(o['boy'],round(float(b),3))
        if c>o['guven']: o['guven'],o['en']=round(float(c),2),[i,[round(float(x)) for x in k]]
    for n,o in enumerate(O,1): o.update(no=n,insan=bool(o['guven']>=.5 or (len(o['kareler'])>=3 and o['boy']>=.15)))
    return O
def yaz(cik,O,n):
    L=sorted({k for o in O if o['insan'] for k in o['kareler']});Path(cik).write_text(json.dumps(dict(adim=ADIM,taranan=n,insan=L,olaylar=O)))
    print(f"insan: {len(L)}/{n} taranan karede; {sum(o['insan'] for o in O)} olay insan, {sum(not o['insan'] for o in O)} olay sayılmadı",flush=True)
def onayla(cik,onay):
    J,A=json.loads(Path(cik).read_text()),json.loads(Path(onay).read_text());no={o['no'] for o in J['olaylar']};e,h=set(A.get('insan',[])),set(A.get('insan_degil',[]))
    if (e|h)-no or e&h: sys.exit(f'HATA: onay dosyasında olmayan ya da çelişen olay no: {sorted((e|h)-no)} {sorted(e&h)}')
    for o in J['olaylar']: o['insan']=o['no'] in e or (o['insan'] and o['no'] not in h)
    yaz(cik,J['olaylar'],J['taranan'])
def sayfa(O,R,orn):
    """Her olay: solda tam kare, sağda kutunun yakını; kırmızı = atılacak, yeşil = insan sayılmadı."""
    import cv2
    k=[]
    for o in O:
        x0,y0,x1,y1=o['en'][1];g=R[o['en'][0]].copy();r=(0,0,255) if o['insan'] else (0,200,0);s=int(max(80,1.6*max(x1-x0,y1-y0)));cx,cy=(x0+x1)//2,(y0+y1)//2;a,b=min(max(0,cx-s//2),W-min(s,H)),min(max(0,cy-s//2),H-min(s,H));y=cv2.resize(g[b:b+min(s,H),a:a+min(s,H)],(360,360),interpolation=cv2.INTER_CUBIC)
        cv2.rectangle(g,(x0,y0),(x1,y1),r,4);p=np.hstack([cv2.resize(g,(640,360),interpolation=cv2.INTER_AREA),y]);cv2.rectangle(p,(0,0),(999,359),r,3);cv2.rectangle(p,(0,0),(560,34),(0,0,0),-1)
        cv2.putText(p,f"#{o['no']} {o['en'][0]/30:.1f}sn x{len(o['kareler'])} guven {o['guven']:.2f} {'ATILACAK' if o['insan'] else 'sayilmadi'}",(8,25),0,.75,r if o['insan'] else (0,255,0),2);k.append(p)
    for s in range(0,len(k),12):
        P=k[s:s+12];P+=[np.zeros_like(P[0])]*(-len(P)%2);cv2.imwrite(str(Path(orn).with_name(f'{Path(orn).stem}_{s//12+1}.jpg')),np.vstack([np.hstack(P[j:j+2]) for j in range(0,len(P),2)]),[1,85])
def tara(v,cik,orn):
    from ultralytics import YOLO
    M=YOLO('yolo11l.pt');B,R,n,kare=[],{},0,[]
    def isle(L):
        for (i,g),r in zip(L,M.predict([x for _,x in L],classes=[0],conf=.3,imgsz=W,verbose=False)):
            if len(r.boxes):
                for c,k in zip(r.boxes.conf.tolist(),r.boxes.xyxy.tolist()): B.append((i,c,k))
                R[i]=g
    p=subprocess.Popen(['ffmpeg','-v','error','-threads','0','-i',v,'-vf',f'select=not(mod(n\\,{ADIM})),scale={W}:{H}:flags=area','-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-'],stdout=subprocess.PIPE,bufsize=W*H*3)
    while len(b:=p.stdout.read(W*H*3))==W*H*3:
        kare.append((n*ADIM,np.frombuffer(b,np.uint8).reshape(H,W,3).copy()));n+=1
        if len(kare)==16: isle(kare);kare=[]
    if kare: isle(kare)
    if p.wait() or not n: sys.exit('HATA: video taranamadı')
    O=olaylastir(B);sayfa(O,R,orn);yaz(cik,O,n)
if __name__=='__main__':
    if sys.argv[1]=='onay': onayla(*sys.argv[2:4])
    else: tara(*sys.argv[1:4])
