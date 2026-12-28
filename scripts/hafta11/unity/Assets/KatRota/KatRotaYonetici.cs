// Bütün kat için erişilebilir rota: hedef seç, rota durduğun yerden zemine çizilsin, yürüdükçe tarif versin.
// Kurulum: menüden "KatRota > Sahneye kur". Elle: (0,0,0) konumunda boş nesne + bu bileşen. Kat modeli (VRKat) da (0,0,0)'da olmalı.
//
// KLAVYE   1-9, 0 hedef      Shift+1-9 oraya ışınlan   P kullanıcı tipi      K 90 cm kuralı      L ikinci kapı kanadı
//          E önüne engel     X engelleri kaldır        C en kısa yolla karşılaştır                R rotayı sil
//          T seçili hedefe sunum (bulunduğun yerden)   B hazır tur (8 sahne)  Y yazısız yürüt
//          N NavMesh karşılaştır                       V sesli tarif
//          M harita          G çizgi kipi              H yardım               F fotoğraf (Goruntuler klasörü)
//          WASD + fare yürü, Shift koş, Esc fareyi bırak
// VR       A menüyü aç/kapat (KatVrMenu): sağ elinle göster, tetikle seç. B seçili hedefe götür / dur. X önüne engel. Y tableti gizle/göster.
//          Sol çubuk yürü, sağ çubuk dön. Menü olmadan da bilgisayar başındaki kişi klavyeden hedef seçebilir (1-9, T).
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.XR;

namespace KatRota
{
    [DefaultExecutionOrder(-100)]
    public class KatRotaYonetici : MonoBehaviour
    {
        [Header("Kullanıcı ve kural")]
        public Profil profil = Profil.TekerlekliSandalye;
        [Tooltip("Açık: 90 cm net genişlik zorunlu (TS 9111). Kapalı: 70 cm altı kapalı, 70-90 cm arası uyarı.")] public bool katiKural = false;
        [Tooltip("Çift kanatlı sınıf kapılarında ikinci kanat da açık sayılsın")] public bool ikinciKanat = false;
        [Tooltip("Oyunun başladığı yer (hedef kimliği). Boş bırakılırsa kameranın sahnedeki yerinden başlar. Sahnede XR Origin varsa onun yeri değişmez.")] public string baslangic = "ASANSOR";
        [Header("Görünüm")]
        public bool tablet = true;
        public bool enKisaGoster = false;
        [Tooltip("Kapalı: çizgi hep görünür, uzaklaştıkça solar. Açık: duvar ve eşyanın arkasında kaybolur.")] public bool gercekciCizgi = false;
        public float cizgiGenisligi = 0.28f, cizgiYuksekligi = 0.05f;
        [Range(0.6f, 2f)] public float yaziOlcegi = 1f;
        [Header("Fizik")]
        [Tooltip("XR Origin düşmesin diye görünmez düz zemin")] public bool zeminCarpistirici = true;
        [Tooltip("Rotadan bu kadar uzaklaşınca yeniden hesapla (m)")] public float sapmaSiniri = 1.6f;

        public KatHaritasi Harita { get; private set; }
        public KatYuruyus Yuruyus { get; private set; }
        public Rota SonRota { get; private set; }
        public Rota EnKisaRota { get; private set; }
        public Hedef SeciliHedef { get; private set; }
        public float Ilerleme { get; private set; }
        public bool Hazir { get; private set; }
        public bool Hesapliyor => gorev != null;
        [NonSerialized] public string altYazi = "", ekBilgi = ""; [NonSerialized] public bool panelGizli, sunumda, tekTur;   // sunumda: hazır tur sürüyor, tuşlar kilitli; tekTur: seçili hedefe sunum sürüyor, ışınlanma kapalı

        Task<KeyValuePair<Rota, Rota>> gorev; bool tekrar; float sapmaSuresi; int seslenen = -1;
        List<string> ihlaller = new List<string>();
        Mesh serit, serit1, seritNav; Material mSerit, mSerit1, mNav; GameObject oSerit, oSerit1, oNav, isaret; Transform direk; TextMesh isaretYazi; Material mIsaret;
        readonly List<GameObject> engelNesneleri = new List<GameObject>();
        List<Vector3> cizgi = new List<Vector3>(); List<float> cizgiM = new List<float>();
        Shader golge; Texture2D ok, serpme;
        // harita
        const float MX0 = -70f, MZ0 = -37f, MPX = 5f; const int MN = 440;
        Texture2D harita; Color32[] haritaTaban, haritaSimdi;
        // VR tableti
        Transform tKok, tNokta; TextMesh tYazi; float yaziZamani;
        [NonSerialized] public bool yardim = true; KatSes ses; string kayitYolu;

        // ---------------- açılış ----------------
        void Awake()
        {
            var ta = Resources.Load<TextAsset>("kat_rota"); var tb = Resources.Load<TextAsset>("kat_rota_bilgi");
            if (ta == null || tb == null) { Debug.LogError("KatRota: Resources/kat_rota.bytes ya da kat_rota_bilgi.json bulunamadı. KatRota klasörünü olduğu gibi Assets içine kopyala."); enabled = false; return; }
#if UNITY_EDITOR
            Girdi.taklit = UnityEditor.SessionState.GetBool("KatRota.taklit", false); UnityEditor.SessionState.SetBool("KatRota.taklit", false);
#else
            Girdi.taklit = false;
#endif
            Harita = KatHaritasi.Oku(ta.bytes); Harita.bilgi = JsonUtility.FromJson<KatBilgisi>(tb.text);
            if (zeminCarpistirici)
            {
                var z = new GameObject("KatRota zemin"); z.transform.SetParent(transform, false); z.transform.localPosition = new Vector3(-26f, -0.25f, 7f);
                z.AddComponent<BoxCollider>().size = new Vector3(110f, 0.5f, 110f);
            }
            kayitYolu = Path.Combine(Application.persistentDataPath, "kat_rota_kayit.csv");
        }

        IEnumerator Start()
        {
            for (int i = 0; i < 40 && !Girdi.VrAcik; i++) yield return null;   // gözlük birkaç kare geç açılabilir
            golge = Resources.Load<Shader>("KatRotaCizgi"); if (golge == null || !golge.isSupported) golge = Shader.Find("Sprites/Default");
            DokulariYap(); CizimleriKur(); HaritaKur();
            Yuruyus = gameObject.GetComponent<KatYuruyus>(); if (Yuruyus == null) Yuruyus = gameObject.AddComponent<KatYuruyus>();
            Yuruyus.Kur(this);
            if (gameObject.GetComponent<KatSunum>() == null) gameObject.AddComponent<KatSunum>();
            if (gameObject.GetComponent<KatNavMesh>() == null) gameObject.AddComponent<KatNavMesh>();
            ses = new KatSes(); ses.Kur(gameObject);
            if (Yuruyus.Vr) { TabletKur(); if (gameObject.GetComponent<KatVrMenu>() == null) gameObject.AddComponent<KatVrMenu>(); }
            Hazir = true;
            Debug.Log($"KatRota hazır: {Harita.bilgi.hedefler.Length} hedef, {Harita.gen}x{Harita.yuk} hücre, kayıt: {kayitYolu}");
        }

        void OnDestroy() { if (ses != null) ses.Kapat(); }

        // ---------------- dışarıdan kullanılan işler ----------------
        public Nokta Konum() { var c = Camera.main; var p = c == null ? Vector3.zero : transform.InverseTransformPoint(c.transform.position); return new Nokta(p.x, p.z); }
        public Hedef HedefBul(string id) { foreach (var h in Harita.bilgi.hedefler) if (h.id == id) return h; return null; }
        public void HedefSec(Hedef h) { SeciliHedef = h; Ilerleme = 0; sesHedef = true; Hesapla(); }
        public void ProfilSec(Profil p)
        {
            profil = p; sesHedef = true; if (SesAcik) { if (SeciliHedef != null) sesTipi = true; else ses.Soyle(ProfilAdi(p)); }
            Hesapla();
        }
        public void RotaSil() { SeciliHedef = null; SonRota = null; EnKisaRota = null; ihlaller.Clear(); Ciz(); }

        public static List<Nokta> Noktalar(float[] f) { var l = new List<Nokta>(); if (f != null) for (int i = 0; i + 1 < f.Length; i += 2) l.Add(new Nokta(f[i], f[i + 1])); return l; }
        // "Üst kata çıkış": yürüyen merdiveni de kullanır, öbür kullanıcılar yalnız asansörü
        // "En yakın tuvalet": tekerlekli sandalye için yalnız kapısında tekerlekli sandalye işareti olan
        public static List<Nokta> HedefNoktalari(Hedef h, Profil p) { if (h.tur == "tuvalet" && p == Profil.TekerlekliSandalye && h.engelli != null && h.engelli.Length > 1) return Noktalar(h.engelli); var l = Noktalar(h.noktalar); if (h.tur == "ustkat" && p != Profil.Yuruyen && l.Count > 1) l.RemoveAt(0); return l; }

        public string HedefAdi => SeciliHedef == null ? "" : SeciliHedef.tur == "tuvalet" && profil == Profil.TekerlekliSandalye ? "Engelli tuvaleti" : SeciliHedef.ad;
        // rotanın bittiği kapının işareti (tuvaletlerde)
        public string Etiket()
        {
            var h = SeciliHedef; var r = SonRota; if (h == null || r == null || !r.bulundu || h.etiket == null || r.cizgi.Count == 0) return ""; var son = r.cizgi[r.cizgi.Count - 1]; var l = Noktalar(h.noktalar); int en = -1; float u = 1.5f;
            for (int i = 0; i < l.Count; i++) { float d = Nokta.Uzaklik(l[i], son); if (d < u) { u = d; en = i; } } return en >= 0 && en < h.etiket.Length ? h.etiket[en] : "";
        }
        public string PanelMetni() => Panel(false);
        public void NavMeshKarsilastir() { var n = GetComponent<KatNavMesh>(); if (n != null) n.Baslat(); }

        public void Isinlan(Hedef h)
        {
            var l = Noktalar(h.yedek != null && h.yedek.Length > 1 ? h.yedek : h.noktalar); var p = l[0];
            Vector3 yon = Vector3.forward; if (h.tur == "derslik") yon = h.id == "D1" ? Vector3.back : Vector3.forward;
            Yuruyus.Isinlan(new Vector3(p.x, 0, p.z), yon);
            if (SeciliHedef != null) Hesapla();
        }

        public void EngelKoy(Nokta p, float r = 0.4f)
        {
            StartCoroutine(BeklerkenYap(() =>
            {
                Harita.engeller.Add(new Engel(p.x, p.z, r));
                var g = GameObject.CreatePrimitive(PrimitiveType.Cylinder); Destroy(g.GetComponent<Collider>()); g.name = "Geçici engel";
                g.transform.SetParent(transform, false); g.transform.localPosition = new Vector3(p.x, 0.55f, p.z); g.transform.localScale = new Vector3(r * 2f, 0.55f, r * 2f);
                var m = Mat(Color.white, false); m.mainTexture = serpme; m.mainTextureScale = new Vector2(6, 2); g.GetComponent<Renderer>().sharedMaterial = m;
                engelNesneleri.Add(g); HaritaCiz(); Hesapla();
            }));
        }
        public void OnumeEngel()
        {
            var c = Camera.main.transform; var f = transform.InverseTransformDirection(c.forward); f.y = 0; f.Normalize(); var k = Konum();
            // rota üzerindeysek engeli rotanın 3 m ilerisine, değilsek baktığımız yöne koy
            var p = SonRota != null && SonRota.cizgi.Count > 1 && SonRota.uzunlukM - Ilerleme > 4f ? KatHaritasi.Ileri(SonRota, Ilerleme + 3f) : new Nokta(k.x + f.x * 2.5f, k.z + f.z * 2.5f);
            EngelKoy(p);
        }
        public void EngelleriSil()
        {
            StartCoroutine(BeklerkenYap(() => { Harita.engeller.Clear(); foreach (var g in engelNesneleri) if (g != null) Destroy(g); engelNesneleri.Clear(); HaritaCiz(); Hesapla(); }));
        }
        // harita hesap sırasında değişmesin
        IEnumerator BeklerkenYap(Action a) { while (gorev != null) yield return null; a(); }

        public void Hesapla()
        {
            if (SeciliHedef == null || Harita == null) { Ciz(); return; }
            if (gorev != null) { tekrar = true; return; }
            foreach (var k in Harita.bilgi.kapilar) k.ikiKanatAcik = ikinciKanat;
            var b = Konum(); var kural = Kural.Olustur(profil, katiKural); var hs = HedefNoktalari(SeciliHedef, profil); var hepsi = Noktalar(SeciliHedef.noktalar); var h = Harita;
            gorev = Task.Run(() => new KeyValuePair<Rota, Rota>(h.RotaBul(b, hs, kural), h.RotaBul(b, hepsi, Kural.EnKisa())));
        }

        // ---------------- her kare ----------------
        void Update()
        {
            if (!Hazir) return;
            if (gorev != null && gorev.IsCompleted)
            {
                var g = gorev; gorev = null;
                if (g.IsFaulted) Debug.LogException(g.Exception);
                else if (SeciliHedef != null)
                {
                    SonRota = g.Result.Key; EnKisaRota = g.Result.Value; Ilerleme = 0;
                    ihlaller = Harita.Ihlaller(EnKisaRota, Kural.Olustur(profil == Profil.Yuruyen ? Profil.Yuruyen : Profil.TekerlekliSandalye, true));
                    Ciz(); Kaydet(); if (!tekrar) Seslendir(true);
                }
                if (tekrar) { tekrar = false; Hesapla(); }
            }
            Tuslar(); if (ses != null) ses.Denetle();
            if (SonRota != null && SonRota.cizgi.Count > 1)
            {
                float sap; var k = Konum(); float y = KatHaritasi.Izdusum(SonRota, k, out sap);
                if (sap < sapmaSiniri) { Ilerleme = y; sapmaSuresi = 0; }
                else { sapmaSuresi += Time.deltaTime; if (sapmaSuresi > 0.8f && gorev == null) { sapmaSuresi = 0; Hesapla(); } }
                SeritRengi(); Seslendir(false);
            }
            if (mSerit != null) mSerit.mainTextureOffset = new Vector2(0, -Time.time * 1.2f % 1f);
            if (isaret != null && isaret.activeSelf && Camera.main != null)
            {
                var c = Camera.main.transform; var d = isaretYazi.transform.position - c.position; isaretYazi.transform.rotation = Quaternion.LookRotation(d, Vector3.up);
                isaretYazi.transform.localScale = Vector3.one * Mathf.Clamp(d.magnitude * 0.06f, 0.35f, 2.2f);
                d.y = 0; float en = Mathf.Lerp(0.02f, 0.22f, Mathf.InverseLerp(0.8f, 4f, d.magnitude)); direk.localScale = new Vector3(en, 1.1f, en);   // yaklaşınca direk görüntüyü kapatmasın
            }
            if (Yuruyus.Vr) TabletGuncelle();
            KapiPerdesi();
        }

        // Derslik 4'ün kapısı modelde kapalı çekilmiş. İçinden geçerken görüntü bulanıklaşmasın diye kapı renginde kısa bir perde iner.
        GameObject perde; Material mPerde; float perdeBit = -1f;
        /// <summary>Işınlanmada yeni bölgenin noktaları yüklenene kadar görüntüyü kapatır</summary>
        public void IsinPerdesi() { perdeBit = Time.time + 0.55f; }
        void KapiPerdesi()
        {
            float a = 0; var p = Konum(); foreach (var k in Harita.bilgi.kapilar) if (k.modeldeKapali && Mathf.Abs((p.x - k.x) * k.iz - (p.z - k.z) * k.ix) < 0.9f) a = Mathf.Max(a, Mathf.InverseLerp(0.85f, 0.40f, Mathf.Abs((p.x - k.x) * k.ix + (p.z - k.z) * k.iz)));
            a = Mathf.Max(a, Mathf.Clamp01((perdeBit - Time.time) / 0.25f)); if (a <= 0.001f) { if (perde != null && perde.activeSelf) perde.SetActive(false); return; }
            var c = Camera.main; if (c == null) return;
            if (perde == null) { perde = GameObject.CreatePrimitive(PrimitiveType.Quad); perde.name = "KatRota kapı perdesi"; Destroy(perde.GetComponent<Collider>()); mPerde = Mat(Color.black, true); mPerde.renderQueue = 3190; perde.GetComponent<Renderer>().sharedMaterial = mPerde; }
            float z = Mathf.Max(0.2f, c.nearClipPlane * 1.3f); var t = perde.transform; if (t.parent != c.transform) t.SetParent(c.transform, false); t.localPosition = new Vector3(0, 0, z); t.localRotation = Quaternion.identity; t.localScale = Vector3.one * z * 8f;
            mPerde.color = new Color(0.20f, 0.23f, 0.25f, Mathf.SmoothStep(0, 1, a)); if (!perde.activeSelf) perde.SetActive(true);
        }

        // VR menüsünün kullandığı ayarlar
        internal bool menuAcik; public bool TabletAcik => tablet; public void TabletDegistir() { tablet = !tablet; }
        public void KuralDegistir() { katiKural = !katiKural; Hesapla(); }
        public void KanatDegistir() { ikinciKanat = !ikinciKanat; Hesapla(); }
        public void EnKisaDegistir() { enKisaGoster = !enKisaGoster; Ciz(); }

        void Tuslar()
        {
            if (Yuruyus.Vr) { if (Girdi.VrBasildi(2)) OnumeEngel(); if (Girdi.VrBasildi(3)) tablet = !tablet; if (Girdi.taklit) return; }
            if (sunumda) { if (Girdi.Basildi(KeyCode.M)) tablet = !tablet; if (Girdi.Basildi(KeyCode.V)) Ses(!SesAcik); return; }
            var hs = Harita.bilgi.hedefler;
            for (int i = 0; i < 10 && i < hs.Length; i++)
                if (Girdi.Basildi(i == 9 ? KeyCode.Alpha0 : KeyCode.Alpha1 + i)) { if (!tekTur && Girdi.Tutuluyor(KeyCode.LeftShift)) Isinlan(hs[i]); else HedefSec(hs[i]); }
            if (Girdi.Basildi(KeyCode.P)) ProfilSec(profil == Profil.TekerlekliSandalye ? Profil.Yuruyen : Profil.TekerlekliSandalye);
            if (Girdi.Basildi(KeyCode.K)) { katiKural = !katiKural; Hesapla(); }
            if (Girdi.Basildi(KeyCode.L)) { ikinciKanat = !ikinciKanat; Hesapla(); }
            if (Girdi.Basildi(KeyCode.E)) OnumeEngel();
            if (Girdi.Basildi(KeyCode.X)) EngelleriSil();
            if (Girdi.Basildi(KeyCode.C)) { enKisaGoster = !enKisaGoster; Ciz(); }
            if (Girdi.Basildi(KeyCode.R)) RotaSil();
            if (Girdi.Basildi(KeyCode.M)) tablet = !tablet;
            if (Girdi.Basildi(KeyCode.G)) { gercekciCizgi = !gercekciCizgi; CizgiKipi(); }
            if (Girdi.Basildi(KeyCode.H)) yardim = !yardim;
            if (Girdi.Basildi(KeyCode.V)) Ses(!SesAcik);
        }

        // ---------------- metinler ----------------
        public static string ProfilAdi(Profil p) => p == Profil.TekerlekliSandalye ? "Tekerlekli sandalye" : "Yürüyen";
        public static float Hiz(Profil p) => p == Profil.TekerlekliSandalye ? 0.8f : 1.2f;   // m/s, süre tahmini için
        public static Color Renk(Profil p) => p == Profil.TekerlekliSandalye ? new Color(0.13f, 0.83f, 0.75f) : new Color(0.45f, 0.86f, 0.40f);
        static string Sure(float s) => s < 60 ? $"{Mathf.CeilToInt(s / 5f) * 5} sn" : $"{(int)(s / 60)} dk {(int)(s % 60) / 10 * 10} sn";

        // sıradaki dönüş: "12 m sonra sola dön"
        public string Siradaki(out int sira, out float kalan)
        {
            sira = -1; kalan = 0; var r = SonRota; if (r == null || r.adimlar.Count == 0) return "";
            float top = r.adimlar[r.adimlar.Count - 1].baslangicM, m = r.uzunlukM < 0.1f ? 0 : Ilerleme * top / r.uzunlukM;
            for (int i = 1; i < r.adimlar.Count; i++)
            {
                var a = r.adimlar[i]; if (a.baslangicM < m + 0.4f && i < r.adimlar.Count - 1) continue;
                sira = i; kalan = Mathf.Max(0, a.baslangicM - m);
                string is_ = a.donus == 2 ? (r.bulundu ? "hedef" : "yol bitiyor") : a.donus > 0 ? "sağa dön" : a.donus < 0 ? "sola dön" : "düz devam et";
                return kalan < 1.2f ? (a.donus == 2 ? (r.bulundu ? "Hedefe ulaştın" : "Buradan ötesi erişilebilir değil") : char.ToUpperInvariant(is_[0]) + is_.Substring(1)) : $"{kalan:0} m sonra {is_}";
            }
            return "";
        }

        string Panel(bool zengin)
        {
            Func<string, string, string> R = (s, c) => zengin ? $"<color={c}>{s}</color>" : s;
            var sb = new StringBuilder();
            if (SeciliHedef == null) { sb.Append("<b>Erişilebilir rota</b>\n").Append(Yuruyus != null && Yuruyus.Vr ? "Menü için A" : Yuruyus != null && Yuruyus.FareSerbest ? "1-9 ile hedef seç, T ile sunumu başlat\nEtrafa bakmak için ekrana tıkla" : "1-9 ile hedef seç, T ile sunumu başlat").Append("\n").Append(R(ProfilAdi(profil), "#9FB3C8")); return sb.ToString(); }
            sb.Append("<b>").Append(HedefAdi).Append("</b>  ").Append(R(ProfilAdi(profil), "#9FB3C8")).Append("\n");
            var r = SonRota; if (r == null) return sb.Append("hesaplanıyor...").ToString();
            if (!r.bulundu) sb.Append(R("Erişilebilir yol yok", "#FF8A7A")).Append("\n").Append(r.neden).Append("\n");
            if (r.cizgi.Count > 1)
            {
                float kalan = Mathf.Max(0, r.uzunlukM - Ilerleme); int s; float k;
                sb.Append("<b>").Append(Siradaki(out s, out k)).Append("</b>\n");
                if (kalan > 1.2f) sb.Append($"{(r.bulundu ? "" : "Ulaşılabilen en yakın yer: ")}{kalan:0} m, yaklaşık {Sure(kalan / Hiz(profil))}\n");
                foreach (var kp in r.kapilar) sb.Append(kp.Net < Kural.StandartCm ? R($"{kp.ad} {kp.Net:0.#} cm (standart 90)", "#FFD27A") : $"{kp.ad} {kp.Net:0.#} cm").Append("\n");
                string et = Etiket(); if (et != "") sb.Append("Kapıdaki işaret: ").Append(et).Append("\n");
                if (r.enDarCm > 0 && r.enDarCm < 390) sb.Append($"En dar geçit ~{r.enDarCm:0} cm\n");
            }
            if (enKisaGoster && EnKisaRota != null && EnKisaRota.bulundu)
            {
                sb.Append(R($"En kısa yol {EnKisaRota.uzunlukM:0} m", "#FF8A7A"));
                if (r.bulundu) sb.Append($" (+{Mathf.Max(0, r.uzunlukM - EnKisaRota.uzunlukM):0.0} m)");
                if (ihlaller.Count > 0) sb.Append(": ").Append(IhlalOzeti());
                sb.Append("\n");
            }
            sb.Append(R($"{(katiKural ? "Kural 90 cm" : "Kural 70 cm")}{(ikinciKanat ? ", iki kanat açık" : "")}{(Harita.engeller.Count > 0 ? ", " + Harita.engeller.Count + " engel" : "")}, Dijkstra {r.sureMs:0} ms", "#7E92A8"));
            if (!string.IsNullOrEmpty(ekBilgi)) sb.Append("\n").Append(R(ekBilgi, "#8FC7FF"));
            return sb.ToString();
        }

        // "2 dar geçit (~75 cm), Derslik 1 kapısı 74 cm"
        string IhlalOzeti()
        {
            int n = 0, en = 999; var l = new List<string>();
            foreach (var s in ihlaller) { int p = s.IndexOf('~'); if (s.StartsWith("dar geçit") && p > 0) { int cm; if (int.TryParse(s.Substring(p + 1).Replace(" cm", ""), out cm)) { n++; en = Math.Min(en, cm); } } else l.Add(s); }
            if (n > 0) l.Insert(0, n == 1 ? $"dar geçit ~{en} cm" : $"{n} dar geçit (en darı ~{en} cm)"); return string.Join(", ", l.ToArray());
        }

        // ---------------- sesli tarif ----------------
        [Tooltip("Yolu sesli anlatır. V tuşu ya da VR menüsü > Ayarlar ile açılıp kapanır")] public bool sesliTarif = true; string sesOnek; bool sesTipi, sesHedef = true, varisSoylendi; int yaklasan = -1;
        public bool SesAcik => sesliTarif && ses != null && ses.Var;
        public bool Konusuyor => ses != null && ses.Konusuyor;
        public KatSes SesMotoru => ses;
        public void Ses(bool a) { if (ses == null || !ses.Var) return; sesliTarif = a; if (!a) { ses.Soyle("Sesli tarif kapalı"); return; } if (SonRota != null && SeciliHedef != null) { sesOnek = "Sesli tarif açık"; Seslendir(true); } else ses.Soyle("Sesli tarif açık"); }
        /// <summary>Kaydı varsa söyler; yoksa sessizce geçer</summary>
        public void Soylet(string s) { if (SesAcik && !string.IsNullOrEmpty(s) && ses.VarMi(s)) ses.Soyle(s); }
        public void SesOnek(string s) { if (SesAcik) sesOnek = s; }
        public void RotayiOku(string onek) { sesOnek = onek; Seslendir(true); }
        static string Metre(float m, string ek, int enCok) => Mathf.Clamp(Mathf.RoundToInt(m), 1, enCok) + ek;

        void Seslendir(bool yeni)
        {
            if (!SesAcik || SonRota == null || SeciliHedef == null) return; var r = SonRota; var l = new List<string>();
            if (yeni)
            {
                bool ilk = sesHedef, yola = sesOnek == "Yola çıkıyoruz", acildi = sesOnek == "Sesli tarif açık"; sesHedef = false; if (sesTipi) l.Add(ProfilAdi(profil)); sesTipi = false; if (sesOnek != null) l.Add(sesOnek); else l.Add(ilk ? HedefAdi : "Rota yenilendi"); if (acildi) l.Add(HedefAdi);
                sesOnek = null; seslenen = 0; yaklasan = 0; varisSoylendi = false;
                if (!r.bulundu) { l.Add("Oraya erişilebilir yol yok"); l.Add(NedenSesi(r.neden)); if (r.cizgi.Count > 1 && r.uzunlukM > 1.5f) l.Add("En yakın noktaya kadar gidebiliriz"); }
                else if (r.uzunlukM > 1.2f && !yola) l.Add(Metre(r.uzunlukM, " metre", 150));
                if (r.cizgi.Count > 1 && r.uzunlukM > 1.2f)
                {
                    if (!tekTur && !sunumda) l.Add(YonSesi()); AdimSesi(r.adimlar[0], l, false);
                }
                else if (r.bulundu) { if (acildi) { varisSoylendi = true; ses.Soyle("Sesli tarif açık"); } else VarisSesi(); return; }
                ses.Soyle(l); return;
            }
            if (gorev != null) return; int i; float k; Siradaki(out i, out k); if (i < 1) return; var a = r.adimlar[i];
            if (i > yaklasan && i > seslenen && k < 4.4f && k > 2.6f && r.adimlar[i].baslangicM - r.adimlar[i - 1].baslangicM > 6f)
            {   // önce haber ver
                yaklasan = i; l.Add(Metre(k, " metre sonra", 4)); l.Add(a.donus == 2 ? (r.bulundu ? "Hedef" : "Yol bitiyor") : DonusSesi(a, "")); ses.Soyle(l); return;
            }
            if (i > seslenen && k < 1.2f)
            {
                seslenen = i; if (a.donus == 2) { VarisSesi(); return; }
                AdimSesi(a, l, true); ses.Soyle(l);
            }
        }

        static string DonusSesi(Adim a, string on) { string d = a.donus > 0 ? "sağa dön" : "sola dön"; if (a.metin.StartsWith("Hafif")) d = "hafif " + d; d = on + d; return char.ToUpperInvariant(d[0]) + d.Substring(1); }
        static void AdimSesi(Adim a, List<string> l, bool simdi)
        {
            if (a.donus == 1 || a.donus == -1) l.Add(DonusSesi(a, simdi ? "şimdi " : "")); if (a.donus != 2 && (!simdi || a.uzunlukM > 3f)) l.Add(Metre(a.uzunlukM, " metre ilerle", 70)); if (a.metin.Contains("kapısı")) l.Add("Kapıdan geç");
        }
        // Yol, bakılan yöne göre ne tarafta?
        string YonSesi()
        {
            var c = Camera.main; if (c == null || SonRota == null) return "Yol önünde"; var b = transform.InverseTransformDirection(c.transform.forward); b.y = 0; var p = Konum(); var q = KatHaritasi.Ileri(SonRota, Ilerleme + 1.5f); var d = new Vector3(q.x - p.x, 0, q.z - p.z);
            if (d.sqrMagnitude < 0.05f || b.sqrMagnitude < 1e-4f) return "Yol önünde"; float a = Vector3.SignedAngle(b, d, Vector3.up); return Mathf.Abs(a) < 40f ? "Yol önünde" : Mathf.Abs(a) > 140f ? "Yol arkanda" : a > 0 ? "Yol sağında" : "Yol solunda";
        }
        public void VarisSesi()
        {
            if (!SesAcik || varisSoylendi || SonRota == null || SeciliHedef == null) return; varisSoylendi = true; seslenen = Mathf.Max(seslenen, SonRota.adimlar.Count - 1); var l = new List<string>();
            if (SonRota.bulundu) { l.Add(HedefAdi); l.Add("Hedefe ulaştın"); string e = Etiket(); if (e != "") l.Add("Kapıdaki işaret: " + e); } else { l.Add("Yol burada bitiyor"); l.Add(NedenSesi(SonRota.neden)); } ses.Soyle(l);
        }
        static string NedenSesi(string s) => s.StartsWith("Kürsü") ? "Kürsüde üç basamak var, rampa yok" : s.Contains("kapısı") ? "Kapı bu kullanıcı için dar" : s.Contains("engel") ? "Yolu geçici bir engel kapatıyor" : s.StartsWith("Geçiş") ? "Geçit bu kullanıcı için dar" : "Uygun geçiş yok";

        void Kaydet()
        {
            try
            {
                bool yeni = !File.Exists(kayitYolu); var r = SonRota; var ci = System.Globalization.CultureInfo.InvariantCulture; var b = r.cizgi.Count > 0 ? r.cizgi[0] : Konum();
                var kp = new List<string>(); foreach (var x in r.kapilar) kp.Add(x.id);
                using (var w = new StreamWriter(kayitYolu, true, new UTF8Encoding(yeni)))
                {
                    if (yeni) w.WriteLine("zaman;baslangic_x;baslangic_z;hedef;kullanici;kural_cm;iki_kanat;engel;ulasildi;uzunluk_m;en_dar_cm;sari_oran;kapilar;neden;sure_ms;en_kisa_m;en_kisa_ihlal");
                    w.WriteLine(string.Join(";", new[] { DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"), b.x.ToString("0.00", ci), b.z.ToString("0.00", ci), SeciliHedef.id, profil.ToString(), katiKural ? "90" : "70", ikinciKanat ? "1" : "0", Harita.engeller.Count.ToString(), r.bulundu ? "1" : "0", r.uzunlukM.ToString("0.00", ci), r.enDarCm.ToString("0", ci), r.sariOran.ToString("0.000", ci), string.Join("+", kp.ToArray()), r.neden, r.sureMs.ToString("0.0", ci), EnKisaRota.uzunlukM.ToString("0.00", ci), string.Join(" | ", ihlaller.ToArray()) }));
                }
            }
            catch (Exception e) { Debug.LogWarning("KatRota kayıt yazılamadı: " + e.Message); }
        }

        // ---------------- çizim ----------------
        internal Material Mat(Color c, bool ustte)
        {
            var m = new Material(golge) { color = c };
            if (m.HasProperty("_ZTest")) { m.SetFloat("_ZTest", ustte ? 8f : 4f); m.SetFloat("_ZWrite", ustte ? 0f : 1f); }
            m.renderQueue = ustte ? 3100 : 2450;   // 2450: 3DGS'ten önce çizilir, öndeki noktalar üstünü örtebilir
            return m;
        }

        void DokulariYap()
        {
            const int n = 64; ok = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Repeat }; var p = new Color32[n * n];
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
                {
                    float u = Mathf.Abs(x - 31.5f) / 32f, v = (y / 64f + u * 0.45f) % 1f; bool c = v > 0.35f && v < 0.60f && u < 0.72f; bool kenar = u > 0.88f;
                    p[y * n + x] = c ? new Color32(255, 255, 255, 255) : kenar ? new Color32(235, 235, 235, 235) : new Color32(190, 190, 190, 175);
                }
            ok.SetPixels32(p); ok.Apply(true);
            serpme = new Texture2D(2, 2, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Point };
            serpme.SetPixels32(new[] { new Color32(225, 60, 45, 255), new Color32(245, 245, 245, 255), new Color32(245, 245, 245, 255), new Color32(225, 60, 45, 255) }); serpme.Apply(false);
        }

        GameObject Serit(string ad, out Mesh m, out Material mt, Color c)
        {
            var g = new GameObject(ad); g.transform.SetParent(transform, false); m = new Mesh { name = ad }; m.MarkDynamic(); mt = Mat(c, true);
            g.AddComponent<MeshFilter>().sharedMesh = m; var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = mt; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; return g;
        }

        void CizimleriKur()
        {
            oSerit1 = Serit("En kısa yol", out serit1, out mSerit1, new Color(1f, 0.32f, 0.26f, 0.85f)); oNav = Serit("NavMesh yolu", out seritNav, out mNav, new Color(0.45f, 0.72f, 1f, 0.9f)); oSerit = Serit("Erişilebilir rota", out serit, out mSerit, Color.white);
            mSerit.mainTexture = ok; mSerit.renderQueue = 3105; CizgiKipi();
            isaret = new GameObject("Hedef işareti"); isaret.transform.SetParent(transform, false);
            var s = GameObject.CreatePrimitive(PrimitiveType.Cylinder); Destroy(s.GetComponent<Collider>()); s.transform.SetParent(isaret.transform, false); s.transform.localPosition = new Vector3(0, 1.1f, 0); s.transform.localScale = new Vector3(0.22f, 1.1f, 0.22f);
            direk = s.transform; mIsaret = Mat(new Color(1, 1, 1, 0.45f), true); s.GetComponent<Renderer>().sharedMaterial = mIsaret;
            var d = GameObject.CreatePrimitive(PrimitiveType.Cylinder); Destroy(d.GetComponent<Collider>()); d.transform.SetParent(isaret.transform, false); d.transform.localPosition = new Vector3(0, 0.03f, 0); d.transform.localScale = new Vector3(0.9f, 0.01f, 0.9f); d.GetComponent<Renderer>().sharedMaterial = mIsaret;
            isaretYazi = Yazi(isaret.transform, new Vector3(0, 2.5f, 0), TextAnchor.LowerCenter, 0.05f); isaret.SetActive(false);
        }

        internal TextMesh Yazi(Transform ust, Vector3 yer, TextAnchor capa, float boy)
        {
            var g = new GameObject("yazı"); g.transform.SetParent(ust, false); g.transform.localPosition = yer; var t = g.AddComponent<TextMesh>(); var r = g.GetComponent<MeshRenderer>(); if (r == null) r = g.AddComponent<MeshRenderer>();
            var f = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"); if (f != null) { t.font = f; r.sharedMaterial = new Material(f.material) { renderQueue = 3200 }; }
            t.anchor = capa; t.alignment = capa == TextAnchor.UpperLeft ? TextAlignment.Left : TextAlignment.Center; t.fontSize = 64; t.characterSize = boy; t.richText = true; t.color = Color.white; return t;
        }

        public void CizgiKipi() { if (mSerit == null) return; if (mSerit.HasProperty("_ZTest")) { mSerit.SetFloat("_ZTest", gercekciCizgi ? 4f : 8f); mSerit.SetFloat("_ZWrite", gercekciCizgi ? 1f : 0f); } mSerit.renderQueue = gercekciCizgi ? 2451 : 3105; SeritRengi(); }

        // Köşeleri yuvarlat, 20 cm'de bir örnekle
        List<Vector3> Yumusat(List<Nokta> c)
        {
            var a = new List<Vector2>(); foreach (var p in c) a.Add(new Vector2(p.x, p.z));
            for (int t = 0; t < 2 && a.Count > 2; t++)
            {
                var b = new List<Vector2> { a[0] }; float en = t == 0 ? 0.45f : 0.16f;
                for (int i = 1; i < a.Count - 1; i++) { Vector2 g = a[i - 1] - a[i], s = a[i + 1] - a[i]; b.Add(a[i] + g.normalized * Mathf.Min(en, g.magnitude * 0.33f)); b.Add(a[i] + s.normalized * Mathf.Min(en, s.magnitude * 0.33f)); }
                b.Add(a[a.Count - 1]); a = b;
            }
            var l = new List<Vector3>();
            for (int i = 1; i < a.Count; i++) { int n = Mathf.Max(1, Mathf.CeilToInt((a[i] - a[i - 1]).magnitude / 0.2f)); for (int k = 0; k < n; k++) { var p = Vector2.Lerp(a[i - 1], a[i], k / (float)n); l.Add(new Vector3(p.x, YerY(p.x, p.y), p.y)); } }
            var z = a[a.Count - 1]; l.Add(new Vector3(z.x, YerY(z.x, z.y), z.y)); return l;
        }
        float YerY(float x, float z) { byte t = Harita.TurAt(new Nokta(x, z)); return cizgiYuksekligi + (t == Tur.Platform ? 0.45f : t == Tur.Basamak ? 0.24f : 0f); }

        static void SeritKur(Mesh m, List<Vector3> c, float gen, float y, List<float> mesafe)
        {
            m.Clear(); if (mesafe != null) mesafe.Clear(); if (c == null || c.Count < 2) return;
            int n = c.Count; var v = new Vector3[n * 2]; var uv = new Vector2[n * 2]; var renk = new Color32[n * 2]; var u = new int[(n - 1) * 6]; float t = 0;
            for (int i = 0; i < n; i++)
            {
                var d = c[Mathf.Min(n - 1, i + 1)] - c[Mathf.Max(0, i - 1)]; d.y = 0; d.Normalize(); var s = new Vector3(d.z, 0, -d.x) * gen * 0.5f; if (i > 0) t += Vector3.Distance(c[i], c[i - 1]); if (mesafe != null) mesafe.Add(t);
                v[2 * i] = c[i] - s + Vector3.up * y; v[2 * i + 1] = c[i] + s + Vector3.up * y; uv[2 * i] = new Vector2(0, t / 0.6f); uv[2 * i + 1] = new Vector2(1, t / 0.6f); renk[2 * i] = renk[2 * i + 1] = new Color32(255, 255, 255, 255);
                if (i < n - 1) { int k = i * 6, q = i * 2; u[k] = q; u[k + 1] = q + 2; u[k + 2] = q + 1; u[k + 3] = q + 1; u[k + 4] = q + 2; u[k + 5] = q + 3; }
            }
            m.vertices = v; m.uv = uv; m.colors32 = renk; m.triangles = u; m.RecalculateBounds();
        }

        void Ciz()
        {
            if (oSerit == null) return;
            bool var_ = SonRota != null && SonRota.cizgi.Count > 1; cizgi = var_ ? Yumusat(SonRota.cizgi) : null; SeritKur(serit, cizgi, cizgiGenisligi, 0, cizgiM); oSerit.SetActive(var_);
            bool k = enKisaGoster && EnKisaRota != null && EnKisaRota.cizgi.Count > 1; SeritKur(serit1, k ? Yumusat(EnKisaRota.cizgi) : null, 0.12f, 0.02f, null); oSerit1.SetActive(k);
            isaret.SetActive(var_);
            if (var_)
            {
                var c = Renk(profil); mSerit.color = c; mIsaret.color = SonRota.bulundu ? new Color(c.r, c.g, c.b, 0.55f) : new Color(1f, 0.42f, 0.32f, 0.55f);
                var son = cizgi[cizgi.Count - 1]; isaret.transform.localPosition = new Vector3(son.x, son.y - cizgiYuksekligi, son.z); isaretYazi.text = SonRota.bulundu ? "<b>" + HedefAdi + "</b>" : "<b>" + HedefAdi + "</b>\nburadan ötesi erişilemez";
            }
            SeritRengi(); HaritaCiz();
        }

        /// <summary>NavMesh karşılaştırmasının yolu (KatNavMesh çağırır)</summary>
        public void NavCiz(List<Vector3> c) { if (oNav == null) return; SeritKur(seritNav, c, 0.10f, 0.08f, null); oNav.SetActive(c != null && c.Count > 1); }

        // Geçilen kısım silikleşir, uzak kısım solar
        Color32[] renkler = new Color32[0];
        void SeritRengi()
        {
            if (serit == null || cizgi == null || cizgiM.Count == 0) return; int n = cizgiM.Count * 2; if (renkler.Length != n) renkler = new Color32[n];
            float olcek = SonRota.uzunlukM > 0.1f ? cizgiM[cizgiM.Count - 1] / SonRota.uzunlukM : 1f, y = Ilerleme * olcek;
            for (int i = 0; i < cizgiM.Count; i++)
            {
                float d = cizgiM[i] - y, a = d < -0.3f ? 0.10f : gercekciCizgi ? 1f : Mathf.Lerp(1f, 0.28f, Mathf.InverseLerp(9f, 28f, d)); if (gercekciCizgi && d < -0.3f) a = 0f;
                renkler[2 * i] = renkler[2 * i + 1] = new Color32(255, 255, 255, (byte)(a * 255));
            }
            serit.colors32 = renkler;
        }

        // ---------------- harita ----------------
        void HaritaKur()
        {
            harita = new Texture2D(MN, MN, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; haritaTaban = new Color32[MN * MN]; haritaSimdi = new Color32[MN * MN];
            for (int i = 0; i < MN; i++) for (int j = 0; j < MN; j++)
                {
                    byte t = Harita.TurAt(new Nokta(MX0 + (j + 0.5f) / MPX, MZ0 + (i + 0.5f) / MPX));
                    haritaTaban[i * MN + j] = t == Tur.Kapali ? new Color32(16, 22, 30, 215) : t == Tur.Esya ? new Color32(120, 128, 138, 255) : t == Tur.SariHat ? new Color32(246, 204, 60, 255) : t == Tur.Platform || t == Tur.Basamak ? new Color32(196, 168, 214, 255) : t >= Tur.KapiYani ? new Color32(170, 226, 180, 255) : new Color32(228, 233, 238, 255);
                }
            HaritaCiz();
        }
        void HaritaCiz()
        {
            if (harita == null) return; Array.Copy(haritaTaban, haritaSimdi, haritaTaban.Length);
            if (enKisaGoster && EnKisaRota != null) HaritaCizgi(EnKisaRota.cizgi, new Color32(255, 80, 66, 255), 1);
            if (SonRota != null) HaritaCizgi(SonRota.cizgi, Renk(profil) * 0.82f + Color.black * 0.18f, 2);
            foreach (var e in Harita.engeller) HaritaNokta(new Nokta(e.x, e.z), 4, new Color32(225, 60, 45, 255));
            if (SonRota != null && SonRota.cizgi.Count > 0) HaritaNokta(SonRota.cizgi[SonRota.cizgi.Count - 1], 5, SonRota.bulundu ? new Color32(20, 120, 60, 255) : new Color32(225, 60, 45, 255));
            harita.SetPixels32(haritaSimdi); harita.Apply(false);
        }
        void HaritaNokta(Nokta p, int r, Color32 c)
        {
            int x = (int)((p.x - MX0) * MPX), y = (int)((p.z - MZ0) * MPX);
            for (int i = -r; i <= r; i++) for (int j = -r; j <= r; j++) if (i * i + j * j <= r * r + 1 && x + j >= 0 && x + j < MN && y + i >= 0 && y + i < MN) haritaSimdi[(y + i) * MN + x + j] = c;
        }
        void HaritaCizgi(List<Nokta> l, Color32 c, int r) { c.a = 255; for (int i = 1; i < l.Count; i++) { int n = Mathf.Max(1, (int)(Nokta.Uzaklik(l[i - 1], l[i]) * MPX)); for (int k = 0; k <= n; k++) { float t = k / (float)n; HaritaNokta(new Nokta(Mathf.Lerp(l[i - 1].x, l[i].x, t), Mathf.Lerp(l[i - 1].z, l[i].z, t)), r, c); } } }

        // ---------------- masaüstü paneli ----------------
        GUIStyle sYazi, sAlt, sKutu; Texture2D koyu, beyaz;
        void OnGUI()
        {
            if (!Hazir || panelGizli) return; float o = Mathf.Max(0.7f, Screen.height / 1080f) * yaziOlcegi;
            if (sYazi == null)
            {
                koyu = new Texture2D(1, 1); koyu.SetPixel(0, 0, new Color(0.05f, 0.08f, 0.11f, 0.86f)); koyu.Apply(); beyaz = Texture2D.whiteTexture;
                sKutu = new GUIStyle { normal = { background = koyu } }; sYazi = new GUIStyle { richText = true, wordWrap = true, normal = { textColor = new Color(0.94f, 0.96f, 0.98f) } }; sAlt = new GUIStyle(sYazi) { alignment = TextAnchor.MiddleCenter };
            }
            sYazi.fontSize = Mathf.RoundToInt(23 * o); sAlt.fontSize = Mathf.RoundToInt(30 * o); float g = 470 * o, k = 18 * o;
            string m = Panel(true); float y = sYazi.CalcHeight(new GUIContent(m), g - 2 * k); GUI.Box(new Rect(k, k, g, y + 2 * k), GUIContent.none, sKutu); GUI.Label(new Rect(2 * k, 2 * k, g - 2 * k, y + 4), m, sYazi);
            if (tablet && harita != null)
            {
                float b = 420 * o, x0 = Screen.width - b - k; GUI.Box(new Rect(x0 - 6, k - 6, b + 12, b + 12), GUIContent.none, sKutu); GUI.DrawTexture(new Rect(x0, k, b, b), harita);
                var p = Konum(); float px = x0 + (p.x - MX0) * MPX / MN * b, py = k + b - (p.z - MZ0) * MPX / MN * b; var eski = GUI.matrix; var renk = GUI.color;
                GUIUtility.RotateAroundPivot(Camera.main.transform.eulerAngles.y - transform.eulerAngles.y, new Vector2(px, py)); GUI.color = new Color(0.86f, 0.12f, 0.45f); GUI.DrawTexture(new Rect(px - 3 * o, py - 15 * o, 6 * o, 15 * o), beyaz); GUI.DrawTexture(new Rect(px - 6 * o, py - 6 * o, 12 * o, 12 * o), beyaz); GUI.matrix = eski; GUI.color = renk;
            }
            if (yardim && !Yuruyus.Vr)
            {
                var sb = new StringBuilder(); var hs = Harita.bilgi.hedefler; for (int i = 0; i < 10 && i < hs.Length; i++) sb.Append($"<b>{(i + 1) % 10}</b> {hs[i].ad}\n");
                sb.Append("\n<b>P</b> kullanıcı tipi   <b>K</b> 90 cm kuralı   <b>L</b> ikinci kanat\n<b>E</b> engel koy   <b>X</b> engelleri kaldır   <b>C</b> en kısa yol\n<b>T</b> seçtiğin hedefe sunum   <b>B</b> hazır tur   <b>N</b> NavMesh\n<b>V</b> sesli tarif: " + (SesAcik ? "açık" : "kapalı") + "   <b>M</b> harita\n<b>G</b> çizgi kipi   <b>F</b> foto   <b>H</b> gizle");
                string h = sb.ToString(); int f = sYazi.fontSize; sYazi.fontSize = Mathf.RoundToInt(19 * o); float hy = sYazi.CalcHeight(new GUIContent(h), g - 2 * k); GUI.Box(new Rect(k, Screen.height - hy - 3 * k, g, hy + 2 * k), GUIContent.none, sKutu); GUI.Label(new Rect(2 * k, Screen.height - hy - 2 * k, g - 2 * k, hy + 4), h, sYazi); sYazi.fontSize = f;
            }
            if (Girdi.taklit)
            {
                string h = "<b>VR TAKLİDİ</b> (gözlük yok). Tepki vermezse ekrana bir iki kez tıkla\n<b>Fare</b> sağ el lazeri   <b>Sol tık</b> tetik\n<b>Sağ tık basılı + fare</b> başını çevir\n<b>WASD</b> yürü   <b>Q / E</b> dön\n<b>1</b> A: menü   <b>2</b> B: götür / dur\n<b>3</b> X: engel   <b>4</b> Y: tablet";
                int f = sYazi.fontSize; sYazi.fontSize = Mathf.RoundToInt(19 * o); float hy = sYazi.CalcHeight(new GUIContent(h), g - 2 * k); GUI.Box(new Rect(k, Screen.height - hy - 3 * k, g, hy + 2 * k), GUIContent.none, sKutu); GUI.Label(new Rect(2 * k, Screen.height - hy - 2 * k, g - 2 * k, hy + 4), h, sYazi); sYazi.fontSize = f;
            }
            if (!string.IsNullOrEmpty(altYazi) && !Yuruyus.Vr) { float w = Mathf.Min(1150 * o, Screen.width * 0.62f), ah = sAlt.CalcHeight(new GUIContent(altYazi), w - 40 * o) + 30 * o; var q = new Rect((Screen.width - w) / 2, Screen.height - ah - 34 * o, w, ah); GUI.Box(q, GUIContent.none, sKutu); GUI.Label(new Rect(q.x + 20 * o, q.y, q.width - 40 * o, q.height), altYazi, sAlt); }
        }

        // ---------------- VR tableti: sol elin üstünde harita ve tarif ----------------
        void TabletKur()
        {
            tKok = new GameObject("KatRota tableti").transform; tKok.SetParent(Camera.main.transform.parent, false);
            Func<string, Vector3, Vector3, Material, Transform> Kare = (ad, yer, boy, mt) => { var g = GameObject.CreatePrimitive(PrimitiveType.Quad); g.name = ad; Destroy(g.GetComponent<Collider>()); g.transform.SetParent(tKok, false); g.transform.localPosition = yer; g.transform.localScale = boy; g.GetComponent<Renderer>().sharedMaterial = mt; return g.transform; };
            var a = Mat(new Color(0.05f, 0.08f, 0.11f, 0.94f), true); a.renderQueue = 3150; Kare("arka", new Vector3(0, 0, 0.002f), new Vector3(0.27f, 0.40f, 1), a);
            var h = Mat(Color.white, true); h.mainTexture = harita; h.renderQueue = 3160; Kare("harita", new Vector3(0, -0.07f, 0), new Vector3(0.25f, 0.25f, 1), h);
            var n = Mat(new Color(0.86f, 0.12f, 0.45f, 1f), true); n.renderQueue = 3170; tNokta = Kare("ben", Vector3.zero, new Vector3(0.010f, 0.010f, 1), n);
            tYazi = Yazi(tKok, new Vector3(-0.125f, 0.193f, -0.001f), TextAnchor.UpperLeft, 0.0015f);
        }

        void TabletGuncelle()
        {
            if (tKok == null) return; bool gor = tablet && !menuAcik; if (tKok.gameObject.activeSelf != gor) tKok.gameObject.SetActive(gor); if (!gor) return;
            var c = Camera.main.transform; Vector3 e; bool el = Girdi.ElKonumu(XRNode.LeftHand, out e) && e.sqrMagnitude > 1e-4f;
            var hedef = el ? tKok.parent.TransformPoint(e) + Vector3.up * 0.20f + c.right * 0.04f : c.position + c.forward * 0.62f - c.right * 0.20f - c.up * 0.16f;
            tKok.position = el ? hedef : Vector3.Lerp(tKok.position, hedef, 1f - Mathf.Exp(-8f * Time.deltaTime)); tKok.rotation = Quaternion.LookRotation(tKok.position - c.position, Vector3.up);
            var p = Konum(); tNokta.localPosition = new Vector3(((p.x - MX0) * MPX / MN - 0.5f) * 0.25f, -0.07f + ((p.z - MZ0) * MPX / MN - 0.5f) * 0.25f, -0.001f);
            yaziZamani -= Time.deltaTime; if (yaziZamani <= 0) { yaziZamani = 0.2f; tYazi.text = Sar(Panel(true), 40); }
        }

        // TextMesh satır kaydırmaz; sözcük sınırından böl
        internal static string Sar(string s, int en)
        {
            var sb = new StringBuilder();
            foreach (var satir in s.Split('\n'))
            {
                int u = 0; foreach (var k in satir.Split(' '))
                {
                    int n = 0; bool et = false; foreach (char ch in k) { if (ch == '<') et = true; else if (ch == '>') et = false; else if (!et) n++; }
                    if (u > 0 && u + n + 1 > en) { sb.Append('\n'); u = 0; } else if (u > 0) { sb.Append(' '); u++; }
                    sb.Append(k); u += n;
                }
                sb.Append('\n');
            }
            return sb.ToString().TrimEnd('\n');
        }
    }
}
