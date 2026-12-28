"""Sınıf duvarlarının onarımı: sınıf modeli kapıları kesilmeden alınır, duvar derinliği sıkıştırılıp koridor yüzünün arkasına çekilir.
u = duvar çizgisine uzaklık; sınıf tarafı artı. Eğitim yok, uydurma nokta yok."""
from ortak import *
from yassi import _R,_q
def sikistir(u,a0,a1,b0,ust):
    """[a0,ust] derinliği tek yönlü olarak [b0,ust]'e; a0..a1 arası (duvarın arkası) b0'a yakın toplanır"""
    v=u.copy();m=u<ust;v[m]=b0+(np.clip(u[m],a0,None)-a0)*(ust-b0)/(ust-a0);return v
def incelt(P,u,sinir,n,ince=.01,k=1.8,der=1.2):
    """u'ya göre 'sinir'in öteki tarafına taşan noktaları n (duvar dikmesi, xz) yönünde inceltir; nokta silmez"""
    P=P.copy();N=np.array([n[0],0,n[1]]) if len(n)==2 else np.array(n);R=_R(P[:,10:14].astype(float));s=np.sqrt(((R.transpose(0,2,1)@N)**2*np.exp(2*P[:,7:10].astype(float))).sum(1))
    d=u-sinir;m=np.flatnonzero((d<der)&(d-k*s<0));L=R[m]*np.exp(P[m,7:10].astype(float))[:,None,:];h=np.maximum(ince,d[m]/k);o=np.minimum(1,h/np.maximum(s[m],1e-6))
    c=np.einsum('i,mij->mj',N,L);L=L-N[None,:,None]*((1-o)[:,None]*c)[:,None,:];w,v=np.linalg.eigh(L@L.transpose(0,2,1));v[np.linalg.det(v)<0,:,0]*=-1
    P[m,7:10]=np.log(np.sqrt(np.maximum(w,1e-10)));P[m,10:14]=_q(v);P[m,:3]+=(np.maximum(0,k*h-d[m])[:,None]*N).astype('f4');return P,len(m)
def cizgi(p,q):
    p,q=np.array(p,float),np.array(q,float);t=(q-p)/np.linalg.norm(q-p);n=np.array([-t[1],t[0]]);return p,t,n
def uz(P,c): return (P[:,[0,2]]-c[0])@c[2]
def oda_al(H,c,x0,x1,a0,b0,ust,arka):
    """H'nin duvar önündeki odası + duvarın içindeki kapılar; uçlar x0..x1"""
    u=uz(H,c);P=H[(u>a0)&(H[:,0]>x0)&(H[:,0]<x1)&(u<arka)].copy();u=uz(P,c);v=sikistir(u,a0,0,b0,ust);P[:,[0,2]]+=((v-u)[:,None]*c[2]).astype('f4');return incelt(P,v,b0-.005,c[2])
def bol(P,m,enb=.2):
    """Seçili büyük noktaları küçük parçalara böler (görünüş aynı kalır); çizim sırası merkeze göre olduğundan duvarın önüne geçmesinler"""
    Q=P[m];K=P[~m]
    for _ in range(14):
        s=np.exp(Q[:,7:10]);e=s.argmax(1);b=s.max(1)>enb
        if not b.any(): break
        A,D=Q[~b],Q[b];e=e[b];i=np.arange(len(D));o=_R(D[:,10:14].astype(float))[i,:,e]*(s[b].max(1)*.72)[:,None];D[i,7+e]+=np.log(.69);X,Y=D.copy(),D.copy();X[:,:3]+=o.astype('f4');Y[:,:3]-=o.astype('f4');Q=np.concatenate([A,X,Y])
    return np.concatenate([K,Q]),len(Q)
def kutula(P,kut,k=2.2):
    """noktaların kuyruğu x0,x1,y0,y1 kutusunun dışına taşmasın"""
    x0,x1,y0,y1=kut
    for n,u in ((np.array([1.,0,0]),P[:,0]-x0),(np.array([-1.,0,0]),x1-P[:,0]),(np.array([0,-1.,0]),y1-P[:,1]))+(((np.array([0,1.,0]),P[:,1]-y0),) if y0 is not None else ()): 
        P,_=incelt(P,{0:P[:,0]-x0,1:x1-P[:,0],2:y1-P[:,1],3:P[:,1]-(y0 or 0)}[0 if n[0]>0 else 1 if n[0]<0 else 2 if n[1]<0 else 3],0.,n,ince=.004,k=k,der=9)
    return P
