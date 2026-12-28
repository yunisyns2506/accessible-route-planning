# Sayıyı yazıya çevirme (say) ve iki metin arasındaki harf hatası oranı (cer)
import re,unicodedata
B=['','bir','iki','üç','dört','beş','altı','yedi','sekiz','dokuz'];O=['','on','yirmi','otuz','kırk','elli','altmış','yetmiş','seksen','doksan']
def say(n):
    n=int(n); y,n=divmod(n,100); return ' '.join(x for x in ((B[y] if y>1 else ''),'yüz' if y else '',O[n//10],B[n%10]) if x) or 'sıfır'
def duz(s):
    s=re.sub(r'\d+',lambda m:' '+say(m.group())+' ',s); s=s.replace('I','ı').replace('İ','i').lower(); return re.sub(r'[^a-zçğıöşüâ]','',s)
def cer(a,b):
    a,b=duz(a),duz(b); p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1): q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]/max(1,len(a))
