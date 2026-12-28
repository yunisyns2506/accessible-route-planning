// Perspektifsiz (ortografik) Gaussian çizimi. Derleme: gcc -O3 -march=native -shared -fPIC -o liborto.so orto.c -lm
#include <math.h>
#include <stdlib.h>
#include <string.h>
// n nokta (derinliğe göre önden arkaya sıralı): u,v merkez(px), a,b,c = ters kovaryans öğeleri(px^-2), r = yarıçap px, al alfa, col rgb
void ciz(int n,const float*u,const float*v,const float*A,const float*B,const float*C,const float*rx,const float*ry,const float*al,const float*col,int W,int H,float*im,float*T){
 for(int i=0;i<n;i++){int x0=(int)floorf(u[i]-rx[i]),x1=(int)ceilf(u[i]+rx[i]),y0=(int)floorf(v[i]-ry[i]),y1=(int)ceilf(v[i]+ry[i]);if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=H)y1=H-1;
  for(int y=y0;y<=y1;y++){float dy=y+.5f-v[i];float*t=T+y*W;for(int x=x0;x<=x1;x++){if(t[x]<.004f)continue;float dx=x+.5f-u[i];float e=A[i]*dx*dx+2*B[i]*dx*dy+C[i]*dy*dy;if(e>9)continue;float w=al[i]*expf(-.5f*e)*t[x];float*p=im+3*(y*W+x);p[0]+=w*col[3*i];p[1]+=w*col[3*i+1];p[2]+=w*col[3*i+2];t[x]-=w;}}}}
