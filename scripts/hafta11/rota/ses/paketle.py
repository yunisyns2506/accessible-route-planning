# klip.pkl -> kat_ses.bytes (IMA ADPCM 4 bit, 22050 Hz). Kullanım: python paketle.py [kat_ses.bytes]
import pickle,struct,sys,numpy as np
from soz import S
A=[7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,60,66,73,80,88,97,107,118,130,143,157,173,190,209,230,253,279,307,337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,1552,1707,1878,2066,2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,15289,16818,18500,20350,22385,24623,27086,29794,32767];K=[-1,-1,-1,-1,2,4,6,8]
def kod(x):
    s=[int(v) for v in np.clip(np.round(x*32767),-32768,32767)]; d=ix=0; b=bytearray((len(s)+1)//2); y=[]
    for i,v in enumerate(s):
        a=A[ix]; f=v-d; c=0
        if f<0: c=8; f=-f
        t=a
        for bit in (4,2,1):
            if f>=t: c|=bit; f-=t
            t>>=1
        g=a>>3
        if c&1: g+=a>>2
        if c&2: g+=a>>1
        if c&4: g+=a
        d=max(-32768,min(32767,d-g if c&8 else d+g)); ix=max(0,min(88,ix+K[c&7])); b[i>>1]|=c<<(4*(i&1)); y.append(d)
    y=np.array(y); s=np.array(s); return bytes(b),10*np.log10((s**2.).mean()/((s-y)**2.).mean())
out=pickle.load(open('klip.pkl','rb')); keys=[k for k in S if k in out]; kb=[]; snr=[]
for k in keys: b,q=kod(out[k][0]); kb.append(b); snr.append(q)
bas=12+sum(2+len(k.encode())+12 for k in keys); ind=b''; p=bas
for k,b in zip(keys,kb): u=k.encode(); ind+=struct.pack('<H',len(u))+u+struct.pack('<iii',p,len(b),len(out[k][0])); p+=len(b)
v=b'KSES'+struct.pack('<ii',22050,len(keys))+ind+b''.join(kb); assert len(v)==p
open(sys.argv[1] if len(sys.argv)>1 else 'kat_ses.bytes','wb').write(v); print(len(keys),'söz',round(len(v)/1e6,2),'MB, en düşük SNR',round(min(snr),1),'ort',round(float(np.mean(snr)),1))
