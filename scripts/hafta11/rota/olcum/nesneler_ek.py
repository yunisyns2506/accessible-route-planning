# Kenarı zayıf nesneler (askı, radyatör), Derslik 1 kapıları, öğrenci sıraları ve kolonlar arası geçitler
from kenar import *
import warnings;warnings.filterwarnings('ignore')
def g(ad,gercek,*a,**k):
    s=kenarlar(*a,**{'enk':.6,**k});w=np.abs(s[:,1]-s[:,0])*100;w=w[~np.isnan(w)];m=np.median(w) if len(w) else np.nan;y=1.4826*np.median(abs(w-m)) if len(w) else np.nan
    print(f'{ad:34s} model {m:7.1f} ±{y:.1f} ({len(w)}) metre {gercek} fark {m-gercek:+.1f} kenar {np.nanmedian(s,0).round(3)}');return m
g('D4 Askı 1',200,X,Y,Z,(-4.31,-2.30),(1.72,2.0),(6.0,7.55),-1)
g('D4 Askı 2 yükseklik',34,Y,X,Z,(1.68,2.03),(3.0,4.5),(6.0,7.55),-1)
g('D4 Radyatör orta gövde',100,XN,Y,Z,(.835,1.85),(.2,.6),(-8.2,-6.6),1,pen=.02)
g('D3 Askı 1',200,X,Y,Z,(-4.08,-2.10),(1.62,1.85),(-22.6,-21.2),-1,pen=.02)
g('D3 Askı 2',200,X,Y,Z,(2.87,4.82),(1.62,1.85),(-22.6,-21.2),-1)
for i,(a,b) in enumerate(((-61.83,-59.71),(-55.198,-53.02),(-44.61,-42.45))): g(f'D1 geniş {i+1}',217.5,X,Y,Z,(a,b),(1.1,3.2),(48.4,50.3),-1)
for i,(a,b) in enumerate(((-58.33,-57.18),(-51.02,-49.87),(-47.65,-46.5))): g(f'D1 dar {i+1}',115.7,X,Y,Z,(a,b),(1.1,3.2),(48.4,50.3),-1)
g('D1 Askı 2',200,XN,Y,Z,(56.0,58.0),(1.85,2.02),(35.3,36.9),1)
for i,(a,b) in enumerate(((-62.35,-60.8),(-55.0,-53.45),(-47.85,-46.3))): g(f'D1 kapı {i+1} koridordan',152.5,X,Y,Z,(a,b),(.4,2.1),(34.2,35.6),-1)
# sıralar: Derslik 3, uzun kenar (z boyunca), üstten
r=[]
for xa,za,zb in ((-5.2,-26.95,-25.42),(-3.7,-26.88,-25.35),(-2.5,-26.87,-25.33),(-1.4,-26.84,-25.3),(2.6,-26.7,-25.17),(-5.0,-29.4,-27.87),(-3.7,-29.45,-27.93),(-2.5,-29.44,-27.91),(-1.3,-29.41,-27.87),(1.3,-29.4,-27.87),(2.65,-29.4,-27.86)):
    s=kenarlar(Z,X,Y,(za,zb),(xa-.2,xa+.1),(.3,1.0),1,enk=.6,pen=.05);r.append(np.nanmedian(np.abs(s[:,1]-s[:,0]))*100)
r=np.array(r);print('D3 sıra uzunluğu',r.round(1),'ortanca',np.median(r).round(1),'metre 156')
# geçitler: 70-130 cm yükseklikte yatay kesit
def cap(x0,x1,z0,z1,ya=.7,yb=1.3):
    im=ciz(X,Z,Y,x0,x1,z0,z1,ya,yb,1,px=.004).astype(int);mor=(abs(im-np.array([89,0,89])).sum(2)>70);return mor
m=cap(-19.4,-15.2,-11.0,-10.75);p=m.mean(0);xs=-19.4+(np.arange(len(p))+.5)*.004;dolu=p>.5
d=np.diff(dolu.astype(int));print('geçit kesiti dolu/boş geçişleri',[(round(xs[i],3),int(v)) for i,v in zip(np.where(d)[0],d[d!=0])])
