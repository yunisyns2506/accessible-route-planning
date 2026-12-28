# Hafta 11 · Unity projesi: kat rotası ve VR

Unity **6000.7.0f1**, URP, Direct3D 12, OpenXR 1.19.1. Kat modelinin üstünde rota çizer, sesli anlatır, gözlük menüsünü açar.

## Kurulum

1. Bu klasörü bilgisayarda kısa bir yola kopyala.
2. Model ve model betiği büyük ya da repoda başka yerde olduğu için burada yok, kopyala:

   | Nereden | Nereye |
   |---|---|
   | [`scripts/hafta11/vr/VRKat.cs`](../vr/VRKat.cs) | `Assets/` |
   | Drive [`vr_paketi/StreamingAssets/vr/`](https://drive.google.com/drive/folders/1i-L4Qwa0ydc6hlJ1bjznAC3FhtzPr5zz) (`kat.ply`, `kat_bolgeler.bin`, `kat_serbest.bin`) | `Assets/StreamingAssets/vr/` |

   `VRKat.cs`'yi Unity'yi açmadan **önce** koy; sahne ona `VRKat.cs.meta` ile bağlı.
3. Projeyi Unity Hub'dan aç. Uyarlanmış Gaussian Splatting eklentisi `Packages/` içindedir (MIT lisanslı, imzasız olduğu için Unity uyarı verebilir). Güncelleme ya da kaldırma.
4. `Assets/Scenes/SampleScene` sahnesini aç. **KatRota > Kendini sına**: beş satır "tamam" yazmalı.
5. **Play**. Asansörün önünde başlarsın. **5** Derslik 4 rotasını çizer, **T** seni bulunduğun yerden oraya anlatarak götürür, **B** hazır turu başlatır.

## Gözlüksüz VR denemesi

**KatRota > VR'ı gözlüksüz dene.** Gözlükte çalışacak kodun aynısını ekranda açar: menü, lazer, götürme, yürüme. Fare sağ el, sol tık tetik, sağ tık basılıyken fare başını çevirir, WASD yürür, Q / E döner, 1 / 2 / 3 / 4 sırayla A / B / X / Y tuşudur.

## Gözlükle (Quest 2 + Link)

1. **KatRota > VR aç (gözlük takılıyken)**. Console'da OpenXR, Multi-pass ve Quest kumandası için "tamam" yazmalı.
2. Meta Quest Link'i aç, gözlüğü bağla, Play.
3. FPS yetmezse **Assets/Settings/PC_RPAsset > Quality > Render Scale** değerini 0,85'ten 0,7'ye indir.
4. Masaüstünde kullanmak için **KatRota > VR kapat (masaüstü sunum)**.

Gözlük takılıyken henüz denenmedi, gözlüksüz VR kipinde denendi.

## Tuşlar

| Tuş | İş | Tuş | İş |
|---|---|---|---|
| 1–9, 0 | Hedef seç | E / X | Önüne engel koy / engelleri kaldır |
| Shift + 1–9 | Oraya ışınlan | C | En kısa yolu da göster (kırmızı) |
| P | Tekerlekli sandalye / yürüyen | T | **Seçili hedefe sunum**, bulunduğun yerden |
| K | 70 cm / 90 cm (TS 9111) kuralı | B | Hazır tur (7 sahne, yaklaşık 2 dakika) |
| L | Kapının ikinci kanadı açık | N | NavMesh ile karşılaştır |
| R | Rotayı sil | V | Sesli tarifi aç / kapat |
| M / H / G | Harita / yardım / çizgi kipi | F | Fotoğraf (`Goruntuler` klasörü) |
| WASD, fare | Yürü, bak | Shift / Esc | Koş / fareyi bırak |

**T (seçili hedefe sunum):** önce rakamla hedefi seç, sonra T. Hedef seçili değilse sorar, rakama basınca kendisi başlar. Yürürken Boşluk duraklatır, başka rakama basarsan o andaki yerden yeni hedefe döner, P/K/L/E/X/C de çalışır, T bitirir.

**B (hazır tur):** Boşluk duraklat / devam, sağ ve sol ok sahne değiştir, B ya da T bitir. Öbür tuşlar kilitlidir, yanlışlıkla basılan tuş turu bozmaz.

## Sesli tarif

Sistem yolu sesli anlatır. Tekerlekli sandalye ve yürüyen tiplerinin ikisinde de vardır, **baştan açıktır**. Kapatıp açmak için:

- **Gözlükte:** menü > **Ayarlar** > **Sesli tarif** (ilk düğme).
- **Masaüstünde:** **V** tuşu. Yardım kutusunda açık mı kapalı mı yazar.

Söyledikleri: hedef ve uzaklık, yolun hangi yanda kaldığı, dönüşten 4 metre önce ve dönüş anında uyarı, kapı, varış ve tuvalet kapısındaki işaret. Yol yoksa nedenini söyler. Play her başladığında ses yeniden açık gelir; hep kapalı başlasın istersen sahnedeki KatRota nesnesinde `Sesli Tarif` kutusunun işaretini kaldır.

Sesler pakettedir (`Resources/kat_ses.bytes`). Windows'a Türkçe ses yüklemek ya da internet gerekmez. Kayıtlar Piper'ın Türkçe "fahrettin" sesiyle üretildi (CC0 lisanslı veri). Sesle komut alma yok.

## Gözlükte kullanım

Rakam ezberlemek yok. Başlayınca önünde büyük bir menü açılır: **elinle göster, tetikle seç.**

1. Üstten kullanıcı tipini, alttan gideceğin yeri seç.
2. **Beni götür**: seni bulunduğun yerden oraya yavaşça götürür, altta adımları yazar. Köşelerde ekran bir an kararıp yönünü çevirir (mide bulandırmasın diye), giderken kenarlar da kararır. **Kendim yürüyeyim**: çizgiyi takip edip sol çubukla yürürsün.
3. Varınca menü 5 saniye sonra kendisi açılır, "Şimdi nereye?" diye sorar.

| Kumanda | İş |
|---|---|
| Tetik (iki elde de) | Menüde seç |
| A | Menüyü aç / kapat |
| B | Seçili hedefe götür / dur |
| X | Önüne engel koy (rota yeniden kurulur) |
| Y | Sol bilekteki tableti gizle / göster |
| Sol çubuk | Yürü (götürülürken dokunursan kontrol sana geçer) |
| Sağ çubuk | Kademeli dön |

Kumandasını kullanamayan biri başıyla da seçebilir: kumanda bağlı değilken düğmeye 1,5 saniye bakmak yeter. **Ayarlar** sayfasında 90 cm kuralı, ikinci kapı kanadı, en kısa yol, sesli tarif, engelleri kaldırma ve asansöre dönme var. Bilgisayar başındaki kişi gözlük takılıyken de klavyeden hedef seçebilir (1–9) ve T ile götürtebilir.

## Nasıl çalışıyor

- **Harita:** 10 cm'lik ızgara (1050 × 1150). Yürünebilir alan `kat_serbest.bin`'den, duvar ve eşya sınırları kat modelinin planından, sarı hissedilebilir hat modelin üstten renkli görünüşünden çıkarıldı. Kapı, kürsü basamağı ve tuvalet yerleri Unity görüntüsüne ölçü çizgisi bindirilerek okundu.
- **Rota:** ağırlıklı Dijkstra. Tekerlekli sandalye 70 cm'den dar yere ve basamağa girmez, duvardan uzak durur. Yürüyen en kısa yola yakın gider.
- **Kapılar:** genişlik haritadan değil şerit metreden gelir (Derslik 3: 74 / 151,5 cm, Derslik 4: 74,5 / 152,5 cm). Derslik 1 kapısı metreyle ölçülmedi, aynı tip sayıldı. Rota açık kanadın ortasından geçer.
- **Tuvalet:** katta görülen sekiz kapıdan ikisinde tekerlekli sandalye işareti var (Derslik 2 bloğu). Tekerlekli sandalye kullanıcısı yalnız bu ikisine gönderilir.

## Dosyalar

| Dosya | İş |
|---|---|
| `Assets/KatRota/RotaCekirdek.cs` | Harita, ağırlıklı Dijkstra, yol sadeleştirme, tarif metni |
| `Assets/KatRota/KatRotaYonetici.cs` | Hedef, kullanıcı tipi, rota çizimi, ekran bilgisi |
| `Assets/KatRota/KatVrMenu.cs`, `KatYuruyus.cs`, `Girdi.cs` | Gözlük menüsü, yürüme, klavye ve kumanda |
| `Assets/KatRota/KatSunum.cs`, `KatSes.cs` | Rota boyunca götürme ve hazır tur, sesli tarif |
| `Assets/KatRota/KatNavMesh.cs` | Unity NavMesh ile karşılaştırma |
| `Assets/KatRota/Resources/` | Harita, hedefler, ses kayıtları |
| `Assets/KatRotaVrAyar/Editor/` | OpenXR ayarı, ölçüm için nokta aktarımı |

Verinin nasıl üretildiği: [`scripts/hafta11/rota/`](../rota/)

## Bilinen sınırlar

- Haritadan okunan geçit genişlikleri ±10 cm'dir.
- Derslik 1, halkanın batı kolu ve Derslik 2 koridorunda metre ölçüsü yok.
- Derslik 2'nin ve tuvaletlerin içi çekilmedi, rota kapının önünde biter.
- Derslik 4'ün kapısı modelde kapalı. İçinden geçerken görüntü kısa süre kapı renginde kararır.
