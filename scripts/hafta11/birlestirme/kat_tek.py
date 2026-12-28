"""Hazır parçaları tek modelde toplar (işlemcide): python3 kat_tek.py <çıktı adı> <yeni parçalar, öncelik sırasıyla>
Her yer tek parçaya ait olur, üst üste binme olmaz: puan = max(o parçanın kamera yoluna uzaklık, 2 m) + 0,6 x sıra; en küçük puan kazanır.
Eski D3/D4 sınıfları kendi odasını, eski koridorlar yeni çekimin olmadığı yeri doldurur."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'/content')
import pycolmap,kat_birlestir as B
from yassi import yassilt
from matplotlib.path import Path as Pt
from scipy.spatial import cKDTree
Y=next(Path('/content/drive/MyDrive').glob('Hafta 11*'));C=Y/'cekim';ESKI=Y/'birlestirme_prova';cik,YENI=sys.argv[1],sys.argv[2:];O=Path('/content/tek');O.mkdir(exist_ok=True)
J=json.loads((Y/'referans/referans.json').read_text());bil=lambda T,S:(T[0]*S[0],T[1]@S[1],T[0]*T[1]@S[2]+T[2]);ters=lambda T:(1/T[0],T[1].T,-T[1].T@T[2]/T[0]);al=lambda j:(j['g'],np.array(j['Q']),np.array(j['d']))
def yeni(a):
    j=json.loads((C/a/'yerlesim.json').read_text());cam=np.array(j['kameralar'])[:,[0,2]]
    if a!='d4_uc': return B.oku(C/a/f'{a}_unity.ply'),cam
    d=C/'d4_uc_1m/outputs/d4_uc_1m';w=json.loads((d/'scene_transform.json').read_text())['world_from_train']   # kullanıcı 1 milyonluğu seçti; aynı kamera yolu
    T=bil(al(j['sfm_unity']),ters((float(w['scale']),np.array(w['rotation']['matrix_3x3']),np.array(w['translation']))));return B.donustur(B.oku(sorted(d.glob('step-*.ckpt/splat.ply'))[-1]),*T).astype('f4'),cam
# geçiş yerleri (Unity x,z): iki modelin parlaklığı burada ortak bakışlardan ölçülüp 6 m içinde yumuşakça eşitlenir
GECIS=[('halka1','d4_koridor',(-15,9.5)),('d4_koridor','d4_uc',(-7,9.5)),('halka1','halka2',(-17.5,-13)),('halka1','halka2',(-34.8,6)),('halka1','halka2',(-20.5,4.8)),('halka2','d3_uc2',(-14.5,-19.4)),('halka2','d2_koridor',(-38,4.8)),('halka1','d1_koridor',(-38,33.5)),('ortak','d4_koridor',(-15,9.5)),('ortak','d3_koridor',(-14.5,-19.4)),('kat25','d3_koridor',(-14.5,-19.4))]
# Derslik 4 koridoru (25.12): zemindeki lekeler ve yeşil duvar lekesi eski koridordan geliyordu. x<-7 giriş eski (doğuya da net), gerisi ve tavan d4_uc; yalnız AÇIK kapı eskiden (yeni çekimde kapı kapalı)
D4_KUTU=(-15,22,7.2,11.9)
d4_eski=lambda P:((P[:,0]<-7)&~((P[:,1]>2.7)&(P[:,0]>-11)))|((P[:,0]>-8)&(P[:,0]<-4.2)&(P[:,2]<8.9)&(P[:,1]>.02)&(P[:,1]<2.45))
# sınıf duvarları (Unity z): sınıf ile koridorun aynı duvarı iki modelde iç içe geçmişti. Sınıf yüzü 25 cm içeri alınır, koridor yüzü kesilmeden kalır, eski yapay levha kullanılmaz
DUVAR={'d4_sinif':7.55,'d3_sinif':-21.23}
D4_YUZ,D4_X=7.38,(-12.6,10.2)   # koridor duvarının arka yüzü sınıfa taşıp mavi lekeler yapıyordu (26.12)
def sinif_cek(S,z0,a=.25):
    S=S[S[:,2]<z0+.15].copy();z=S[:,2];m=z>z0-.65;z[m]=z0-.65+(z[m]-z0+.65)*(1-a/.65);return S
# Derslik 1'in içi (24.12 gecesi): koridor duvarı 2 cm üst üste geldi; duvar çizgisinin kuzeyi sınıf modelinden, güneyi koridordan
D1_ODA=[(-62.95,35.27),(-40.5,35.53),(-40.5,75),(-62.95,75)]
def d1_ic(k=np.zeros(3)):
    '''Yalnız odanın içi; koridora bakan yüz iki kez görünmesin diye sınıf yüzü 8 cm içeri alınır'''
    S=B.oku(C/'d1_sinif/d1_sinif_unity.ply');S=S[Pt(D1_ODA).contains_points(S[:,[0,2]])&(B.opk(S)>.02)&(np.exp(S[:,7:10]).max(1)<8)].astype('f4');u=S[:,2]-(35.27+(S[:,0]+62.95)*.26/22.45);m=u<.6;S[m,2]+=(.08*(1-u[m]/.6)).astype('f4');S[:,:3]+=k.astype('f4');return S
def ham_d4():
    '''Derslik 4 koridorunun duvarı kesilmemiş ilk hali (Hafta 7)'''
    H7=next(Path('/content/drive/MyDrive').glob('Hafta 7*'));b=json.loads((H7/'spirula_birlesik/birlestir_b3k.json').read_text())['koridor'];p=max((H7/'spirula_koridor/outputs/koridor_b2').glob('step-*.ckpt/splat.ply'),key=lambda p:p.stat().st_mtime)
    H=B.donustur(B.oku(p),float(b['g']),np.array(b['Q']),np.array(b['d'])).astype('f4');return H[Pt([(-21,-6.2),(-15.6,-6.2),(-15.6,7.25),(12,7.25),(12,12.5),(-21,12.5)]).contains_points(H[:,[0,2]])]
def yaz1(P,p):
    """SH1 olarak yazar (yeni modeller zaten SH1); dosya yarıdan küçük"""
    ad=['x','y','z','f_dc_0','f_dc_1','f_dc_2']+[f'f_rest_{i}' for i in range(9)]+['opacity','scale_0','scale_1','scale_2','rot_0','rot_1','rot_2','rot_3'];k=[0,1,2,3,4,5]+[14+15*c+j for c in range(3) for j in range(3)]+list(range(6,14))
    with open(p,'wb') as f: f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\n'%len(P)+''.join(f'property float {a}\n' for a in ad)+'end_header\n').encode());f.write(P[:,k].astype('<f4').tobytes())
def eski(k):
    r=pycolmap.Reconstruction(str(Y/'referans'/k));g,Q,d=al(J['sfm_unity'][k]);X=np.array([i.projection_center() for i in r.images.values() if i.has_pose]);return (g*X@Q.T+d)[:,[0,2]]
# ilk 6: kullanıcının gösterdiği bozuk yerler; sonrakiler sınıf duvarları, köşeler, geçişler
BAK=[((-34.8,1.4,8),(-34.8,1.3,20)),((-34.8,1.4,28),(-34.8,1.3,15)),((-34,1.4,4.8),(-20,1.3,4.8)),((-34,1.4,9.4),(-20,1.3,9.4)),((-17.6,1.4,2),(-30,1.0,2)),((-13,1.4,9.6),(0,1.3,9.6)),((-1,1.4,9.6),(-12,1.3,9.6)),((8,1.4,9.6),(-4,1.3,9.6)),((-1.3,1.4,0),(-6,1.3,7.6)),((-13,1.4,-19.4),(0,1.3,-19.4)),((2,1.4,-19.4),(-10,1.3,-19.4)),((0,1.4,-28),(-6,1.3,-21)),((-17.3,1.4,9.5),(-17.3,1.3,0)),((-17.3,1.4,-6),(-17.3,1.3,-15)),((-17.3,1.4,12),(-17.3,1.3,25)),((-17.3,1.4,30),(-17.3,1.3,15)),((-34.8,1.4,4.8),(-45,1.3,4.8)),((-45,1.4,4.8),(-34,1.3,4.8)),((-34.8,1.4,33.6),(-45,1.3,33.6)),((-45,1.4,33.6),(-34,1.3,33.6)),((-46.9,1.5,33.4),(-46.9,1.3,40)),((-43,1.5,37.5),(-56,1.1,46)),((-61,1.6,48),(-45,1.1,38)),((-46.5,1.5,40),(-46.9,1.2,33))]
def onizle(M,ad):
    D=lambda g,h:B.bak(g,h,W=1280,H=720,fov=90,ayna=True);G=[D(g,h) for g,h in BAK]
    g=[B.ciz(M,c)[0] for c in G];B.kay(np.vstack([np.hstack(g[a:a+2]) for a in range(0,len(g),2)]),C.parent/f'{ad}_dikisler.jpg')
if __name__=='__main__':
    par={a:yeni(a) for a in YENI};KAY={}
    for a,k in (('d4_koridor','k4'),('d3_koridor','k3')):
        if 'kat25' in YENI: continue   # iki koridorun da tamamı yeni eğitimden; eski Derslik 3 koridoru 11 nokta verip kat25'in rengini %20 koyultuyordu
        P=ham_d4() if a=='d4_koridor' else B.oku(ESKI/f'{a}_unity.ply');cam=eski(k);l,h=np.percentile(P[B.opk(P)>.5][:,[0,2]],[2,98],0);ic=((cam>l-3)&(cam<h+3)).all(1);print(a,'kamera',cam.min(0).round(1),cam.max(0).round(1),'kapsam içinde %',round(ic.mean()*100),flush=True);par[a]=(P,cam[ic])
    for a,b,o in GECIS:   # geçişte ölçülen küçük kayma giderilir; yalnız öteleme (dönme uzun koridorun zeminini eğer)
        if a not in par or b not in par or b.startswith('halka') or b in('d4_koridor','d3_koridor'): continue   # eski koridorlar sabit: sınıflar onlara bağlı
        T,i=B.ince_ayar(par[b][0],par[a][0],lambda X:(np.hypot(X[:,0]-o[0],X[:,2]-o[1])<6)&(X[:,1]>-.3)&(X[:,1]<3.2),(.05,3.,.3));print('hiza',b,'->',a,i,flush=True)
        if T: c=np.array([o[0],1.,o[1]]);k=T[0]*T[1]@c+T[2]-c;print('   öteleme cm',(k*100).round(1),flush=True);KAY[b]=KAY.get(b,0)+k;par[b][0][:,:3]+=k.astype('f4');par[b]=(par[b][0],par[b][1]+k[[0,2]])
    for a,b,o in GECIS:
        if a not in par or b not in par: continue
        o=np.array(o);rng=np.random.default_rng(0);v=[]
        for k in(a,b):
            c=par[k][1];c=c[np.linalg.norm(c-o,axis=1)<4]
            if len(c): v+=B.bakis_yol(np.c_[c[:,0],np.full(len(c),1.35),c[:,1]],12,rng)
        yer={k:np.linalg.norm(par[k][0][:,[0,2]]-o,axis=1) for k in(a,b)};yak={k:par[k][0][yer[k]<25] for k in(a,b)}
        g,h,i=B.olc(yak[a],yak[b],v) if v else (0,0,{'uygulandi':False});print('renk',a,b,o,i,flush=True)
        if i['uygulandi']: A_,B_=B.esitle(par[a][0],par[b][0],yer[a],yer[b],g,h,6.);par[a]=(A_,par[a][1]);par[b]=(B_,par[b][1])
    ad=list(par);T=[cKDTree(par[a][1]) for a in ad];oda=[]
    for k,v in J['odalar'].items(): v=np.array(v);v[v[:,1]>v[:,1].mean(),1]=DUVAR[k]-.3;oda.append(Pt(v))
    SIN=(C/'d1_sinif/yerlesim.json').exists()
    k1=KAY.get('d1_koridor',np.zeros(3))   # sınıf koridora bağlı: koridor ne kadar kaydıysa o da kayar
    D1=None;q=np.array(D1_ODA)+k1[[0,2]]
    if SIN and ({'ortak','kat25'}&set(YENI)):   # ortak eğitimde koridor yer değiştirdi: sınıf içi de aynı dönme+ötelemeyle taşınır (d1_ortak.py)
        j=json.loads((C/'ortak/d1_kayma.json').read_text());D1=(1.,np.array(j['Q']),np.array(j['d']));q=(np.c_[q[:,0],np.zeros(len(q)),q[:,1]]@D1[1].T+D1[2])[:,[0,2]]
    if SIN: oda.append(Pt(q))
    cik_P=[];renk=[]
    for i,a in enumerate(ad):
        P=par[a][0];X=P[:,[0,2]];s=np.stack([np.maximum(t.query(X,workers=4)[0],2)+.6*k for k,t in enumerate(T)]);m=(s.argmin(0)==i)&(B.opk(P)>.02)&(np.exp(P[:,7:10]).max(1)<8)&(s.min(0)<60)
        if 'kat25' in par:   # 25.12 çekimi: Derslik 4 koridorunun tamamı yeni modelden (kapı bu çekimde açık), eski koridor hiç karışmaz
            x0,x1,z0,z1=D4_KUTU;kutu=(X[:,0]>x0)&(X[:,0]<x1)&(X[:,1]>z0)&(X[:,1]<z1);iyi=(B.opk(P)>.02)&(np.exp(P[:,7:10]).max(1)<8)
            m=np.where(kutu,iyi&(a=='kat25'),m)
        elif 'd4_uc' in par:
            x0,x1,z0,z1=D4_KUTU;kutu=(X[:,0]>x0)&(X[:,0]<x1)&(X[:,1]>z0)&(X[:,1]<z1);iyi=(B.opk(P)>.02)&(np.exp(P[:,7:10]).max(1)<8)
            m=np.where(kutu,iyi&(d4_eski(P) if a=='d4_koridor' else ~d4_eski(P) if a=='d4_uc' else False),m)
        for o in oda: m&=~o.contains_points(X)
        P=P[m]
        if a=='kat25': P,yn=yassilt(P,D4_YUZ,1,*D4_X,k=1.8);print('Derslik 4 duvarı: inceltilen koridor noktası',yn,flush=True)
        cik_P.append(P);renk+= [i]*len(P);print(f'{a}: {len(P)} -> {int(m.sum())}',flush=True)
    for a in('d4_sinif','d3_sinif'):
        P=sinif_cek(B.oku(ESKI/f'{a}_unity.ply'),DUVAR[a]);kd=Path('/content/yerlesim')/f'{a}_kayma.json';P[:,:3]+=np.array(json.loads(kd.read_text())['d'],'f4') if kd.exists() else 0;print(a,'kayma',kd.exists())
        if a=='d4_sinif' and 'kat25' in par: P,yn=yassilt(P,D4_YUZ,-1,*D4_X,k=1.8);print('Derslik 4 duvarı: inceltilen sınıf noktası',yn,flush=True)
        cik_P.append(P);renk+=[len(ad)]*len(P);print(a,len(P),flush=True)
    if SIN: P=d1_ic(k1);P=B.donustur(P,*D1).astype('f4') if D1 else P;cik_P.append(P);renk+=[len(ad)+1]*len(P);print('d1_sinif',len(P),flush=True)
    M=np.concatenate(cik_P);print('TOPLAM',len(M),flush=True);yaz1(M,O/f'{cik}.ply')
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    k=np.flatnonzero((B.opk(M)>.5)&(M[:,1]>-.3)&(M[:,1]<2.2));k=np.random.default_rng(0).choice(k,min(len(k),1500000),False);fig,ax=plt.subplots(1,2,figsize=(26,17))
    ax[0].scatter(M[k,0],M[k,2],c=np.clip(.5+B.C0*M[k,3:6],0,1),s=.15);sc=ax[1].scatter(M[k,0],M[k,2],c=np.array(renk)[k],s=.15,cmap='tab10',vmin=0,vmax=9)
    for i,a in enumerate(ad): ax[1].plot([],[],'o',color=plt.cm.tab10(i/9),label=a)
    ax[1].plot([],[],'o',color=plt.cm.tab10(len(ad)/9),label='eski D3/D4 sınıfları');ax[1].plot([],[],'o',color=plt.cm.tab10((len(ad)+1)/9),label='Derslik 1 içi');ax[1].legend(fontsize=14)
    for x in ax: x.set_xlim(-76,22);x.set_ylim(-40,62);x.set_aspect('equal')
    ax[0].set_title('üstten görünüş');ax[1].set_title('hangi yer hangi modelden');fig.tight_layout();fig.savefig(C.parent/f'{cik}_ustten.png',dpi=70)
    onizle(M,cik)
    print('TEK MODEL BITTI',flush=True)
