"""kat25 eğitim klasörünü kurar: python veri_kur.py <ortak veri klasörü> <yerleşim klasörü> <videolar klasörü> <çıktı veri klasörü>
Eski kareler ve derinlikleri olduğu gibi bağlanır; yeni kareler videodan çıkarılıp renk kazancı uygulanır."""
import json,os,shutil,sys
from pathlib import Path
import numpy as np,cv2,pycolmap
import kare_cikar as KC
O,Y,V,C=map(Path,sys.argv[1:5]);r=pycolmap.Reconstruction(str(Y/'son'));kz=json.loads((Y/'kazanc.json').read_text());vid=json.loads((Y/'videolar.json').read_text())
def bagla(a,b):
    if b.exists(): return
    b.parent.mkdir(parents=True,exist_ok=True)
    try: os.link(a,b)
    except OSError: shutil.copyfile(a,b)
n=0
for alt in ('images','depths','normals'):
    for f in (O/alt).rglob('*'):
        if f.is_file(): bagla(f,C/alt/f.relative_to(O/alt));n+=1
print('eski dosya',n,flush=True);G=[i for i in r.images.values() if i.has_pose];gerek={}
for i in G:
    a=i.name.split('/')
    if a[0] in vid: gerek.setdefault(a[0],{})[int(a[2][:6])]=i.name
for a,k in gerek.items():
    if all((C/'images'/q).exists() for q in k.values()): print(a,'kareler zaten var');continue
    x=[p for p in V.iterdir() if p.suffix.lower()=='.mov' and p.stat().st_size==vid[a]['boyut']];assert len(x)==1,f'HATA: {a} videosu bulunamadı ({vid[a]["boyut"]} bayt): {V}'
    t=C.parent/f'{C.name}_{a}_kare';shutil.rmtree(t,ignore_errors=True);KC.cikar(x[0],k,t,kz[a],os.cpu_count() or 4)
    for no,ad in k.items(): b=C/'images'/ad;b.parent.mkdir(parents=True,exist_ok=True);os.replace(t/f'{no:06d}.jpg',b)
    shutil.rmtree(t)
eks=[i.name for i in G if not (C/'images'/i.name).exists()];assert not eks,f'HATA: eksik kare {len(eks)} {eks[:3]}'
# doğru kareler mi: pakete konmuş küçük örneklerle karşılaştır
for f in sorted((Y/'ornek').glob('*.png')):
    a,no=f.stem.rsplit('_',1);q=cv2.resize(cv2.imread(str(C/'images'/gerek[a][int(no)])),(320,180),interpolation=cv2.INTER_AREA).astype(float);h=np.abs(q-cv2.imread(str(f)).astype(float)).mean();print('örnek',f.stem,'fark/255',round(h,2));assert h<4,'HATA: çıkan kare beklenenden farklı'
(C/'sparse/0').mkdir(parents=True,exist_ok=True)
for f in (Y/'son').iterdir(): shutil.copyfile(f,C/'sparse/0'/f.name)
if (Y/'tohum.ply').exists(): shutil.copyfile(Y/'tohum.ply',C/'tohum.ply')
print('VERI HAZIR kare',len(G),{a:len(k) for a,k in gerek.items()})
