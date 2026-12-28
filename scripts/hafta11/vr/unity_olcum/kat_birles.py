"""Yalnız değişen bölgelerin yeni ölçümünü eski ölçümle birleştirir. kat_birles.py poz | birles <085|070>"""
import sys,re,glob,numpy as np
Y='C:/spirula/is/son2/kat/';S='C:/spirula/unity_test/sonuc/';H='C:/spirula/unity_test/cikti/VrOlcum_Data/StreamingAssets/vr/'
D=[n for n in range(24) if len(np.load(Y+f'ek_{n:02d}.npy'))>=8000]  # 800 binin %1'i
if sys.argv[1]=='poz':
    L=[l for l in open('C:/spirula/is/son2/vr/kat_paketi/kat_poz.csv') if l.strip() and int(l.split(',')[0]) in D]
    open(H+'kat_poz.csv','w',newline='').writelines(L);print('olculecek bolgeler',D,'bakis',len(L))
else:
    a=sys.argv[2];R=lambda f:open(f,encoding='utf8').read().splitlines()
    e=R(S+f'onarim_oncesi/kat_{a}_800.txt');y=R(S+f'yeni_{a}.txt');ei=[i for i,l in enumerate(e) if ' cizilen ' in l];yi=[l for l in y if ' cizilen ' in l]
    assert len(ei)==len(yi)==24,(len(ei),len(yi))
    for n in D: assert e[ei[n]][:32]==yi[n][:32];print(yi[n].split('|')[0],'| once',re.search(r'ort\s+\S+',e[ei[n]])[0],re.search(r'agir\s+\S+',e[ei[n]])[0]);e[ei[n]]=yi[n]
    v=[float(x) for i in ei for x in e[i].split('|')[1].split()];m=max(v);j=[i for i,l in enumerate(e) if l.startswith('EN AGIR')][0];e[j]=f'EN AGIR {m:.1f} ms {1000/m:.0f} FPS'
    open(S+f'kat_{a}_800.txt','w',encoding='utf8').write('\n'.join(e)+'\n');print(e[j],'| 13,9 ms icinde',sum(x<=13.9 for x in v),'/',len(v))
