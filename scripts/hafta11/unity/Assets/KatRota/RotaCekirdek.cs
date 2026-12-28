// Bütün kat için erişilebilir rota çekirdeği. Unity'ye bağımlı değildir; aynı dosya Unity dışında da denenebilir.
// Harita: kat_rota.bytes (10 cm ızgara). Her hücrede zemin türü ve en yakın engele uzaklık (açıklık) vardır.
// Yöntem: ağırlıklı Dijkstra (istenirse A*), sonra maliyeti artırmayan ip germe ile düzleştirme.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;

namespace KatRota
{
    public enum Profil { TekerlekliSandalye = 0, Yuruyen = 2 }

    // Zemin türleri (kat_rota.bytes)
    public static class Tur { public const byte Kapali = 0, Zemin = 1, SariHat = 2, Platform = 3, Basamak = 4, KapiYani = 5, Kapi = 6, Esya = 7; public static bool Dolu(byte t) => t == Kapali || t == Esya; }

    public struct Nokta
    {
        public float x, z;
        public Nokta(float x, float z) { this.x = x; this.z = z; }
        public static float Uzaklik(Nokta a, Nokta b) { float dx = a.x - b.x, dz = a.z - b.z; return (float)Math.Sqrt(dx * dx + dz * dz); }
    }

    [Serializable] public class Kapi { public string id, ad, kaynak; public float x, z, ix, iz, genislik_cm, cift_cm; public bool modeldeKapali; [NonSerialized] public bool ikiKanatAcik, kapali; public float Net => ikiKanatAcik ? cift_cm : genislik_cm; }
    [Serializable] public class Hedef { public string id, ad, tur, not; public float[] noktalar, yedek, engelli, kapilar; /* kapilar: noktalarla aynı sırada, bakılacak kapının ortası; engelli: tekerlekli sandalye işareti olanlar */ public string[] etiket; /* noktalarla aynı sırada: kapıdaki işaret */ }
    [Serializable] public class Bolge { public string ad; public float x0, x1, z0, z1; public bool Icinde(Nokta p) => p.x >= x0 && p.x <= x1 && p.z >= z0 && p.z <= z1; }
    [Serializable] public class KatBilgisi { public string surum, birim; public Hedef[] hedefler; public Kapi[] kapilar; public Bolge[] bolgeler; public float[] sari; }

    public struct Engel { public float x, z, r; public Engel(float x, float z, float r) { this.x = x; this.z = z; this.r = r; } }

    public class Kural
    {
        public Profil profil;
        public float enAzAciklik;      // m: gövde yarıçapı; altındaki hücreye girilmez
        public float rahatAciklik;     // m: altındaki hücre pahalıdır, rota duvardan uzak durur
        public float darCezasi;        // rahat açıklığın altında en çok bu kadar kat ek maliyet
        public float sariDisi;         // sarı hat dışındaki zeminin çarpanı
        public bool basamakYasak;
        public float enAzKapiCm;
        public const float StandartCm = 90f;

        // katı = TS 9111'deki 90 cm net genişlik zorunlu; değilse 70 cm altı kapalı, 70-90 cm arası uyarı
        public static Kural Olustur(Profil p, bool kati)
        {
            switch (p)
            {
                case Profil.TekerlekliSandalye: return new Kural { profil = p, enAzAciklik = kati ? 0.45f : 0.35f, rahatAciklik = 0.75f, darCezasi = 1.2f, sariDisi = 1f, basamakYasak = true, enAzKapiCm = kati ? 90f : 70f };
                default: return new Kural { profil = p, enAzAciklik = 0.25f, rahatAciklik = 0.50f, darCezasi = 0.4f, sariDisi = 1f, basamakYasak = false, enAzKapiCm = 50f };
            }
        }
        // Karşılaştırma: erişilebilirliği hiç bilmeyen en kısa yol (Yöntem 1)
        public static Kural EnKisa() => new Kural { profil = Profil.Yuruyen, enAzAciklik = 0.20f, rahatAciklik = 0.20f, darCezasi = 0f, sariDisi = 1f, basamakYasak = false, enAzKapiCm = 0f };
    }

    public class Adim { public string metin; public float baslangicM, uzunlukM; public Nokta yer; public int donus; /* -1 sol, 0 düz, 1 sağ, 2 varış */ }

    public class Rota
    {
        public bool bulundu;            // hedefe tam ulaşıldı
        public bool kismi;              // hedefe ulaşılamadı; en yakın ulaşılabilir noktaya kadar çizildi
        public string neden = "";       // ulaşılamadıysa nedeni
        public List<Nokta> cizgi = new List<Nokta>();
        public List<Adim> adimlar = new List<Adim>();
        public List<Kapi> kapilar = new List<Kapi>();
        public float uzunlukM, sariOran, enDarCm, maliyet;
        public Nokta enDarYer;
        public int hedefSirasi = -1, acilanHucre;
        public double sureMs;
    }

    public class KatHaritasi
    {
        public int gen, yuk; public float x0, z0, h;
        public byte[] tur, aciklikYuruyen, aciklikSandalye;   // açıklık birimi 2 cm
        public KatBilgisi bilgi = new KatBilgisi();
        public readonly List<Engel> engeller = new List<Engel>();   // çalışırken eklenen geçici engeller

        float[] uz; int[] onceki; int[] damga; bool[] bitti; int sayac;
        float[] yA; int[] yI; int yN;   // ikili yığın

        public static KatHaritasi Oku(byte[] b)
        {
            using (var r = new BinaryReader(new MemoryStream(b)))
            {
                if (r.ReadByte() != 'K' || r.ReadByte() != 'R' || r.ReadByte() != 'T' || r.ReadByte() != '1') throw new InvalidDataException("kat_rota.bytes tanınmadı");
                var k = new KatHaritasi { gen = r.ReadInt32(), yuk = r.ReadInt32(), x0 = r.ReadSingle(), z0 = r.ReadSingle(), h = r.ReadSingle() };
                int n = k.gen * k.yuk;
                k.tur = r.ReadBytes(n); k.aciklikYuruyen = r.ReadBytes(n); k.aciklikSandalye = r.ReadBytes(n);
                if (k.aciklikSandalye.Length != n) throw new InvalidDataException("kat_rota.bytes eksik");
                k.uz = new float[n]; k.onceki = new int[n]; k.damga = new int[n]; k.bitti = new bool[n];
                k.yA = new float[1 << 16]; k.yI = new int[1 << 16];
                return k;
            }
        }

        public int Hucre(float x, float z)
        {
            int j = (int)Math.Floor(((double)x - x0) / h + 0.002), i = (int)Math.Floor(((double)z - z0) / h + 0.002);   // tam hücre sınırındaki noktalar her derleyicide aynı hücreye düşsün
            return i < 0 || j < 0 || i >= yuk || j >= gen ? -1 : i * gen + j;
        }
        public Nokta Merkez(int c) => new Nokta(x0 + (c % gen + 0.5f) * h, z0 + (c / gen + 0.5f) * h);
        public bool Yurunebilir(float x, float z) { int c = Hucre(x, z); return c >= 0 && !Tur.Dolu(tur[c]); }
        public byte TurAt(Nokta p) { int c = Hucre(p.x, p.z); return c < 0 ? Tur.Kapali : tur[c]; }
        public string BolgeAdi(Nokta p) { if (bilgi.bolgeler != null) foreach (var b in bilgi.bolgeler) if (b.Icinde(p)) return b.ad; return ""; }

        Kapi KapiAt(int c)
        {
            if (bilgi.kapilar == null) return null;
            var p = Merkez(c); Kapi en = null; float u = 2f;
            foreach (var k in bilgi.kapilar) { float d = Nokta.Uzaklik(p, new Nokta(k.x, k.z)); if (d < u) { u = d; en = k; } }
            return en;
        }

        float Aciklik(int c, Kural k)
        {
            float a = (k.basamakYasak ? aciklikSandalye[c] : aciklikYuruyen[c]) * 0.02f;
            if (engeller.Count > 0) { var p = Merkez(c); foreach (var e in engeller) { float d = Nokta.Uzaklik(p, new Nokta(e.x, e.z)) - e.r; if (d < a) a = d; } }
            return a;
        }

        // Hücrenin metre başına maliyeti; geçilemezse sonsuz
        public float Agirlik(int c, Kural k)
        {
            byte t = tur[c];
            if (Tur.Dolu(t)) return float.PositiveInfinity;
            if (k.basamakYasak && (t == Tur.Platform || t == Tur.Basamak)) return float.PositiveInfinity;
            if (t == Tur.Kapi)
            {
                var kp = KapiAt(c);
                if (kp != null && (kp.kapali || kp.Net < k.enAzKapiCm)) return float.PositiveInfinity;
            }
            float a = Aciklik(c, k);
            if (t == Tur.Kapi || t == Tur.KapiYani)
            {
                // rota açılan kanadın ortasından geçsin: kapının içinde eksenden en çok 15 cm sapar, önünde ve arkasında pay huni gibi açılır
                var kx = KapiAt(c);
                if (kx != null)
                {
                    var p = Merkez(c); float dik = Math.Abs((p.x - kx.x) * kx.iz - (p.z - kx.z) * kx.ix), boy = Math.Abs((p.x - kx.x) * kx.ix + (p.z - kx.z) * kx.iz);
                    if (dik > (t == Tur.Kapi ? 0.151f : 0.20f + 1.2f * Math.Max(0f, boy - 0.55f))) return float.PositiveInfinity;
                }
                if (a <= 0.05f) return float.PositiveInfinity;
                return 1f + (0.45f - Math.Min(0.45f, a)) * 2f;   // kapı genişliği ayrıca kapı kuralıyla denetlenir; ortadan geçsin
            }
            if (a < k.enAzAciklik) return float.PositiveInfinity;
            float w = 1f;
            if (a < k.rahatAciklik) w += k.darCezasi * (k.rahatAciklik - a) / Math.Max(0.01f, k.rahatAciklik - k.enAzAciklik);
            if (k.sariDisi > 1f && t != Tur.SariHat) w *= k.sariDisi;
            if (t == Tur.Basamak) w *= 1.5f;
            return w;
        }

        // Noktaya en yakın, bu profille durulabilen hücre
        public int EnYakinGecerli(Nokta p, Kural k, float yaricap)
        {
            int c0 = Hucre(p.x, p.z);
            if (c0 >= 0 && !float.IsInfinity(Agirlik(c0, k))) return c0;
            int r = (int)Math.Ceiling(yaricap / h), ci = (int)Math.Floor(((double)p.z - z0) / h + 0.002), cj = (int)Math.Floor(((double)p.x - x0) / h + 0.002), en = -1; float eu = yaricap;
            for (int i = Math.Max(0, ci - r); i <= Math.Min(yuk - 1, ci + r); i++)
                for (int j = Math.Max(0, cj - r); j <= Math.Min(gen - 1, cj + r); j++)
                {
                    int c = i * gen + j; if (Tur.Dolu(tur[c])) continue;
                    float u = Nokta.Uzaklik(p, Merkez(c));
                    if (u < eu && !float.IsInfinity(Agirlik(c, k)) && ArasiAcik(p, Merkez(c))) { eu = u; en = c; }
                }
            return en;
        }

        // Başlangıcı duvarın öbür tarafına taşımamak için: aradaki çizgi duvardan geçiyor mu?
        bool ArasiAcik(Nokta a, Nokta b)
        {
            float u = Nokta.Uzaklik(a, b); int n = Math.Max(1, (int)(u / (h * 0.5f))); int kapali = 0;
            for (int i = 0; i <= n; i++) { float t = i / (float)n; if (!Yurunebilir(a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t)) kapali++; }
            return kapali * h * 0.5f < 0.45f;   // eşya/duvar dibinden kurtulmaya yeter, duvarı aşmaya yetmez
        }

        // ---------------- yığın ----------------
        void Koy(float a, int c)
        {
            if (yN == yA.Length) { Array.Resize(ref yA, yN * 2); Array.Resize(ref yI, yN * 2); }
            int i = yN++;
            while (i > 0) { int u = (i - 1) >> 1; if (yA[u] <= a) break; yA[i] = yA[u]; yI[i] = yI[u]; i = u; }
            yA[i] = a; yI[i] = c;
        }
        int Al(out float a)
        {
            int c = yI[0]; a = yA[0]; yN--;
            if (yN > 0)
            {
                float s = yA[yN]; int sc = yI[yN]; int i = 0;
                while (true) { int k = 2 * i + 1; if (k >= yN) break; if (k + 1 < yN && yA[k + 1] < yA[k]) k++; if (yA[k] >= s) break; yA[i] = yA[k]; yI[i] = yI[k]; i = k; }
                yA[i] = s; yI[i] = sc;
            }
            return c;
        }

        static readonly int[] DI = { 0, 0, 1, -1, 1, 1, -1, -1 }, DJ = { 1, -1, 0, 0, 1, -1, 1, -1 };
        const float Kok2 = 1.41421356f;
        float[] agr; int[] agrDamga;

        float AgirlikHizli(int c, Kural k)
        {
            if (agrDamga[c] == sayac) return agr[c];
            float w = Agirlik(c, k); agr[c] = w; agrDamga[c] = sayac; return w;
        }

        // Dijkstra (yildiz = true ise A*). Hedeflerden ilk ulaşılanı döndürür; hiçbirine ulaşılamazsa -1.
        int Ara(int bas, List<int> hedefler, Kural k, bool yildiz, out int acilan)
        {
            int n = gen * yuk; if (agr == null) { agr = new float[n]; agrDamga = new int[n]; }
            sayac++; yN = 0; acilan = 0;
            var hs = new HashSet<int>(hedefler);
            uz[bas] = 0; onceki[bas] = -1; damga[bas] = sayac; bitti[bas] = false; Koy(yildiz ? Kestirim(bas, hedefler) : 0, bas);
            while (yN > 0)
            {
                float a; int c = Al(out a);
                if (bitti[c]) continue;
                bitti[c] = true; acilan++;
                if (hs.Contains(c)) return c;
                int ci = c / gen, cj = c % gen; float wc = AgirlikHizli(c, k), uc = uz[c];
                for (int d = 0; d < 8; d++)
                {
                    int i = ci + DI[d], j = cj + DJ[d];
                    if (i < 0 || j < 0 || i >= yuk || j >= gen) continue;
                    int m = i * gen + j;
                    if (Tur.Dolu(tur[m])) continue;
                    if (damga[m] == sayac && bitti[m]) continue;
                    float w = AgirlikHizli(m, k); if (float.IsInfinity(w)) continue;
                    if (d >= 4 && (float.IsInfinity(AgirlikHizli(ci * gen + j, k)) || float.IsInfinity(AgirlikHizli(i * gen + cj, k)))) continue;   // köşe kesme yok
                    float y = uc + (d < 4 ? h : h * Kok2) * 0.5f * (wc + w);
                    if (damga[m] != sayac || y < uz[m]) { damga[m] = sayac; bitti[m] = false; uz[m] = y; onceki[m] = c; Koy(yildiz ? y + Kestirim(m, hedefler) : y, m); }
                }
            }
            return -1;
        }
        float Kestirim(int c, List<int> hedefler)
        {
            float en = float.MaxValue; int ci = c / gen, cj = c % gen;
            foreach (int t in hedefler) { int di = Math.Abs(t / gen - ci), dj = Math.Abs(t % gen - cj); float u = h * (Math.Max(di, dj) + (Kok2 - 1f) * Math.Min(di, dj)); if (u < en) en = u; }
            return en * 0.9999f;
        }

        List<int> Yol(int c) { var l = new List<int>(); while (c >= 0) { l.Add(c); c = onceki[c]; } l.Reverse(); return l; }

        /// <summary>Başlangıçtan hedeflerin (birden çoksa en ucuzunun) birine rota.</summary>
        public Rota RotaBul(Nokta bas, IList<Nokta> hedefler, Kural k, bool yildiz = false)
        {
            var sw = Stopwatch.StartNew(); var r = new Rota();
            int b = EnYakinGecerli(bas, k, 1.6f);
            if (b < 0) { r.neden = "Başlangıç noktasında bu kullanıcı için yeterli boşluk yok"; r.sureMs = sw.Elapsed.TotalMilliseconds; return r; }
            var hc = new List<int>(); var hSira = new List<int>();
            for (int i = 0; i < hedefler.Count; i++) { int c = EnYakinGecerli(hedefler[i], k, 1.0f); if (c >= 0) { hc.Add(c); hSira.Add(i); } }
            int son = -1; int acilan = 0;
            if (hc.Count > 0) { son = Ara(b, hc, k, yildiz, out acilan); r.acilanHucre = acilan; }
            if (son >= 0)
            {
                r.bulundu = true; r.hedefSirasi = hSira[hc.IndexOf(son)]; r.maliyet = uz[son];
                Tamamla(r, Yol(son), k);
            }
            else Aciklama(r, b, hedefler, k);
            sw.Stop(); r.sureMs = sw.Elapsed.TotalMilliseconds;
            Adimla(r, k);
            return r;
        }

        // Ulaşılamadı: engelsiz en kısa yolu bul, ilk engeli söyle ve ona kadarki erişilebilir kısmı çiz
        void Aciklama(Rota r, int b, IList<Nokta> hedefler, Kural k)
        {
            var yk = Kural.EnKisa(); var hc = new List<int>(); int a;
            foreach (var p in hedefler) { int c = EnYakinGecerli(p, yk, 1.5f); if (c >= 0) hc.Add(c); }
            int yb = EnYakinGecerli(Merkez(b), yk, 1f);
            int s = hc.Count == 0 || yb < 0 ? -1 : Ara(yb, hc, yk, false, out a);
            if (s < 0 && engeller.Count > 0 && hc.Count > 0)
            {   // engelsiz hâlini ara: yolu kapatan geçici engel mi?
                var e = new List<Engel>(engeller); engeller.Clear(); s = Ara(yb < 0 ? b : yb, hc, yk, false, out a); var gec = s < 0 ? null : Yol(s); engeller.AddRange(e);
                if (gec != null) { r.neden = "Geçici engel yolu tamamen kapatıyor, başka bağlantı yok"; Kismi(r, b, gec, k); return; }
            }
            if (s < 0) { r.neden = "Hedefe yürünebilir bağlantı yok"; return; }
            var yol = Yol(s);
            int ilk = -1;
            for (int i = 0; i < yol.Count; i++) if (float.IsInfinity(Agirlik(yol[i], k))) { ilk = i; if (Neden(yol[i], k, out r.neden)) break; }
            Kismi(r, b, yol, k);
            if (string.IsNullOrEmpty(r.neden)) r.neden = "Bu kullanıcı için uygun geçiş yok";
        }

        // bu profille ulaşılabilen, yol üzerindeki son hücreye kadar çiz
        void Kismi(Rota r, int b, List<int> yol, Kural k)
        {
            int a; Ara(b, new List<int> { -2 }, k, false, out a);
            for (int i = yol.Count - 1; i >= 0; i--)
                if (damga[yol[i]] == sayac && bitti[yol[i]]) { r.kismi = true; r.maliyet = uz[yol[i]]; Tamamla(r, Yol(yol[i]), k); break; }
        }

        bool Neden(int c, Kural k, out string s)
        {
            byte t = tur[c];
            if (k.basamakYasak && (t == Tur.Basamak || t == Tur.Platform)) { s = "Kürsü platformu 45 cm yüksek, 3 basamak var, rampa yok"; return true; }
            if (t == Tur.Kapi)
            {
                var kp = KapiAt(c);
                if (kp != null) { s = kp.kapali ? kp.ad + " kapalı" : $"{kp.ad} {kp.Net:0.#} cm, gereken {k.enAzKapiCm:0} cm. İkinci kanat açılırsa {kp.cift_cm:0.#} cm"; return true; }
            }
            if (engeller.Count > 0) { var p = Merkez(c); foreach (var e in engeller) if (Nokta.Uzaklik(p, new Nokta(e.x, e.z)) - e.r < k.enAzAciklik) { s = "Yolu geçici engel kapatıyor"; return true; } }
            s = $"Geçiş ~{Math.Max(0f, Aciklik(c, k)) * 200f:0} cm, gereken {k.enAzAciklik * 200f:0} cm"; return false;
        }

        // ---------------- düzleştirme ve ölçüler ----------------
        // a-b doğrusunun maliyeti; geçilemiyorsa sonsuz
        float CizgiMaliyeti(Nokta a, Nokta b, Kural k)
        {
            float u = Nokta.Uzaklik(a, b); int n = Math.Max(1, (int)Math.Ceiling(u / (h * 0.5f))); float t = 0;
            for (int i = 0; i < n; i++)
            {
                float s = (i + 0.5f) / n; int c = Hucre(a.x + (b.x - a.x) * s, a.z + (b.z - a.z) * s);
                if (c < 0) return float.PositiveInfinity;
                float w = Agirlik(c, k); if (float.IsInfinity(w)) return w; t += w;
            }
            return t * u / n;
        }

        void Tamamla(Rota r, List<int> yol, Kural k)
        {
            // ip germe: kısaltma ancak maliyeti artırmıyorsa yapılır (sarı hattan çıkmaz, duvara yanaşmaz)
            var c = new List<Nokta>(); int i = 0; int son = yol.Count - 1; c.Add(Merkez(yol[0]));
            while (i < son)
            {
                int j = Math.Min(son, i + 420); int adim = Math.Max(1, (j - i) / 24); int sec = i + 1;
                for (; j > i + 1; j -= adim)
                {
                    float m = CizgiMaliyeti(Merkez(yol[i]), Merkez(yol[j]), k);
                    if (m <= (uz[yol[j]] - uz[yol[i]]) * 1.012f + 0.01f) { sec = j; break; }
                    adim = Math.Max(1, (j - i) / 24);
                }
                c.Add(Merkez(yol[sec])); i = sec;
            }
            // neredeyse aynı doğrultudaki noktaları at
            for (int q = c.Count - 2; q > 0; q--)
            {
                float d = DogruyaUzaklik(c[q], c[q - 1], c[q + 1]);
                if (d < 0.04f && CizgiMaliyeti(c[q - 1], c[q + 1], k) < float.PositiveInfinity) c.RemoveAt(q);
            }
            r.cizgi = c;
            float toplam = 0, sari = 0, dar = float.MaxValue; var gorulen = new HashSet<Kapi>();
            for (int q = 1; q < c.Count; q++)
            {
                float u = Nokta.Uzaklik(c[q - 1], c[q]); int n = Math.Max(1, (int)Math.Ceiling(u / 0.05f)); toplam += u;
                for (int s = 0; s <= n; s++)
                {
                    var p = new Nokta(c[q - 1].x + (c[q].x - c[q - 1].x) * s / n, c[q - 1].z + (c[q].z - c[q - 1].z) * s / n);
                    int m = Hucre(p.x, p.z); byte t = tur[m];
                    if (t == Tur.SariHat && s < n) sari += u / n;
                    if (t == Tur.Kapi) { var kp = KapiAt(m); if (kp != null && gorulen.Add(kp)) r.kapilar.Add(kp); }
                    else if (s % 2 == 0 && t != Tur.KapiYani && t != Tur.Basamak && t != Tur.Platform)
                    {
                        float g = GecitCm(p, new Nokta(c[q].x - c[q - 1].x, c[q].z - c[q - 1].z), k); if (g < dar) { dar = g; r.enDarYer = p; }
                    }
                }
            }
            r.uzunlukM = toplam; r.sariOran = toplam > 0.01f ? sari / toplam : 0f; r.enDarCm = dar == float.MaxValue ? 0f : dar;
        }

        // Yürüyüş yönüne dik serbest genişlik (cm): iki yandaki ilk engele uzaklıkların toplamı. Harita 10 cm olduğundan hata payı ±10 cm.
        public float GecitCm(Nokta p, Nokta yon, Kural k)
        {
            float u = (float)Math.Sqrt(yon.x * yon.x + yon.z * yon.z); if (u < 1e-5f) return 400f;
            float dx = -yon.z / u, dz = yon.x / u, t = 0;
            for (int s = -1; s <= 1; s += 2)
            {
                float m = 0;
                for (; m < 2f; m += 0.05f)
                {
                    float x = p.x + s * dx * m, z = p.z + s * dz * m; int c = Hucre(x, z); if (c < 0) break;
                    byte q = tur[c]; if (Tur.Dolu(q) || (k.basamakYasak && (q == Tur.Platform || q == Tur.Basamak))) break;
                    bool e = false; foreach (var en in engeller) if (Nokta.Uzaklik(new Nokta(x, z), new Nokta(en.x, en.z)) < en.r) { e = true; break; }
                    if (e) break;
                }
                t += m;
            }
            return t * 100f;
        }

        static float DogruyaUzaklik(Nokta p, Nokta a, Nokta b)
        {
            float dx = b.x - a.x, dz = b.z - a.z, u = dx * dx + dz * dz; if (u < 1e-6f) return Nokta.Uzaklik(p, a);
            float t = Math.Max(0f, Math.Min(1f, ((p.x - a.x) * dx + (p.z - a.z) * dz) / u));
            return Nokta.Uzaklik(p, new Nokta(a.x + t * dx, a.z + t * dz));
        }

        // ---------------- yol tarifi ----------------
        void Adimla(Rota r, Kural k)
        {
            r.adimlar.Clear(); if (r.cizgi.Count < 2) return;
            var c = Sadelestir(r.cizgi, 0.45f);
            // çok kısa parçaları komşusuna kat
            for (bool degisti = true; degisti && c.Count > 2;)
            {
                degisti = false;
                for (int i = 0; i + 1 < c.Count; i++)
                {
                    if (Nokta.Uzaklik(c[i], c[i + 1]) >= 1.7f || KapiYakin(c[i], r) || KapiYakin(c[i + 1], r)) continue;
                    if (i == 0) c.RemoveAt(1); else if (i + 1 == c.Count - 1) c.RemoveAt(i);
                    else { c[i] = new Nokta((c[i].x + c[i + 1].x) / 2, (c[i].z + c[i + 1].z) / 2); c.RemoveAt(i + 1); }
                    degisti = true; break;
                }
            }
            float yolM = 0;
            for (int i = 1; i < c.Count; i++)
            {
                float u = Nokta.Uzaklik(c[i - 1], c[i]);
                int donus = 0; string on = "";
                if (i > 1)
                {
                    double a0 = Math.Atan2(c[i - 1].x - c[i - 2].x, c[i - 1].z - c[i - 2].z), a1 = Math.Atan2(c[i].x - c[i - 1].x, c[i].z - c[i - 1].z);
                    double d = (a1 - a0) * 180 / Math.PI; while (d > 180) d -= 360; while (d < -180) d += 360;   // artı = sağ (Unity: saat yönü)
                    if (Math.Abs(d) > 30) { donus = d > 0 ? 1 : -1; on = (Math.Abs(d) < 60 ? "Hafif " : "") + (d > 0 ? "sağa dön, " : "sola dön, "); if (on[0] == 's') on = "S" + on.Substring(1); }
                }
                var orta = new Nokta((c[i - 1].x + c[i].x) / 2, (c[i - 1].z + c[i].z) / 2);
                if (donus == 0 && r.adimlar.Count > 0) { var o = r.adimlar[r.adimlar.Count - 1]; o.uzunlukM += u; o.metin = Metin(o, r, k); yolM += u; continue; }
                var ad = new Adim { baslangicM = yolM, uzunlukM = u, yer = c[i - 1], donus = donus };
                ad.metin = on; onEk[ad] = on; yerAdi[ad] = BolgeAdi(orta); ad.metin = Metin(ad, r, k); r.adimlar.Add(ad); yolM += u;
            }
            onEk.Clear(); yerAdi.Clear();
            var v = new Adim { baslangicM = yolM, yer = c[c.Count - 1], donus = 2, metin = r.bulundu ? "Hedefe ulaştın" : "Buradan ötesi erişilebilir değil" };
            r.adimlar.Add(v);
        }
        static bool KapiYakin(Nokta p, Rota r) { foreach (var k in r.kapilar) if (Nokta.Uzaklik(p, new Nokta(k.x, k.z)) < 1.3f) return true; return false; }
        readonly Dictionary<Adim, string> onEk = new Dictionary<Adim, string>(), yerAdi = new Dictionary<Adim, string>();
        string Metin(Adim a, Rota r, Kural k)
        {
            string on = onEk[a], yer = yerAdi[a], m = $"{Math.Max(1, Math.Round(a.uzunlukM)):0} m ilerle";
            string s = on + m + (yer != "" ? " (" + yer + ")" : "");
            foreach (var kp in r.kapilar) { float km = Izdusum(r, new Nokta(kp.x, kp.z)); if (km > a.baslangicM && km <= a.baslangicM + a.uzunlukM) s += $", {kp.ad.ToLowerInvariant().Replace("derslik", "Derslik")} ({kp.Net:0.#} cm)"; }
            return char.ToUpper(s[0], new System.Globalization.CultureInfo("tr-TR")) + s.Substring(1);
        }

        static List<Nokta> Sadelestir(List<Nokta> c, float esik)
        {
            var tut = new bool[c.Count]; tut[0] = tut[c.Count - 1] = true; var y = new Stack<int[]>(); y.Push(new[] { 0, c.Count - 1 });
            while (y.Count > 0)
            {
                var q = y.Pop(); float en = esik; int ei = -1;
                for (int i = q[0] + 1; i < q[1]; i++) { float d = DogruyaUzaklik(c[i], c[q[0]], c[q[1]]); if (d > en) { en = d; ei = i; } }
                if (ei > 0) { tut[ei] = true; y.Push(new[] { q[0], ei }); y.Push(new[] { ei, q[1] }); }
            }
            var s = new List<Nokta>(); for (int i = 0; i < c.Count; i++) if (tut[i]) s.Add(c[i]); return s;
        }

        // Rota üzerinde baştan m metre ilerideki nokta
        public static Nokta Ileri(Rota r, float m)
        {
            if (r.cizgi.Count == 0) return new Nokta(float.NaN, float.NaN);
            for (int i = 1; i < r.cizgi.Count; i++)
            {
                float u = Nokta.Uzaklik(r.cizgi[i - 1], r.cizgi[i]);
                if (m <= u) { float t = u < 1e-5f ? 0 : Math.Max(0, m) / u; return new Nokta(r.cizgi[i - 1].x + (r.cizgi[i].x - r.cizgi[i - 1].x) * t, r.cizgi[i - 1].z + (r.cizgi[i].z - r.cizgi[i - 1].z) * t); }
                m -= u;
            }
            return r.cizgi[r.cizgi.Count - 1];
        }
        // p'nin rota üzerindeki en yakın yeri (baştan metre)
        public static float Izdusum(Rota r, Nokta p) { float s; return Izdusum(r, p, out s); }
        public static float Izdusum(Rota r, Nokta p, out float sapma)
        {
            float en = float.MaxValue, yer = 0, top = 0;
            for (int i = 1; i < r.cizgi.Count; i++)
            {
                Nokta a = r.cizgi[i - 1], b = r.cizgi[i]; float dx = b.x - a.x, dz = b.z - a.z, u = (float)Math.Sqrt(dx * dx + dz * dz);
                float t = u < 1e-5f ? 0 : Math.Max(0f, Math.Min(1f, ((p.x - a.x) * dx + (p.z - a.z) * dz) / (u * u)));
                float d = Nokta.Uzaklik(p, new Nokta(a.x + t * dx, a.z + t * dz));
                if (d < en) { en = d; yer = top + t * u; }
                top += u;
            }
            sapma = en; return yer;
        }

        /// <summary>Erişilebilirliği bilmeyen bir rotanın bu kullanıcı için kaç yerde ihlal içerdiği (Yöntem 1 karşılaştırması).</summary>
        public List<string> Ihlaller(Rota r, Kural k)
        {
            var l = new List<string>(); if (r.cizgi.Count < 2) return l; bool onceIhlal = false; var kapiG = new HashSet<Kapi>(); bool plt = false;
            for (float m = 0; m <= r.uzunlukM; m += 0.05f)
            {
                var p = Ileri(r, m); int c = Hucre(p.x, p.z); byte t = tur[c];
                if (t == Tur.Kapi) { var kp = KapiAt(c); if (kp != null && kp.Net < Kural.StandartCm && kapiG.Add(kp)) l.Add($"{kp.ad} {kp.Net:0.#} cm"); onceIhlal = false; continue; }
                if (t == Tur.KapiYani) { onceIhlal = false; continue; }
                if (t == Tur.Basamak || t == Tur.Platform) { if (k.basamakYasak && !plt) { l.Add("basamak/platform"); plt = true; } continue; }
                if (TurAt(new Nokta(p.x + 0.6f, p.z)) == Tur.Basamak || TurAt(new Nokta(p.x - 0.6f, p.z)) == Tur.Basamak || TurAt(new Nokta(p.x, p.z + 0.6f)) == Tur.Basamak || TurAt(new Nokta(p.x, p.z - 0.6f)) == Tur.Basamak) continue;
                var q = Ileri(r, m + 0.1f); float g = GecitCm(p, new Nokta(q.x - p.x, q.z - p.z), k);
                bool dar = g < Kural.StandartCm; if (dar && !onceIhlal) l.Add($"dar geçit ~{g:0} cm"); onceIhlal = dar;
            }
            return l;
        }
    }
}
