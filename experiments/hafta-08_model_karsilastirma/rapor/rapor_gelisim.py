"""3DGS modellerinin gelişim raporu (hocaya, haftalık rapordan ayrı): kısa metin, büyük görseller.
Veri: ../veri/*_olcutler.json; ayarlar scripts/hafta08/karsilastirma/modeller.py; görseller gorseller/.
Kullanım: python rapor_gelisim.py   (çıktı: ../Gelisim_Raporu.pdf)
"""
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

K = Path(__file__).resolve().parent
sys.path.insert(0, str(K.parents[2] / 'scripts/hafta08/karsilastirma'))
from modeller import KAYIT  # noqa: E402

V = {p.name.replace('_olcutler.json', ''): json.loads(p.read_text(encoding='utf-8')) for p in (K.parent / 'veri').glob('*_olcutler.json')}


def ort(g, k):
    m = V.get(g, {}).get(k)
    return statistics.mean(x['psnr_rd'] for x in m['kareler'].values()) if m and m['kareler'] else None


def d(x):
    return '—' if x is None else f'{x:.1f}'.replace('.', ',')


A = lambda k: d(ort('c2', k))   # noqa: E731  …0 test kareleri
B = lambda k: d(ort('c2b', k))  # noqa: E731  …1 test kareleri (eski SfM'li Spirula modelleri)
TEST_A = {'E0', 'E0H2', 'E0B', 'E1'}; TEST_B = {'SPB3', 'T3', 'T6', 'U8'}


def sekil(ad, yazi, sinif=''):
    return f"<figure class='{sinif}'><img src='gorseller/{ad}.jpg'><figcaption>{yazi}</figcaption></figure>"


def tablo():
    sat = []
    for r in KAYIT:
        g = r['grup']
        if g in ('c2', 'birlesik'):
            p = ort('c2b', r['kod']) if r['kod'] in TEST_B else ort('c2', r['kod'])
        elif g == 'k1':
            p = ort('k1', r['kod'])
        else:
            p = ort(g, r['kod'])
        adim = '—' if not r['adim'] else f"{r['adim'] // 1000}k"
        gs = '—' if not r['gaussian'] else f"{r['gaussian'] / 1e6:.2f}".replace('.', ',')
        ad = r['ad'] + ('' if r['durum'] == 'var' else f" <i>({r['durum']})</i>")
        sat.append(f"<tr{' class=sonuk' if r['durum'] != 'var' else ''}><td><b>{r['kod']}</b></td><td class='n'>{r['hafta']}</td><td>{ad}</td>"
                   f"<td>{r['sfm']}</td><td>{r['egitim']}</td><td class='n'>{adim}</td><td class='n'>{gs}</td><td class='n'>{d(p)}</td></tr>")
    return ("<table class='kucuk'><thead><tr><th>Kod</th><th class='n'>Hafta</th><th>Model</th><th>SfM</th><th>Eğitim ve ayarlar</th>"
            "<th class='n'>Adım</th><th class='n'>Gaussian (M)</th><th class='n'>Test karelerinde PSNR (dB)</th></tr></thead><tbody>" + ''.join(sat) + '</tbody></table>')


SAHNE = [('kursu', 'Kürsü', '1150 / 1151'), ('tahta', 'Tahta ve beyaz duvar', '0300 / 0301'), ('salon', 'Salon', '0610 / 0611'), ('kapi', 'Kapı', '0550 / 0551')]

RAPOR = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>3DGS Gelişimi</title>
<link rel="stylesheet" href="stil.css"><style>
figure img {{ width: 100%; }} table.kucuk {{ font-size: 6.9pt; }} table.kucuk td, table.kucuk th {{ padding: .8mm 1.3mm; }}
tr.sonuk td {{ color: #8a92a3; }} .page {{ break-before: page; }}
</style></head><body>

<h2><span class="no">1</span>Özet</h2>
<p class="lead">Hafta 3'ten bu yana eğitilen bütün 3DGS modelleri aynı gerçek karelerin kamera pozundan çizildi ve fotoğrafla yan yana kondu. Derslik 4 üç kez çekildi (hafta 5, 05.11, 06.11);
her sahne için her çekimden aynı nesneyi gösteren bir <b>test karesi</b> (modelin eğitimde görmediği kare) seçildi ve o çekimin bütün modelleri bu karede çizildi.
Böylece hafta 5'ten hafta 8'e gelişim tek sayfada izlenebiliyor.</p>
<table><thead><tr><th>Hafta</th><th>Ne değişti</th><th>Sonuç</th></tr></thead><tbody>
<tr><td>3</td><td>Videodan fotoğrafa; tek parça SfM; antialiased, 30k adım</td><td>İlk kullanılabilir modeller (oda, sınıf-01)</td></tr>
<tr><td>4</td><td>SfM yöntemleri karşılaştırıldı</td><td>Büyük salon için LoMa + sıralı + döngü seçildi</td></tr>
<tr><td>5</td><td>Büyük derslik, 1000 kare, metrik ölçek; 1440p big; pozlama düzeltmesi (H2)</td><td>Derslik 4'ün ilk modeli; 4K gereksiz</td></tr>
<tr><td>6</td><td>Yeniden çekim (1× denendi, 0,5× ile tekrar); sınıf + koridor tek, metrik model</td><td>Unity'de gezilebilir model; 1× lens zayıf kaldı</td></tr>
<tr><td>7</td><td>Spirula eğitimi; Gaussian bütçesi; eski kareler + eski SfM (B3)</td><td>Kürsü bozulması giderildi; Unity'de 0,91 M Gaussian, 79 FPS (M2)</td></tr>
<tr class="vurgu"><td>8</td><td>3 M ve 6 M Gaussian taraması</td><td>Kendi test karelerinde {B('T3')} ve {B('T6')} dB; 0,8 M'lık B3 ({B('SPB3')} dB) ile aynı düzey</td></tr>
</tbody></table>
<div class="kutu"><div class="bas">Görsellerden çıkan</div><ul>
<li>Hafta 5'ten hafta 8'e en büyük görsel fark <b>bozuk bölgelerin kalkması</b>: hafta 7'nin ilk Spirula modellerinde kürsü dağınık, B3'ten itibaren temiz.</li>
<li>Test karelerindeki PSNR hafta 6'dan bu yana yaklaşık aynı (E0 {A('E0')}, B3 {B('SPB3')}, c3m {B('T3')} dB). Kazanç sayıdan çok Unity'ye giden modelin küçülmesinde ve temizlenmesinde.</li>
<li>Hafta 5 modelleri kendi karelerinde temiz ama beyaz duvarlarda gri lekeli; pozlama düzeltmesi (H2) bunları azaltıyor.</li>
<li>1× lensle çekilen 05.11 modelinde (K1) kapı ve tahta çevresi dağınık; geniş açı (0,5×) kalıyor.</li>
</ul></div>
<p class="cap">PSNR: renk düzeltmeli, dB (yüksek iyi), yalnız aynı çekimin modelleri arasında karşılaştırılabilir; farklı çekimlerin kareleri ve ışığı farklı.</p>

<h2 class="page"><span class="no">2</span>Derslik 4: hafta 5'ten hafta 8'e aynı bakış</h2>
<p>Her sayfa bir sahne, modeller zaman sırasıyla. Her çekimin önünde kendi gerçek karesi var: hafta 5 çekimi, 05.11 çekimi (1× lens) ve 06.11 çekimi.
06.11 çekiminin eski SfM'le eğitilen Spirula modelleri (B3, c3m, c6m, Unity B3K) başka bir test bölmesi kullandığı için 0,8 sn sonraki karede çizildi; o karenin de gerçek fotoğrafı sayfada.</p>
""" + ''.join(f"""{'<div class="page"></div>' if i else ''}<h3>{ad}</h3>
{sekil(f'gelisim_{k}', f'<b>Şekil {i + 1}. {ad}.</b> Sol üstten sağa ve aşağı zaman sırası; her çekimin önünde kendi gerçek karesi. Alt köşede o test karesindeki PSNR.')}
""" for i, (k, ad, kare) in enumerate(SAHNE)) + f"""

<h2 class="page"><span class="no">3</span>Unity'ye giden model (VR'da görülen)</h2>
{sekil('gelisim_unity', '<b>Şekil 5. Unity FPS ölçüm pozlarından birleşik modeller.</b> Sütunlar: hafta 6 birleşik model (1,39 M), hafta 7 Spirula TAM (4,46 M, 16,5 FPS), son model B3K (0,91 M, 79 FPS). Gerçek kare yok.')}
<p>Hafta 7'nin tam Spirula modelinde kürsü dağınık ve model Unity için çok ağır; son model beşte bir Gaussian'la temiz ve MacBook Air M2'de 79 FPS'te çalışıyor.</p>

<h2><span class="no">4</span>Başlangıç: sınıf-01 (hafta 3–4)</h2>
{sekil('sinif01_buyuk', '<b>Şekil 6. Sınıf-01, iki test karesi.</b> Hafta 3 ayar denemeleri ve hafta 4 SfM yöntemi. Kamera pozu optimizasyonu sahneyi kaydırıyor; antialiased + 30k adım en net.')}

<h2 class="page"><span class="no">Ek A</span>Bütün modeller ve ayarları</h2>
<p class="cap">Son sütun her modelin kendi test karelerinde, renk düzeltmeli PSNR ortalaması (dB). Farklı ortamların değerleri birbiriyle karşılaştırılamaz. Gri: model dosyası yok.</p>
{tablo()}

<h2 class="page"><span class="no">Ek B</span>Derslik 4: bütün modeller</h2>
""" + ''.join(f"""{'<div class="page"></div>' if i else ''}<h3>{ad}: hafta 5 ve 05.11 çekimleri</h3>{sekil(f'tum_{k}_h5', 'D1 taban, D2 hierarchical, D3 SIFT, D4 1440p big, D5 4K big, D6 kamera opt., D7 H2, D8 DN-Splatter, D9 1440p big + H2, K1 1× lens.')}
<div class="page"></div><h3>{ad}: 06.11 çekimi (hafta 6–8)</h3>{sekil(f'tum_{k}_c2', 'E0 taban, E0H2, E0B 1440p big + H2, E1 kare seçimi, SP0 Spirula 3 M, SPY1 budama, SPB1 800k, SPB2 derinlik/normal, U1–U2 hafta 6 Unity; ikinci gerçek kareden sonra SPB3, T3 (3 M), T6 (6 M), U8 (B3K).')}
""" for i, (k, ad, _) in enumerate(SAHNE)) + "</body></html>"

KAPAK = (K / 'kapak.html').read_text(encoding='utf-8')
KAPAK = KAPAK.replace('HAFTA 8 · MODEL KARŞILAŞTIRMASI', '3DGS MODELLERİNİN GELİŞİMİ').replace(
    'Şimdiye kadar eğitilen bütün 3DGS modelleri, aynı karelerden', 'Hafta 3’ten hafta 8’e 3DGS modellerimiz, aynı karelerden').replace(
    'Hafta 8 · Model karşılaştırması', '3DGS gelişimi')
(K / 'rapor_gelisim.html').write_text(RAPOR, encoding='utf-8'); (K / 'kapak_gelisim.html').write_text(KAPAK, encoding='utf-8')
(K / 'stil_gelisim.css').write_text((K / 'stil.css').read_text(encoding='utf-8').replace('Hafta 8 · Bütün 3DGS modellerinin karşılaştırması', '3DGS modellerinin gelişimi'), encoding='utf-8')
(K / 'rapor_gelisim.html').write_text(RAPOR.replace('href="stil.css"', 'href="stil_gelisim.css"'), encoding='utf-8')

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CIKTI = K.parent / 'Gelisim_Raporu.pdf'


def yazdir(html, pdf):
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([EDGE, '--headless', '--disable-gpu', f'--user-data-dir={prof}', '--no-pdf-header-footer', '--print-to-pdf-no-header',
                        '--virtual-time-budget=10000', f'--print-to-pdf={pdf}', html.as_uri()], check=True, capture_output=True, timeout=240)


from pypdf import PdfReader, PdfWriter  # noqa: E402
with tempfile.TemporaryDirectory() as t:
    t = Path(t); yazdir(K / 'kapak_gelisim.html', t / 'k.pdf'); yazdir(K / 'rapor_gelisim.html', t / 'r.pdf')
    w = PdfWriter()
    for f in ('k.pdf', 'r.pdf'):
        for p in PdfReader(t / f).pages: w.add_page(p)
    w.add_metadata({'/Title': '3DGS modellerinin gelişimi', '/Author': 'Sabri Duruk, Yunis Teymurlu'})
    with open(CIKTI, 'wb') as f: w.write(f)
print(CIKTI, len(PdfReader(CIKTI).pages), 'sayfa')
