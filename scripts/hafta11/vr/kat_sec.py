"""kat.ply + kat_bolgeler.bin yazar. kat_sec.py <bölge başına en çok nokta>"""
from kat_onar import *
import struct
TR={'bati':'batı','dogu':'doğu','koprusu':'köprüsü','Halka doğu -1':'Halka doğu (Derslik 3 tarafı)','Halka doğu 0':'Halka doğu (orta)','Halka batı 0':'Halka batı (güney)'}
def tr(a):
    for k,v in TR.items(): a=a.replace(k,v)
    return a
def main():
    KMX=int(sys.argv[1]);D=O+'vr/kat_paketi/';os.makedirs(D,exist_ok=True);kay=O+'hafta11_son_model_v2.ply'
    L=[liste(n)[:KMX] for n in range(len(AD))];u=np.zeros(10372317,bool)
    for l in L: u[l]=True
    sec=np.flatnonzero(u);yeni=np.full(len(u),-1,'i8');yeni[sec]=np.arange(len(sec))
    with open(kay,'rb') as f:
        h=b''
        while not h.endswith(b'end_header\n'): h+=f.readline()
    H=np.memmap(kay,'<f4','r',len(h),(len(u),h.count(b'property ')))
    with open(D+'kat.ply','wb') as f:
        f.write(h.replace(b'element vertex %d'%len(u),b'element vertex %d'%len(sec)))
        for a in range(0,len(sec),500000): f.write(np.ascontiguousarray(H[sec[a:a+500000]]).tobytes())
    bas=8+sum(4+len(tr(a).encode())+16+4+8 for a in AD);yer=bas;o=struct.pack('<ii',0x4B415431,len(AD))
    for a,l in zip(AD,L): b=tr(a).encode();o+=struct.pack('<i',len(b))+b+struct.pack('<4fiq',*K[a],len(l),yer);yer+=4*len(l)
    assert len(o)==bas
    with open(D+'kat_bolgeler.bin','wb') as f:
        f.write(o)
        for l in L: v=yeni[l];assert (v>=0).all();f.write(v.astype('<u4').tobytes())
    np.save(Y+'sec.npy',sec);print(len(sec),'nokta',round(os.path.getsize(D+'kat.ply')/1e6),'MB, liste',round(yer/1e6),'MB',[len(l) for l in L])
if __name__=='__main__': main()
