"""Ortak hizalanmış karelerden eğitim klasörü kurar: python3 ortak_veri.py <ortak model klasörü>  -> /content/cekim/ortak/veri/ortak
halka1'in eğitim kareleri silindiği için videodan aynı seçimle yeniden çıkarılır (hizalamadaki kareyle aynı olduğu denetlenir)."""
import os,shutil,subprocess,sys,json
from pathlib import Path
import numpy as np,pycolmap
from PIL import Image
C=Path('/content/cekim');V=C/'ortak/veri/ortak';I=V/'images';r=pycolmap.Reconstruction(sys.argv[1]);ad=sorted(i.name for i in r.images.values() if i.has_pose)
h=C/'halka1/egitim/video'
if not h.exists():
    t=C/'halka1/egitim_tmp';shutil.rmtree(t,ignore_errors=True);t.mkdir();s=(C/'halka1/select.txt').read_text();sel=s[:s.index(',split')]
    (t/'s.txt').write_text(sel+',scale=2560:1440:flags=lanczos[c]');subprocess.check_call(['nice','-n','10','ffmpeg','-v','error','-y','-i','/content/v/halka1.mov','-filter_complex_script',str(t/'s.txt'),'-map','[c]','-fps_mode','passthrough','-q:v','2',str(t/'%04d.jpg')])
    f=sorted(t.glob('*.jpg'));n=sorted(p.name for p in (C/'halka1/sfm_img/video').glob('*.jpg'));assert len(f)==len(n),(len(f),len(n))
    for a,b in zip(f,n): a.rename(t/b)
    (t/'s.txt').unlink();h.parent.mkdir(exist_ok=True);t.rename(h)
k=lambda p:np.asarray(Image.open(p).convert('L').resize((320,180),Image.BOX),float)
n=[a for a in ad if a.startswith('halka1/')];e=[np.abs(k(h/Path(a).name)-k(C/a.replace('/video/','/sfm_img/video/'))).mean() for a in n[::25]];print('halka1 kare farkı (0-255) en çok',round(max(e),2));assert max(e)<2
shutil.rmtree(V,ignore_errors=True);eks=[]
for a in ad:
    v,_,f=a.split('/');s=next((p for p in(C/v/'egitim/video'/f,C/v/'veri'/v/'images/video'/f) if p.exists()),None);d=I/a
    if s is None: eks.append(a);continue
    d.parent.mkdir(parents=True,exist_ok=True);os.link(s,d)
der=0   # önceki eğitimlerin derinlik haritaları aynı karelerin: yeniden hesaplanmaz
for a in ad:
    v,_,f=a.split('/')
    for alt in('depths','normals'):
        for son in('.png','.png.geometry-complete'):
            s=C/v/'veri'/v/alt/'video'/(f[:-4]+son);d=V/alt/v/'video'/s.name
            if s.exists(): d.parent.mkdir(parents=True,exist_ok=True);os.link(s,d);der+=1
print('hazır derinlik dosyası',der)
print('kare',len(ad),'eksik',len(eks),eks[:5]);assert not eks
for c in r.cameras.values(): c.rescale(2560,1440)
for i in r.images.values():
    for p in i.points2D: p.xy=p.xy*(2560/1920)
(V/'sparse/0').mkdir(parents=True);r.write(str(V/'sparse/0'));print('VERI HAZIR',V,{str(q):sum(a.startswith(q+'/') for a in ad) for q in sorted({a.split('/')[0] for a in ad})})
