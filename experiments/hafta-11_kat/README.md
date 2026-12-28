# Hafta 11 · Kat rotası ve ölçü sonuçları

| Dosya | İçerik |
|---|---|
| `rotalar.csv` | 4 başlangıç, 9 hedef, 4 yöntem: 128 rotanın uzunluğu, en dar yeri, geçtiği kapılar |
| `dijkstra_navmesh.csv` | Tekerlekli sandalye rotaları: ağırlıklı Dijkstra ve Unity NavMesh |
| `olcu_dogrulama.csv` | Şerit metre ve kat modeli; rapordaki 19 ölçü ve dışarıda kalanlar, nedenleriyle |
| `karo_araligi.csv` | Sarı karoların 12 bölgedeki aralığı (modelin ölçeği katın her yerinde aynı mı) |

Öne çıkanlar:
- 19 ölçüde ortalama mutlak hata 1,9 cm, en büyük 4,2 cm. Derslik 3'ün içi yaklaşık %2 küçük.
- Derslik 1, halkanın batı kolu ve Derslik 2 koridorunda metre ölçüsü yok.
- Dijkstra 16 çiftin hepsinde tam yol buldu, NavMesh 9'unda. Tekerlekli sandalyeyle çıkılamayan kürsü için NavMesh 4 denemenin 3'ünde yolu tamamlanmış gösterdi; Dijkstra dördünde de "ulaşılamaz" dedi.

![Erişilebilirlik haritası](gorseller/erisilebilirlik_haritasi.jpg)

Sarı: hissedilebilir yüzey. Mor: kürsü platformu. Yeşil: açık sınıf kapısı. Koyu gri nokta: asansör, mavi: tuvalet, yeşil nokta: tekerlekli sandalye işaretli tuvalet, mor nokta: merdiven.

![Asansörden Derslik 1'e üç rota](gorseller/uc_rota.jpg)

Diğer görseller `gorseller/` klasöründe: koridorda rota, üst kata çıkış, en yakın tuvalet, kürsü, VR menüsü, ölçü görünüşleri.
