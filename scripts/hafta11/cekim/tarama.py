"""23 Aralık kliplerinin netlik + insan taraması (GPU'suz Colab). Çıktı: Hafta 11 Çalışmaları/dokum/tarama.json + resimler.
Bulanıklık: 30 fps'te 1/100 sn pozlama = kare aralığının 0,3'ü -> bulanıklık(4K px) = 0,3 x hareket(px/kare)."""
import glob,json,os,shutil,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
import cv2,numpy as np
DOK='/content/drive/MyDrive/Hafta 11 Çalışmaları/dokum';KAY=glob.glob('/content/drive/MyDrive/23 Aral*')[0];L='/content/yerel';os.makedirs(L,exist_ok=True);T0=time.time()
say=lambda *a:print(f'[{(time.time()-T0)/60:5.1f} dk]',*a,flush=True)
D=json.load(open(f'{DOK}/dokum.json'));SON=f'{DOK}/tarama.json';S=json.load(open(SON)) if os.path.exists(SON) else {}
from ultralytics import YOLO
M=YOLO('yolo11s.pt')
def ikili(a):
    f,t=a;b=subprocess.run(['ffmpeg','-v','error','-ss',f'{t:.2f}','-i',f,'-frames:v','2','-vf','scale=320:180:flags=area,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    if len(b)<2*57600: return None
    x,y=np.frombuffer(b[:115200],np.uint8).reshape(2,180,320);return float(np.median(np.linalg.norm(cv2.calcOpticalFlowFarneback(x,y,None,.5,3,15,3,5,1.2,0),axis=2)))*12
def kalan(g,w):   # w genişliğine indirip geri büyütünce kaybolan ayrıntı (64 px bloklarda RMS)
    h=round(g.shape[0]*w/g.shape[1]);r=cv2.resize(cv2.resize(g,(w,h),interpolation=cv2.INTER_AREA),(g.shape[1],g.shape[0]),interpolation=cv2.INTER_LANCZOS4)
    e=(g.astype('f4')-r)[:g.shape[0]//64*64,:g.shape[1]//64*64];return np.sqrt((e.reshape(e.shape[0]//64,64,-1,64)**2).mean((1,3)))
kirp=[]
for d in D:
    ad=d['klip']
    if ad in S: continue
    v=f'{L}/{ad}.mov';src=next(x for x in glob.glob(KAY+'/*') if os.path.basename(x)==d['dosya'])
    if not os.path.exists(v) or os.path.getsize(v)!=os.path.getsize(src): shutil.copy(src,v)
    say(ad,'kopyalandı');K=f'{L}/kf_{ad}';shutil.rmtree(K,ignore_errors=True);os.makedirs(K)
    pt=[float(x.split(',')[0]) for x in subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-skip_frame','nokey','-show_entries','frame=pts_time','-of','csv=p=0',v],text=True).split() if x.strip(',')]
    subprocess.run(['ffmpeg','-v','error','-skip_frame','nokey','-i',v,'-fps_mode','passthrough','-q:v','2',f'{K}/%05d.jpg'],check=True)
    fl=sorted(glob.glob(K+'/*.jpg'));n=min(len(fl),len(pt));fl,pt=fl[:n],pt[:n];say(ad,f'{n} anahtar kare, aralık {np.median(np.diff(pt)):.2f} sn')
    ad_=max(1,round(.9/np.median(np.diff(pt))));ins=[];orn=[];net=[]
    for i in range(0,n,ad_):
        im=cv2.imread(fl[i]);r=M.predict(im,classes=[0],conf=.3,imgsz=960,verbose=False)[0];c=r.boxes.conf.numpy();b=r.boxes.xyxy.numpy();boy=[(q[3]-q[1])/im.shape[0] for q in b]
        if len(c): ins.append([round(pt[i],2),len(c),round(float(c.max()),2),round(float(max(boy)),3)])
        if len(c) and (not orn or pt[i]-orn[-1][0]>4): p=cv2.resize(r.plot(line_width=8),(480,270));cv2.putText(p,f'{pt[i]//60:.0f}:{pt[i]%60:04.1f}',(6,28),0,.9,(0,255,255),2);orn.append((pt[i],p))
        if i%(3*ad_)==0:
            g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY);e14,e10=kalan(g,2560),kalan(g,1920);net.append([round(pt[i],2),*[round(float(np.percentile(e,q)),2) for e in(e14,e10) for q in(10,50,90,98)],round(float(cv2.Laplacian(cv2.resize(g,(960,540),interpolation=cv2.INTER_AREA),cv2.CV_32F).var()),1)])
    if orn:
        o=[p for _,p in orn[:40]];o+=[np.zeros_like(o[0])]*(-len(o)%5);cv2.imwrite(f'{DOK}/insan_{ad}.jpg',np.vstack([np.hstack(o[k:k+5]) for k in range(0,len(o),5)]),[1,80])
    # en ayrıntılı karenin en ayrıntılı bölgesi: solda 4K, sağda 1440p'ye inip dönmüş
    t=max(net,key=lambda q:q[3])[0];g=cv2.imread(fl[pt.index(min(pt,key=lambda q:abs(q-t)))]);e=kalan(cv2.cvtColor(g,cv2.COLOR_BGR2GRAY),2560);y,x=np.unravel_index(cv2.blur(e,(7,5)).argmax(),e.shape);y=min(max(0,y*64-160),g.shape[0]-360);x=min(max(0,x*64-288),g.shape[1]-640)
    r=cv2.resize(cv2.resize(g,(2560,1440),interpolation=cv2.INTER_AREA),(3840,2160),interpolation=cv2.INTER_LANCZOS4);q=cv2.resize(cv2.resize(g,(1920,1080),interpolation=cv2.INTER_AREA),(3840,2160),interpolation=cv2.INTER_LANCZOS4);w=np.hstack([z[y:y+360,x:x+640] for z in(g,r,q)]).copy();cv2.putText(w,f'{ad} {t:.0f}s  4K | 1440p | 1080p',(8,28),0,.9,(0,255,255),2);kirp.append(w);cv2.imwrite(f'{DOK}/netlik_{ad}.png',w)
    with ThreadPoolExecutor(3) as P: h=[q for q in P.map(ikili,[(v,t) for t in np.arange(.5,d['sn']-.5,2.5)]) if q is not None]
    h=np.array(h);S[ad]=dict(sn=d['sn'],anahtar=n,taranan=len(range(0,n,ad_)),insan=ins,netlik=net,hareket=[round(q,1) for q in h.tolist()])
    json.dump(S,open(SON,'w'),ensure_ascii=False);a=np.array(net)[:,1:].mean(0).round(2)
    say(ad,f'insanlı {len(ins)}/{S[ad]["taranan"]} | hareket px/kare %10-50-90: {np.percentile(h,[10,50,90]).round(1).tolist()} | 1440p üstü ayrıntı {a[:4].tolist()} 1080p üstü {a[4:8].tolist()}');shutil.rmtree(K)
say('TARAMA BİTTİ')
