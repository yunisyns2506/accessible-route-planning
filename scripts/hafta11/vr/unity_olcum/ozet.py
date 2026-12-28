import re,sys,glob,os
for a in sys.argv[1:]:
    f=f'C:/spirula/unity_test/sonuc/{a}.txt'
    if not os.path.exists(f): print(a,'yok');continue
    t=open(f,encoding='utf8').read();m=[(float(x),float(y)) for x,y in re.findall(r'ort_ms ([\d.]+) p95 ([\d.]+)',t)];s=[x for x,_ in m]
    if len(s)<10: print(a,'eksik',s,t[-200:]);continue
    print(f'{a:8} sinif {sum(s[:5])/5:6.2f} ms {5000/sum(s[:5]):5.0f} FPS (en agir {max(s[:5]):.1f}) | koridor {sum(s[5:])/5:6.2f} ms {5000/sum(s[5:]):5.0f} FPS (en agir {max(s[5:]):.1f}) | p95 max {max(y for _,y in m):.1f}')
