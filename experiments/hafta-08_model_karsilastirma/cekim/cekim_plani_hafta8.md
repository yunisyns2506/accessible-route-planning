# Hafta 8 çekimi: 0,5× video + 1× fotoğraf (Derslik 4 ve koridor)

**Fikir:** 0,5× video SfM'in omurgası olur (hafta 6'da 1500/1500 kare oturdu). 1× fotoğraflar ayrıntı ister bölgelere (kürsü, masa, tahta duvarı, kapılar, köşeler) eklenir. 1× lens 0,5×'e göre aynı uzaklıkta **2 kat** piksel/derece verir; fotoğraf 12 MP, video karesi 2 MP.

**Krokiler:** [rota_hafta8_video.png](rota_hafta8_video.png) · [rota_hafta8_foto.png](rota_hafta8_foto.png)

## Nasıl birleşecek (işleme)

1. **Video SfM** hafta 6 ile aynı: 1500 kare, LoMa + sequential/döngü + incremental. Bu, A modelinin (yalnız video) pozları.
2. **Fotoğraflar aynı modele eklenir:** fotoğraflar ayrı klasörde, kendi kamera parametreleriyle (COLMAP'te klasör başına ayrı kamera). Her fotoğraf video karelerinin en benzerleriyle (sözlük ağacı) ve diğer fotoğraflarla eşleştirilir, mevcut modele kaydedilir (`image_registrator`), sonra hepsi birlikte demet ayarı (`bundle_adjuster`). Video pozları bozulmaz, fotoğraflar aynı metrik çerçeveye oturur.
3. **Eğitim:** A = yalnız video kareleri; B = video kareleri + fotoğraflar (fotoğraflar 1440 px'e küçültülür). İkisinde de **aynı video test kareleri** eğitime girmez, karşılaştırma bu karelerde yapılır. Fotoğrafların %10'u da test için ayrılır (yakın bakış kalitesi).
4. Riskler: fotoğrafların bir kısmı oturmayabilir (az doku, çok yakın çekim) — oturmayanlar atılır, A etkilenmez. Pozlama farkı lekeye döner — bu yüzden fotoğrafta da ISO, enstantane ve beyaz dengesi **videoyla aynı değerlerde kilitli**.

> Bu birleşimi daha önce denemedik. Tek risk eklenen fotoğraflar; video A'yı tek başına zaten veriyor.

## Ayarlar

| | Video (0,5×) | Fotoğraf (1×) |
| :--- | :--- | :--- |
| Uygulama | Blackmagic Camera (hafta 6 ayarları) | Elle ayar veren bir kamera uygulaması (ör. Lightroom Mobile "Profesyonel", ProCamera, Halide) |
| Lens | 13 mm (0,5×) | 26 mm (1×) |
| Çözünürlük | 4K 30 fps, HEVC | 12 MP, JPEG/HEIF en yüksek; Live Photo **kapalı**, Akıllı HDR / Gece modu **kapalı** |
| ISO | salonda sabit (A'da bak, kilitle) | **videodakiyle aynı** |
| Enstantane | 1/200 (titreşimde 1/100) | 1/100–1/200 (bulanıklık olmasın) |
| Beyaz dengesi | sabit K değeri | **videodakiyle aynı K** |
| Odak | sabit | her istasyonda nesneye dokunup kilitle |
| Sabitleme | kapalı | — (her fotoğrafta 1 sn dur) |

Videoda kullandığın ISO, enstantane ve K değerlerini not al / ekran görüntüsü al; fotoğrafta aynısını gir.

## A · Video (~22 dk, tek kayıt, kesmeden)

Başlangıç/bitiş ★ (K3'ün 1 m içi, salona dönük, 3 sn dur). Her bölüm başında 2 sn kıpırdama.

| # | Bölüm | Yükseklik | Dikey | Yatay | Süre |
| :---: | :--- | :--- | :---: | :--- | ---: |
| 1 | Dalga duvar turu (duvardan 1 m) | 1,2 ↔ 1,8 m | 10° aşağı | 45° sola (salon ortası) | ~3 dk |
| 2 | Alçak tur, ters yön (duvardan 1,8 m) | 0,9–1,0 m | 5° yukarı | 45° sağa | ~3 dk |
| 3 | Sıra araları: her aradan arkaya git, aynı aradan dön | 1,2 m | 15° aşağı | 45° sağa | ~9 dk |
| 4 | **Kürsü + masa**: 1,5 m'den iki tur | 1,3 m, sonra 0,9 m | 15° aşağı | nesneye | ~2 dk |
| 5 | **Kapılar** K1–K4 (açık): önünden 2 m → 0,7 m düz yaklaş, geri çekil | 1,4 m | düz | kapıya | ~2 dk |
| 6 | Zemin (35° aşağı) ve tavan (35° yukarı) kısa şeritler, ★'a dönüş | 1,4 m / ~2 m | | düz | ~3 dk |

Hafta 6'dan fark: **kürsü turu ve kapı yaklaşmaları geri geldi.** Kürsü bozulmasının kaynağı kürsü çevresinde az kamera olmasıydı (Spirula seçiminde −%19).

## B · Fotoğraf (~170 fotoğraf, ~35 dk)

Videodan hemen sonra, ışık ve kapı durumu değişmeden.

| İstasyon | Nerede | Kaç | Not |
| :--- | :--- | ---: | :--- |
| Kürsü | 1,5 m yarıçaplı çember, 30° arayla, 1,6 m ve 1,2 m | 24 | her noktada kürsünün tamamı kadrajda |
| Masa | önünden yarım çember, 2 yükseklik | 12 | |
| Tahta duvarı | sıraların ucu ile kürsü arasında, duvara paralel, 0,8 m adım, 2 yükseklik | ~26 | kadrajda hep tahta kenarı ya da pano olsun; boş beyaz duvar yok |
| Kapılar K1–K4 | içeriden 2 m'de 5'li yay (−45°, −20°, 0°, +20°, +45°), kapı tam açık, 2 yükseklik | 40 | 0° fotoğrafında kasa ve iki kenar kadrajda (ölçüm belgesi) |
| K3 dışı + koridordaki kapılar | dışarıdan aynı 5'li yay | 10/kapı | 8 kapı ölçümüyle aynı fotoğraflar |
| Köşeler | 4 köşe × 3 | 12 | |
| Asansör | kapı açık ve kapalı, 5'li yay | 10 | |

**Kurallar:** her fotoğraf arası bir adım **yer değiştir** (olduğun yerde dönmek derinlik vermez); komşu fotoğraflar %60–70 örtüşsün; her fotoğrafta 1 sn sabit dur; yakın bakışta kadrajın en az üçte biri dokulu olsun.

## Koridor

Video hafta 6 ile aynı (asansör → K3, dönüş ters yön, 0,5×). Fotoğraf: asansör, K3 ve ölçülecek diğer kapılar için 5'li yay (tablodaki gibi).

## Kontrol listesi

- [ ] Blackmagic ayarları ve değerler not edildi (ISO, enstantane, K)
- [ ] Fotoğraf uygulamasında aynı ISO / enstantane / K girildi, HDR ve Live Photo kapalı
- [ ] Bütün ışıklar açık, kapılar açık ve çekim boyunca aynı durumda, salonda kimse yok
- [ ] 1 dk deneme video + 5 deneme fotoğraf, keskinlik ve renk aynı mı bakıldı
- [ ] Depolama: video ~10 GB + fotoğraf ~0,5 GB boş yer
