# Hafta 9 son rapor: telefon karsilastirmasi + egitim yontemi karsilastirmasi -> rapor/Hafta9_Rapor.html ve .pdf
import base64, io, json, subprocess
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

K = Path(__file__).resolve().parent; A = K / "alt_sonuc"; S = A / "sekiller"; R = K / "rapor"
D = json.loads((A / "sonuc_alt.json").read_text(encoding="utf-8"))
TEL = {"iphone11": "iPhone 11", "iphone18": "iPhone 18"}; RENK = {"iphone11": "#d9822b", "iphone18": "#2b6cd9"}
YON = [("Spirula (100k)", "Spirula 100k"), ("LichtFeld (30k)", "LichtFeld 30k"), ("Faster-GS (30k)", "Faster-GS 30k")]
v = lambda x, n=3: f"{x:.{n}f}".replace(".", ",")


def lp(t, y): return np.array([k["lpips"] for k in D[t][y]["kare"]])


def sekil_dagilim():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(1, 2, figsize=(10.6, 2.9), sharex=True, sharey=True)
    rng = np.random.default_rng(1)
    for a, t in zip(ax, TEL):
        for i, (y, ad) in enumerate(YON):
            x = lp(t, y); yy = 2 - i
            a.scatter(x, yy + rng.uniform(-.2, .2, len(x)), s=15, color=RENK[t], alpha=.45, lw=0)
            a.plot([x.mean()] * 2, [yy - .33, yy + .33], color="#1d1d1f", lw=2)
            a.text(x.mean(), yy + .36, v(x.mean()), ha="center", va="bottom", fontsize=9.5, color="#1d1d1f")
        a.set_yticks([2, 1, 0]); a.set_yticklabels([ad for _, ad in YON]); a.set_ylim(-.5, 2.75); a.set_xlim(0, .6)
        a.set_title(TEL[t], fontsize=11, loc="left"); a.set_xlabel("LPIPS (düşük = gerçeğe daha yakın)")
        a.grid(axis="x", color="#e6e6e6", lw=.8); a.set_axisbelow(True)
        for k in ("top", "right", "left"): a.spines[k].set_visible(False)
        a.tick_params(axis="y", length=0)
    fig.tight_layout(); fig.savefig(S / "9_yontem_dagilim.png", dpi=160); plt.close(fig)


def sekil_kareler(t):
    """Olcumde esit aralikla secilmis dort test karesinin tamami: gercek | Spirula | LichtFeld | Faster-GS."""
    on = "iphone11" if t == "iphone11" else "iphone18"; F = "C:/Windows/Fonts/arial.ttf"; FB = "C:/Windows/Fonts/arialbd.ttf"
    W, H, B, U, AL = 620, 347, 8, 40, 26
    ds = sorted((A / "ham").glob(f"{on}_*.jpg")); im = Image.new("RGB", (4 * W + 3 * B, U + len(ds) * (H + AL + 6)), "white")
    d = ImageDraw.Draw(im)
    for j, b in enumerate(["Gerçek kare", "Spirula 100k", "LichtFeld 30k", "Faster-GS 30k"]):
        d.text((j * (W + B) + 2, 6), b, fill="#1d1d1f", font=ImageFont.truetype(FB, 25))
    for i, p in enumerate(ds):
        _, vid, no = p.stem.split("_"); k = f"{vid}/{no}_eval.jpg"; h = Image.open(p).convert("RGB"); w = h.width // 4; y = U + i * (H + AL + 6)
        for j in range(4):
            im.paste(h.crop((j * w, 0, (j + 1) * w, h.height)).resize((W, H), Image.LANCZOS), (j * (W + B), y))
            yazi = f"test karesi {vid}/{no}" if j == 0 else "LPIPS " + v(next(q["lpips"] for q in D[t][YON[j - 1][0]]["kare"] if q["ad"] == k))
            d.text((j * (W + B) + 2, y + H + 2), yazi, fill="#555", font=ImageFont.truetype(F, 19))
    im.save(S / f"10_kareler_{on}.png")


def img(ad, alt):
    p = S / ad; im = Image.open(p).convert("RGB"); b = io.BytesIO()
    if ad[0] in "678" or ad.startswith("10_"): im.save(b, "JPEG", quality=90, subsampling=0); tip = "jpeg"
    else: im.save(b, "PNG", optimize=True); tip = "png"
    return f'<figure><img src="data:image/{tip};base64,{base64.b64encode(b.getvalue()).decode()}" alt="{alt}"></figure>'


def tablo_yontem():
    s30 = {"iphone11": ("24,31", "0,905", "0,258"), "iphone18": ("23,21", "0,903", "0,202")}
    sure = {"iphone11": ("83 dk", "~26 dk", "25 dk", "14 dk"), "iphone18": ("79 dk", "–", "24 dk", "13 dk")}
    o = "<table><tr><th>telefon · yöntem</th><th>splat</th><th>eğitim (L4)</th><th>PSNR ↑</th><th>renk düzeltmeli PSNR ↑</th><th>SSIM ↑</th><th>LPIPS ↓</th></tr>"
    for t in TEL:
        for i, (y, ad) in enumerate(YON):
            m = D[t][y]; en = min(D[t][q]["lpips"] for q, _ in YON) == m["lpips"]; l = v(m["lpips"])
            o += (f"<tr{' class=ust' if i == 0 else ''}><td>{TEL[t]} · {ad}</td><td>{v(m['gauss'] / 1e6, 2)} M</td><td>{sure[t][0 if i == 0 else i + 1]}</td><td>{v(m['psnr'], 2)}</td>"
                  f"<td>{v(m['psnr_rk'], 2)}</td><td>{v(m['ssim'])}</td><td>{'<b>' + l + '</b>' if en else l}</td></tr>")
            if i == 0:
                a, b, c = s30[t]; o += f"<tr><td>{TEL[t]} · Spirula 30k *</td><td>3,00 M</td><td>{sure[t][1]}</td><td>{a}</td><td>–</td><td>{b}</td><td>{c}</td></tr>"
    return o + "</table>"


def yuzde(t, y): return round(100 * float(np.mean(lp(t, YON[0][0]) < lp(t, y))))


L = "https://drive.google.com/file/d/{}/view"
MODEL = [("iPhone 11", "Spirula 100k", "744 MB", "1QNHhEtz5Fd2gjzfuFdiXhqNyvf0LOf8H", "ply_modeller"), ("iPhone 11", "LichtFeld 30k", "744 MB", "1C4nZGqcXLfyatlR_MMQDZAmYYx6lSTcp", "kamera/alt"),
         ("iPhone 11", "Faster-GS 30k", "100 MB", "1s1Ttay85hwJKgTNpBxn-1bt2LAxjMMPY", "kamera/alt"), ("iPhone 18", "Spirula 100k", "744 MB", "1EXlLNaRQHaxkjLy15kPjynblSPAnAvmF", "ply_modeller"),
         ("iPhone 18", "LichtFeld 30k", "744 MB", "1yRVZMacdLmubVZScxWzn5XOuDfYSW3W8", "kamera/alt"), ("iPhone 18", "Faster-GS 30k", "85 MB", "1OTlVMfhcn2s2GWZ-KYZrRAerCR28scf8", "kamera/alt"),
         ("iPhone 18", "Spirula 100k, girdi σ = 1 px bulanık", "744 MB", "1xGI8pfhxBqP9FvBB1SYgyAET0_1Wf-Mc", "ply_modeller")]

CSS = """@page{size:A4;margin:14mm 13mm}*{box-sizing:border-box}body{font-family:Calibri,'Segoe UI',sans-serif;max-width:1080px;margin:26px auto;padding:0 18px;color:#1d1d1f;line-height:1.45;font-size:16px}
h1{font-size:27px;margin:0 0 4px;color:#1F4E79}h2{font-size:20px;margin:30px 0 6px;color:#1F4E79;border-bottom:1px solid #cfd9e5;padding-bottom:3px}h3{font-size:16.5px;margin:18px 0 4px}
p{margin:6px 0}ul{margin:6px 0;padding-left:20px}li{margin:4px 0}figure{margin:10px 0}img{max-width:100%;display:block}table{border-collapse:collapse;margin:10px 0;font-size:14.5px;width:100%}
td,th{border:1px solid #d5dde6;padding:4px 8px;text-align:right}td:first-child,th:first-child{text-align:left}th{background:#eaf1f8}tr.ust td{border-top:2px solid #8aa5c2}.sol td,.sol th{text-align:left}
.ozet{background:#eef4fa;border-left:4px solid #1F4E79;padding:8px 18px;margin:14px 0}.not{color:#555;font-size:14px}a{color:#1b5fae}
@media print{body{margin:0;padding:0;max-width:none;font-size:10.4pt;line-height:1.36}h1{font-size:18pt}h2{font-size:13.5pt;margin-top:15px;break-after:avoid}h3{font-size:11.5pt;break-after:avoid}table{font-size:9.2pt}.not{font-size:9pt}
figure,table,.ozet,tr{break-inside:avoid}p:has(+figure),p:has(+table){break-after:avoid}.ozet,th{-webkit-print-color-adjust:exact;print-color-adjust:exact}}"""


def html():
    g = lambda t, i: v(D[t][YON[i][0]]["lpips"])
    mip = {t: D[t]["Spirula (100k) [mip işleme]"] for t in TEL}
    modeller = "".join(f"<tr><td>{a}</td><td><a href='{L.format(i)}'>{b}</a></td><td>{c}</td><td>Hafta_9_Çalışmaları/{e}</td></tr>" for a, b, c, i, e in MODEL)
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hafta 9 · Telefon ve eğitim yöntemi karşılaştırması</title><style>{CSS}</style></head><body>
<h1>Hafta 9 · Telefon ve eğitim yöntemi karşılaştırması</h1>
<p class="not">Aynı koridor, iki telefon: iPhone 11 (4K H.264, 1080p'ye indirildi) ve iPhone 18 Pro (1080p HEVC HDR, SDR'ye çevrildi; raporda "iPhone 18"). Telefon başına 1000 kare: yaklaşık 900 eğitim, 100 test. Kamera konumları COLMAP (LoMa) ile bulundu. Tüm eğitimler NVIDIA L4 üzerinde yapıldı.</p>
<div class="ozet"><b>Özet</b><ul>
<li><b>En iyi yöntem Spirula 100k.</b> Algısal hata (LPIPS) iki telefonda da en düşük: iPhone 11'de {g('iphone11', 0)}, iPhone 18'de {g('iphone18', 0)}. LichtFeld'den test karelerinin %{yuzde('iphone11', YON[1][0])} ve %{yuzde('iphone18', YON[1][0])}'sinde, Faster-GS'ten %{yuzde('iphone11', YON[2][0])} ve %{yuzde('iphone18', YON[2][0])}'ünde daha iyi.</li>
<li><b>LichtFeld 30k, ortalamada Spirula'nın 30k hâline yakın, ama yer yer dağılıyor.</b> Bazı duvar, köşe ve tablolarda belirgin bulanıklık var; iPhone 11 modeli SuperSplat denememizde takıldı.</li>
<li><b>Faster-GS en hızlı ve en küçük model</b> (13–14 dk, yaklaşık 0,4 M splat), ama en bulanık sonuç onun.</li>
<li><b>iPhone 18'in LPIPS değeri üç yöntemde de daha iyi, PSNR değeri ise üçünde de daha düşük.</b> Farkı girdi karelerinin netliği açıklamıyor.</li>
<li><b>Girdi netliği önemli.</b> iPhone 18 kareleri 1 piksel bulanıklaştırılınca LPIPS 0,155'ten 0,179'a kötüleşti.</li></ul></div>

<h2>1 · Eğitim yöntemleri: Spirula, LichtFeld, Faster-GS</h2>
<p>Üç yöntem aynı kareler ve kamera konumlarıyla eğitildi. Test kareleri eğitimde kullanılmadı. Modellerin hepsi aynı programla (gsplat) görüntülenip ölçüldü.</p>
{tablo_yontem()}
<p class="not">* Spirula 30k, 100k'lık eğitimin ara ölçümüdür ve Spirula'nın kendi programıyla alındı; model dosyası saklanmadı. Aynı programın 100k değerleri (LPIPS 0,226 ve 0,155) ortak ölçüme yakın. PSNR ve SSIM: yüksek iyi. LPIPS: düşük iyi. Renk düzeltmeli PSNR, kareler arası renk ve parlaklık kaymasını giderdikten sonraki değerdir. Spirula'nın süresi yalnız eğitim döngüsüdür.</p>
<p>Aşağıda her nokta bir test karesi, dik çizgi ortalamadır.</p>
{img('9_yontem_dagilim.png', 'Üç yöntemin test karelerindeki LPIPS dağılımı')}
<h3>Sonuçların anlamı</h3><ul>
<li><b>Spirula'nın ham PSNR'ı düşük</b>, çünkü bazı karelerde renk kayıyor (örneğin duvar turuncuya dönüyor). Renk düzeltilince LichtFeld'i iki telefonda da geçiyor, Faster-GS ile aynı düzeye geliyor.</li>
<li><b>Eşit adımda (30k) LichtFeld'in ortalaması biraz daha iyi:</b> LPIPS iPhone 11'de 0,247 ve 0,258, iPhone 18'de 0,188 ve 0,202. Süreler de benzer. Ancak Spirula'nın 30k değeri 100k'ya göre planlanmış bir eğitimin ortasından alındığı için karşılaştırma tam eşit değil.</li>
<li><b>Ek 70k adım Spirula'ya en çok keskinlik kazandırdı:</b> LPIPS 0,258'den 0,226'ya ve 0,202'den 0,155'e indi; PSNR yalnız 0,2–0,5 dB arttı.</li></ul>
<h3>Aynı karelerde görüntü</h3>
<p>Kareler elle seçilmedi; ölçüm programı test listesinden eşit aralıkla aldı. LichtFeld iPhone 11'de duz/0260 ve sag45/0200, iPhone 18'de sag45/0170 karelerinde belirgin biçimde dağılıyor. Faster-GS de sag45 karelerinde benzer biçimde bulanık; diğer karelerde fark daha küçük.</p>
<p><b>iPhone 11</b></p>{img('10_kareler_iphone11.png', 'iPhone 11 test kareleri, üç yöntem')}
<p><b>iPhone 18</b></p>{img('10_kareler_iphone18.png', 'iPhone 18 test kareleri, üç yöntem')}
<h3>LichtFeld modeli neden takılıyor?</h3>
<p>iPhone 11 modellerinin içeriği ölçüldü. LichtFeld ile Spirula'nın splat sayısı aynı, ama LichtFeld'in splat'ları çok daha büyük ve saydam. Görüntüleyici her pikselde çok sayıda saydam katmanı üst üste çizmek zorunda kalıyor; takılmanın olası nedeni bu.</p>
<table><tr><th>iPhone 11 modeli</th><th>Spirula 100k</th><th>LichtFeld 30k</th><th>Faster-GS 30k</th></tr>
<tr><td>splat sayısı</td><td>3,00 M</td><td>3,00 M</td><td>0,42 M</td></tr><tr><td>splat boyutu, ortanca</td><td>0,003</td><td>0,010</td><td>0,025</td></tr>
<tr><td>en büyük %1'in boyut eşiği</td><td>0,04</td><td>0,46</td><td>0,27</td></tr><tr><td>opaklık, ortanca</td><td>0,22</td><td>0,02</td><td>0,07</td></tr>
<tr><td>neredeyse görünmez splat (opaklık &lt; 0,1)</td><td>%28</td><td>%91</td><td>%57</td></tr></table>
<p class="not">Boyutlar sahnenin kendi biriminde (metre değil).</p>
<h3>Kullanılan ayarlar</h3>
<table class="sol"><tr><th>yöntem</th><th>ayar</th></tr>
<tr><td>Spirula</td><td>100k adım, en çok 3 M splat. Derinlik denetimi, kamera düzeltmesi, uçuşan parça bastırma ve mip açık.</td></tr>
<tr><td>LichtFeld Studio 0.5.4.3</td><td>30k adım, MCMC, en çok 3 M splat. Diğer ayarlar varsayılan.</td></tr>
<tr><td>Faster-GS</td><td>30k adım, varsayılan yoğunlaştırma, yakın düzlem 0,1. 3 M, 2 M ve 1,5 M sınırlı MCMC denemeleri bellek hatasıyla durdu; bu yüzden splat sayısı diğerlerinden az.</td></tr></table>

<h2>2 · Telefonlar: iPhone 11 ve iPhone 18</h2>
<p>Bu bölümdeki değerler Spirula 100k modellerinden ve Spirula'nın kendi ölçümünden.</p>
<table><tr><th>model</th><th>PSNR ↑</th><th>hizalı PSNR ↑</th><th>SSIM ↑</th><th>LPIPS ↓</th><th>MUSIQ ↑</th><th>CLIP-IQA ↑</th><th>NIQE ↓</th></tr>
<tr><td>iPhone 11</td><td>24,50</td><td>29,71</td><td>0,911</td><td>0,226</td><td>51,1</td><td>0,379</td><td>6,58</td></tr>
<tr><td>iPhone 18</td><td>23,67</td><td>28,58</td><td>0,913</td><td>0,155</td><td>47,1</td><td>0,397</td><td>6,29</td></tr>
<tr><td>iPhone 18, girdi σ = 1 px bulanık</td><td>23,49</td><td>28,42</td><td>0,908</td><td>0,179</td><td>34,4</td><td>0,375</td><td>6,87</td></tr></table>
<p class="not">PSNR, SSIM ve LPIPS her modeli kendi telefonunun kareleriyle karşılaştırır. MUSIQ, CLIP-IQA ve NIQE görüntüyü gerçek kareye bakmadan puanlar. Hizalı PSNR: konum ve renk düzeltmesinden sonra.</p>
{img('4_egri.png', 'Eğitim boyunca test kalitesi')}
<h3>Girdi kareleri</h3>
<p>Modelden bağımsız ölçümde iPhone 11 kareleri iPhone 18'den bulanık çıkmadı; ince ayrıntıda biraz daha güçlü bile. Buna karşılık daha gürültülü (0,25 ve 0,07) ve daha karanlık (125 ve 172).</p>
{img('1_spektrum.png', 'Girdi karelerinin ayrıntı spektrumu')}{img('2_girdi.png', 'Girdi karelerinin netlik, gürültü, hareket ve parlaklığı')}
<h3>Gerçek kareye bakmayan ölçütler</h3>
<p>Ölçütler tek bir telefonu öne çıkarmıyor: MUSIQ iPhone 11'i, CLIP-IQA ve NIQE iPhone 18'i daha iyi buluyor.</p>
{img('5_referanssiz.png', 'Referanssız kalite ölçütleri')}
<h3>Girdi netliği telefon farkını açıklıyor mu?</h3>
<p>Hayır. iPhone 18'in LPIPS üstünlüğü 0,072; girdi netliği hesaba katılınca 0,076, hareket de eklenince yine 0,076. Gürültü eklenince fark kayboluyor, ama gürültü iki telefonu zaten birbirinden ayırdığı için bu, nedeni kanıtlamaz.</p>
{img('3_iliski.png', 'Kare başına girdi kalitesi ve görüntü hatası')}
<h3>Denetimli deney: girdiyi bulanıklaştırmak</h3>
<p>iPhone 18'in eğitim kareleri 1 piksel bulanıklaştırılıp model yeniden eğitildi; geri kalan her şey aynı tutuldu. LPIPS 0,025 kötüleşti (test karelerinin %82'sinde, p &lt; 0,001), PSNR 0,18 dB düştü. Bu etki, iki telefon arasındaki LPIPS farkının yaklaşık %35'i kadar.</p>
{img('8_bozma.png', 'Temiz ve bulanık girdiyle eğitilen modeller')}
<h3>Aynı yerden görüntüler</h3>
{img('7_ayni_yer.png', 'İki telefonun aynı yeri gösteren kareleri')}

<h2>3 · Sonuç ve öneri</h2><ul>
<li><b>Ana model olarak Spirula 100k kullanılmalı.</b> Daha uzun sürüyor (yaklaşık 80 dk), ama her iki telefonda da en keskin sonucu veriyor. iPhone 11 modeli SuperSplat denememizde de takılmadı.</li>
<li><b>Faster-GS hızlı ön izleme için uygun.</b> 14 dakikada çekimin işe yarayıp yaramadığını gösterir.</li>
<li><b>LichtFeld bu ayarlarla tercih edilmemeli.</b> Daha uzun eğitim veya derinlik denetimi sonucu değiştirebilir; denenmedi.</li>
<li><b>Yeni kamera almak için kanıt henüz yeterli değil.</b> Bunun için iki telefonla aynı çözünürlük, aynı renk ayarı ve aynı anda çekim gerekir.</li></ul>
<h2>4 · Sınırlar</h2><ul class="not">
<li>Yöntemler varsayılana yakın ayarlarla, birer kez eğitildi. Adım sayıları ve ek özellikler farklı; sonuç algoritmaları değil, bu ayar setlerini karşılaştırır.</li>
<li>Ortak ölçümde mip kapalıydı. Spirula mip ile eğitildiği için kendi yöntemiyle görüntülenince biraz daha iyi: LPIPS {v(mip['iphone11']['lpips'])} (iPhone 11) ve {v(mip['iphone18']['lpips'])} (iPhone 18).</li>
<li>Test kareleri çekim yolu üzerinde. Yolun dışındaki görünüm ölçülmedi.</li>
<li>Telefonlar farklı çözünürlük ve renk ayarıyla, farklı anlarda çekti. Kameranın etkisi çekim ayarından ayrılamaz.</li></ul>
<h2>5 · Model dosyaları (Google Drive)</h2>
<table class="sol"><tr><th>telefon</th><th>model (.ply)</th><th>boyut</th><th>klasör</th></tr>{modeller}</table>
<p class="not">Açmak için dosyayı indirip <a href="https://superspl.at/editor">SuperSplat</a> editörüne sürükleyin. Kaynak veriler: kamera/alt/sonuc_alt.json, kamera/deney/. Rapor tarihi: 11.12.2026.</p></body></html>"""


if __name__ == "__main__":
    sekil_dagilim(); sekil_kareler("iphone11"); sekil_kareler("iphone18")
    h = html(); assert "iphone18" not in h.split("base64")[0].lower()
    (R / "Hafta9_Rapor.html").write_text(h, encoding="utf-8")
    subprocess.run(["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={R / 'Hafta9_Rapor.pdf'}", (R / "Hafta9_Rapor.html").as_uri()], check=True, capture_output=True, timeout=120)
    for p in ("Hafta9_Rapor.html", "Hafta9_Rapor.pdf"): print(p, round((R / p).stat().st_size / 1e6, 1), "MB")
