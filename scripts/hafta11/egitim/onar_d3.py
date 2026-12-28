"""d3_uc onarımı: koridorda tekrar eden kapı/radyatörlerin yanlış eşleşmelerini siler, yalnız kamera yolunu yeniden kurar. Asıl dosyalara dokunmaz.
python3 onar_d3.py -> /content/cekim/d3_onar (kat_egit.py'ye 'SfM kaynağı' olarak verilir)"""
import os,shutil,site,sqlite3,subprocess,sys
from pathlib import Path
import numpy as np
A=Path('/content/onarim/d3_uc');B=Path('/content/cekim/d3_onar');S=B/'sfm'
# kare -> yol boyunca konum (m): asansör 0, köşe ~11, Derslik 3 kapısı ~21, koridor ucu ~45 (kare dökümünden elle işaretlendi)
X=[0,13,80,95,137,190,215,228,255,285,304,318,347,372,407,430,500,513];U=[0,.5,11,13,21,32,37,39.5,45,45,41,38.5,33.5,22.5,14,11,1,0]
u=np.interp(np.arange(514),X,U);yon=np.r_[np.zeros(270),np.ones(244)]
def kalsin(i,j):
    i,j=min(i,j),max(i,j)
    if j-i<=20: return True
    if yon[i]==yon[j]: return False
    return abs(u[i]-u[j])<=3
if not (B/'hazir').exists():
    shutil.rmtree(B,ignore_errors=True);shutil.copytree(A,B,ignore=shutil.ignore_patterns('outputs','egitim','veri','sparse_video','sfm_mapper.bitti'));c=sqlite3.connect(S/'video.db')
    ad={i:int(n.split('/')[-1][:4])-1 for i,n in c.execute('select image_id,name from images')};sil=[]
    H=c.execute('select pair_id from two_view_geometries where rows>0').fetchall()
    for (p,) in H:
        b=p%2147483647;a=(p-b)//2147483647
        if not kalsin(ad[a],ad[b]): sil.append((p,))
    c.executemany('delete from two_view_geometries where pair_id=?',sil);c.commit();c.close();print('bağ',len(H),'silinen',len(sil),flush=True);(B/'hazir').touch()
l=[str(d/'lib') for s in site.getsitepackages() if (Path(s)/'nvidia').is_dir() for d in sorted((Path(s)/'nvidia').iterdir()) if (d/'lib').is_dir()];env=dict(os.environ,LD_LIBRARY_PATH=':'.join(l+['/content/colmap/lib']))
shutil.rmtree(S/'sparse_video',ignore_errors=True);(S/'sparse_video').mkdir()
with open(B/'logs/onar_mapper.log','w') as f: rc=subprocess.call(['/content/colmap/bin/colmap','mapper','--database_path',str(S/'video.db'),'--image_path',str(B/'sfm_img'),'--output_path',str(S/'sparse_video'),'--default_random_seed','42'],stdout=f,stderr=subprocess.STDOUT,env=env)
print('mapper',rc,sorted(p.name for p in (S/'sparse_video').iterdir()),flush=True)
if not rc: (B/'logs/sfm_mapper.bitti').write_text('{"dk":0,"onarim":true}')
print('ONARIM BITTI',flush=True)
