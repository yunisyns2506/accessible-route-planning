// VR menüsü: önünde duran büyük panel. Elinle göster (lazer), tetikle seç. Kumanda yoksa başınla bak ve 1,5 saniye bekle.
// A menüyü açar/kapatır. Oyun başlayınca ve hedefe varınca kendisi açılır. KatRotaYonetici VR'da kendisi ekler.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR;

namespace KatRota
{
    public class KatVrMenu : MonoBehaviour
    {
        class Dugme { public GameObject g; public Material m; public TextMesh t; public Rect r; public Action is_; public Func<string> yazi; public Func<bool> secili; public Color renk; public float parla, boy; }

        public bool kenarKarartma = true;
        [Tooltip("Kumanda yokken bakarak seçme süresi (sn)")] public float bakmaSuresi = 1.5f;

        const float W = 1.40f, H = 1.16f;
        static readonly Color Zemin = new Color(0.05f, 0.08f, 0.11f, 0.985f), Normal = new Color(0.13f, 0.20f, 0.28f, 1f), Secili = new Color(0.05f, 0.48f, 0.44f, 1f), Vurgu = new Color(0.06f, 0.60f, 0.54f, 1f), Kirmizi = new Color(0.55f, 0.18f, 0.16f, 1f);

        KatRotaYonetici y; KatSunum su; Transform ust, panel, lazer, imlec, solEl, sagEl, altPanel; Material mLazer, mKenar, mPerde; GameObject kenar, perde; TextMesh altYazi, bilgi; Mesh altMesh; string altSon = null; int altSatir = -1;
        readonly List<Dugme> dugmeler = new List<Dugme>(); readonly List<GameObject> parcalar = new List<GameObject>();
        int sayfa; string baslik = ""; XRNode el = XRNode.RightHand; Dugme uzerinde; float bakma, kilit, uzakSure, bilgiZamani, kenarA; bool ilk = true, varisSayildi; Rota varisRota;

        public bool Acik => panel != null && panel.gameObject.activeSelf;
        public string UzerindekiYazi => uzerinde == null ? "" : uzerinde.yazi();

        void Start()
        {
            y = GetComponent<KatRotaYonetici>(); su = GetComponent<KatSunum>(); var kafa = Camera.main.transform; ust = kafa.parent;
            panel = new GameObject("KatRota VR menüsü").transform; panel.SetParent(ust, false); panel.gameObject.SetActive(false);
            lazer = Silindir("lazer", ust, new Color(0.35f, 0.95f, 0.88f, 0.75f), 3245, out mLazer); Material mi; imlec = Silindir("imleç", ust, Color.white, 3250, out mi);
            Material me; solEl = Silindir("sol el", ust, new Color(0.75f, 0.80f, 0.85f, 0.95f), 3208, out me); sagEl = Silindir("sağ el", ust, new Color(0.75f, 0.80f, 0.85f, 0.95f), 3208, out me);
            // alt yazı
            altPanel = new GameObject("KatRota VR alt yazısı").transform; altPanel.SetParent(ust, false); var ag = new GameObject("zemin"); ag.transform.SetParent(altPanel, false); altMesh = new Mesh(); ag.AddComponent<MeshFilter>().sharedMesh = altMesh; var am = y.Mat(Zemin, true); am.renderQueue = 3210; ag.AddComponent<MeshRenderer>().sharedMaterial = am;
            altYazi = Etiket(altPanel, Vector3.zero, TextAnchor.MiddleCenter, 0.046f, 3230); altPanel.gameObject.SetActive(false);
            KenarKur(kafa);
        }

        // ---------------- parçalar ----------------
        Transform Silindir(string ad, Transform u, Color c, int sira, out Material m) { var g = GameObject.CreatePrimitive(PrimitiveType.Cylinder); g.name = "KatRota " + ad; Destroy(g.GetComponent<Collider>()); g.transform.SetParent(u, false); m = y.Mat(c, true); m.renderQueue = sira; g.GetComponent<Renderer>().sharedMaterial = m; g.SetActive(false); return g.transform; }
        TextMesh Etiket(Transform u, Vector3 yer, TextAnchor capa, float em, int sira) { var t = y.Yazi(u, yer, capa, em * 0.115f * 64f / 48f); t.fontSize = 48; var r = t.GetComponent<MeshRenderer>(); if (r != null && r.sharedMaterial != null) r.sharedMaterial.renderQueue = sira; return t; }

        static Mesh Yuvarlak(float x0, float x1, float y0, float y1, float r, Mesh m = null)
        {
            if (m == null) m = new Mesh(); else m.Clear(); const int K = 6; var v = new List<Vector3> { new Vector3((x0 + x1) / 2, (y0 + y1) / 2, 0) };
            var kose = new[] { new Vector2(x1 - r, y1 - r), new Vector2(x0 + r, y1 - r), new Vector2(x0 + r, y0 + r), new Vector2(x1 - r, y0 + r) };
            for (int c = 0; c < 4; c++) for (int i = 0; i <= K; i++) { float a = (c * 90f + i * 90f / K) * Mathf.PI / 180f; v.Add(new Vector3(kose[c].x + r * Mathf.Cos(a), kose[c].y + r * Mathf.Sin(a), 0)); }
            int n = v.Count - 1; var u = new int[n * 3]; for (int i = 0; i < n; i++) { u[3 * i] = 0; u[3 * i + 1] = 1 + (i + 1) % n; u[3 * i + 2] = 1 + i; }
            var renk = new Color32[v.Count]; for (int i = 0; i < renk.Length; i++) renk[i] = new Color32(255, 255, 255, 255);
            m.vertices = v.ToArray(); m.uv = new Vector2[v.Count]; m.colors32 = renk; m.triangles = u; m.RecalculateBounds(); return m;
        }

        GameObject Kutu(string ad, Rect r, Color c, int sira, out Material m)
        {
            var g = new GameObject(ad); g.transform.SetParent(panel, false); g.AddComponent<MeshFilter>().sharedMesh = Yuvarlak(r.x, r.x + r.width, r.y, r.y + r.height, Mathf.Min(0.03f, r.height * 0.3f)); m = y.Mat(c, true); m.renderQueue = sira; g.AddComponent<MeshRenderer>().sharedMaterial = m; parcalar.Add(g); return g;
        }

        Dugme Ekle(float x, float yy, float w, float h, Func<string> yazi, Action is_, Func<bool> secili = null, Color? renk = null, float em = 0.043f)
        {
            var d = new Dugme { r = new Rect(x, yy, w, h), is_ = is_, yazi = yazi, secili = secili, renk = renk ?? Normal }; d.g = Kutu("düğme", d.r, d.renk, 3220, out d.m);
            string s = yazi(); d.boy = Mathf.Min(em, (w - 0.05f) / (0.54f * Mathf.Max(4, s.Length))); d.t = Etiket(panel, new Vector3(x + w / 2, yy + h / 2, -0.002f), TextAnchor.MiddleCenter, d.boy, 3230); d.t.text = s; parcalar.Add(d.t.gameObject); dugmeler.Add(d); return d;
        }
        TextMesh Metin(float x, float yy, string s, float em, Color c) { var t = Etiket(panel, new Vector3(x, yy, -0.002f), TextAnchor.UpperLeft, em, 3230); t.text = s; t.color = c; parcalar.Add(t.gameObject); return t; }

        // ---------------- sayfalar ----------------
        public void Ac(int s = 0, string b = null)
        {
            sayfa = s; if (b != null) baslik = b; else if (s == 0) baslik = "Nereye gitmek istiyorsun?"; Sayfa(); if (!Acik) Ortala(); panel.gameObject.SetActive(true); kilit = Time.time + 0.35f; bakma = 0; if (s == 0) y.Soylet(baslik);
        }
        public void Kapat() { if (panel != null) panel.gameObject.SetActive(false); uzerinde = null; bakma = 0; }

        void Ortala()
        {
            var kafa = Camera.main.transform; var f = ust == null ? kafa.forward : ust.InverseTransformDirection(kafa.forward); f.y = 0; if (f.sqrMagnitude < 1e-4f) f = Vector3.forward; f.Normalize(); var k = kafa.localPosition;
            panel.localPosition = new Vector3(k.x, Mathf.Max(0.95f, k.y - 0.08f), k.z) + f * 1.35f; panel.localRotation = Quaternion.LookRotation(f, Vector3.up); uzakSure = 0;
        }

        void Sayfa()
        {
            foreach (var g in parcalar) if (g != null) Destroy(g); parcalar.Clear(); dugmeler.Clear(); uzerinde = null; bilgi = null; Material mz; Kutu("zemin", new Rect(-W / 2, -H / 2, W, H), Zemin, 3215, out mz);
            float sol = -W / 2 + 0.04f, gen = W - 0.08f, tepe = H / 2; var hs = y.Harita.bilgi.hedefler; var beyaz = new Color(0.95f, 0.97f, 0.99f); var gri = new Color(0.62f, 0.70f, 0.78f);
            if (sayfa == 0)
            {
                Metin(sol + 0.01f, tepe - 0.035f, "<b>" + baslik + "</b>", 0.056f, beyaz);
                float yk = tepe - 0.225f, w3 = (gen - 0.04f) / 3, w2 = (gen - 0.02f) / 2; TipDugmeleri(sol, yk, w2); int n = Mathf.Min(10, hs.Length);
                for (int i = 0; i < n; i++)
                {
                    var h = hs[i]; float x = sol + (i / 5) * (w2 + 0.02f), yy = yk - 0.150f - (i % 5) * 0.132f;
                    Ekle(x, yy, w2, 0.118f, () => h.tur == "tuvalet" && y.profil == Profil.TekerlekliSandalye ? "Engelli tuvaleti" : h.ad, () => { y.HedefSec(h); Ac(1); }, () => y.SeciliHedef == h);
                }
                float ya = -H / 2 + 0.075f; Ekle(sol, ya, w3, 0.085f, () => "Ayarlar", () => Ac(2), null, null, 0.036f); Ekle(sol + w3 + 0.02f, ya, w3, 0.085f, () => "Rotayı sil", () => { su.VrDur(""); y.RotaSil(); Kapat(); }, null, null, 0.036f); Ekle(sol + 2 * (w3 + 0.02f), ya, w3, 0.085f, () => "Kapat", Kapat, null, null, 0.036f);
                Metin(sol + 0.01f, -H / 2 + 0.058f, "Elinle göster, tetikle seç. Sol çubuk yürü, sağ çubuk dön. Menü: A", 0.034f, gri);
            }
            else if (sayfa == 1)
            {
                Metin(sol + 0.01f, tepe - 0.035f, "<b>" + y.HedefAdi + "</b>", 0.062f, beyaz); bilgi = Metin(sol + 0.01f, tepe - 0.14f, "", 0.052f, beyaz); BilgiYaz();
                float w2 = (gen - 0.02f) / 2; Ekle(sol, -0.20f, w2, 0.20f, () => "Beni götür", () => { Kapat(); su.Gotur(); }, null, Secili, 0.060f); Ekle(sol + w2 + 0.02f, -0.20f, w2, 0.20f, () => "Kendim yürüyeyim", () => { Kapat(); su.VrDur(""); su.VrMesaj("Çizgiyi takip et. Sol çubukla yürü, sağ çubukla dön", 7f); y.RotayiOku(y.HedefAdi); }, null, null, 0.052f);
                float w3 = (gen - 0.04f) / 3; TipDugmeleri(sol, -0.345f, w2);
                Ekle(sol, -H / 2 + 0.075f, w3, 0.085f, () => "Geri", () => Ac(0), null, null, 0.036f); Metin(sol + 0.01f, -H / 2 + 0.055f, "Yolda B: dur ya da devam et. A: menü. X: önüne engel koy", 0.034f, gri);
            }
            else
            {
                Metin(sol + 0.01f, tepe - 0.035f, "<b>Ayarlar</b>", 0.056f, beyaz); float w2 = (gen - 0.02f) / 2; Func<bool, string> ak = b => b ? "açık" : "kapalı"; int i = 0;
                Action<Func<string>, Action, Func<bool>> E = (s, a, b) => { Ekle(sol + (i % 2) * (w2 + 0.02f), tepe - 0.255f - (i / 2) * 0.132f, w2, 0.118f, s, () => { a(); if (Acik) Sayfa(); }, b); i++; };
                E(() => "Sesli tarif: " + ak(y.SesAcik), () => y.Ses(!y.SesAcik), () => y.SesAcik);
                E(() => "90 cm kuralı: " + ak(y.katiKural), y.KuralDegistir, () => y.katiKural); E(() => "İki kapı kanadı: " + ak(y.ikinciKanat), y.KanatDegistir, () => y.ikinciKanat);
                E(() => "En kısa yolu göster: " + ak(y.enKisaGoster), y.EnKisaDegistir, () => y.enKisaGoster);
                E(() => "Önüme engel koy", y.OnumeEngel, null); E(() => "Engelleri kaldır", y.EngelleriSil, null);
                E(() => "Kenar karartma: " + ak(kenarKarartma), () => kenarKarartma = !kenarKarartma, () => kenarKarartma); E(() => "Köşede beni çevir: " + ak(su.vrDondur), () => su.vrDondur = !su.vrDondur, () => su.vrDondur); E(() => "Bilek tableti: " + ak(y.TabletAcik), y.TabletDegistir, () => y.TabletAcik);
                E(() => "Asansörün önüne dön", () => { su.VrDur(""); y.Isinlan(y.HedefBul("ASANSOR")); Kapat(); }, null);
                Ekle(sol, -H / 2 + 0.075f, (gen - 0.04f) / 3, 0.085f, () => "Geri", () => Ac(0), null, null, 0.036f);
            }
        }

        void TipDugmeleri(float x, float yy, float w)
        {
            var pr = new[] { Profil.TekerlekliSandalye, Profil.Yuruyen }; for (int i = 0; i < 2; i++) { var p = pr[i]; Ekle(x + i * (w + 0.02f), yy, w, 0.10f, () => KatRotaYonetici.ProfilAdi(p), () => { y.ProfilSec(p); Sayfa(); }, () => y.profil == p, null, 0.042f); }
        }

        void BilgiYaz()
        {
            if (bilgi == null) return; var sat = y.PanelMetni().Replace("<b>", "").Replace("</b>", "").Split('\n'); var l = new List<string>();
            for (int i = 1; i < sat.Length; i++) if (sat[i] != "" && !sat[i].StartsWith("Kural")) l.Add(sat[i]); bilgi.text = KatRotaYonetici.Sar(string.Join("\n", l.ToArray()), 46);
        }

        // ---------------- her kare ----------------
        void Update()
        {
            if (y == null || !y.Hazir || panel == null) return;
            if (ilk && Time.timeSinceLevelLoad > 1.5f) { ilk = false; Ac(0); }
            if (Girdi.VrBasildi(0)) { if (Acik) Kapat(); else { if (su.Gidiyor) su.VrDur(""); Ac(0); } }
            Varis(); if (Acik) { if (Time.time > bilgiZamani) { bilgiZamani = Time.time + 0.25f; BilgiYaz(); } Isaretle(); } else { lazer.gameObject.SetActive(false); imlec.gameObject.SetActive(false); }
            Eller();
        }

        // Hedefe varınca (götürülerek ya da kendi yürüyerek) 3 saniye sonra menü yeniden açılır
        void Varis()
        {
            var r = y.SonRota; if (r != varisRota) { if (r == null || varisRota == null || !varisSayildi || r.uzunlukM > 3f) varisSayildi = r == null || r.uzunlukM < 2.2f; varisRota = r; }
            if (su.VarisAni > 0 && su.VarisAni != sonVaris) { sonVaris = su.VarisAni; varisAn = Time.time; varisSayildi = true; }
            if (!su.Gidiyor && !varisSayildi && r != null && r.cizgi.Count > 1 && r.uzunlukM - y.Ilerleme < 1.3f) { varisSayildi = true; su.VrMesaj(su.VarisYazisi(), 10f); varisAn = Time.time; }
            if (varisAn > 0 && Time.time > varisAn + 5f) { varisAn = -1; if (!Acik && !su.Gidiyor) Ac(0, y.SonRota != null && !y.SonRota.bulundu ? "Buradan ötesi yok. Başka nereye?" : "Vardık. Şimdi nereye?"); }
        }
        float varisAn = -1, sonVaris = -1;

        void Isaretle()
        {
            Vector3 p; Quaternion q; bool kumanda = Girdi.ElPozu(el, out p, out q);
            if (!kumanda) { var o = el == XRNode.RightHand ? XRNode.LeftHand : XRNode.RightHand; if (Girdi.ElPozu(o, out p, out q)) { el = o; kumanda = true; } }
            bool sagT = Girdi.VrBasildi(4), solT = Girdi.VrBasildi(5), tetik = el == XRNode.RightHand ? sagT : solT; if (!tetik && (sagT || solT)) { el = sagT ? XRNode.RightHand : XRNode.LeftHand; }   // öbür elin tetiği: lazer o ele geçer
            var kafa = Camera.main.transform; if (!kumanda) { p = kafa.localPosition; q = kafa.localRotation; }
            Vector3 dp = ust == null ? p : ust.TransformPoint(p), dy = (ust == null ? q : ust.rotation * q) * Vector3.forward; var o_ = panel.InverseTransformPoint(dp); var d = panel.InverseTransformDirection(dy); Dugme yeni = null; bool vurdu = false; float t = 1.6f; Vector3 nokta = Vector3.zero;
            if (d.z > 0.05f) { float s = -o_.z / d.z; if (s > 0) { nokta = o_ + d * s; if (Mathf.Abs(nokta.x) < W / 2 && Mathf.Abs(nokta.y) < H / 2) { vurdu = true; t = s; foreach (var b in dugmeler) if (nokta.x >= b.r.x && nokta.x <= b.r.x + b.r.width && nokta.y >= b.r.y && nokta.y <= b.r.y + b.r.height) yeni = b; } } }
            if (yeni != uzerinde) { uzerinde = yeni; bakma = 0; if (yeni != null && kumanda) Girdi.Titret(el, 0.15f, 0.015f); }
            if (!kumanda && uzerinde != null && Time.time > kilit) bakma += Time.deltaTime;
            // görünüm
            lazer.gameObject.SetActive(kumanda); if (kumanda) { var bit = dp + dy * t; lazer.position = (dp + bit) / 2; lazer.rotation = Quaternion.LookRotation(dy) * Quaternion.Euler(90, 0, 0); lazer.localScale = new Vector3(0.0035f, t / 2, 0.0035f); }
            imlec.gameObject.SetActive(vurdu); if (vurdu) { imlec.position = panel.TransformPoint(new Vector3(nokta.x, nokta.y, -0.004f)); imlec.rotation = panel.rotation * Quaternion.Euler(90, 0, 0); imlec.localScale = new Vector3(0.022f, 0.0005f, 0.022f); }
            foreach (var b in dugmeler)
            {
                b.parla = Mathf.MoveTowards(b.parla, b == uzerinde ? 1f : 0f, Time.deltaTime * 8f); var c = b.secili != null && b.secili() ? Secili : b.renk; c = Color.Lerp(c, b.renk == Secili || (b.secili != null && b.secili()) ? Vurgu : new Color(0.22f, 0.34f, 0.46f, 1f), b.parla);
                if (b == uzerinde && bakma > 0) c = Color.Lerp(c, Vurgu, bakma / bakmaSuresi); b.m.color = c;
            }
            if (uzerinde != null && Time.time > kilit && (tetik || bakma > bakmaSuresi)) { var a = uzerinde.is_; bakma = 0; kilit = Time.time + 0.35f; Girdi.Titret(el, 0.5f, 0.04f); a(); }
        }

        void Eller()
        {
            if (!y.Yuruyus.KendiRig) return; El(XRNode.LeftHand, solEl); El(XRNode.RightHand, sagEl);
        }
        void El(XRNode n, Transform t) { Vector3 p; Quaternion q; bool v = Girdi.ElPozu(n, out p, out q); t.gameObject.SetActive(v); if (!v) return; t.localPosition = p - q * Vector3.forward * 0.05f; t.localRotation = q * Quaternion.Euler(90, 0, 0); t.localScale = new Vector3(0.032f, 0.055f, 0.032f); }

        void LateUpdate()
        {
            if (y == null || !y.Hazir || panel == null) return; var kafa = Camera.main.transform;
            if (Acik)
            {   // panelden uzaklaşınca ya da arkada kalınca yeniden önüne gelir
                var v = panel.localPosition - kafa.localPosition; v.y = 0; var f = ust == null ? kafa.forward : ust.InverseTransformDirection(kafa.forward); f.y = 0; bool uzak = Mathf.Abs(panel.localPosition.y - Mathf.Max(0.95f, kafa.localPosition.y - 0.08f)) > 0.35f || v.magnitude > 2.2f || v.magnitude < 0.45f || Vector3.Dot(v.normalized, f.normalized) < 0.25f; uzakSure = uzak ? uzakSure + Time.deltaTime : 0; if (uzakSure > 1f) Ortala();
            }
            y.menuAcik = Acik; AltYazi(kafa);
            if (perde.activeSelf != su.Kararma > 0.003f) perde.SetActive(su.Kararma > 0.003f); mPerde.color = new Color(0.01f, 0.015f, 0.02f, su.Kararma);
            kenarA = Mathf.MoveTowards(kenarA, kenarKarartma && su.VrHizi > 0.15f ? 0.92f : 0f, Time.deltaTime * 1.8f); if (kenar.activeSelf != kenarA > 0.01f) kenar.SetActive(kenarA > 0.01f); mKenar.color = new Color(0.02f, 0.03f, 0.04f, kenarA);
        }

        void AltYazi(Transform kafa)
        {
            string s = y.altYazi ?? ""; bool goster = s != "" && !Acik; if (altPanel.gameObject.activeSelf != goster) { altPanel.gameObject.SetActive(goster); altSon = null; if (goster) altPanel.localPosition = AltHedef(kafa); } if (!goster) return;
            if (s != altSon) { altSon = s; string k = KatRotaYonetici.Sar(s, 46); altYazi.text = k; int n = k.Split('\n').Length; if (n != altSatir) { altSatir = n; float h = 0.05f + n * 0.058f; Yuvarlak(-0.62f, 0.62f, -h / 2, h / 2, 0.025f, altMesh); } }
            altPanel.localPosition = Vector3.Lerp(altPanel.localPosition, AltHedef(kafa), 1f - Mathf.Exp(-4f * Time.deltaTime)); altPanel.localRotation = Quaternion.LookRotation(altPanel.localPosition - kafa.localPosition, Vector3.up);
        }
        Vector3 AltHedef(Transform kafa) { var f = ust == null ? kafa.forward : ust.InverseTransformDirection(kafa.forward); f.y = 0; if (f.sqrMagnitude < 1e-4f) f = Vector3.forward; return kafa.localPosition + f.normalized * 1.55f + Vector3.down * 0.52f; }

        // Götürülürken görüş alanının kenarını karartan halka (mide bulantısını azaltır)
        void KenarKur(Transform kafa)
        {
            kenar = new GameObject("KatRota kenar karartma"); kenar.transform.SetParent(kafa, false); kenar.transform.localPosition = new Vector3(0, 0, 1f); const int N = 48; var r = new[] { 0.60f, 0.95f, 6f }; var a = new byte[] { 0, 255, 255 };
            var v = new Vector3[N * 3]; var c = new Color32[N * 3]; var u = new int[N * 12]; for (int i = 0; i < N; i++) for (int k = 0; k < 3; k++) { float t = i * 2f * Mathf.PI / N; v[i * 3 + k] = new Vector3(r[k] * Mathf.Cos(t), r[k] * Mathf.Sin(t), 0); c[i * 3 + k] = new Color32(255, 255, 255, a[k]); }
            for (int i = 0; i < N; i++) for (int k = 0; k < 2; k++) { int p = i * 3 + k, q = (i + 1) % N * 3 + k, j = (i * 2 + k) * 6; u[j] = p; u[j + 1] = q; u[j + 2] = p + 1; u[j + 3] = p + 1; u[j + 4] = q; u[j + 5] = q + 1; }
            var m = new Mesh(); m.vertices = v; m.uv = new Vector2[v.Length]; m.colors32 = c; m.triangles = u; m.RecalculateBounds(); kenar.AddComponent<MeshFilter>().sharedMesh = m; mKenar = y.Mat(new Color(0, 0, 0, 0), true); mKenar.renderQueue = 3205; kenar.AddComponent<MeshRenderer>().sharedMaterial = mKenar; kenar.SetActive(false);
            perde = new GameObject("KatRota perde"); perde.transform.SetParent(kafa, false); perde.transform.localPosition = new Vector3(0, 0, 0.5f); perde.AddComponent<MeshFilter>().sharedMesh = Yuvarlak(-4f, 4f, -4f, 4f, 0.5f); mPerde = y.Mat(new Color(0, 0, 0, 0), true); mPerde.renderQueue = 3290; perde.AddComponent<MeshRenderer>().sharedMaterial = mPerde; perde.SetActive(false);
        }
    }
}
