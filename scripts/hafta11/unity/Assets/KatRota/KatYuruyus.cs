// Yürüme: masaüstünde WASD + fare, VR'da sol çubuk yürüme / sağ çubuk dönme. Duvar ve eşyadan geçilmez (kat_rota haritası).
// VR'da sahnede XR Origin'in kendi hareketi varsa ona dokunulmaz, yalnız duvardan geçiş engellenir.
// KatRotaYonetici bu bileşeni kendisi ekler; elle eklemek gerekmez.
using UnityEngine;
using UnityEngine.XR;

namespace KatRota
{
    [DefaultExecutionOrder(-50)]
    public class KatYuruyus : MonoBehaviour
    {
        public KatRotaYonetici yonetici;
        public float yurumeHizi = 1.4f, kosmaHizi = 3.5f, vrHizi = 1.3f, vrDonusDerecesi = 30f, fareHassasiyeti = 0.12f;
        public float gozYuksekligi = 1.6f, sandalyeGozYuksekligi = 1.2f, govde = 0.15f;
        [HideInInspector] public bool otomatik, cekim;    // otomatik: KatSunum kamerayı kendisi yürütürken; cekim: deneme çekimi, fare kullanıcıda kalır

        Transform kafa, rig; bool vr, kendiRig, baskaHareket, donusBekle, fareSerbest = true; float fareBasla;   // fare, oyuna tıklanınca bakışa bağlanır
        float yaw, pitch; Vector3 sonGecerli; bool sonVar;
        public bool Vr => vr;
        public Transform Rig => rig;
        public bool FareSerbest => !vr && fareSerbest;

        KatHaritasi H => yonetici.Harita;
        Vector3 Yerel(Vector3 w) => yonetici.transform.InverseTransformPoint(w);
        Vector3 Dunya(Vector3 l) => yonetici.transform.TransformPoint(l);

        public void Kur(KatRotaYonetici y)
        {
            yonetici = y; var cam = Camera.main;
            if (cam == null) { var g = new GameObject("Main Camera"); g.tag = "MainCamera"; cam = g.AddComponent<Camera>(); g.AddComponent<AudioListener>(); cam.nearClipPlane = 0.05f; Debug.Log("KatRota: sahnede kamera yoktu, eklendi"); }
            kafa = cam.transform; vr = Girdi.VrAcik;
            if (vr) VrKur(); else MasaustuKur();
        }

        void MasaustuKur()
        {
            rig = kafa;
            foreach (var m in kafa.GetComponents<MonoBehaviour>())   // aynı kamerayı iki betik sürmesin
            {
                if (m == null || !m.enabled) continue; string ad = m.GetType().Name;
                if (ad.Contains("Yuruyus") || ad.Contains("SerbestKamera") || ad.Contains("FreeFly") || ad.Contains("FPSKontrol") || ad.Contains("FlyCam")) { m.enabled = false; Debug.Log("KatRota: kameradaki " + ad + " bu oyun süresince kapatıldı"); }
            }
            var e = kafa.eulerAngles; yaw = e.y; pitch = 5f;
            if (!Basla()) Isinlan(Yerel(kafa.position), Quaternion.Euler(0, yaw, 0) * Vector3.forward);
        }

        bool Basla()
        {
            var h = string.IsNullOrEmpty(yonetici.baslangic) ? null : yonetici.HedefBul(yonetici.baslangic); if (h == null) return false;
            var l = KatRotaYonetici.Noktalar(h.yedek != null && h.yedek.Length > 1 ? h.yedek : h.noktalar); Isinlan(new Vector3(l[0].x, 0, l[0].z), Vector3.forward); return true;
        }

        void VrKur()
        {
            for (Transform t = kafa.parent; t != null && rig == null; t = t.parent)
                foreach (var m in t.GetComponents<MonoBehaviour>()) if (m != null && m.GetType().Name == "XROrigin") { rig = t; break; }
            if (rig == null && kafa.parent != null) rig = kafa.root;
            if (rig == null)
            {
                rig = new GameObject("KatRota VR").transform; var p = Yerel(kafa.position); p.y = 0; rig.position = Dunya(p);
                kafa.SetParent(rig, false); kafa.localPosition = new Vector3(0, 1.6f, 0); kendiRig = true; var kc = kafa.GetComponent<Camera>(); if (kc != null) kc.nearClipPlane = Mathf.Min(kc.nearClipPlane, 0.08f);
                var l = new System.Collections.Generic.List<XRInputSubsystem>(); SubsystemManager.GetSubsystems(l);
                foreach (var s in l) s.TrySetTrackingOriginMode(TrackingOriginModeFlags.Floor);
                Application.onBeforeRender += KafaGuncelle;
                Debug.Log("KatRota: sahnede XR Origin yok, kendi VR kamerası kuruldu");
            }
            else foreach (var m in rig.GetComponentsInChildren<MonoBehaviour>(false))
                    if (m != null && m.isActiveAndEnabled && (m.GetType().Name.Contains("MoveProvider") || m.GetType().Name.Contains("VrYuruyus"))) { baskaHareket = true; break; }
            if (!kendiRig || !Basla()) Isinlan(Yerel(kafa.position), kafa.forward);
            Debug.Log("KatRota: VR (" + XRSettings.loadedDeviceName + "), hareket: " + (baskaHareket ? "XR Origin'in kendisi" : "KatRota sol çubuk"));
        }

        void OnDestroy() { if (kendiRig) Application.onBeforeRender -= KafaGuncelle; if (!vr) { Cursor.lockState = CursorLockMode.None; Cursor.visible = true; } }
        void KafaGuncelle() { Vector3 p; Quaternion q; if (kafa != null && Girdi.KafaPozu(out p, out q)) { kafa.localPosition = p; kafa.localRotation = q; } }

        bool Bos(float x, float z)
        {
            float r = govde, k = r * 0.7f;
            return H.Yurunebilir(x, z) && H.Yurunebilir(x + r, z) && H.Yurunebilir(x - r, z) && H.Yurunebilir(x, z + r) && H.Yurunebilir(x, z - r)
                && H.Yurunebilir(x + k, z + k) && H.Yurunebilir(x - k, z + k) && H.Yurunebilir(x + k, z - k) && H.Yurunebilir(x - k, z - k);
        }

        Vector3 EnYakinBos(Vector3 p)
        {
            if (Bos(p.x, p.z)) return p;
            for (float r = 0.1f; r < 25f; r += 0.1f)
                for (int a = 0; a < 24; a++) { float t = a * Mathf.PI / 12f, x = p.x + r * Mathf.Cos(t), z = p.z + r * Mathf.Sin(t); if (Bos(x, z)) return new Vector3(x, 0, z); }
            return new Vector3(-17.8f, 0, 0);   // halkanın doğu kolu
        }

        // Platformların üstü 45 cm yüksektir
        float ZeminY(Vector3 p) { byte t = H.TurAt(new Nokta(p.x, p.z)); return t == Tur.Platform ? 0.45f : t == Tur.Basamak ? 0.22f : 0f; }
        float Goz => yonetici.profil == Profil.TekerlekliSandalye ? sandalyeGozYuksekligi : gozYuksekligi;

        /// <summary>Oyuncuyu haritadaki bir noktaya (yerel x-z) taşır ve verilen yöne çevirir.</summary>
        public void Isinlan(Vector3 p, Vector3 bakis)
        {
            p = EnYakinBos(p); p.y = ZeminY(p); bakis.y = 0; if (sonVar && Vector3.Distance(new Vector3(p.x, 0, p.z), new Vector3(sonGecerli.x, 0, sonGecerli.z)) > 3f) yonetici.IsinPerdesi();
            if (vr)
            {
                if (bakis.sqrMagnitude > 1e-4f) { var f = kafa.forward; f.y = 0; if (f.sqrMagnitude > 1e-4f) rig.RotateAround(kafa.position, Vector3.up, Vector3.SignedAngle(f, bakis, Vector3.up)); }
                var h = kafa.position; var w = Dunya(p); Tasi(new Vector3(w.x - h.x, 0, w.z - h.z)); var rp = rig.position; rig.position = new Vector3(rp.x, w.y, rp.z);
            }
            else
            {
                pitch = 5f; if (bakis.sqrMagnitude > 1e-4f) yaw = Quaternion.LookRotation(bakis).eulerAngles.y;
                kafa.position = Dunya(new Vector3(p.x, p.y + Goz, p.z)); kafa.rotation = Quaternion.Euler(pitch, yaw, 0);
            }
            sonGecerli = p; sonVar = true;
        }

        /// <summary>Masaüstünde bakış yönünü ayarlar (derece; pitch artı = aşağı)</summary>
        public void Bak(float y, float p) { if (vr) return; yaw = y; pitch = p; kafa.rotation = Quaternion.Euler(p, y, 0); }

        /// <summary>VR'da oyun alanını rota boyunca kaydırır (yerel x-z); bakış yönüne dokunmaz</summary>
        public void VrKaydir(Vector3 d) { if (vr) { d.y = 0; Tasi(yonetici.transform.TransformDirection(d)); } }
        /// <summary>VR'da oyun alanını başın çevresinde çevirir (derece). Yalnız ekran kararmışken ya da kademeli dönüşte kullanılır.</summary>
        public void VrDon(float derece) { if (vr) rig.RotateAround(kafa.position, Vector3.up, derece); }
        public void VrYonel(Vector3 yerelYon) { if (!vr) return; var d = yonetici.transform.TransformDirection(yerelYon); d.y = 0; var f = kafa.forward; f.y = 0; if (d.sqrMagnitude > 1e-4f && f.sqrMagnitude > 1e-4f) VrDon(Vector3.SignedAngle(f, d, Vector3.up)); }
        public bool KendiRig => kendiRig;

        // Zemin düzeyi: gözlük sonradan takılırsa ya da çalışma zamanı "Floor" kipini vermezse kamera yerde kalmasın
        float zeminSaati, alcakSure, yukseklikEk;
        void ZeminDenetle()
        {
            if (Girdi.taklit) return; float ky = kafa.localPosition.y; alcakSure = ky < 0.45f && kafa.localPosition.sqrMagnitude > 1e-8f ? alcakSure + Time.deltaTime : 0;
            if (Time.time > zeminSaati)
            {
                zeminSaati = Time.time + 1f; var l = new System.Collections.Generic.List<XRInputSubsystem>(); SubsystemManager.GetSubsystems(l);
                foreach (var s in l) if (s.running && s.GetTrackingOriginMode() != TrackingOriginModeFlags.Floor) s.TrySetTrackingOriginMode(TrackingOriginModeFlags.Floor);
            }
            if (yukseklikEk == 0 && alcakSure > 4f) { yukseklikEk = 1.45f - ky; Debug.LogWarning("KatRota: gözlük zemin yüksekliğini vermiyor, kamera " + yukseklikEk.ToString("0.00") + " m yükseltildi"); }
            else if (yukseklikEk != 0 && ky > 0.9f) { yukseklikEk = 0; Debug.Log("KatRota: zemin yüksekliği geldi"); }
        }

        void Tasi(Vector3 d)
        {
            var cc = rig.GetComponent<CharacterController>(); bool acik = cc != null && cc.enabled; if (acik) cc.enabled = false;
            rig.position += d; if (acik) cc.enabled = true;
        }

        // p'den d kadar ilerle; engel varsa kenarından kay, kapı gibi dar yerde kendini ortala
        Vector3 Kay(Vector3 p, Vector3 d)
        {
            if (Bos(p.x + d.x, p.z + d.z)) return p + d;
            float u = d.magnitude; if (u < 1e-5f) return p;
            Vector3 yon = d / u, dik = new Vector3(-yon.z, 0, yon.x);
            for (float k = 0.03f; k <= 0.42f; k += 0.03f)
                for (int s = -1; s <= 1; s += 2) { var c = p + d + dik * (k * s); if (Bos(c.x, c.z)) return Vector3.MoveTowards(p, c, u * 1.2f); }
            if (Bos(p.x + d.x, p.z)) return new Vector3(p.x + d.x, p.y, p.z);
            if (Bos(p.x, p.z + d.z)) return new Vector3(p.x, p.y, p.z + d.z);
            return p;
        }

        void Update()
        {
            if (yonetici == null || H == null || kafa == null) return;
            if (vr) VrAdim(); else MasaustuAdim();
        }

        void MasaustuAdim()
        {
            if (Girdi.Basildi(KeyCode.Escape)) fareSerbest = true;
            if (Girdi.SolTik()) fareSerbest = false;
            var istenen = fareSerbest || cekim ? CursorLockMode.None : CursorLockMode.Locked;
            if (Cursor.lockState != istenen) { fareBasla = Time.time + 0.2f; Cursor.lockState = istenen; Cursor.visible = fareSerbest || cekim; }
            if (otomatik) { var e = kafa.eulerAngles; yaw = e.y; pitch = e.x > 180f ? e.x - 360f : e.x; sonGecerli = Yerel(kafa.position); return; }
            if (!fareSerbest && Time.time > fareBasla) { var f = Girdi.Fare(); yaw += f.x * fareHassasiyeti; pitch = Mathf.Clamp(pitch - f.y * fareHassasiyeti, -80f, 80f); }
            Vector3 ileri = Quaternion.Euler(0, yaw, 0) * Vector3.forward, sag = Quaternion.Euler(0, yaw, 0) * Vector3.right, y = Vector3.zero;
            if (Girdi.Tutuluyor(KeyCode.W) || Girdi.Tutuluyor(KeyCode.UpArrow)) y += ileri;
            if (Girdi.Tutuluyor(KeyCode.S) || Girdi.Tutuluyor(KeyCode.DownArrow)) y -= ileri;
            if (Girdi.Tutuluyor(KeyCode.D)) y += sag;
            if (Girdi.Tutuluyor(KeyCode.A)) y -= sag;
            var p = Yerel(kafa.position); float goz = p.y;
            if (y.sqrMagnitude > 0) p = Kay(p, y.normalized * ((Girdi.Tutuluyor(KeyCode.LeftShift) ? kosmaHizi : yurumeHizi) * Mathf.Min(0.05f, Time.deltaTime)));
            p.y = Mathf.Lerp(goz, ZeminY(p) + Goz, 1f - Mathf.Exp(-10f * Time.deltaTime));
            kafa.position = Dunya(p); kafa.rotation = Quaternion.Euler(pitch, yaw, 0); sonGecerli = p; sonVar = true;
        }

        void VrAdim()
        {
            if (kendiRig) { KafaGuncelle(); ZeminDenetle(); }
            if (!baskaHareket)
            {
                var m = Girdi.Cubuk(XRNode.LeftHand); var t = Girdi.Cubuk(XRNode.RightHand);
                if (m.magnitude > 0.15f)
                {
                    var f = kafa.forward; f.y = 0; f.Normalize(); var s = new Vector3(f.z, 0, -f.x);
                    var d = (f * m.y + s * m.x) * (vrHizi * Mathf.Min(0.05f, Time.deltaTime)); var p = Yerel(kafa.position); var q = Kay(p, d); Tasi(new Vector3(q.x - p.x, 0, q.z - p.z));
                }
                if (Mathf.Abs(t.x) > 0.7f) { if (!donusBekle) { rig.RotateAround(kafa.position, Vector3.up, vrDonusDerecesi * Mathf.Sign(t.x)); donusBekle = true; } }
                else if (Mathf.Abs(t.x) < 0.3f) donusBekle = false;
            }
        }

        // Başka bir hareket betiği duvarın içine soktuysa son geçerli yere döndür (eşyanın üstüne eğilmek serbest)
        void LateUpdate()
        {
            if (!vr || H == null || kafa == null) return;
            var p = Yerel(kafa.position); byte t = H.TurAt(new Nokta(p.x, p.z));
            if (t != Tur.Kapali) { sonGecerli = p; sonVar = true; }
            else if (sonVar) { var h = Kay(new Vector3(sonGecerli.x, 0, sonGecerli.z), new Vector3(p.x - sonGecerli.x, 0, p.z - sonGecerli.z) * 0.5f); Tasi(new Vector3(h.x - p.x, 0, h.z - p.z)); }
            float zy = Dunya(new Vector3(0, ZeminY(Yerel(kafa.position)), 0)).y + yukseklikEk, ry = rig.position.y;
            if (kendiRig || ry < zy - 0.4f) rig.position = new Vector3(rig.position.x, Mathf.Lerp(ry, zy, kendiRig ? 1f - Mathf.Exp(-10f * Time.deltaTime) : 1f), rig.position.z);
        }
    }
}
