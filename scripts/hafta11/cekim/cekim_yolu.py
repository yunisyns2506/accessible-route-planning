"""Halka 1'in saat yönünde yeniden çekimi için yol haritası"""
from PIL import Image,ImageDraw,ImageFont
import math
im=Image.open('sonuc_tek/halka1_yon.png').convert('RGB');d=ImageDraw.Draw(im);f=lambda n:ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',n)
S=(20,24,26);BOS=im.getpixel((900,560));Y=(8,135,70);T=(225,110,0);W=(255,255,255);SARI=im.getpixel((1140,1130))
d.rectangle((0,0,1850,299),fill=W)
# eski okları sil
d.rectangle((846,468,1090,831),fill=BOS);d.text((968,650),'Boşluk',font=f(36),fill=S,anchor='mm')
for r in((790,410,840,868),(806,410,1090,461),(1096,410,1151,826),(800,838,1090,871)): d.rectangle(r,fill=W)
d.rectangle((1096,829,1151,1110),fill=SARI);d.rectangle((1092,829,1100,868),fill=SARI)
def ok(p,q,c,n=24):
    a=math.atan2(q[1]-p[1],q[0]-p[0]);d.polygon([(q[0]+n*1.5*math.cos(a),q[1]+n*1.5*math.sin(a))]+[(q[0]+n*math.cos(a+s*math.pi/2),q[1]+n*math.sin(a+s*math.pi/2)) for s in(1,-1)],fill=c)
def yol(P,c,oklar,w=16):
    d.line(P,fill=c,width=w,joint='curve')
    for p,q in oklar: ok(p,q,c)
a,b=1138,1110
yol([(b,1105),(b,856),(815,856),(815,435),(a,435),(a,1105)],Y,[((b,1050),(b,960)),((1000,856),(930,856)),((815,800),(815,690)),((815,600),(815,530)),((900,435),(985,435)),((a,480),(a,600)),((a,700),(a,770)),((a,950),(a,1010))])
yol([(1160,840),(1420,840)],T,[((1160,840),(1420,840))],12);yol([(1440,872),(1190,872)],T,[((1440,872),(1190,872))],12)
yol([(815,1300),(815,1625),(1060,1625)],T,[((815,1300),(815,1450)),((815,1625),(1000,1625))],12)
def no(x,y,t,c): d.ellipse((x-30,y-30,x+30,y+30),fill=c,outline=W,width=4);d.text((x,y),t,font=f(38),fill=W,anchor='mm')
no(1124,1135,'1',Y);no(1500,856,'2',T);no(750,1390,'3',T)
d.text((30,20),'Halka 1: saat yönünde çekim yolu',font=f(50),fill=S)
for y,c,t in((112,Y,'1  Asıl çekim: asansör, köprü, Derslik 2 önü, Derslik 1 önü, cam cephe, WC, asansör. İki tur.'),(172,T,'2  Kısa ek: halkadan Derslik 4 koridoruna gir, kapıyı geç, dön'),(232,T,'3  Yalnız şerit kalktıysa: halkanın güneyindeki çekilmemiş kısım')):
    d.rounded_rectangle((30,y+8,100,y+28),8,fill=c);d.text((120,y),t,font=f(34),fill=S)
im.save('sonuc_tek/cekim_yolu.png')
