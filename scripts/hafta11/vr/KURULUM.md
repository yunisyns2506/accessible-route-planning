# Optimize kat modeli: Unity kurulumu

Kaynak: `hafta11_son_model_v2.ply` (10,37 M nokta, değiştirilmedi). Koordinat: Unity, y yukarı, metre; zemin y = 0.

| Dosya | Ne |
|---|---|
| `StreamingAssets/vr/kat.ply` | Bütün kat, 9.306.847 nokta, 856 MB |
| `StreamingAssets/vr/kat_bolgeler.bin` | 24 bölgenin kutusu ve önem sırasıyla nokta listesi, 94 MB |
| `StreamingAssets/vr/kat_serbest.bin` | 20 cm'lik yürünebilir alan haritası (duvar, kapı, korkuluk) |
| `VRKat.cs` | Bulunulan bölgenin en önemli 800 bin noktasını çizdirir |
| `Packages/org.nesnausk.gaussian-splatting` | UnityGaussianSplatting 2.0.0 (MIT), yamalı. **Asıl eklentiyle çalışmaz** |

## Kurulum
1. Unity 6 + URP. Eklenti önceden kuruluysa kaldır, bu klasörü projenin `Packages/` altına koy.
2. Grafik API: **D3D12**. URP renderer'a `GaussianSplatURPFeature` ekle.
3. Üç veri dosyasını `Assets/StreamingAssets/vr/` altına, `VRKat.cs`'yi `Assets/` içine koy.
4. (0,0,0) konumunda boş bir nesne aç, `VRKat` ekle. `kafa` boşsa `Camera.main` kullanılır. Eski kat modelini sahneden kapat.
5. VR: OpenXR **Multi-pass** (eklentinin tek geçişli stereo desteği yok). URP render ölçeği **0,85**.
6. FPS yetmezse önce ölçeği 0,7 yap, sonra `noktaSiniri` 600000.

Rota için: `VRKat.Yurunebilir(Vector3)` bir noktaya yürünüp yürünemeyeceğini söyler. Sınıf içindeki sıra ve sandalyeler haritada engel sayılmaz.

## Ölçülen hız
RTX 2060, iki göz, 0,85 ölçek (göz başına 1537×1564), Windows sürümü, **gözlüksüz**. 72 FPS sınırı 13,9 ms.

| Ölçek | En ağır bakış | 72 FPS sınırındaki bakış | Kat turu ortalaması |
|---|---|---|---|
| 0,85 | 61 FPS | 182 / 192 | 88 FPS |
| 0,70 | 80 FPS | 192 / 192 | 109 FPS |

Sınırı aşan bakışların çoğu Halka ve kuzey köprüsünde, birkaçı Derslik 3 ve 4 koridorlarının doğu yarısındadır. Bölge tabloları `olcum/` klasöründe. Gözlükle denenmedi; Quest Link ekran kartından ek pay alır.

Bilinen kusur: orta köprülerde ve duvara çok yaklaşınca bazı bakışlarda küçük koyu lekeler görülebilir.

## Eklentideki değişiklikler (`olcum/eklenti_2.0.0_yama.diff`)
1. Erken eleme: önden arkaya çizerken dolan pikselin arkası hesaplanmaz (~%15 hızlı).
2. `SetVisibleSplats(liste, adet)`: modelin yalnız seçilen noktaları sıralanıp çizilir.
3. `m_Hidden`: model bellekte kalır, çizilmez.
4. Dosya okuma düzeltmesi: okuma komutu geçici bellekte duruyordu, büyük PLY'lerde hata ve çökme yapıyordu; kalıcı belleğe alındı.
