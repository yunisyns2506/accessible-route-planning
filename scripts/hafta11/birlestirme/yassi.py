"""Ortak duvarın iki yüzü birbirine karışmasın: duvarı aşan noktalar silinmez, kendi yüzlerine yassıltılır (z yönünde ince, x-y'de aynı)."""
import numpy as np
def _R(q):
    w,x,y,z=(q/np.linalg.norm(q,axis=1,keepdims=True)).T;return np.stack([1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)],1).reshape(-1,3,3)
def _q(R):
    from scipy.spatial.transform import Rotation as Ro;q=Ro.from_matrix(R).as_quat();return q[:,[3,0,1,2]]
def sz(P): R=_R(P[:,10:14].astype(float));return np.sqrt((R[:,2]**2*np.exp(2*P[:,7:10].astype(float))).sum(1))
def yassilt(P,duzlem,yon,x0,x1,der=1.2,ince=.012,k=2.5):
    """yon=+1: noktalar z>duzlem tarafında kalmalı, -1: z<duzlem. Dönen: (P, kaç nokta değişti)"""
    P=P.copy();s=sz(P);u=(P[:,2]-duzlem)*yon;m=np.flatnonzero((P[:,0]>x0)&(P[:,0]<x1)&(np.abs(P[:,2]-duzlem)<der)&(u-k*s<0)&(u>-.35))
    if not len(m): return P,0
    R=_R(P[m,10:14].astype(float));L=R*np.exp(P[m,7:10].astype(float))[:,None,:];h=np.maximum(ince,u[m]/k);o=np.minimum(1,h/np.maximum(s[m],1e-6));L[:,2]*=o[:,None];w,v=np.linalg.eigh(L@L.transpose(0,2,1));v[np.linalg.det(v)<0,:,0]*=-1
    P[m,7:10]=np.log(np.sqrt(np.maximum(w,1e-10)));P[m,10:14]=_q(v);P[m,2]=duzlem+yon*np.maximum(u[m],k*h);return P,len(m)
