"""Gece eğitimi (kullanıcı onayı 24.12.2026 00:35): bölgeleri keser, insan taraması yapar, sırayla eğitip yerleştirir. Yeniden çalıştırılırsa biten adımları atlar."""
import glob,json,os,shutil,subprocess,sys,time
from pathlib import Path
Y='/content/drive/MyDrive/Hafta 11 Çalışmaları';DOK=f'{Y}/dokum';V='/content/v';L=f'{Y}/cekim/gece.log';C=Path('/content/cekim');T0=time.time();os.makedirs(V,exist_ok=True)
# ad, parçalar (klip, başla, bitir), kare, Gaussian, adım, komşu ('' = eski D3/D4 ve ana koridor)
# kare 1000'i geçmesin: COLMAP'te 1000 karenin üstünde her genel düzeltme 3 dk yerine 40-100 dk sürüyor (seçim istenenden ~%3 fazla verebiliyor)
ISLER=[('halka1',    [('C007',0,296),('C008',0,47),('C009',0,80)],1000,4000000,100000,''),
       ('d3_uc',     [('C010',0,165)],                             500,1000000, 60000,''),
       ('halka2',    [('C012',0,294)],                             700,2500000,100000,''),
       ('d2_koridor',[('C005',90,291),('C006',0,25)],              650,2000000,100000,'halka1'),
       ('d1_koridor',[('C004',0,135),('C004',682,804)],            650,2200000,100000,'halka1'),
       ('d1_sinif',  [('C004',95,722)],                            940,2000000,100000,'d1_koridor')]
def say(*a):
    m=f"[{time.strftime('%d.%m %H:%M:%S',time.gmtime(time.time()+10800))} TR +{(time.time()-T0)/60:.0f} dk] "+' '.join(map(str,a));print(m,flush=True)
    try:
        with open(L,'a') as f: f.write(m+'\n')
    except OSError as e: print('günlük yazılamadı',e,flush=True)
def kos(*a,ad='',izin=False):
    """Komutu çalıştırır, son satırlarını hata olursa Drive günlüğüne yazar."""
    k=f'/content/kos_{ad or Path(str(a[0])).name}.txt'
    with open(k,'a') as f: rc=subprocess.call([str(x) for x in a],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
    if rc:
        say(f'HATA {ad or a[0]} (kod {rc}):',open(k,errors='replace').read()[-1500:])
        if not izin: sys.exit(1)
    return rc
os.makedirs(f'{Y}/cekim',exist_ok=True);say('GECE BAŞLADI',[x[0] for x in ISLER])
# 1. kurulum
if not Path('/content/kurulum.ok').exists():
    for f in glob.glob(glob.escape(f'{Y}/betikler')+'/*.*'): shutil.copy(f,'/content/') if not Path(f).name.startswith('gece_v') else None
    for n,s in GOMULU.items(): Path('/content',n).write_text(s)
    kos(sys.executable,'-m','pip','install','-q','--no-deps','ultralytics','ultralytics-thop',ad='pip1');kos(sys.executable,'-m','pip','install','-q','pycolmap-cuda12==4.2.1','plyfile',ad='pip2')
    kos(sys.executable,'-c',"from ultralytics import YOLO;YOLO('/content/yolo11l.pt')",ad='yolo');kos(sys.executable,'/content/kat_kayit.py',ad='kat_kayit');Path('/content/kurulum.ok').touch();say('kurulum tamam')
os.chdir('/content');KL={}
for x in json.load(open(f'{DOK}/dokum.json')): KL[x['klip']]=next(q for q in glob.glob('/content/drive/MyDrive/23 Aral*/*') if os.path.basename(q)==x['dosya']) if x['klip']!='C011' else ''
# 2. kesme (yeniden kodlama yok)
sure=lambda f:float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',f]).split()[0])
for ad,P,*_ in ISLER:
    if Path(f'{V}/{ad}.mov').exists(): continue
    L_=[]
    for i,(k,a,b) in enumerate(P):
        t=f'{V}/{ad}_{i}.ts';kos('ffmpeg','-v','error','-y','-ss',a,'-to',b,'-i',KL[k],'-map','0:v:0','-c','copy','-f','mpegts',t,ad='kes');L_.append(f"file '{t}'\nduration {sure(t)+.2:.3f}\n")
    Path(f'{V}/{ad}.txt').write_text(''.join(L_));kos('ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{V}/{ad}.txt','-c','copy','-tag:v','hvc1',f'{V}/{ad}_.mov',ad='ekle')
    s,h=sure(f'{V}/{ad}_.mov'),sum(b-a for _,a,b in P)
    if abs(s-h)>3+.5*len(P): say(f'UYARI {ad}: süre {s:.0f} sn, beklenen {h}')
    os.replace(f'{V}/{ad}_.mov',f'{V}/{ad}.mov');say(f'{ad} kesildi: {s:.0f} sn')
# 3. insan taraması: hepsi, sonra elle denetim için resimler Drive'a
for ad,*_ in ISLER:
    g,d=C/ad/'logs',Path(Y,'cekim',ad);g.mkdir(parents=True,exist_ok=True);d.mkdir(parents=True,exist_ok=True)
    if (g/'insan.json').exists(): continue
    kos(sys.executable,'-u','/content/insan_tara.py',f'{V}/{ad}.mov',g/'insan_.json',d/'insan.jpg',ad=f'insan_{ad}');os.replace(g/'insan_.json',g/'insan.json');shutil.copy(g/'insan.json',d/'insan_ilk.json');J=json.loads((g/'insan.json').read_text());say(f"{ad} insan taraması: {len(J['insan'])}/{J['taranan']} kare, olaylar {[(o['no'],o['guven'],int(o['insan'])) for o in J['olaylar']]}")
say('TARAMA BİTTİ, insan_onay.json bekleniyor')
def onay(bekle=0):
    """dokum/insan_onay*.json = {bölge: {insan:[no], insan_degil:[no]}}. Gelmezse varsayılan karar geçerli."""
    s=time.time()
    while True:
        f=sorted(glob.glob(glob.escape(DOK)+'/insan_onay*.json'))
        if f:
            try: return json.loads(open(f[-1]).read())
            except (OSError,ValueError): pass
        if time.time()-s>bekle: return None
        os.listdir(DOK);time.sleep(20)
def onay_uygula(ad,bekle):
    if (C/ad/'logs/onay.ok').exists() or (C/ad/'logs/analiz.bitti').exists(): return
    A=onay(bekle)
    if A and ad in A:
        p=C/ad/'logs/onay.json';p.write_text(json.dumps(A[ad]))
        if not kos(sys.executable,'/content/insan_tara.py','onay',C/ad/'logs/insan.json',p,ad='onay',izin=True): say(ad,'insan denetimi uygulandı',A[ad]);(C/ad/'logs/onay.ok').touch();return
    say(ad,'için denetim gelmedi, varsayılan karar kullanılıyor')
# 4. eğit + yerleştir
def yol(ad,klip):
    import unicodedata,numpy as np,matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    nf=lambda x:unicodedata.normalize('NFC',os.path.splitext(os.path.basename(x))[0]).strip().casefold();J=json.loads(ISARET[ISARET.index('{'):]);T=[np.array(y['xz'],float) for v in J['videolar'] for k in klip if nf(KL[k])==nf(v['ad']) for y in v['yollar']]
    c=np.array(json.load(open(f'{Y}/cekim/{ad}/yerlesim.json'))['kameralar'])[:,[0,2]];t=np.concatenate([p[i]+(p[i+1]-p[i])*np.linspace(0,1,40)[:,None] for p in T for i in range(len(p)-1)]);u=np.linalg.norm(c[:,None]-t[None],axis=2).min(1);fig,ax=plt.subplots(figsize=(8,8))
    for p in T: ax.plot(*p.T,color='0.75',lw=8,solid_capstyle='round')
    ax.scatter(*c.T,c=range(len(c)),s=6,cmap='viridis');ax.set_aspect('equal');ax.set_title(f'{ad}: gri = çizilen yol, renkli = kamera yolu');fig.savefig(f'{Y}/cekim/{ad}/yol.png',dpi=110);say(f'{ad} yol: çizgiye ortanca {np.median(u):.1f} m, en kötü %10 {np.percentile(u,90):.1f} m')
import threading;eksik=[];yerlesen=set()
for n,(ad,P,kare,cap,adim,komsu) in enumerate(ISLER):
    d=Path(Y,'cekim',ad);bitti=d/'gece_bitti.json'
    if bitti.exists():
        if (d/'yerlesim.json').exists(): yerlesen.add(ad)
        say(ad,'daha önce bitti, atlandı');continue
    g=C/ad/'logs';t=None
    if n==0 and not (g/'ayrinti.npy').exists():   # denetim beklenirken 4K netlik ölçümü sürsün
        def olc(): (kos(sys.executable,'-u','/content/keskin_4k.py',f'{V}/{ad}.mov','/content/ayr.npy',ad='keskin',izin=True) or os.replace('/content/ayr.npy',g/'ayrinti.npy'))
        t=threading.Thread(target=olc);t.start()
    onay_uygula(ad,1500 if n==0 else 0)
    if t: t.join()
    b=time.time();say(f'{ad} EĞİTİM BAŞLADI: {kare} kare, {cap/1e6:g} milyon, {adim} adım')
    if kos(sys.executable,'-u','/content/kat_egit.py',ad,f'{V}/{ad}.mov',kare,cap,adim,1,1440,ad=f'egit_{ad}',izin=True): eksik.append(ad);say(ad,'EĞİTİLEMEDİ, sıradakine geçiliyor');continue
    (d/'sfm').mkdir(exist_ok=True);shutil.copy(C/ad/'sfm/video.db',d/'sfm/video.db')   # sonradan yeniden yerleştirmek için
    (d/'degerlendirme').mkdir(exist_ok=True);kos('rsync','-am','--include=*/','--include=*.jpg','--include=*.png','--include=*.json','--exclude=*',f'{C}/{ad}/outputs/{ad}/',f'{d}/degerlendirme/',ad='degerlendirme',izin=True)
    say(f'{ad} EĞİTİLDİ ({(time.time()-b)/60:.0f} dk)');yer=False
    if komsu and komsu not in yerlesen: say(f'{ad} yerleştirilmedi: komşusu {komsu} yerleşmemiş')
    elif not kos(sys.executable,'-u','/content/kat_yerlestir.py',ad,*([komsu] if komsu else []),ad=f'yer_{ad}',izin=True):
        yer=True;yerlesen.add(ad);say(f'{ad} YERLEŞTİ',[{k:v for k,v in a.items() if k!='kareler'} for a in json.loads((d/'yerlesim.json').read_text())['adaylar'][:2]])
        try: yol(ad,sorted({k for k,*_ in P}))
        except Exception as e: say('yol çizilemedi:',e)
    if yer: bitti.write_text(json.dumps(dict(ad=ad,dk=round((time.time()-b)/60))))
    else: eksik.append(ad+' (yerleşim)')
    shutil.rmtree(C/ad/'egitim',ignore_errors=True);shutil.rmtree(C/ad/'veri',ignore_errors=True)   # diskte yer aç, SfM kalır
say('EKSİK:' if eksik else 'HEPSİ BİTTİ',eksik);sys.exit(1 if eksik else 0)
