// T: seçili hedefe sunum. Bulunduğun yerden başlar, adım adım anlatarak yürür. Hedef seçili değilse önce sorar.
//    Sürerken: Boşluk duraklat/devam, 1-9 hedefi değiştir (yine o andaki yerden), P/K/L/E/X/C ayar değiştir, T bitir.
// B: hazır tur, 7 sahne. Sürerken: Boşluk duraklat/devam, sağ-sol ok sahne değiştir, B ya da T bitir; öbür tuşlar kilitlidir.
// Y: kamerayı seçili rota boyunca yazısız yürütür.
// VR: menüdeki "Beni götür" ya da B. Kafa dönüşüne hiç dokunmaz, yavaş ve sabit hızla kaydırır, kenarları karartır, köşelerde ekranı bir an karartıp yönü çevirir; çubuğa dokununca bırakır.
using System.Collections;
using UnityEngine;

namespace KatRota
{
    public class KatSunum : MonoBehaviour
    {
        public float yurutmeHizi = 2.2f;
        KatRotaYonetici y; Coroutine is_; bool tur, tek, cekimde, durakladi; int atla, sahne; float baslama = -99f, mesajBit, soruBit; string metin = ""; Hedef tekHedef, gorulen;
        void Awake() { y = GetComponent<KatRotaYonetici>(); }

        void Update()
        {
            if (!y.Hazir) return; if (y.Yuruyus.Vr) { VrGuncelle(); return; }
#if UNITY_EDITOR
            if (is_ == null && UnityEditor.SessionState.GetBool("KatRota.cekim", false)) { UnityEditor.SessionState.SetBool("KatRota.cekim", false); is_ = StartCoroutine(Cekim(Mathf.Max(0, 14f - Time.timeSinceLevelLoad))); }   // model yüklensin
#endif
            if (!cekimde) TurTuslari();
            if (tur) y.altYazi = metin + (metin == "" ? "" : $"\n<size={Mathf.RoundToInt(17 * Mathf.Max(0.7f, Screen.height / 1080f) * y.yaziOlcegi)}><color=#9FB3C8>{(tek ? "Sunum" : $"Hazır tur {sahne + 1}/{SahneSayisi}")}{(durakladi ? "   <b>DURAKLATILDI</b>" : "")}   Boşluk: {(durakladi ? "devam" : "duraklat")}   {(tek ? "1-9: hedef değiştir   T: bitir" : "Sağ ok: sonraki   B: bitir")}</color></size>");
            else if (mesajBit > 0 && Time.time > mesajBit) { mesajBit = 0; y.altYazi = ""; }
            if (Girdi.Basildi(KeyCode.F)) Fotograf("foto_" + System.DateTime.Now.ToString("HHmmss"));
            if (Application.isEditor && is_ == null && !tur && Girdi.Basildi(KeyCode.J)) is_ = StartCoroutine(Cekim());
            if (!tur && Girdi.Basildi(KeyCode.Y)) { bool acikti = is_ != null; Durdur(); if (!acikti && y.SonRota != null) is_ = StartCoroutine(Tek()); }
        }

        // ---------------- VR ----------------
        public float vrGoturmeHizi = 1.1f; [Tooltip("Köşelerde kullanıcıyı gidiş yönüne çevir")] public bool vrDondur = true;
        public float Kararma { get; private set; }   // 0-1, KatVrMenu çizer
        public bool Gidiyor => tur; public float VrHizi { get; private set; } public float VarisAni { get; private set; } = -1f;
        public void VrMesaj(string s, float sn) { if (!tur) Mesaj(s, sn); }
        public void Gotur() { if (y.SeciliHedef == null) return; Durdur(); baslama = Time.time; tur = true; tek = true; eskiYardim = y.yardim; VarisAni = -1f; is_ = StartCoroutine(VrTur_()); }
        public void VrDur(string mesaj) { Durdur(); VrHizi = 0; Kararma = 0; if (mesaj != "") Mesaj(mesaj, 6f); }

        void VrGuncelle()
        {
            if (Girdi.VrBasildi(1) || (!Girdi.taklit && Girdi.Basildi(KeyCode.T))) { if (tur) VrDur("Durdun. Devam etmek için B, menü için A"); else if (y.SeciliHedef != null) Gotur(); else Mesaj("Önce menüden hedef seç: A", 4f); }
            else if (tur && y.SeciliHedef != tekHedef && tekHedef != null) { if (y.SeciliHedef == null) VrDur(""); else Gotur(); }
            if (tur) y.altYazi = metin; else if (mesajBit > 0 && Time.time > mesajBit) { mesajBit = 0; y.altYazi = ""; }
        }

        IEnumerator VrTur_()
        {
            y.tekTur = true; atla = 0; durakladi = false; tekHedef = y.SeciliHedef; metin = "Rota kuruluyor"; yield return RotaBekle(); y.SesOnek("Yola çıkıyoruz"); y.Hesapla(); yield return RotaBekle();
            var r = y.SonRota; string ad = y.HedefAdi; if (r == null) { VrDur("Rota kurulamadı"); yield break; }
            if (r.cizgi.Count < 2 || r.uzunlukM < VrKala(r) + 0.3f) { VrDur(r.bulundu ? "Zaten buradasın: " + ad : "Erişilebilir yol yok. " + r.neden); yield break; }
            metin = $"{ad}: {r.uzunlukM:0} m" + (r.bulundu ? "" : ". Tam ulaşılamıyor, en yakın noktaya gidiyoruz") + ". Durmak için B";
            float m = y.Ilerleme, hiz = 0, donM = 0; var yonum = Yon(r, m, 0.3f, 1.4f); if (vrDondur) yield return Kirp(() => y.Yuruyus.VrYonel(yonum)); yield return Bekle(1.8f); m = y.Ilerleme; var once = KatHaritasi.Ileri(r, m);
            while (true)
            {
                if (y.SonRota != r) { r = y.SonRota; if (r == null || r.cizgi.Count < 2) break; m = y.Ilerleme; once = KatHaritasi.Ileri(r, m); donM = 0; }
                float son = r.uzunlukM - VrKala(r); if (m >= son) break;
                if (Girdi.Cubuk(UnityEngine.XR.XRNode.LeftHand).magnitude > 0.4f) { VrDur("Sen yürüyorsun, çizgiyi takip et. Tekrar götürmem için B"); yield break; }
                if (vrDondur && m >= donM && Mathf.Abs(Vector3.SignedAngle(yonum, Yon(r, m, 0.1f, 0.9f), Vector3.up)) > 28f)
                {   // köşe: hep birden ve ekran karanlıkken döner, başın kendi hareketine karışmaz
                    var yeni = Yon(r, m, 0.8f, 2.2f); float a = Vector3.SignedAngle(yonum, yeni, Vector3.up); yield return Kirp(() => y.Yuruyus.VrDon(a)); yonum = yeni; donM = m + 1.1f; hiz *= 0.5f; if (y.SonRota != r) continue;
                }
                hiz = Mathf.MoveTowards(hiz, vrGoturmeHizi * Mathf.Clamp01((son - m) * 0.8f + 0.2f), 0.9f * Time.deltaTime); m += hiz * Time.deltaTime; VrHizi = hiz;
                var p = KatHaritasi.Ileri(r, m); var k = y.Konum(); var hata = new Vector3(p.x - k.x, 0, p.z - k.z) * (1f - Mathf.Exp(-1.5f * Time.deltaTime)); float enCok = 0.4f * Time.deltaTime; if (hata.magnitude > enCok) hata = hata.normalized * enCok;
                y.Yuruyus.VrKaydir(new Vector3(p.x - once.x, 0, p.z - once.z) + hata); once = p; metin = AdimYazisi(r, m); yield return null;
            }
            Vector3 kapi; if (vrDondur && VarisKapisi(out kapi)) yield return Kirp(() => { var k = y.Konum(); y.Yuruyus.VrYonel(new Vector3(kapi.x - k.x, 0, kapi.z - k.z)); });
            VrDur(VarisYazisi()); y.VarisSesi(); mesajBit = Time.time + 12f; VarisAni = Time.time;
        }
        static Vector3 Yon(Rota r, float m, float a, float b) { float son = r.uzunlukM; var p = KatHaritasi.Ileri(r, Mathf.Min(m + a, Mathf.Max(0, son - 0.4f))); var q = KatHaritasi.Ileri(r, Mathf.Min(m + b, son)); return new Vector3(q.x - p.x, 0, q.z - p.z); }
        IEnumerator Kirp(System.Action a) { while (Kararma < 1f) { Kararma = Mathf.Min(1f, Kararma + Time.deltaTime / 0.14f); yield return null; } a(); yield return null; while (Kararma > 0f) { Kararma = Mathf.Max(0f, Kararma - Time.deltaTime / 0.20f); yield return null; } }
        bool VarisKapisi(out Vector3 kapi)
        {
            kapi = Vector3.zero; var h = y.SeciliHedef; var r = y.SonRota; if (h == null || h.kapilar == null || r == null || r.cizgi.Count == 0) return false; var son = r.cizgi[r.cizgi.Count - 1]; var l = KatRotaYonetici.Noktalar(h.noktalar); var k = KatRotaYonetici.Noktalar(h.kapilar); float u = 2f; bool v = false;
            for (int i = 0; i < l.Count && i < k.Count; i++) { float d = Nokta.Uzaklik(l[i], son); if (d < u) { u = d; kapi = new Vector3(k[i].x, 0, k[i].z); v = true; } } return v;
        }
        float VrKala(Rota r) { var h = y.SeciliHedef; return !r.bulundu ? 1f : h != null && h.kapilar != null && h.kapilar.Length > 1 ? 1.1f : 0.6f; }

        public string VarisYazisi()
        {
            var r = y.SonRota; var h = y.SeciliHedef; if (r == null || h == null) return "";
            if (!r.bulundu) return "Buradan ötesi erişilebilir değil. " + r.neden; string isaret = y.Etiket();
            return ($"{y.HedefAdi}: hedefe ulaştık. " + (isaret != "" ? "Kapıdaki işaret: " + isaret + "." : h.tur == "tuvalet" ? "" : h.not)).Trim();
        }

        void TurTuslari()
        {
            bool t = Girdi.Basildi(KeyCode.T), b = Girdi.Basildi(KeyCode.B), yeni = Time.time - baslama < 3f;   // ilk 3 saniyede ikinci basış yok sayılır
            if (tur && (tek ? t : t || b)) { if (!yeni) { bool tk = tek; Durdur(); Mesaj(tk ? "Sunum durduruldu. Buradan devam etmek için T" : "Hazır tur durduruldu. Yeniden başlatmak için B", 8f); } }
            else if (b) { Durdur(); tur = true; is_ = StartCoroutine(Tur_()); }
            else if (t && y.SeciliHedef == null) { Mesaj("Nereye gidelim? 1-9 ile hedef seç, bulunduğun yerden başlayalım", 15f); soruBit = Time.time + 15f; }
            else if (t || (!tur && soruBit > Time.time && y.SeciliHedef != null)) { Durdur(); baslama = Time.time; TekBaslat(); }
            else if (tur && tek && y.SeciliHedef != tekHedef) { if (y.SeciliHedef == null) { Durdur(); Mesaj("Rota silindi, sunum durdu. Yeni hedef için 1-9, sonra T"); } else { StopAllCoroutines(); TekBaslat(); } }   // yürürken hedef değişti
            if (!tur && y.SeciliHedef != null && y.SeciliHedef != gorulen) Mesaj(y.HedefAdi + " seçildi. Sunumu başlatmak için T", 6f);
            gorulen = y.SeciliHedef; if (!tur) return;
            if (Girdi.Basildi(KeyCode.Space)) durakladi = !durakladi;
            if (tek) return;
            if (Girdi.Basildi(KeyCode.RightArrow)) { atla = 1; durakladi = false; }
            if (Girdi.Basildi(KeyCode.LeftArrow)) { atla = -1; durakladi = false; }
        }

        // F: tek fotoğraf. J (yalnız Editor) ya da menüden "Deneme fotoğraflarını çek": proje klasöründeki cekim.txt'teki bakışları sırayla çeker.
        static string Klasor() { string k = System.IO.Path.Combine(Application.isEditor ? System.IO.Path.GetDirectoryName(Application.dataPath) : Application.persistentDataPath, "Goruntuler"); System.IO.Directory.CreateDirectory(k); return k; }
        void Fotograf(string ad) { string f = System.IO.Path.Combine(Klasor(), ad + ".png"); ScreenCapture.CaptureScreenshot(f); Debug.Log("KatRota: fotoğraf " + f); }

        // satır: ad;x;z;yaw;pitch;kullanıcı(0-2);hedef;seçenek
        // seçenek: C en kısa yol, H paneli gizle, B büyük yazı, G gerçekçi çizgi, K 90 cm kuralı, L ikinci kanat, N NavMesh, V sesli tarif, Y rotayı yürüt, E:x:z:r engel
        // "TUR;3" satırı sunum turunu oynatır, 3 saniyede bir çeker. Sonuçlar Goruntuler/cekim_kayit.txt dosyasına da yazılır.
        IEnumerator Cekim(float once = 0)
        {
            string f = System.IO.Path.Combine(System.IO.Path.GetDirectoryName(Application.dataPath), "cekim.txt"); if (!System.IO.File.Exists(f)) { Debug.Log("KatRota: cekim.txt yok"); is_ = null; yield break; }
            Application.runInBackground = true; cekimde = true; y.Yuruyus.cekim = true; bool eskiY = y.yardim; y.yardim = false; if (once > 0) yield return new WaitForSeconds(once);
            var ci = System.Globalization.CultureInfo.InvariantCulture; bool eskiG = y.gercekciCizgi; float eskiO = y.yaziOlcegi; var kayit = new System.Text.StringBuilder(); string kf = System.IO.Path.Combine(Klasor(), "cekim_kayit.txt");
            foreach (var satir in System.IO.File.ReadAllLines(f))
            {
                var p = satir.Trim().Split(';'); if (satir.StartsWith("#")) continue;
                if (p[0] == "TUR")
                {
                    float ara = p.Length > 1 ? float.Parse(p[1], ci) : 3f; bool bitti = false; tur = true; StartCoroutine(Sonra(Tur_(), () => bitti = true)); int k = 0;
                    while (!bitti) { yield return new WaitForSeconds(ara); if (bitti) break; k++; Fotograf("tur_" + k.ToString("00")); kayit.AppendLine("== tur_" + k.ToString("00") + " | " + y.altYazi + "\n" + y.PanelMetni()); }
                    Toparla(); continue;
                }
                if (p.Length < 7) continue; string sec = p.Length > 7 ? p[7] : "";
                y.RotaSil(); y.EngelleriSil(); yield return RotaBekle(); y.ekBilgi = ""; y.NavCiz(null); y.katiKural = sec.Contains("K"); y.ikinciKanat = sec.Contains("L"); y.profil = p[5].Trim() == "0" ? Profil.TekerlekliSandalye : Profil.Yuruyen; y.enKisaGoster = sec.Contains("C"); y.panelGizli = sec.Contains("H"); y.yaziOlcegi = sec.Contains("B") ? 1.7f : eskiO; y.gercekciCizgi = sec.Contains("G"); y.CizgiKipi();
                float yaw = float.Parse(p[3], ci); y.Yuruyus.otomatik = true; y.Yuruyus.Isinlan(new Vector3(float.Parse(p[1], ci), 0, float.Parse(p[2], ci)), Quaternion.Euler(0, yaw, 0) * Vector3.forward); y.Yuruyus.Bak(yaw, float.Parse(p[4], ci));
                int e = sec.IndexOf("E:"); if (e >= 0) { var q = sec.Substring(e + 2).Split(':'); y.EngelKoy(new Nokta(float.Parse(q[0], ci), float.Parse(q[1], ci)), float.Parse(q[2], ci)); }
                if (p[6] != "-") y.HedefSec(y.HedefBul(p[6])); yield return RotaBekle(); if (sec.Contains("N")) { y.NavMeshKarsilastir(); yield return new WaitForSeconds(8f); } if (sec.Contains("V")) { y.Ses(true); yield return new WaitForSeconds(4f); }
                yield return new WaitForSeconds(1.2f); float t0 = Time.realtimeSinceStartup, enk = 0; int n = 0; while (Time.realtimeSinceStartup - t0 < 0.6f) { yield return null; n++; enk = Mathf.Max(enk, Time.unscaledDeltaTime); }
                Fotograf(p[0]); var r = y.SonRota; kayit.AppendLine($"== {p[0]} | {n / (Time.realtimeSinceStartup - t0):0} FPS, en kötü kare {enk * 1000:0.0} ms" + (r == null ? "" : $" | bulundu={r.bulundu} uzunluk={r.uzunlukM:0.00} maliyet={r.maliyet:0.00} neden={r.neden}")).AppendLine(y.PanelMetni()); if (r != null) foreach (var a in r.adimlar) kayit.AppendLine("   - " + a.metin);
                yield return new WaitForSeconds(0.4f); if (sec.Contains("V")) y.Ses(false);
                if (sec.Contains("Y") && r != null) { bool bitti = false; int k = 0; StartCoroutine(Sonra(Yurut(9999f), () => bitti = true)); while (!bitti) { yield return new WaitForSeconds(1f); k++; Fotograf(p[0] + "_" + k.ToString("00")); } }
                System.IO.File.WriteAllText(kf, kayit.ToString());
            }
            kayit.AppendLine("== bitti"); System.IO.File.WriteAllText(kf, kayit.ToString());
            y.panelGizli = false; y.yaziOlcegi = eskiO; y.gercekciCizgi = eskiG; y.CizgiKipi(); y.enKisaGoster = false; y.katiKural = false; y.ikinciKanat = false; y.yardim = eskiY; y.RotaSil(); y.EngelleriSil(); y.Yuruyus.otomatik = false; y.Yuruyus.cekim = false; cekimde = false; is_ = null; Debug.Log("KatRota: çekim bitti");
#if UNITY_EDITOR
            if (UnityEditor.SessionState.GetBool("KatRota.cekimCik", false)) { UnityEditor.SessionState.SetBool("KatRota.cekimCik", false); yield return new WaitForSeconds(1f); UnityEditor.EditorApplication.ExitPlaymode(); }
#endif
        }
        IEnumerator Sonra(IEnumerator i, System.Action a) { yield return i; a(); }

        void Durdur() { StopAllCoroutines(); is_ = null; y.Yuruyus.cekim = false; cekimde = false; Toparla(); }
        void Toparla()
        {
            VrHizi = 0; y.Yuruyus.otomatik = false; y.altYazi = ""; metin = ""; durakladi = false; atla = 0; soruBit = 0; mesajBit = 0; if (!tur) return;
            tur = false; if (tek) { tek = false; y.tekTur = false; y.yardim = eskiYardim; return; }   // kullanıcının engel ve ayarlarına dokunma
            y.sunumda = false; y.yardim = eskiYardim; y.enKisaGoster = false; y.katiKural = false; y.ikinciKanat = false; y.EngelleriSil();
        }
        void Mesaj(string s, float sn = 4f) { y.altYazi = s; mesajBit = Time.time + sn; y.Soylet(s); }

        // tur içinde bekleme: duraklatılınca saat durur, sahne atlanınca hemen biter
        IEnumerator Bekle(float sn) { for (float t = 0; t < sn && atla == 0;) { if (!durakladi) t += Time.deltaTime; yield return null; } }

        IEnumerator Tek() { yield return Yurut(9999f); y.Yuruyus.otomatik = false; is_ = null; }

        IEnumerator RotaBekle() { yield return null; yield return null; while (y.Hesapliyor) yield return null; yield return null; }

        // Kamerayı rota boyunca yürüt; enCok metre sonra ya da hedefe kala metre kalınca dur. Yolda rota değişirse yenisinden sürer.
        IEnumerator Yurut(float enCok, float kala = 0.6f)
        {
            var kam = Camera.main.transform; var r = y.SonRota; if (r == null || r.cizgi.Count < 2) yield break;
            y.Yuruyus.otomatik = true; float m = y.Ilerleme, son = Mathf.Min(r.uzunlukM - kala, m + enCok), hiz = 0, gidilen = 0; Vector3 bak = Vector3.zero;
            while (m < son && atla == 0)
            {
                if (durakladi) { hiz = 0; yield return null; continue; }
                if (y.SonRota != r) { r = y.SonRota; if (r == null || r.cizgi.Count < 2) break; if (tek) kala = Kala(r); m = y.Ilerleme; son = Mathf.Min(r.uzunlukM - kala, m + enCok - gidilen); }
                if (tek) metin = AdimYazisi(r, m); hiz = Mathf.MoveTowards(hiz, yurutmeHizi * (tek && r.uzunlukM > 40f ? 1.3f : 1f) * Mathf.Clamp01((son - m) * 0.8f + 0.15f), 2f * Time.deltaTime); m += hiz * Time.deltaTime; gidilen += hiz * Time.deltaTime;
                var p = KatHaritasi.Ileri(r, m); var on = KatHaritasi.Ileri(r, Mathf.Min(r.uzunlukM, m + 2.4f)); float g = y.profil == Profil.TekerlekliSandalye ? 1.2f : 1.6f;
                byte t = y.Harita.TurAt(p); if (t == Tur.Platform) g += 0.45f; else if (t == Tur.Basamak) g += 0.22f;
                var yer = y.transform.TransformPoint(new Vector3(p.x, g, p.z)); kam.position = Vector3.Lerp(kam.position, yer, 1f - Mathf.Exp(-7f * Time.deltaTime));
                var d = new Vector3(on.x - p.x, 0, on.z - p.z); if (d.magnitude > 1.1f) bak = y.transform.TransformDirection(d.normalized + Vector3.down * 0.12f); if (bak.sqrMagnitude > 0.02f) { kam.rotation = Quaternion.Slerp(kam.rotation, Quaternion.LookRotation(bak), 1f - Mathf.Exp(-3.2f * Time.deltaTime)); }
                yield return null;
            }
            if (!tur) y.Yuruyus.otomatik = false;
        }

        // Kamerayı bir noktaya çevir ve orada tut
        IEnumerator Bak(Nokta n, float sn, float yukseklik = 0.4f)
        {
            var kam = Camera.main.transform; y.Yuruyus.otomatik = true; var h = y.transform.TransformPoint(new Vector3(n.x, yukseklik, n.z));
            for (float t = 0; t < sn && atla == 0;) { if (!durakladi) t += Time.deltaTime; kam.rotation = Quaternion.Slerp(kam.rotation, Quaternion.LookRotation(h - kam.position), 1f - Mathf.Exp(-3f * Time.deltaTime)); yield return null; }
        }

        // ---------------- T: bulunduğun yerden seçili hedefe ----------------
        void TekBaslat() { if (!tur) eskiYardim = y.yardim; tur = true; tek = true; soruBit = 0; mesajBit = 0; is_ = StartCoroutine(TekTur_()); }
        void Bitir(string s) { y.VarisSesi(); Durdur(); Mesaj(s + "\nYeni hedef için 1-9, sonra T", 25f); }
        float Kala(Rota r) { var h = y.SeciliHedef; return !r.bulundu ? 1.7f : h != null && h.kapilar != null && h.kapilar.Length > 1 ? 2.2f : 0.6f; }

        IEnumerator TekTur_()
        {
            y.tekTur = true; y.yardim = false; y.Yuruyus.otomatik = true; atla = 0; durakladi = false; tekHedef = y.SeciliHedef; metin = "Rota kuruluyor"; yield return RotaBekle();
            var k = y.Konum(); y.Hesapla(); yield return RotaBekle();   // eski rota başka yerden başlıyor olabilir: şimdiki yerden yeniden kur
            var r = y.SonRota; string ad = y.HedefAdi; if (r == null) { Bitir("Rota kurulamadı"); yield break; }
            if (r.cizgi.Count < 2 || r.uzunlukM < Kala(r) + 0.3f)
            {
                metin = r.bulundu ? "Zaten buradasın: " + ad : "Erişilebilir yol yok. " + r.neden; yield return KapiyaBak(1.8f); Bitir(metin); yield break;
            }
            string nereden = y.Harita.BolgeAdi(k), kim = KatRotaYonetici.ProfilAdi(y.profil).ToLowerInvariant();
            metin = (nereden == "" ? "" : char.ToUpper(nereden[0]) + nereden.Substring(1) + " \u2192 ") + $"{ad}, {kim} için {r.uzunlukM:0} m" + (r.bulundu ? "" : ". Tam ulaşılamıyor, en yakın noktaya gidiyoruz");
            yield return Bak(KatHaritasi.Ileri(r, Mathf.Min(3f, r.uzunlukM)), 2.2f, 1.0f); yield return Yurut(9999f, Kala(r));
            r = y.SonRota; if (r == null) { Bitir("Rota silindi"); yield break; }
            metin = VarisYazisi();
            yield return KapiyaBak(2.5f); Bitir(metin);
        }

        // Yürürken alt yazı: yaklaşılan kapı, yoksa o anki yol tarifi
        string AdimYazisi(Rota r, float m)
        {
            var p = KatHaritasi.Ileri(r, m); foreach (var k in r.kapilar) if (Nokta.Uzaklik(p, new Nokta(k.x, k.z)) < 2.2f) return $"{k.ad} {k.Net:0.#} cm" + (k.Net < Kural.StandartCm ? ", standart en az 90 cm" : "");
            if (r.adimlar.Count == 0) return metin; float top = r.adimlar[r.adimlar.Count - 1].baslangicM, x = r.uzunlukM < 0.1f ? 0 : m * top / r.uzunlukM; string s = r.adimlar[0].metin;
            for (int i = 1; i < r.adimlar.Count - 1; i++) if (r.adimlar[i].baslangicM <= x + 0.8f) s = r.adimlar[i].metin; return s;
        }

        // Rotanın bittiği kapıya dön (tuvaletteki işaret, asansör, merdiven görünsün)
        IEnumerator KapiyaBak(float sn)
        {
            var h = y.SeciliHedef; var r = y.SonRota; if (atla != 0 || h == null || h.kapilar == null || r == null || r.cizgi.Count == 0) yield break;
            var son = r.cizgi[r.cizgi.Count - 1]; var l = KatRotaYonetici.Noktalar(h.noktalar); var k = KatRotaYonetici.Noktalar(h.kapilar); int en = -1; float u = 2f;
            for (int i = 0; i < l.Count && i < k.Count; i++) { float d = Nokta.Uzaklik(l[i], son); if (d < u) { u = d; en = i; } }
            if (en >= 0) yield return Bak(k[en], sn, 1.35f);
        }

        // Işınlan, rotayı kur, rotanın yönüne bak, yazıyı göster, bekle, yürü. {m}: rotanın uzunluğu
        IEnumerator Sahne(string baslangic, string hedef, Profil p, string yazi, float bekle, float yuru)
        {
            metin = yazi.Contains("{m}") ? "Rota kuruluyor" : yazi; y.Yuruyus.otomatik = true; y.RotaSil(); y.profil = p; y.Isinlan(y.HedefBul(baslangic)); y.HedefSec(y.HedefBul(hedef)); yield return RotaBekle();
            var r = y.SonRota; if (r != null && r.cizgi.Count > 1) { var a = r.cizgi[0]; var b = KatHaritasi.Ileri(r, 2f); y.Yuruyus.Isinlan(new Vector3(a.x, 0, a.z), y.transform.TransformDirection(new Vector3(b.x - a.x, 0, b.z - a.z))); }
            metin = yazi.Replace("{m}", r == null ? "" : r.uzunlukM.ToString("0")); yield return Bekle(bekle); if (atla != 0) yield break; if (yuru > 0) yield return Yurut(yuru); else if (yuru < 0) yield return Yurut(9999f, -yuru);   // eksi: hedefe o kadar metre kala dur
        }

        const int SahneSayisi = 7;
        IEnumerator SahneOyna(int i)
        {
            switch (i)
            {
                case 0:
                    yield return Sahne("ASANSOR", "D4", Profil.TekerlekliSandalye, "Asansörden Derslik 4'e, tekerlekli sandalye için en uygun yol", 2.5f, 999f); if (atla != 0) yield break;
                    metin = "Kapının tek kanadı 74,5 cm. TS 9111 en az 90 cm ister, bu yüzden panelde uyarı var."; yield return Bekle(4.5f); break;
                case 1: yield return Sahne("D1", "UST_KAT", Profil.Yuruyen, "Derslik 1'den üst kata: yürüyen biri merdivene gider", 3f, 9f); break;
                case 2: yield return Sahne("D1", "UST_KAT", Profil.TekerlekliSandalye, "Aynı istek, tekerlekli sandalye: sistem merdiveni hiç önermez, asansöre götürür", 3.5f, 14f); break;
                case 3: yield return Sahne("ASANSOR", "WC", Profil.Yuruyen, "En yakın tuvalet: yürüyen biri {m} m ötedeki kapıya gider", 2.5f, -2.4f); yield return KapiyaBak(4f); break;
                case 4: y.enKisaGoster = true; yield return Sahne("ASANSOR", "WC", Profil.TekerlekliSandalye, "Tekerlekli sandalye: o kapıda engelli işareti yok. Sistem {m} m ötedeki işaretli tuvalete götürür.", 3.5f, -2.6f); yield return KapiyaBak(4.5f); break;
                case 5:
                    yield return Sahne("ASANSOR", "D1", Profil.TekerlekliSandalye, "Yolda beklenmedik bir engel olursa...", 2f, 4f); if (atla != 0) yield break;
                    var on = KatHaritasi.Ileri(y.SonRota, y.Ilerleme + 14f); y.EngelKoy(on, 1.3f); yield return RotaBekle();
                    metin = "Köprü kapandı. Rota milisaniyeler içinde yandaki köprüden yeniden kuruldu."; yield return Bak(on, 4f); if (atla == 0) yield return Yurut(18f); break;
                case 6: yield return Sahne("D4", "KURSU4", Profil.TekerlekliSandalye, "Kürsüye çıkış: 45 cm platform, 3 basamak, rampa yok. Sistem nedenini söyler ve en yakın noktaya götürür.", 4f, -1.9f); yield return Bekle(4f); break;
            }
        }

        bool eskiYardim;
        IEnumerator Tur_()
        {
            baslama = Time.time; mesajBit = 0; atla = 0; durakladi = false; sahne = 0; if (!cekimde) eskiYardim = y.yardim; y.yardim = false; y.sunumda = true; y.Yuruyus.otomatik = true; metin = "Hazır tur başlıyor"; tek = false;
            y.tablet = true; y.katiKural = false; y.ikinciKanat = false; y.enKisaGoster = false; y.EngelleriSil(); yield return RotaBekle();
            while (sahne < SahneSayisi)
            {
                atla = 0; yield return SahneOyna(sahne); int k = atla == 0 ? 1 : atla; atla = 0; y.enKisaGoster = false;
                if (y.Harita.engeller.Count > 0) { y.EngelleriSil(); yield return RotaBekle(); }
                sahne = Mathf.Max(0, sahne + k);
            }
            sahne = SahneSayisi - 1; if (!cekimde) { Durdur(); Mesaj("Hazır tur bitti. Kendi hedefin için 1-9, sonra T", 15f); }
        }
    }
}
