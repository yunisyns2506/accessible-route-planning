from duz import *
O='C:/spirula/is/son2/';d=np.load(O+'d1.npz');K,S=d['K'],d['S'];H=np.load(O+'d1_ham.npy')
c=cizgi((-63.008,35.206),(-40.558,35.49));print('S kenar',S[:,0].min(),S[:,0].max(),S[:,2].max())
Y,n=oda_al(H,c,S[:,0].min(),S[:,0].max(),-.30,.13,.7,S[:,2].max()-35.3);Y,_=incelt(Y,uz(Y,c),.10,c[2],k=3.2);uy=uz(Y,c);Y,_=bol(Y,(uy<.45)&(np.exp(Y[:,7:10]).max(1)>.12),.12);print('sinif',len(S),'->',len(Y),'ince',n)
u=-uz(K,c);m=(K[:,0]>-63)&(K[:,0]<-40.5)&(u>-.05)&(u<1.2);k,n=incelt(K[m],u[m],0.,-c[2]);K2=K.copy();K2[m]=k;print('koridor ince',n,'/',m.sum())
np.savez(O+'d1_yeni.npz',K=K2,S=Y)
if __name__=='__main__':
    M=[('ESKI',np.concatenate([K,S])),('YENI',np.concatenate([K2,Y]))]
    tablo(M,[('ic kapi1',(-46.5,1.5,40),(-46.9,1.2,33)),('ic kapi2',(-54.5,1.5,39),(-54.5,1.3,35)),('ic kapi3',(-61,1.5,39),(-61,1.3,35)),('ic genel',(-52,1.5,46),(-52,1.3,34))],'d1i.jpg',W=800,H=450,fov=80)
    tablo(M,[('kor kapi1',(-46.8,1.5,32.5),(-46.9,1.3,36)),('kor capraz',(-43,1.5,33),(-48,1.3,35.4)),('kor kapi2',(-54.5,1.5,32.5),(-54.5,1.3,36)),('kor boyunca',(-40,1.5,33.3),(-60,1.3,34.3))],'d1k.jpg',W=800,H=450,fov=80)
