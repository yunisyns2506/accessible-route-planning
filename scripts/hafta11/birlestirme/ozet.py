"""Geri gönderilecek çıktıları denetler, SONUC/ozet.json ve ozet.txt yazar: python ozet.py <SONUC> <kayit>"""
import hashlib,json,re,sys
from pathlib import Path
import numpy as np
S,K=map(Path,sys.argv[1:3]);o={};p=S/'hafta11_son_model.ply'
with open(p,'rb') as f:
    n=0;ad=[]
    while True:
        s=f.readline().decode().strip()
        if s.startswith('element vertex'): n=int(s.split()[-1])
        elif s.startswith('property'): ad.append(s.split()[-1])
        elif s=='end_header': break
    b=f.tell();t=np.memmap(p,'<f4','r',b,(n,len(ad)));q=np.asarray(t[::max(1,n//200000)])
h=hashlib.sha256()
with open(p,'rb') as f:
    while c:=f.read(1<<24): h.update(c)
o['son_model']={'nokta':n,'bayt':p.stat().st_size,'boyut_dogru':p.stat().st_size==b+4*n*len(ad),'bozuk_deger':int((~np.isfinite(q)).sum()),'sinirlar_xyz':[np.percentile(q[:,:3],1,0).round(1).tolist(),np.percentile(q[:,:3],99,0).round(1).tolist()],'sha256':h.hexdigest()}
for x in 'AB': f=K/f'{x}_BITTI';o[x]=f.read_text().strip() if f.exists() else 'yok'
for f in sorted((K/'B_model').glob('*.json')):
    if 'metric' in f.name: j=json.loads(f.read_text());o['B_olcum']={k:v for k,v in j.items() if isinstance(v,(int,float))} if isinstance(j,dict) else str(j)[:400]
g=(S/'gunluk/gunluk.txt').read_text(errors='replace').splitlines();o['hatalar']=[x for x in g if 'HATA' in x or 'UYARI' in x][-20:]
z=(S/'gunluk/birlestir.log');o['birlestirme']=[x for x in z.read_text(errors='replace').splitlines() if re.search(r'->|TOPLAM|hiza|renk|fark cm|öteleme|sınıf',x)][:40] if z.exists() else []
o['resimler']=sorted(f.name for f in S.glob('*.jpg'))+sorted(f.name for f in S.glob('*.png'));o['test_kareleri']=len(list((S/'kareler').glob('*'))) if (S/'kareler').exists() else 0
m=o['son_model'];l,u=m['sinirlar_xyz'];o['TAMAM']=bool(m['boyut_dogru'] and m['bozuk_deger']==0 and n>3_000_000 and u[0]-l[0]>50 and u[2]-l[2]>40 and o['B']!='yok' and any(f.startswith('kars') for f in o['resimler']))
(S/'ozet.json').write_text(json.dumps(o,ensure_ascii=False,indent=1));print('SONUC DENETIMI:','TAMAM' if o['TAMAM'] else 'EKSIK VAR, ozet.json dosyasina bak');print(json.dumps({k:o[k] for k in('son_model','A','B','hatalar','resimler','test_kareleri')},ensure_ascii=False,indent=1))
