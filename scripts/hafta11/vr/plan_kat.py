from vr_ortak import *
from PIL import ImageDraw
M=B.oku(O+'hafta11_son_model_v2.ply').astype('f4');np.save(V+'tam.npy',M)
x,y,z=M[:,0],M[:,1],M[:,2];o=B.opk(M);print('sinir',[np.percentile(a,[.5,99.5]).round(1) for a in(x,y,z)])
k=(o>.3)&(y>.3)&(y<2.2);s=11;X0,X1,Z0,Z1=-75,30,-55,60
h,_,_=np.histogram2d(z[k],x[k],bins=((Z1-Z0)*s,(X1-X0)*s),range=((Z0,Z1),(X0,X1)),weights=o[k]);h=np.clip(h/40,0,1)**.5
im=Image.fromarray(((1-h[::-1])*255).astype('u1')).convert('RGB');d=ImageDraw.Draw(im)
for v in range(X0,X1+1,5): d.text(((v-X0)*s,2),str(v),fill='green');d.line(((v-X0)*s,0,(v-X0)*s,im.height),fill=(210,235,210))
for v in range(Z0,Z1+1,5): d.text((2,(Z1-v)*s),str(v),fill='green');d.line((0,(Z1-v)*s,im.width,(Z1-v)*s),fill=(210,235,210))
im.save(SC+'plan_kat.png')
