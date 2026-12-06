"""Model karşılaştırma raporunu üretir: kapak.html + rapor.html -> Edge ile PDF.
Veri: ../veri/*_olcutler.json (render_karsilastir.py çıktısı), model ayarları scripts/hafta08/karsilastirma/modeller.py.
Kullanım: python rapor_olustur.py   (çıktı: ../Model_Karsilastirma_Raporu.pdf)
"""
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

K = Path(__file__).resolve().parent
sys.path.insert(0, str(K.parents[2] / 'scripts/hafta08/karsilastirma'))
from modeller import G, KAYIT  # noqa: E402

V = {p.name.replace('_olcutler.json', ''): json.loads(p.read_text(encoding='utf-8')) for p in (K.parent / 'veri').glob('*_olcutler.json')}


def ort(grup, kod, alan='psnr_rd'):
    m = V.get(grup, {}).get(kod)
    if not m or not m['kareler']: return None
    return statistics.mean(x[alan] for x in m['kareler'].values())


def sayi(x, n=2):
    return '—' if x is None else f'{x:,.{n}f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')


def gauss(kod, grup, g):
    n = V.get(grup, {}).get(kod, {}).get('gaussian') or g
    return '—' if not n else (f'{n / 1e6:.2f}'.replace('.', ',') + ' M')


TEST_A = {'E0', 'E0H2', 'E0B', 'E1'}          # 0010, 0020, ... nerfstudio test kareleri
TEST_B = {'SPB3', 'T3', 'T6', 'U8'}           # 0001, 0011, ... Spirula (interval 10) test kareleri


def kayit(r):
    """'25,23 dB ham' -> ('25,23', 'ham'); FPS ve diğerleri -> ('—', metin)."""
    o = r['kayitli_olcut']
    if ' dB' in o:
        v, t = o.split(' dB', 1); return v, t.strip(' ()')
    return '—', ('' if o == '—' else o)


def tablo(grup):
    c2 = grup in ('c2', 'birlesik')
    sat = []
    for r in [r for r in KAYIT if r['grup'] == grup]:
        cls = ' class="sonuk"' if r['durum'] != 'var' else ''
        ad = r['ad'] + ('' if r['durum'] == 'var' else f" <i>({r['durum']})</i>")
        adim = '—' if not r['adim'] else f"{r['adim'] // 1000}k"
        if c2:
            a, b = ort('c2', r['kod']), ort('c2b', r['kod'])
            pa = f"<b>{sayi(a)}</b>" if r['kod'] in TEST_A else sayi(a)
            pb = f"<b>{sayi(b)}</b>" if r['kod'] in TEST_B else sayi(b)
            olc = f"<td class='n'>{pa}</td><td class='n'>{pb}</td>"
        else:
            olc = f"<td class='n'>{sayi(ort(grup, r['kod']))}</td>"
        kv, kt = kayit(r)
        son = (f"<td>{kt}</td>" if grup == 'birlesik' else f"<td class='n'>{kv}</td><td>{kt}</td>")
        sat.append(f"<tr{cls}><td><b>{r['kod']}</b></td><td class='n'>{r['hafta']}</td><td>{ad}</td><td>{r['sfm']}</td>"
                   f"<td>{r['egitim']}</td><td class='n'>{adim}</td><td class='n'>{gauss(r['kod'], grup, r['gaussian'])}</td>{olc}{son}</tr>")
    bas = ("<th class='n'>…0 karelerinde (dB)</th><th class='n'>…1 karelerinde (dB)</th>" if c2 else "<th class='n'>Bu 4 karede (dB)</th>")
    bas2 = "<th>Unity FPS (MacBook Air M2)</th>" if grup == 'birlesik' else "<th class='n'>Haftanın testi (dB)</th><th>Test ölçütü</th>"
    return ("<table class='kucuk'><thead><tr><th>Kod</th><th class='n'>Hafta</th><th>Model</th><th>SfM</th><th>Eğitim ve ayarlar</th>"
            f"<th class='n'>Adım</th><th class='n'>Gaussian</th>{bas}{bas2}</tr></thead><tbody>" + ''.join(sat) + '</tbody></table>')


def sekil(ad, yazi, sinif=''):
    return f"<figure class='{sinif}'><img src='gorseller/{ad}.jpg'><figcaption>{yazi}</figcaption></figure>"


P = lambda g, k: sayi(ort(g, k))  # noqa: E731
PA = lambda k: sayi(ort('c2', k)); PB = lambda k: sayi(ort('c2b', k))  # noqa: E731  …0 / …1 test kareleri
n_model = sum(1 for r in KAYIT if r['durum'] == 'var')
n_cizilen = len({k for g in V.values() for k in g}) + 3  # benzersiz kod + oda-01 (eski render'lar)

RAPOR = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Model Karşılaştırması</title>
<link rel="stylesheet" href="stil.css"><style>
table.kucuk {{ font-size: 7pt; margin-bottom: 2.5mm; }} table.kucuk td, table.kucuk th {{ padding: 1mm 1.4mm; }}
tr.sonuk td {{ color: #8a92a3; }}
figure img {{ width: auto; max-width: 100%; max-height: 150mm; margin: 0 auto; }} figure.dar img {{ max-height: 95mm; }} figure.uzun img {{ max-height: 200mm; }}
</style></head><body>

<h2><span class="no">1</span>Özet</h2>
<p class="lead">Şimdiye kadar eğitilen <b>{n_model} 3DGS modelinin</b> hepsi, her ortamda aynı dört gerçek karenin kamera pozundan çizildi ve gerçek fotoğrafla yan yana kondu.
Hafta 3'te video karelerinden eğitilen ilk oda modeli serbest bakışta kullanılamıyordu; hafta 5'ten itibaren büyük bir derslik metre ölçekli ve tek parça modelleniyor.
Hafta 6–8 arasında Derslik 4 modellerinin kendi test karelerindeki PSNR'ı yaklaşık aynı kaldı (E0 {PA('E0')}, B3 {PB('SPB3')}, c3m {PB('T3')} dB). Kazanç, kürsü gibi bozuk bölgelerin
giderilmesinde ve Unity'ye giden modelin küçülmesinde: son model B3K 0,91 M Gaussian'la temiz ve MacBook Air M2'de 79 FPS'te çalışıyor.</p>
<div class="kpis">
  <div class="kpi"><div class="v">{n_model}</div><div class="t">model; hepsi bu raporda aynı karelerden çizildi</div></div>
  <div class="kpi"><div class="v">5</div><div class="t">ortam: oda, sınıf-01, Derslik 4 (3 çekim), koridor, birleşik</div></div>
  <div class="kpi"><div class="v">{PB('T3')} dB</div><div class="t">Derslik 4'te en iyi (c3m, 3 M), kendi test karelerinde; E0 {PA('E0')} dB</div></div>
  <div class="kpi"><div class="v">15,8 → 26,2 dB</div><div class="t">kürsü karesi: Spirula'nın kendi SfM'i (SP0) → eski kareler + eski SfM (B3)</div></div>
</div>
<div class="kutu"><div class="bas">Başlıca bulgular</div><ul>
<li><b>Veri ve SfM, eğitim ayarından daha belirleyici.</b> Kürsü bozulması Spirula'nın kendi kare seçimi ve SfM'inden geliyordu; aynı eğitim eski 1500 kare ve eski COLMAP SfM ile yapılınca (B3) kürsü karesi 15,8 dB yerine 26,2 dB.</li>
<li><b>Hafta 6–8 arasında PSNR artmadı, algısal benzerlik biraz arttı.</b> Kendi test karelerinde E0 {PA('E0')}, B3 {PB('SPB3')}, c3m (3 M) {PB('T3')}, c6m (6 M) {PB('T6')} dB; LPIPS E0'da 0,304, c3m'de 0,295 (düşük iyi). Gaussian sayısını 0,8 M'dan 6 M'a çıkarmak 0,2 dB'den az fark yarattı.</li>
<li><b>Çözünürlük ve büyük model bir miktar netlik veriyor, 4K vermiyor.</b> Hafta 5'te 1440p big {P('h5', 'D4')} dB, 1080p {P('h5', 'D1')} dB, 4K {P('h5', 'D5')} dB.</li>
<li><b>Kamera pozu optimizasyonu ve monoküler derinlik her seferinde kötüleştirdi</b> (sınıf-01 G4, hafta 5 H ve DN).</li>
<li><b>1× lensli 05.11 çekimi zayıf kaldı:</b> SfM'de 14 kare kayboldu, hafta 6 test PSNR'ı 20,18 dB (ham); kendi karelerinde kapı 18,7 dB. Geniş açılı (0,5×) çekimler daha sağlam.</li>
<li><b>Eğitim karesi ile test karesi arasında yaklaşık 1 dB fark var:</b> E0, eğitimde gördüğü komşu karelerde {PB('E0')} dB, test karelerinde {PA('E0')} dB. Bu yüzden her model kendi test karesinde değerlendirildi.</li>
</ul></div>

<h2><span class="no">2</span>Nasıl karşılaştırıldı</h2>
<p>Her modelin <b>.ply</b> dosyası standart 3DGS rasterleştirmesiyle (gsplat 1.5.3, Colab L4; SuperSplat ve Unity eklentisi de aynı Gaussian'ları aynı yöntemle çiziyor) çizildi. Kamera, gerçek karenin
SfM'deki pozu; görüntü 1080p (sınıf-01'de 1080×1920 dikey). Model başka bir koordinat çerçevesindeyse kamera, eğitimde kaydedilen dönüşümlerle (nerfstudio
dataparser, Spirula scene_transform, birleştirme kayıtları) o çerçeveye taşındı. Böylece her model aynı yerden, aynı açıyla bakıyor. Hizalama, aynı modelin hem
eğitim çıktısından hem Unity dosyasından çizilen görüntülerinin birebir aynı çıkmasıyla doğrulandı (B3 ve B3K).</p>
<p><b>Ölçüt:</b> her karede, çizilen görüntüyle gerçek kare arasındaki <b>renk düzeltmeli PSNR</b> (dB, yüksek iyi). Pozlama düzeltmeli modeller (H2) ve Spirula modelleri
nötr renk çizdiği için ham PSNR onları haksız yere düşük gösterir; renk düzeltmesi (3×3 + sabit) bu farkı ayırır, netlik ve geometri farkını ayırmaz.
Dört kare az olduğu için sayılar sıralama değil eğilim gösterir; o haftanın raporundaki test ölçütü tabloda ayrıca verildi.</p>
<p><b>Kareler:</b> her ortamda kürsü, tahta ve beyaz duvar, salon ve kapı (koridorda asansör, koridor, tabela, K3 kapısı); birleşik Unity modelleri Unity FPS ölçüm pozlarından. Farklı çekimlerin kareleri farklı olduğu için PSNR yalnız aynı ortamın modelleri arasında karşılaştırılmalı. Sınıf-01 ve hafta 5'te dört kare bütün modellerin test karesi.
Derslik 4 2. çekimde nerfstudio modelleri (E0, E0H2, E0B, E1) …0 ile biten kareleri, eski SfM ile eğitilen Spirula modelleri (SPB3, T3, T6, U8) …1 ile biten kareleri test için ayırmış;
iki küme de çizildi ve her model kendi test karesinde değerlendirildi. Spirula'nın kendi kare seçimiyle eğitilen SP0–SPB2'nin test kareleri bu kümelerde değil.</p>

<h2 class="page"><span class="no">3</span>Bütün modeller ve ayarları</h2>
<p>Kod sütunu şekillerdeki etiketlerle aynı. Gri satırlar model dosyası kalmamış koşular.</p>
<h3>Oda-01 (ev odası, RTX 2060) ve sınıf-01 (331 kare, 1 fps dikey video, 1080×1920)</h3>{tablo('oda')}{tablo('sinif01')}
<h3>Derslik 4: hafta 5 (0,5×, 4K 30 fps, 1000 kare, 100 test) ve 05.11 (1×, 4K 60 fps, 1500 kare)</h3>{tablo('h5')}{tablo('k1')}
<h3>Derslik 4, 2. çekim (06.11; 0,5×, 4K 30 fps, 1500 kare, 150 test)</h3>{tablo('c2')}
<h3>Koridor (422 kare; Spirula modelleri 247 kare) ve birleşik Unity modelleri</h3>{tablo('koridor')}{tablo('birlesik')}
<p class="cap">alcc: Spirula'nın renk ve hizalama düzeltmeli test PSNR'ı; renk düz.: hafta 5–6'daki renk düzeltmeli PSNR; ham: düzeltmesiz. Bunlar farklı test kümelerinde
ölçüldü ve birbirleriyle karşılaştırılamaz. Kalın sayı: modelin kendi test karesi. Birleşik modellerin PSNR'ı Derslik 4 2. çekim karelerinde. Son sütundaki FPS'ler MacBook Air M2'de, Unity eklentisi 1.1.1 ya da 2.0 ile (hafta 7 raporu).</p>

<h2 class="page"><span class="no">4</span>Başlangıç: oda ve sınıf-01 (hafta 3–4)</h2>
{sekil('oda01', '<b>Şekil 1. Oda-01.</b> Üstte video karelerinden eğitilen O1: serbest bakışta bulanık iğne yapılar. Ortada 79 fotoğraflık O2, altta 512 fotoğraflık O3; her çiftte solda gerçek fotoğraf, sağda model. Bu modellerin kamera kayıtları yerelde olmadığı için hafta 3 render\’ları kullanıldı (eğitim kareleri).', 'dar')}
{sekil('sinif01', '<b>Şekil 2. Sınıf-01.</b> Satırlar dört kare, sütunlar modeller (S1–S7 hafta 3 ayar denemeleri, S8–S10 hafta 4 SfM yöntemleri). Alt köşede o karedeki renk düzeltmeli PSNR. Kamera optimizasyonlu S5 belirgin kayık ve bulanık; antialiased 30k (S3) en yüksek.')}
<p>Hafta 3'ün ana dersi: video karelerinden düşük çözünürlükte eğitilen ilk model serbest bakışta kullanılamaz, fotoğraf sayısı ve SfM'in tek parça olması kaliteyi belirliyor.
Sınıf-01'de ayarlar arasındaki fark küçük (S1 {P('sinif01', 'S1')} dB, S3 {P('sinif01', 'S3')} dB); yalnız kamera poz optimizasyonu (S5, {P('sinif01', 'S5')} dB) sahneyi kaydırıyor.
Hafta 4'te üç SfM yönteminin modelleri bu küçük sınıfta birbirine yakın ({P('sinif01', 'S8')}, {P('sinif01', 'S9')}, {P('sinif01', 'S10')} dB); LoMa'nın üstünlüğü büyük salonda (hafta 5) ortaya çıktı.</p>

<h2><span class="no">5</span>Derslik 4, ilk çekim (hafta 5)</h2>
{sekil('h5', '<b>Şekil 3. Derslik 4, hafta 5 (0,5× lens, 1000 kare).</b> Sütunlar: kürsü (0250), tahta ve beyaz duvar (0370), salon (0610), kapı (0500). D1 taban, D2 hierarchical, D3 SIFT, D4 1440p big, D5 4K big, D6 H (pozlama + kamera opt.), D7 H2, D8 DN-Splatter, D9 1440p big + H2.')}
<p>1440p big (D4, {P('h5', 'D4')} dB) bu dört karede en iyi; 4K (D5, {P('h5', 'D5')} dB) ek netlik getirmiyor. Kamera optimizasyonlu H (D6, {P('h5', 'D6')} dB) yine kayık;
DN-Splatter'da (D8) portre bozuk. H2 (D7, D9) hafta 5 raporundaki gibi beyaz duvarı daha düz gösteriyor; sayısal fark küçük.</p>

<h2 class="page"><span class="no">6</span>Derslik 4, ikinci çekim (hafta 6–8)</h2>
{sekil('k1', f'<b>Şekil 4. 05.11 çekimi (1× lens, K1).</b> Ortalama {P("k1", "K1")} dB. Dar açıyla kapı (1480) ve tahta (0310) çevresinde kopuk, bulanık bölgeler var. Sınıf 06.11’de 0,5× lensle yeniden çekildi.')}
{sekil('c2_nerfstudio', '<b>Şekil 5. 06.11 çekimi, nerfstudio modelleri.</b> E0 taban, E0H2 pozlama düzeltmesi, E0B 1440p big + H2, E1 kapsam tabanlı kare seçimi. Dördü birbirine çok yakın.')}
<p>Nerfstudio modellerinde ayarlar belirgin fark yaratmadı (kendi test karelerinde E0 {PA('E0')}, E0H2 {PA('E0H2')}, E0B {PA('E0B')}, E1 {PA('E1')} dB). Netlik sınırının kare seçimi ya da
çözünürlük değil eğitim yöntemi olduğu düşünülerek Spirula'ya geçildi.</p>
{sekil('c2_spirula', '<b>Şekil 6. Spirula modelleri, …0 kareleri.</b> SP0 ultra (3 M), SPY1 budama, SPB1 baştan 800k, SPB2 derinlik/normal + floater, SPB3 eski kareler + eski SfM, T3 3 M, T6 6 M. Bu kareler SPB3, T3 ve T6 için eğitim karesi; kendi test kareleri Şekil 8’de. Spirula render’ları nötr renkte; PSNR renk farkını ayırıyor.')}
{sekil('c2_kursu', '<b>Şekil 7. Kürsü karesi (1150), bütün Derslik 4 modelleri yan yana.</b> SP0–SPB2’de kürsünün solunda ve altında yayvan, bulanık Gaussian’lar; SPB3’ten itibaren temiz.')}
<p>Spirula'nın kendi kare seçimi ve SfM'iyle eğitilen dört modelde (SP0, SPY1, SPB1, SPB2) kürsü karesi 16–18 dB; diğer karelerde nerfstudio modelleriyle aynı düzeyde.
Gaussian bütçesi, budama ya da derinlik denetimi kürsüyü düzeltmedi. Aynı eğitim eski 1500 kare ve eski COLMAP SfM ile yapılınca (SPB3) kürsü düzeldi.
Kendi test karelerinde (Şekil 8) SPB3 {PB('SPB3')}, T3 {PB('T3')}, T6 {PB('T6')} dB: nerfstudio tabanı E0 ({PA('E0')} dB) ile aynı düzey. 3 M ve 6 M bütçe PSNR'ı artırmadı.</p>
{sekil('c2b', '<b>Şekil 8. Spirula test kareleri (1151, 0301, 0611, 0551), Şekil 5–6’daki karelerin 0,8 sn sonrası.</b> SPB3, T3, T6 ve U8 için test, E0, E0H2 ve E0B için eğitim karesi.', 'uzun')}
{sekil('c2_unity', '<b>Şekil 9. Aynı kareler, Unity\’ye giden birleşik modeller.</b> U1 hafta 6 (1080 + koridor), U2 hafta 6 (1440 + gerçek zemin), U8 hafta 7 B3K. U8\’in salon karesindeki siyah alan, sınıf kutusu dışında kalıp kırpılan bölge.')}

<h2><span class="no">7</span>Koridor</h2>
{sekil('koridor', '<b>Şekil 10. Koridor (asansör → K3).</b> R1 1440p big, R2 + H2, R3 Spirula ultra, R4 Y1, R5 B1, R6 B2 (son Unity modelindeki koridor).')}
<p>Koridorda en yüksek PSNR nerfstudio 1440p big (R1, {P('koridor', 'R1')} dB). Spirula koridorları {P('koridor', 'R6')}–{P('koridor', 'R5')} dB. Spirula koridorları kendi 247 karelik seçimleriyle eğitildi ve kameralar onlara birleştirme dönüşümüyle taşındı;
hangi karelerin bu modellerde test karesi olduğu bilinmediği ve küçük bir hizalama farkı olabileceği için iki grubun dB değerleri birbiriyle karşılaştırılamaz. Görselde asansör, tabela ve kapı hepsinde okunaklı.</p>

<h2><span class="no">8</span>Birleşik Unity modelleri (VR'da görülen)</h2>
{sekil('birlesik', '<b>Şekil 11. Unity FPS ölçüm pozları.</b> Sütunlar: kürsüye karşıdan (1,5 m), salondan tahtaya (poz 1), en ağır poz (poz 2), kürsü önünden salona (poz 3). Satırlar: U1–U2 hafta 6, U3 Spirula TAM (4,46 M), U4 budanmış (2,69 M), U5 Y1, U6 B1K, U7 B2K, U8 B3K (0,91 M).')}
<p>Bu bakışlar Unity'de FPS ölçtüğümüz pozlar, gerçek kare yok. Kürsü bozulması U3–U7'de (hafta 7 Spirula modelleri) görünüyor; U8 (B3K) temiz ve U3'ün beşte biri kadar Gaussian'la benzer netlikte.
U1'de zemin lekeli; U2'deki gerçek karelerden üretilen düz zemin bunu azaltıyor ama tamamen gidermiyor.</p>

<h2 class="page"><span class="no">9</span>Nasıl başladık, nereye geldik</h2>
<table><thead><tr><th>Hafta</th><th>Model</th><th>Ne değişti</th><th>Sonuç</th></tr></thead><tbody>
<tr><td>3</td><td>O1 → O3</td><td>Videodan fotoğrafa; 512 fotoğraf, tek parça SfM</td><td>İğne yapılar kalktı, ilk kullanılabilir oda modeli</td></tr>
<tr><td>3</td><td>S1 → S3</td><td>Antialiased + 30k adım</td><td>Sınıf-01'de {P('sinif01', 'S1')} → {P('sinif01', 'S3')} dB; kamera opt. elendi</td></tr>
<tr><td>4</td><td>S8–S10</td><td>SfM yöntemi (SIFT / LoMa / ALIKED)</td><td>Küçük sınıfta fark az; büyük salon için LoMa + döngü seçildi</td></tr>
<tr><td>5</td><td>D1 → D4</td><td>Büyük salon, 1000 kare, 1440p big</td><td>{P('h5', 'D1')} → {P('h5', 'D4')} dB; 4K gereksiz, metrik ölçek</td></tr>
<tr><td>5</td><td>D7</td><td>Pozlama düzeltmesi (H2)</td><td>Beyaz duvar lekeleri azaldı</td></tr>
<tr><td>6</td><td>K1 → E0</td><td>1× lensten 0,5× lense, 1500 kare</td><td>{P('k1', 'K1')} dB → {PA('E0')} dB (farklı kareler)</td></tr>
<tr><td>6</td><td>U1, U2</td><td>Sınıf + koridor tek, metrik model</td><td>Unity'de gezilebilir; 1,39 M Gaussian, 17–39 FPS (Quest 2)</td></tr>
<tr><td>7</td><td>SP0, U3</td><td>Spirula, 3 M Gaussian</td><td>Kürsü bozuk (15,8 dB); 4,46 M ile 16,5 FPS</td></tr>
<tr><td>7</td><td>SPB1, U6</td><td>Baştan 800k bütçe</td><td>Budamadan iyi; 77 FPS (M2)</td></tr>
<tr><td>7</td><td>SPB3, U8</td><td>Eski kareler + eski COLMAP SfM</td><td>Kürsü düzeldi; {PB('SPB3')} dB, 0,91 M, 79 FPS (M2)</td></tr>
<tr class="vurgu"><td>8</td><td>T3, T6</td><td>3 M ve 6 M Gaussian</td><td>{PB('T3')} / {PB('T6')} dB; E0 ile aynı düzey, LPIPS biraz daha iyi</td></tr>
</tbody></table>
<p class="cap">Hafta 5 ile hafta 6–8 modelleri farklı çekimlerin farklı karelerinde ölçüldü; aradaki dB farkı doğrudan karşılaştırılamaz.</p>

<h2><span class="no">10</span>Sonuç ve yeni çekim için çıkarımlar</h2>
<div class="kutu"><div class="bas">Sonraki modellere aynı yöntemle eklenecek</div><ul>
<li>Bütün modeller tek bir listede (<code>modeller.py</code>) ve tek bir çizim betiğinde (<code>render_karsilastir.py</code>); yeni çekimin modelleri yeni satır olarak eklenip aynı kareleri seçilerek bu rapora girer.</li>
<li>Kalite sınırını belirleyen veri: kürsü gibi az görülen bölgeler, poz doğruluğu ve kare seçimi. Gaussian sayısını 0,8 M'ın üstüne çıkarmak bu sahnede PSNR getirmedi.</li>
<li>Yeni çekimde: 0,5× ana tur + kürsü, kapı ve köşeler için yakın tur; pozlama ve beyaz dengesi kilitli; hızlı enstantane; dönüşler duvardan uzakta.</li>
</ul></div>
</body></html>"""

KAPAK = """<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Model Karşılaştırması</title><style>
@page { size: A4; margin: 0; } html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: "Segoe UI", Calibri, Arial, sans-serif; color: #1d2433; }
.sayfa { width: 210mm; height: 297mm; position: relative; overflow: hidden; }
.ust { background: #14213d; height: 150mm; padding: 22mm 16mm 0; color: #fff; }
.etiket { color: #e08a4a; font-size: 8pt; font-weight: 700; letter-spacing: .25em; }
h1 { font-size: 26pt; line-height: 1.17; margin: 11mm 0 8mm; font-weight: 700; max-width: 125mm; }
.alt { font-size: 10pt; color: #c9cfdb; max-width: 125mm; line-height: 1.55; }
.resim { position: absolute; right: 0; top: 98mm; width: 80mm; height: 80mm; border-radius: 3mm 0 0 3mm; overflow: hidden; }
.resim img { width: 100%; height: 100%; object-fit: cover; }
.meta { position: absolute; left: 16mm; top: 196mm; font-size: 9.5pt; line-height: 1.5; }
.meta b { display: block; color: #c4621d; font-size: 7pt; letter-spacing: .2em; margin-top: 6mm; }
.alt-serit { position: absolute; left: 16mm; right: 16mm; bottom: 14mm; border-top: 0.6px solid #dfe3ea; padding-top: 2.5mm; font-size: 7.5pt; color: #5b6475; display: flex; justify-content: space-between; }
</style></head><body><div class="sayfa">
<div class="ust"><div class="etiket">HAFTA 8 · MODEL KARŞILAŞTIRMASI</div>
<h1>Şimdiye kadar eğitilen bütün 3DGS modelleri, aynı karelerden</h1>
<div class="alt">Hafta 3'ten hafta 8'e oda, sınıf-01, Derslik 4 ve koridor modelleri: hangi veriyle ve hangi ayarlarla eğitildikleri, aynı gerçek karelerde nasıl göründükleri ve kaliteyi neyin artırdığı</div></div>
<div class="resim"><img src="gorseller/kapak.jpg" alt=""></div>
<div class="meta"><b>PROJE</b>Engelli Bireyler İçin Akıllı Erişilebilir<br>Rota Planlama
<b>HAZIRLAYANLAR</b>Sabri Duruk · Yunis Teymurlu
<b>DANIŞMAN</b>Öğr. Gör. Koray AKİ
<b>TARİH</b>30 Kasım 2026</div>
<div class="alt-serit"><span>Bursa Uludağ Üniversitesi</span><span>Hafta 8 · Model karşılaştırması</span></div>
</div></body></html>"""

(K / 'rapor.html').write_text(RAPOR, encoding='utf-8'); (K / 'kapak.html').write_text(KAPAK, encoding='utf-8')

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CIKTI = K.parent / 'Model_Karsilastirma_Raporu.pdf'


def yazdir(html, pdf):
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([EDGE, '--headless', '--disable-gpu', f'--user-data-dir={prof}', '--no-pdf-header-footer', '--print-to-pdf-no-header',
                        '--virtual-time-budget=8000', f'--print-to-pdf={pdf}', html.as_uri()], check=True, capture_output=True, timeout=180)


from pypdf import PdfReader, PdfWriter  # noqa: E402
with tempfile.TemporaryDirectory() as t:
    t = Path(t); yazdir(K / 'kapak.html', t / 'k.pdf'); yazdir(K / 'rapor.html', t / 'r.pdf')
    w = PdfWriter()
    for f in ('k.pdf', 'r.pdf'):
        for p in PdfReader(t / f).pages: w.add_page(p)
    w.add_metadata({'/Title': 'Hafta 8 - Model karşılaştırması', '/Author': 'Sabri Duruk, Yunis Teymurlu'})
    with open(CIKTI, 'wb') as f: w.write(f)
print(CIKTI, len(PdfReader(CIKTI).pages), 'sayfa')
