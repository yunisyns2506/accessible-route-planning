"""Eğitilen yeni çekimi eski modelin (Unity) çerçevesine yerleştirir: python3 kat_yerlestir.py <ad> [k3|k4|komşu yeni çekimin adı]
Önce kat_prova.py (referans) ve kat_egit.py <ad> bitmiş olmalı. Yeni özellik çıkarmaz: iki veritabanı birleştirilir, yalnız aradaki kareler eşleştirilir."""
import json,os,shutil,site,subprocess,sys
from pathlib import Path
Y=Path('/content/drive/MyDrive/Hafta 11 Çalışmaları');R=Y/'referans';ad=sys.argv[1];KUL=sys.argv[2:] or ['k3','k4'];KOM=None if set(KUL)<={'k3','k4'} else KUL[0];C=Path('/content/cekim')/ad;D=Y/'cekim'/ad;W=Path('/content/yer')/'-'.join([ad]+sys.argv[2:]);W.mkdir(parents=True,exist_ok=True)
if os.environ.get('KAT_LD')!='1':
    l=[str(d/'lib') for s in site.getsitepackages() if (Path(s)/'nvidia').is_dir() for d in sorted((Path(s)/'nvidia').iterdir()) if (d/'lib').is_dir()];os.environ.update(KAT_LD='1',LD_LIBRARY_PATH=':'.join(l+['/content/colmap/lib',os.environ.get('LD_LIBRARY_PATH','')]));os.execv(sys.executable,[sys.executable,'-u',*sys.argv])
import numpy as np,pycolmap
sys.path.insert(0,str(Path(__file__).parent))
import kat_kayit as K,kat_birlestir as B
say=lambda *a:print(*a,flush=True)
bil=lambda T,S:(T[0]*S[0],T[1]@S[1],T[0]*T[1]@S[2]+T[2]);ters=lambda T:(1/T[0],T[1].T,-T[1].T@T[2]/T[0])
J=json.loads((R/'referans.json').read_text());DZ=np.diag([1,1,-1.]) if J['yansima'] else np.eye(3);al=lambda j:(j['g'],np.array(j['Q']),np.array(j['d']))
sfmy=lambda a:next((p for p in(C.parent/a/'sfm',D.parent/a/'sfm') if (p/'video.db').exists()),None) or sys.exit(f'HATA: {a} için SfM yok, önce kat_egit.py')
sfm=sfmy(ad)
def kos(*a):
    lg=W/f'{a[0]}.log'
    with open(lg,'w') as f: rc=subprocess.call(['/content/colmap/bin/colmap',*map(str,a)],stdout=f,stderr=subprocess.STDOUT)
    if rc: say(lg.read_text(errors='replace')[-1500:]);raise SystemExit(f'HATA {a[0]}')
enb=lambda s:max((pycolmap.Reconstruction(str(p.parent)) for p in (s/'sparse_video').rglob('images.bin')),key=lambda r:r.num_reg_images());rY=enb(sfm)
if KOM:   # zincir: eski modele değmeyen çekim, daha önce yerleşmiş komşu çekime bağlanır
    KUL=[KOM];J['sfm_unity']={KOM:json.loads((D.parent/KOM/'yerlesim.json').read_text())['sfm_unity']};rR={KOM:enb(sfmy(KOM))};REFDB=sfmy(KOM)/'video.db'
    for im in rR[KOM].images.values(): im.name='komsu/'+im.name   # iki çekimde kare adları aynı
else: rR={k:pycolmap.Reconstruction(str(R/k)) for k in KUL};REFDB=R/'ref.db'
DB=W/'db.db'
if not (W/'db.ok').exists():
    DB.unlink(missing_ok=True)
    for a,b in((REFDB,W/'a.db'),(sfm/'video.db',W/'b.db')): shutil.copy(a,b)
    if KOM:
        import sqlite3;con=sqlite3.connect(W/'a.db');con.execute("update images set name='komsu/'||name");con.commit();con.execute('pragma wal_checkpoint(truncate)');con.close()
    kos('database_merger','--database_path1',W/'a.db','--database_path2',W/'b.db','--merged_database_path',DB);(W/'db.ok').touch()
ny=sorted(K.merkezler(rY));nr={k:sorted(K.merkezler(r)) for k,r in rR.items()};assert not set(ny)&{n for v in nr.values() for n in v},'kare adları çakışıyor'
def esle(etiket,c):
    if (W/f'{etiket}.ok').exists(): return
    c=sorted(set(c));say(f'{etiket}: {len(c)} çift');(W/'cift.txt').write_text('\n'.join(' '.join(p) for p in c)+'\n');kos('matches_importer','--database_path',DB,'--match_list_path',W/'cift.txt','--match_type','pairs','--FeatureMatching.type','LOMA_B');(W/f'{etiket}.ok').touch()
adim=max(4,len(ny)//150);esle('kaba',[(a,b) for a in ny[::adim] for k in KUL for b in nr[k][::5]])
Tr={k:(lambda T:(T[0],DZ@T[1],DZ@T[2]))(al(J['sfm_unity'][k])) for k in KUL};oku=lambda:[c for k in KUL for c in K.ciftleri_oku(DB,rY,rR[k],Tr[k])]
cf=oku();iy={n:i for i,n in enumerate(ny)};ir={n:(k,i) for k in KUL for i,n in enumerate(nr[k])};en=sorted(cf,key=lambda c:-len(c[2]))[:250];say(f'kaba 3B çift {len(cf)}')
if not en: raise SystemExit('HATA: yeni çekim eski koridorlarla hiç eşleşmedi')
esle('yogun',[(ny[i],nr[ir[b][0]][j]) for a,b,*_ in en for i in range(max(0,iy[a]-2),min(len(ny),iy[a]+3)) for j in range(max(0,ir[b][1]-2),min(len(nr[ir[b][0]]),ir[b][1]+3))])
cY=np.array([K.merkezler(rY)[n] for n in ny]);yas=[np.array(p)*[1,DZ[2,2]] for p in J['odalar'].values()];aday=K.kumele(oku(),say=say);s=K.sec(aday,cY,yasak=yas,say=say);T=(s['T'][0],DZ@s['T'][1],DZ@s['T'][2])
oz={'sfm_unity':{'g':T[0],'Q':T[1].tolist(),'d':T[2].tolist()},'adaylar':[{k:v for k,v in a.items() if k not in('T','ciftler')} for a in aday],'kameralar':K.uy(T,cY).round(3).tolist()}
sp=sorted((D/'outputs'/ad).glob('step-*.ckpt/splat.ply'),key=lambda p:p.stat().st_mtime)
if sp:
    w=json.loads(next((D/'outputs'/ad).rglob('scene_transform.json')).read_text())['world_from_train'];TK=bil(T,ters((float(w['scale']),np.array(w['rotation']['matrix_3x3']),np.array(w['translation']))));B.yaz(B.donustur(B.oku(sp[-1]),*TK).astype('f4'),D/f'{ad}_unity.ply');oz['ply']=f'{ad}_unity.ply'
else: say('UYARI: splat yok, yalnız konum yazıldı')
(D/'yerlesim.json').write_text(json.dumps(oz,ensure_ascii=False,indent=1));say('YERLEŞTİ',D/'yerlesim.json')
