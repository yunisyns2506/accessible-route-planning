# Unity'de "KatRota > Ölçüm verisi çıkar" menüsünün yazdığı nokta dosyasını okur (Unity projesinde Olcum/kat_nokta.bin).
# Yol: OLCUM_NOKTA ortam değişkeni, yoksa bu klasördeki kat_nokta.bin
import os,numpy as np
F=os.environ.get('OLCUM_NOKTA',os.path.join(os.path.dirname(os.path.abspath(__file__)),'kat_nokta.bin'))
dt=np.dtype([('p','<i4',3),('a','u1'),('c','u1',3),('s','u1',3),('q','i1',4)])
def yukle():
    n=np.fromfile(F,'<i4',1,offset=4)[0]; return np.fromfile(F,dt,n,offset=8)
