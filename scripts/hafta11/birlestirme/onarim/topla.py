"""Onarılan Derslik 4 ve Derslik 1 bölgelerini tam modele geri koyar"""
from ortak import *
import re
O='C:/spirula/is/son2/';M=B.oku(O+'hafta11_son_model.ply');s=np.cumsum([0,6872224,784547,783231,1803227]);assert s[-1]==len(M)
K,D3=M[:s[1]],M[s[2]:s[3]];x,z=K[:,0],K[:,2];a=(x>-24)&(x<26)&(z>-14)&(z<20);b=(x>-70)&(x<-32)&(z>24)&(z<54)
d4,d1=np.load(O+'d4_yeni.npz'),np.load(O+'d1_yeni.npz');assert a.sum()==len(np.load(O+'d4.npz')['K']) and b.sum()==len(np.load(O+'d1.npz')['K'])
par=[K[~a&~b],d4['K'],d1['K'],d4['S'],D3,d1['S']];Y=np.concatenate(par).astype('f4');assert np.isfinite(Y).all();Y[:,10:14]/=np.linalg.norm(Y[:,10:14],axis=1,keepdims=True)
src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'kat_tek.py'),encoding='utf8').read() if False else None
def yaz1(P,p):
    ad=['x','y','z','f_dc_0','f_dc_1','f_dc_2']+[f'f_rest_{i}' for i in range(9)]+['opacity','scale_0','scale_1','scale_2','rot_0','rot_1','rot_2','rot_3'];k=[0,1,2,3,4,5]+[14+15*c+j for c in range(3) for j in range(3)]+list(range(6,14)) if P.shape[1]>40 else [0,1,2,3,4,5]+list(range(14,23))+list(range(6,14))
    with open(p,'wb') as f: f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\n'%len(P)+''.join(f'property float {a}\n' for a in ad)+'end_header\n').encode());f.write(P[:,k].astype('<f4').tobytes())
print('sutun',M.shape[1],'eski',len(M),'yeni',len(Y),[len(q) for q in par]);yaz1(Y,O+'hafta11_son_model_v2.ply');np.save(O+'v2_d3.npy',np.concatenate([K[(x>-24)&(x<26)&(z<-14)&(z>-45)],D3]))
