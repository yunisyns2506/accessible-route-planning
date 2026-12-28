# Şerit metreyle ölçülmüş nesneleri kat modelinde ölçer (pencere, kapı, askı, radyatör, asansör ...) -> nesneler.json
from kenar import *
import json,warnings;warnings.filterwarnings('ignore')
S=[]
def g(oda,ad,gercek,tur,*a,**k):
    s=kenarlar(*a,**{'enk':1.2,**k});w=np.abs(s[:,1]-s[:,0])*100;n=~np.isnan(w);w=w[n]
    if len(w)<4: print(f'{oda:4s}{ad:34s} BULUNAMADI',np.nanmedian(s,0));return
    m=np.median(w);y=1.4826*np.median(abs(w-m));S.append(dict(oda=oda,ad=ad,gercek=gercek,tur=tur,model=round(float(m),1),yay=round(float(y),1),n=len(w)));print(f'{oda:4s}{ad:34s} model {m:7.1f} ±{y:.1f} ({len(w)}) metre {gercek:7.1f} fark {m-gercek:+.1f} (%{(m/gercek-1)*100:+.1f}) kenar {np.nanmedian(s,0).round(3)}')
T,A='metre','aynı tip'
# Derslik 4
for i,(a,b) in enumerate(((-8.45,-6.3),(-1.66,.48),(8.65,10.8))): g('D4',f'Geniş pencere {i+1}',217.5,T if i==0 else A,XN,Y,Z,(a,b),(1.0,3.0),(-8.2,-6.6),1)
for i,(a,b) in enumerate(((-4.75,-3.6),(2.3,3.43),(5.85,7.0))): g('D4',f'Dar pencere {i+1}',115.7,T if i==0 else A,XN,Y,Z,(a,b),(1.0,3.0),(-8.2,-6.6),1)
g('D4','Radyatör (orta)',100,T,XN,Y,Z,(.83,1.86),(.15,.65),(-8.2,-6.6),1)
for i,(a,b) in enumerate(((-4.28,-2.3),(2.72,4.71))): g('D4',f'Askı {i+1} genişlik',200,T if i==0 else A,X,Y,Z,(a,b),(1.75,1.98),(6.0,7.55),-1)
for i,(a,b) in enumerate(((-7.14,-5.64),(.0,1.49),(7.29,8.79))): g('D4',f'Kapı {i+1} kasa içi (içten)',152.5,T if i==0 else A,X,Y,Z,(a,b),(1.0,2.1),(6.0,7.55),-1)
g('D4','Öğretmen masası',130,T,Z,Y,X,(3.9,5.21),(.95,1.2),(-12.9,-9.0),1)
# kürsü odaya göre yaklaşık 12 derece çapraz duruyor: ön kenar kendi doğrultusunda ölçülür
t=np.radians(12.4);g('D4','Kürsü üst levha, ön kenar',69,T,(np.sin(t),0,np.cos(t)),Y,(np.cos(t),0,-np.sin(t)),(.818,1.515),(1.53,1.6),(-12.4,-10.55),1)
# Derslik 3
for i,(a,b) in enumerate(((-8.436,-6.304),(-1.803,.319),(8.418,10.537))): g('D3',f'Geniş pencere {i+1}',217,T if i==0 else A,XN,Y,Z,(a,b),(1.0,3.0),(-36.3,-34.9),1)
for i,(a,b) in enumerate(((-4.83,-3.7),(2.1,3.23),(5.61,6.75))): g('D3',f'Dar pencere {i+1}',116,T if i==0 else A,XN,Y,Z,(a,b),(1.0,3.0),(-36.3,-34.9),1)
g('D3','Radyatör (küçük) 1',80,T,XN,Y,Z,(-6.046,-5.242),(.15,.6),(-36.3,-34.9),1)
g('D3','Tek kanatlı kapı (K03)',92,T,ZN,Y,X,(32.02,32.92),(.2,1.9),(8.0,9.6),-1)
g('D3','Ana kapı kasa içi (K02, içten)',151.5,T,X,Y,Z,(-6.85,-5.32),(.8,2.0),(-22.6,-21.2),-1)
for i,(a,b) in enumerate(((.23,1.70),(7.43,8.89))): g('D3',f'Çift kapı K0{4+i} kasa içi',151.5,A,X,Y,Z,(a,b),(.8,2.0),(-22.6,-21.2),-1)
for i,(a,b) in enumerate(((-4.05,-2.08),(2.88,4.83))): g('D3',f'Askı {i+1} genişlik',200,A,X,Y,Z,(a,b),(1.62,1.85),(-22.6,-21.2),-1)
# Derslik 1
for i,(a,b) in enumerate(((-61.85,-59.75),(-55.17,-53.05),(-44.6,-42.45))): g('D1',f'Geniş pencere {i+1}',217.5,A,X,Y,Z,(a,b),(1.15,3.2),(48.6,50.2),-1)
for i,(a,b) in enumerate(((-58.35,-57.2),(-51.05,-49.9),(-47.65,-46.5))): g('D1',f'Dar pencere {i+1}',115.7,A,X,Y,Z,(a,b),(1.15,3.2),(48.6,50.2),-1)
g('D1','Radyatör (orta)',100,A,X,Y,Z,(-52.55,-51.52),(.35,.8),(48.6,50.2),-1)
for i,(a,b) in enumerate(((48.98,50.98),(55.98,57.96))): g('D1',f'Askı {i+1} genişlik',200,A,XN,Y,Z,(a,b),(1.85,2.02),(35.3,36.9),1)
for i,(a,b) in enumerate(((53.24,54.76),(60.52,62.03))): g('D1',f'Kapı {i+2} kasa içi (içten)',152.5,A,XN,Y,Z,(a,b),(.9,2.1),(35.3,36.9),1)
# Koridor, halka
g('Asansör','Asansör 1 net açıklık',90,T,Z,Y,X,(-8.87,-7.97),(.3,1.6),(-21,-18.6),1)
g('Asansör','Asansör 2 net açıklık',90,T,Z,Y,X,(-6.65,-5.75),(.3,1.6),(-21,-18.6),1)
g('D3 kor','Kız tuvaleti kapısı, net',100,T,XN,Y,Z,(12.63,13.635),(.2,1.9),(-21.9,-20.7),1)
g('D3 kor','Yangın dolabı',70,T,XN,Y,Z,(11.3,12.03),(.75,1.45),(-21.9,-20.7),1)
g('D3 kor','Derslik 3 sabit kanat',77.5,T,XN,Y,Z,(5.905,6.69),(.3,1.9),(-21.9,-20.75),1,pen=.015)
json.dump(S,open('nesneler.json','w'),ensure_ascii=False,indent=0)
for o in('D4','D3','D1'):
    r=[s['model']/s['gercek']-1 for s in S if s['oda']==o and s['yay']<2];print(o,len(r),'ortanca %',round(np.median(r)*100,2),'aralık',round(min(r)*100,1),round(max(r)*100,1))
