# Bütün katın erişilebilirlik haritasını kurar: kat_rota.bytes (10 cm ızgara) + kat_rota_bilgi.json (hedefler, kapılar, sarı hat, bölgeler)
# Kullanım: python rota_verisi.py [cikti_klasoru]   (varsayılan: cikti/)
# Girdiler (girdi/ klasöründe): kat_serbest.bin (20 cm yürünebilir alan, Drive'daki vr_paketi'nden kopyalanır),
#   yuruyus_izgarasi.json (Derslik 3-4, 10 cm, 3DGS'ten), kat_plani.jpg (nokta yoğunluğu, 11 piksel/m).
# Sarı hissedilebilir yüzeyin çizgileri (SARI) modelin üstten renkli görünüşünden ölçüldü.
import json,os,struct,sys,numpy as np,cv2
from scipy import ndimage as nd
B=os.path.dirname(os.path.abspath(__file__));GIRDI=os.path.join(B,'girdi','');CIKTI=os.path.join(sys.argv[1] if len(sys.argv)>1 else os.path.join(B,'cikti'),'');os.makedirs(CIKTI,exist_ok=True)
H=.1;X0,Z0=-75.,-55.;NX,NZ=1050,1150
xs=X0+(np.arange(NX)+.5)*H;zs=Z0+(np.arange(NZ)+.5)*H;XX,ZZ=np.meshgrid(xs,zs)
def kutu(x0,x1,z0,z1): return (XX>x0)&(XX<x1)&(ZZ>z0)&(ZZ<z1)
b=open(GIRDI+'kat_serbest.bin','rb').read();g,y=struct.unpack('<ii',b[:8]);S=np.frombuffer(b[20:],'u1').reshape(y,g)>0
serb=np.kron(S,np.ones((2,2),bool))                       # 20 cm -> 10 cm
# --- kat planından koyu cisimler (sandalye, sıra, kolon, koltuk, cam bölme)
plan=cv2.imread(GIRDI+'kat_plani.jpg');hsv=cv2.cvtColor(plan,cv2.COLOR_BGR2HSV);gri=plan.max(2)
def koyu(esik):
    m=((gri<esik)&(hsv[...,1]<90)).astype('f4')
    return cv2.remap(cv2.GaussianBlur(m,(3,3),.6),((XX+75)*11-.5).astype('f4'),((60-ZZ)*11-.5).astype('f4'),cv2.INTER_LINEAR)>.42
# --- odalar
j=json.load(open(GIRDI+'yuruyus_izgarasi.json'));Z=np.array(j['zemin_mm']).reshape(j['nx'],j['nz']).T>-30000
esk=np.zeros((NZ,NX),bool);a=round((j['z0']-Z0)/H);c=round((j['x0']-X0)/H);esk[a:a+j['nz'],c:c+j['nx']]=Z
esk=nd.binary_closing(esk,np.ones((3,3)))
ODA=dict(D4=(-12.1,9.0,-6.7,7.2),D3=(-11.5,9.0,-35.4,-21.6),D1=(-62.0,-41.8,36.0,49.6))
PLT=dict(D4=(-12.1,-10.0,-7.0,7.3),D3=(-11.6,-9.4,-35.6,-21.4),D1=(-42.95,-41.1,35.7,48.25))   # kenarlar Unity test fotoğrafından ölçüldü (28.12)
# basamaklar: platforma yalnız buradan çıkılır (Derslik 3 ölçüldü: 17+15+13 cm; öbürleri aynı düzen varsayımı)
BAS=dict(D3=[(-9.7,-8.85,-22.45,-21.5),(-9.7,-8.85,-35.5,-34.8)],D4=[(-10.3,-9.1,6.45,7.3),(-10.3,-9.1,-6.95,-6.2)],D1=[(-43.65,-42.7,35.7,36.35),(-43.75,-42.7,47.2,48.25)])   # x0,x1,z0,z1; her kürsünün iki ucunda basamak var
KESYA=dict(D4=[(-10.95,-10.3,3.9,5.25),(-10.8,-10.35,3.05,3.75),(-11.3,-10.95,4.4,5.0)],D3=[(-10.75,-9.75,-25.05,-23.7),(-10.4,-9.65,-25.65,-24.9),(-10.9,-10.75,-24.7,-24.15)],D1=[(-42.75,-42.0,37.9,39.3),(-42.0,-41.65,38.3,38.9)])   # masa, kürsü, sandalye
# kat_serbest.bin duvardan pay bırakır (VR'da duvara girmemek için). Gerçek genişlik için, plandaki koyu duvar/korkuluk
# çizgisine kadar en çok 40 cm genişlet; koyu hücreyi geçme.
duvar=(cv2.remap((gri<150).astype('f4')*(hsv[...,1]<110),((XX+75)*11-.5).astype('f4'),((60-ZZ)*11-.5).astype('f4'),cv2.INTER_LINEAR)>.4)
serb_ham=serb.copy()
for _ in range(4): serb|=nd.binary_dilation(serb,nd.generate_binary_structure(2,1))&~duvar
serb&=~(nd.binary_dilation(duvar,nd.generate_binary_structure(2,1))&~serb_ham&duvar)
engel=~serb
CEP=[(-17,-12.2,11.4,20.9),(-17,-12.4,-17.4,-8.1),(-41,-36.2,22.3,31.6),(-41,-36.2,-6.4,2.8)]   # oturma köşeleri: açık renkli koltuk/sehpa
esya=koyu(120)&~kutu(-12.4,9.6,-36.2,-20.9)&~kutu(-12.4,9.6,-7.4,8.05)&~kutu(-62.3,-41.4,36,50)
for c_ in CEP: esya|=nd.binary_closing(koyu(205),np.ones((5,5)))&kutu(*c_)
def temiz(m,en_az):                                        # küçük lekeleri at
    L,n=nd.label(m,np.ones((3,3)));s=np.bincount(L.ravel());s[0]=0;return s[L]>=en_az
esya=temiz(esya,5);engel|=esya
# halkadaki cam bölmeler ve yuvarlak kolonlar (plandan ölçülen yerler)
for x0_,x1_,zc in((-41.3,-37.2,31.82),(-41.3,-37.0,25.02),(-41.3,-36.9,2.98),(-41.3,-36.85,-3.85),(-16.1,-12.0,18.0),(-16.1,-12.0,11.25),(-15.65,-12.1,-10.8),(-15.6,-11.7,-17.65)): engel|=kutu(x0_,x1_,zc-.11,zc+.11)
for xc,zc in((-36.3,32.2),(-36.15,25.0),(-36.0,-3.86),(-36.2,17.9),(-17.0,18.0),(-17.0,32.5),(-17.0,25.2),(-16.65,-3.65),(-16.64,-10.91),(-16.55,-18.09)): engel|=np.hypot(XX-xc,ZZ-zc)<.18
for o in('D4','D3'):
    q=kutu(*ODA[o]);engel[q]=(~esk)[q]
for o in ODA:                                              # sandalye ve sıralar: plandaki koyu bloklar
    q=kutu(*ODA[o])&~kutu(*PLT[o]);engel|=temiz(nd.binary_closing(koyu(175),np.ones((4,4))),9)&q&kutu(ODA[o][0]+(1 if o!='D1' else -9),ODA[o][1]-(1 if o=='D1' else -9),ODA[o][2]+.6,ODA[o][3]-.6)
platform=np.zeros_like(engel);basamak=np.zeros_like(engel)
for o,p in PLT.items():
    q=kutu(*p);platform|=q;engel[q]=False
    for e_ in KESYA[o]: engel|=kutu(*e_)
    for b_ in BAS[o]: basamak|=kutu(*b_)
# platform kenarı (basamak dışında geçilmez)
ic=nd.binary_erosion(platform,np.ones((3,3)));kenar=platform&~ic
for o,p in PLT.items():
    kx=p[1] if o!='D1' else p[0];engel|=kutu(kx-.12,kx+.12,p[2],p[3])&~basamak
    if o=='D1': engel|=kutu(p[0],p[1],p[3]-.1,p[3]+.12)
# --- duvar bantları + kapılar
engel|=kutu(-12.6,9.8,7.3,8.0)|kutu(-12.6,9.8,-21.65,-20.85)|kutu(-63,-41.2,35.0,36.0)
engel|=kutu(-12.7,-12.1,-7.4,8)|kutu(-12.6,-11.6,-36.2,-20.85)
# modelde açık duran kapı kanatları
engel|=kutu(-5.32,-5.12,-21.6,-20.1)|kutu(-47.78,-47.62,34.5,35.4)
KAPI=[ # kimlik, ad, merkez x,z, yön (kapıdan içeri), açıklık bandı (m), tek kanat net cm, iki kanat cm, kaynak
 dict(id='K_D4',modeldeKapali=True,ad='Derslik 4 kapısı',x=-5.95,z=7.6,ix=0,iz=-1,genislik_cm=74.5,cift_cm=152.5,kaynak='şerit metre (Hafta 6)'),
 dict(id='K_D3',ad='Derslik 3 kapısı',x=-5.62,z=-21.25,ix=0,iz=-1,genislik_cm=74.0,cift_cm=151.5,kaynak='şerit metre (Hafta 8)'),
 dict(id='K_D1',ad='Derslik 1 kapısı',x=-47.27,z=35.5,ix=0,iz=1,genislik_cm=74.0,cift_cm=151.5,kaynak='aynı tip kapı; metreyle ölçülmedi, modelde ~70 cm'),
]
kapi=np.zeros_like(engel);muaf=np.zeros_like(engel)
for k in KAPI:
    q=kutu(k['x']-.4,k['x']+.4,k['z']-.55,k['z']+.55);engel&=~q;kapi|=q
    muaf|=kutu(k['x']-.45,k['x']+.45,k['z']-1.05,k['z']+1.05)
# tek hücrelik gürültü
engel|=nd.binary_closing(engel,np.ones((2,2)))&~kapi
engel&=~basamak                                            # basamak yolu açık
serbest=~engel
L,n=nd.label(serbest);ana=L[int((9.5-Z0)/H),int((-18-X0)/H)];serbest=(L==ana)|(platform&serbest)
L,n=nd.label(serbest);serbest=L==L[int((9.5-Z0)/H),int((-18-X0)/H)]
# --- açıklık (en yakın engele uzaklık); tekerlekli sandalye için platform kenarı da engeldir
ac_y=nd.distance_transform_edt(serbest)*H-H/2
sand=serbest&~platform&~basamak;ac_s=nd.distance_transform_edt(sand)*H-H/2
# --- sarı hissedilebilir yüzey (haritadan ölçülen düz hatlar)
SARI=[[-17.8,-20.9,-17.8,33.7],[-35.1,-6.6,-35.1,33.6],[-34.9,4.7,-17.8,4.7],[-35.1,33.6,-17.8,33.7],[-17.8,9.7,14.0,9.7],[-17.8,-19.17,14.7,-19.17],
 [-67.3,4.5,-35.1,4.6],[-67.3,33.5,-35.1,33.6],[14.0,9.7,14.0,8.2],[14.7,-19.17,14.7,-20.4],[-67.3,4.5,-67.3,5.9],[-67.3,33.5,-67.3,34.8],
 [-17.8,19.1,-14.0,19.1],[-17.8,-9.6,-14.3,-9.6],[-17.8,-15.4,-15.5,-15.4],[-38.5,29.9,-35.1,29.9],[-39.0,23.7,-35.1,23.7],[-38.5,.9,-35.1,.9],[-38.2,-5.2,-35.1,-5.2],
 [-18.9,-8.3,-17.8,-8.3],[-18.9,-6.2,-17.8,-6.2],
 [-13.2,9.7,-13.2,8.4],[-13.1,-19.17,-13.1,-20.6],[-40.1,4.6,-40.1,5.9],[-40.2,33.6,-40.2,34.9],
 [-6.0,9.7,-6.0,8.7],[-5.9,-19.17,-5.9,-20.1],[-47.0,33.6,-47.0,34.6],[-47.0,4.6,-47.0,5.7]]
sari=np.zeros_like(engel)
for x0,z0,x1,z1 in SARI:
    dx,dz=x1-x0,z1-z0;t=np.clip(((XX-x0)*dx+(ZZ-z0)*dz)/(dx*dx+dz*dz),0,1);sari|=np.hypot(XX-x0-t*dx,ZZ-z0-t*dz)<.2
sari&=serbest
tur=np.zeros((NZ,NX),'u1');tur[serbest]=1;tur[sari]=2;tur[serbest&platform]=3;tur[serbest&basamak]=4;tur[serbest&muaf]=5;tur[serbest&kapi]=6
zemin_ici=(serb|(esk&(kutu(*ODA['D3'])|kutu(*ODA['D4']))))
for o in ODA: zemin_ici|=kutu(*ODA[o])
esya_h=zemin_ici&~serbest&~kutu(-12.6,9.8,7.15,8.0)&~kutu(-12.6,9.8,-21.65,-20.85)&~kutu(-63,-41.2,35.0,36.0);tur[esya_h]=7   # eşya: geçilmez ama alçak
ac=lambda a:np.clip(np.round(a*50),0,250).astype('u1')   # 2 cm birim
with open(CIKTI+'kat_rota.bytes','wb') as f: f.write(b'KRT1'+struct.pack('<iifff',NX,NZ,X0,Z0,H)+tur.tobytes()+ac(np.where(serbest,ac_y,0)).tobytes()+ac(np.where(sand,ac_s,0)).tobytes())
HEDEF=[
 dict(id='ASANSOR',ad='Asansör',tur='asansor',noktalar=[[-18.7,-6.2],[-18.7,-8.35]],yedek=[[-17.2,-7.2]],kapilar=[[-19.45,-6.2],[-19.45,-8.4]],not_='Kapısı 90 cm, kabini 130x150 cm.'),
 dict(id='D1',ad='Derslik 1',tur='derslik',noktalar=[[-45.6,40.5]],not_=''),
 dict(id='D2',ad='Derslik 2 (kapı önü)',tur='derslik',noktalar=[[-47.0,5.3]],kapilar=[[-47.0,6.6]],not_='İçi çekilmedi, rota kapının önünde biter.'),
 dict(id='D3',ad='Derslik 3',tur='derslik',noktalar=[[-8.2,-26.5]],not_=''),
 dict(id='D4',ad='Derslik 4',tur='derslik',noktalar=[[-8.2,1.5]],not_=''),
 dict(id='WC',ad='En yakın tuvalet',tur='tuvalet',noktalar=[[-13.13,-20.3],[-13.28,-8.45],[-13.46,8.3],[-39.6,5.85],[-39.63,34.9],[-39.77,22.45],[-39.3,-6.25],[-13.62,20.55]],engelli=[[-39.6,5.85],[-39.77,22.45]],kapilar=[[-13.13,-21.04],[-13.28,-7.70],[-13.46,7.54],[-39.59,6.62],[-39.63,35.64],[-39.77,21.69],[-39.29,-7.0],[-13.62,21.30]],etiket=['kadın','erkek','kadın','erkek ve engelli','erkek','kadın ve engelli','kadın','erkek'],not_='Otomatik cam kapı, açıkken 100 cm (şerit metre). Tekerlekli sandalye işareti yalnız Derslik 2 bloğundaki iki kapıda var'),
 dict(id='MERDIVEN',ad='Merdiven (üst kat)',tur='merdiven',noktalar=[[-34.75,7.2]],kapilar=[[-31.0,7.2]],not_='Tekerlekli sandalye için uygun değil, üst kata asansörle çıkılır.'),
 dict(id='UST_KAT',ad='Üst kata çıkış',tur='ustkat',noktalar=[[-34.75,7.2],[-18.7,-6.2],[-18.7,-8.35]],kapilar=[[-31.0,7.2],[-19.45,-6.2],[-19.45,-8.4]],not_='Yürüyen merdiveni de kullanır, tekerlekli sandalye asansöre gider.'),
 dict(id='KURSU4',ad='Derslik 4 kürsüsü',tur='kursu',noktalar=[[-10.6,2.5]],yedek=[[-9.0,2.5]],not_='45 cm yüksek platform, 3 basamak, rampa yok.'),
 dict(id='KURSU3',ad='Derslik 3 kürsüsü',tur='kursu',noktalar=[[-10.5,-26.6]],yedek=[[-8.9,-26.6]],not_='45 cm yüksek platform, 3 basamak (17+15+13 cm), rampa yok.'),
 dict(id='DINLENME',ad='Dinlenme alanı',tur='dinlenme',noktalar=[[-15.6,-13.3],[-15.6,14.6],[-37.6,27.5],[-37.6,-.6]],not_=''),
]
BOLGE=[['Derslik 4',*ODA['D4']],['Derslik 3',*ODA['D3']],['Derslik 1',*ODA['D1']],['Derslik 4 koridoru',-16.6,16,7.6,11],['Derslik 3 koridoru',-16.6,17,-21.5,-17.9],['Derslik 1 koridoru',-69,-37,32.4,36],['Derslik 2 koridoru',-69,-37,3.4,6.6],
 ['kuzey köprüsü',-34.2,-19,32.5,36.3],['orta köprü (kuzey)',-34.2,-19,8.6,10.6],['orta köprü (güney)',-34.2,-19,3.6,5.8],['halkanın doğu kolu',-19.2,-12,-21,36.3],['halkanın batı kolu',-41.2,-34,-7,36.3]]
json.dump(dict(surum='2026-12-28',birim='metre, Unity x-z',hedefler=[{('not' if k=='not_' else k):([c for p in v for c in p] if k in('noktalar','yedek','engelli','kapilar') else v) for k,v in h.items()} for h in HEDEF],kapilar=KAPI,
 bolgeler=[dict(ad=b_[0],x0=b_[1],x1=b_[2],z0=b_[3],z1=b_[4]) for b_ in BOLGE],sari=[c for s in SARI for c in s]),open(CIKTI+'kat_rota_bilgi.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('serbest m2',serbest.sum()*H*H,'sandalye m2',sand.sum()*H*H,'sari m',sum(np.hypot(s[2]-s[0],s[3]-s[1]) for s in SARI))
for esik in(.35,.45,.6,.75):
    m=(sand&(ac_s>=esik))|((tur>=5)&serbest);L,n=nd.label(m,np.ones((3,3)));k=L[int((9.5-Z0)/H),int((-18-X0)/H)]
    print('aciklik>=',esik,'ulasilan alan',round((L==k).sum()*H*H),{h['id']:[bool(L[int((p[1]-Z0)/H),int((p[0]-X0)/H)]==k) for p in h['noktalar']] for h in HEDEF})
R=np.zeros((NZ,NX,3),'u1')+30;ren={1:(235,235,235),2:(0,200,240),3:(210,170,220),4:(200,80,220),5:(190,240,190),6:(80,200,80),7:(120,110,100)}
for t,cc in ren.items(): R[tur==t]=cc
R[(ac_s<.45)&(tur==1)&~platform]=(200,205,255)
for h in HEDEF:
    for p in h['noktalar']: cv2.circle(R,(int((p[0]-X0)/H),int((p[1]-Z0)/H)),5,(0,0,230),-1)
cv2.imwrite(CIKTI+'harita_onizleme.png',cv2.resize(R[::-1][180:1080,50:930],None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST))
