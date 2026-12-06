"""Render çıktılarından rapor şekillerini üretir (montaj.py ile). Çıktı: render/sekiller/*.jpg
Kullanım (betikler klasöründe): python sekiller.py
"""
import subprocess
import sys
from pathlib import Path

R = Path('../render'); S = R / 'sekiller'; S.mkdir(exist_ok=True)
SEK = [
    ('h5', 'h5', 'D1,D2,D3,D4,D5,D6,D7,D8,D9', '0250,0370,0610,0500', 300, None, False),
    ('k1', 'k1', 'K1', '0850,0310,1440,1480', 300, None, False),
    ('c2_nerfstudio', 'c2', 'E0,E0H2,E0B,E1', '1150,0300,0610,0550', 300, None, False),
    ('c2_spirula', 'c2', 'SP0,SPY1,SPB1,SPB2,SPB3,T3,T6', '1150,0300,0610,0550', 300, None, False),
    ('c2_unity', 'c2', 'U1,U2,U8', '1150,0300,0610,0550', 300, None, False),
    ('c2_kursu', 'c2', 'E0,E0H2,E0B,E1,SP0,SPY1,SPB1,SPB2,SPB3,T3,T6,U8', '1150', 210, '0.35,0.0,0.95,1.0', True),
    ('c2b', 'c2b', 'E0,E0H2,E0B,SP0,SPY1,SPB1,SPB2,SPB3,T3,T6,U8', '1151,0301,0611,0551', 300, None, False),
    ('koridor', 'koridor', 'R1,R2,R3,R4,R5,R6', '0010,0060,0130,0170', 300, None, False),
    ('birlesik', 'birlesik', 'U1,U2,U3,U4,U5,U6,U7,U8', 'kursu_karsi,poz1,poz2,poz3', 300, None, False),
]
for ad, grup, mod, kar, gen, kirp, tr in SEK:
    if not (R / grup / 'olcutler.json').exists(): print('yok', grup); continue
    k = [sys.executable, 'montaj.py', str(R), grup, str(S / f'{ad}.jpg'), '--modeller', mod, '--kareler', kar, '--genislik', str(gen)]
    if kirp: k += ['--kirp', kirp]
    if tr: k += ['--transpoz']
    subprocess.run(k, check=False)
