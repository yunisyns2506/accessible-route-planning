"""Derslik 2 koridorunun doğru yeri ile programın karıştırdığı yerler, kroki üstünde (doğrudan PNG)"""
import json,re,sys
from PIL import Image,ImageDraw,ImageFont
s=open('Kroki_Isaretle.html',encoding='utf-8').read();svg=[m for m in re.findall(r'<svg.*?</svg>',s,re.S) if 'id="k"' in m][0];t=open('isaret.txt',encoding='utf-8').read();J=json.loads(t[t.index('{'):])
K=3.4;UST=300;X0=-190;im=Image.new('RGB',(int(544.4*K),int(448.8*K)+UST),'white');d=ImageDraw.Draw(im);fo=lambda n,b=True:ImageFont.truetype('arialbd.ttf' if b else 'arial.ttf',n)
q=lambda x,y:((x-X0)*K,y*K+UST);px=lambda m:q((m[0]+15.7)*5.1+149.4,(11-m[1])*5.1+155.5)
R={'bg':'#ffffff','ink':'#16191a','soft':'#eceeed','mid':'#596062','done':'#fbe9a3','room':'#dadddc','void':'#c3ced1','red':'#c4161c','teal':'#0b6f7c','sec':'#ffd21f'}
def r(v): m=re.match(r'var\(--(\w+)\)',v or '');return R.get(m.group(1)) if m else ('#c3ced1' if (v or '').startswith('url') else None if v in(None,'none') else v)
g=svg[svg.index('</defs>'):]
for m in re.finditer(r'<(rect|path|text)([^>]*)>(?:([^<]*)</text>)?',g):
    a=dict(re.findall(r'([\w-]+)="([^"]*)"',m.group(2)));f,c=r(a.get('fill')),r(a.get('stroke'))
    if m.group(1)=='rect':
        x,y,w,h=[float(a.get(k,0)) for k in('x','y','width','height')];d.rectangle([*q(x,y),*q(x+w,y+h)],fill=f,outline=c,width=3)
    elif m.group(1)=='path':
        n=[float(v) for v in re.findall(r'-?\d+\.?\d*',a.get('d',''))]
        if re.fullmatch(r'[ML\d\s.\-]+',a.get('d','')): d.line([q(*n[i:i+2]) for i in range(0,len(n)-1,2)],fill=c or '#16191a',width=3)
    elif m.group(3) and not re.search('bilinmiyor|Oda ekle',m.group(3)): d.text(q(float(a.get('x',0)),float(a.get('y',0))-4),m.group(3),'#16191a',fo(34),anchor={'middle':'mm','end':'rm'}.get(a.get('text-anchor'),'lm'))
for o in J['odalar']:
    if o['ad'].startswith('Derslik'):
        a,b=px(o['kose'][0]),px(o['kose'][1]);k=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])];d.rectangle(k,fill='#dadddc',outline='#16191a',width=4);d.text(((k[0]+k[2])/2,(k[1]+k[3])/2),o['ad'].replace('Derslik','Derslik '),'#16191a',fo(34),anchor='mm')
def yol(P,c,w=16):
    p=[px(x) for x in P]
    for cc,ww in(('white',w+10),(c,w)):
        d.line(p,fill=cc,width=ww,joint='curve');[d.ellipse([x-ww/2,y-ww/2,x+ww/2,y+ww/2],fill=cc) for x,y in p]
def no(m,n,c): x,y=px(m);d.ellipse([x-32,y-32,x+32,y+32],fill=c,outline='white',width=5);d.text((x,y),str(n),'white',fo(42),anchor='mm')
def kesik(P,c):
    for a,b in zip(P[:-1],P[1:]):
        a,b=px(a),px(b);L=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5;n=max(1,int(L/13))
        for i in range(0,n,2): u,v=i/n,min(1,(i+1)/n);d.line([a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u,a[0]+(b[0]-a[0])*v,a[1]+(b[1]-a[1])*v],fill=c,width=7)
D=[(-11.5,9),(-19,9.4),(-30,9.5),(-34,8.6),(-35.6,6.8),(-36,4.8),(-42,4.4),(-50,4.8),(-60,4.4),(-68,4.2)]
B=[(-12,38),(-32,38),(-38,36),(-41,33.4),(-50,34),(-65,33.4)];C=[(12,10.6),(-3,9.4),(-13,9.8),(-16,7),(-21,5),(-42,4.2)]
yol(B,'#c4161c');yol(C,'#c2600a');yol(D,'#15803d',20)
siz=[y['xz'] for v in J['videolar'] if v['no'] in(7,8) for y in v['yollar']];siz[0]=siz[0][4:];[kesik(p,'#0b57c4') for p in siz]
no(D[-1],1,'#15803d');no(B[-1],2,'#c4161c');no(C[0],3,'#c2600a')
d.rectangle([0,0,im.width,UST-10],fill='white');d.text((30,18),'Derslik 2 koridorunun videosu katta nereye oturuyor?','#16191a',fo(50))
for i,(c,y) in enumerate([('#15803d','1  Kullandığım yer: kuzey köprüsü, sonra Derslik 2 koridoru'),('#c4161c','2  Benzettiği yer: Derslik 1 koridoru (köprü kısmı cam cephenin dışında kalıyor)'),('#c2600a','3  Benzettiği yer: güney köprüsü, sonra Derslik 4 koridoru'),('#0b57c4','Kesikli mavi: senin krokide çizdiğin yol')]):
    d.rounded_rectangle([30,100+i*48,110,118+i*48],9,fill=c);d.text((130,90+i*48),y,'#16191a',fo(34))
im.save(sys.argv[1]);print(im.size)
