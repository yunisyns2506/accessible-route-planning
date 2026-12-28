# Her sözü birkaç ayarla okutur, geri yazıya çevirip en az hatalı kaydı seçer -> klip.pkl
import pickle,os,numpy as np
from konusma import tts,oku; from metin import cer; from soz import S
v=[tts('fahrettin',1.12,.35,.4),tts('fahrettin',1.2,.25,.3),tts('fahrettin',1.05,.5,.6)]
def kirp(x,hz):
    p=int(hz*.01); n=len(x)//p; r=np.sqrt((x[:n*p].reshape(n,p)**2).mean(1)); k=np.where(r>.012)[0]
    a=max(0,k[0]*p-int(hz*.03)); b=min(len(x),(k[-1]+1)*p+int(hz*.05)); x=x[a:b].copy(); f=int(hz*.008); x[:f]*=np.linspace(0,1,f); g=int(hz*.03); x[-g:]*=np.linspace(1,0,g)
    y=x[np.abs(x)>.02]; x*=.13/np.sqrt((y**2).mean()); t=np.abs(x).max(); return x*min(1,.93/t)
out=pickle.load(open('klip.pkl','rb')) if os.path.exists('klip.pkl') else {}
for i,(k,al) in enumerate(S.items()):
    if k in out and out[k][2] in al: continue
    en=None
    for d in range(9):
        m=al[(d//2)%len(al)]; a=v[d%3].generate(m); x=kirp(np.array(a.samples),a.sample_rate); y=oku(x,a.sample_rate); c=cer(m,y)+.02*((d//2)%len(al)>0)
        if en is None or c<en[1]: en=(x,c,m,y)
        if c<=.021: break
    out[k]=en
    if i%25==0: print('ILERLEME',i,len(S),flush=True); pickle.dump(out,open('klip.pkl','wb'))
out={k:out[k] for k in S}; pickle.dump(out,open('klip.pkl','wb'))
c=[o[1] for o in out.values()]; print('BITTI',len(out),'temiz',sum(z<=.03 for z in c),'ort',round(float(np.mean(c)),3),'sure',round(sum(len(o[0]) for o in out.values())/22050),'sn')
for k,o in sorted(out.items(),key=lambda t:-t[1][1])[:40]: print('KOTU' if o[1]>.12 else 'IYI',round(o[1],2),'|',k,'|',o[2],'=>',o[3])
