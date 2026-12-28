// Bütün kat: tek modelden yalnız bulunulan bölgeden görülebilen noktaları çizer (yamalı eklenti gerekir).
// StreamingAssets/vr/kat.ply (bütün bölgelerin noktaları) + kat_bolgeler.bin (bölge kutuları ve önem sırasıyla nokta listeleri).
// Kurulum: (0,0,0) konumundaki boş bir nesneye ekle. Bölge değişince yalnız liste değişir; dosya yüklenmez, takılma olmaz.
using System;using System.Collections.Generic;using System.IO;using System.Threading.Tasks;
using GaussianSplatting.Runtime;using UnityEngine;

public class VRKat : MonoBehaviour
{
    public class Bolge
    {
        public string ad; public Vector4 kutu; public int adet; public long yer;   // kutu: x0,x1,z0,z1
        public GraphicsBuffer liste; public int cizilen; internal Task<uint[]> is_;
        public float Uzaklik(Vector3 p)
        {
            float dx = Mathf.Max(0f, Mathf.Max(kutu.x - p.x, p.x - kutu.y)), dz = Mathf.Max(0f, Mathf.Max(kutu.z - p.z, p.z - kutu.w));
            return Mathf.Sqrt(dx * dx + dz * dz);
        }
    }
    [Tooltip("Boşsa Camera.main (VR'da gözlük kamerası)")] public Transform kafa;
    public string model = "vr/kat.ply", bolgeDosyasi = "vr/kat_bolgeler.bin";
    [Tooltip("Aynı anda çizilen en çok nokta. FPS düşükse azalt (600000, 450000).")] public int noktaSiniri = 800000;
    [Tooltip("Saniyede bir FPS'i Console'a yazar")] public bool fpsYaz = true;

    public readonly List<Bolge> bolgeler = new List<Bolge>();
    public Bolge Etkin { get; private set; }
    public GaussianSplatRenderer cizici { get; private set; }
    public bool Hazir => cizici != null && cizici.HasValidRenderSetup && Etkin != null && Etkin.liste != null;
    string yol; float sure, enKotu; int kare;
    byte[] serbest; int gen, yuk; float sx, sz, hucre;   // kat_serbest.bin: 20 cm'lik yürünebilir alan haritası (isteğe bağlı)

    /// <summary>Bu noktaya yürünebilir mi? (y önemsiz; harita dosyası yoksa her yer yürünebilir sayılır)</summary>
    public bool Yurunebilir(Vector3 p)
    {
        if (serbest == null) return true;
        int j = Mathf.FloorToInt((p.x - sx) / hucre), i = Mathf.FloorToInt((p.z - sz) / hucre);
        return i >= 0 && j >= 0 && i < yuk && j < gen && serbest[i * gen + j] != 0;
    }

    void Awake()
    {
        yol = Path.Combine(Application.streamingAssetsPath, bolgeDosyasi);
        using (var r = new BinaryReader(File.OpenRead(yol)))
        {
            if (r.ReadInt32() != 0x4B415431) throw new InvalidDataException("kat_bolgeler.bin tanınmadı");
            int n = r.ReadInt32();
            for (int i = 0; i < n; i++)
                bolgeler.Add(new Bolge { ad = System.Text.Encoding.UTF8.GetString(r.ReadBytes(r.ReadInt32())), kutu = new Vector4(r.ReadSingle(), r.ReadSingle(), r.ReadSingle(), r.ReadSingle()), adet = r.ReadInt32(), yer = r.ReadInt64() });
        }
        string h = Path.Combine(Application.streamingAssetsPath, "vr/kat_serbest.bin");
        if (File.Exists(h)) using (var r = new BinaryReader(File.OpenRead(h))) { gen = r.ReadInt32(); yuk = r.ReadInt32(); sx = r.ReadSingle(); sz = r.ReadSingle(); hucre = r.ReadSingle(); serbest = r.ReadBytes(gen * yuk); }
        var g = new GameObject("Kat modeli"); g.SetActive(false); g.transform.SetParent(transform, false);
        cizici = g.AddComponent<GaussianSplatRenderer>(); cizici.m_SourcePath = model; cizici.m_Hidden = true; g.SetActive(true);
        SinirDegistir(noktaSiniri);
    }

    // Listenin başı en önemli noktalardır; ilk N tanesi alınır, bellekte sıralı okunsun diye dizine göre dizilir.
    public void SinirDegistir(int sinir)
    {
        noktaSiniri = sinir;
        foreach (var b in bolgeler)
        {
            int n = Math.Min(sinir, b.adet); long y = b.yer; string d = yol;
            b.is_ = Task.Run(() =>
            {
                var ham = new byte[n * 4];
                using (var f = new FileStream(d, FileMode.Open, FileAccess.Read, FileShare.Read)) { f.Position = y; int k = 0; while (k < ham.Length) { int o = f.Read(ham, k, ham.Length - k); if (o == 0) throw new EndOfStreamException(); k += o; } }
                var l = new uint[n]; Buffer.BlockCopy(ham, 0, l, 0, ham.Length); Array.Sort(l); return l;
            });
        }
    }

    void Al(Bolge b)
    {
        var l = b.is_.Result; b.is_ = null; bool etkin = b == Etkin; var eski = b.liste;
        b.liste = new GraphicsBuffer(GraphicsBuffer.Target.Structured, Math.Max(1, l.Length), 4); b.liste.SetData(l); b.cizilen = l.Length;
        if (etkin) cizici.SetVisibleSplats(b.liste, b.cizilen);
        eski?.Dispose();
    }

    void Update()
    {
        if (kafa == null && Camera.main != null) kafa = Camera.main.transform;
        // karede en çok bir liste belleğe alınır; önce bulunulan bölgeninki
        if (Etkin != null && Etkin.is_ != null && Etkin.is_.IsCompleted) Al(Etkin);
        else foreach (var b in bolgeler) if (b.is_ != null && b.is_.IsCompleted) { Al(b); break; }
        if (kafa != null) Guncelle(transform.InverseTransformPoint(kafa.position));
        if (fpsYaz) FpsSay();
    }

    public void Guncelle(Vector3 p)
    {
        Bolge en = null; float u = float.MaxValue;
        foreach (var b in bolgeler) { float v = b.Uzaklik(p); if (v < u) { u = v; en = b; } }
        if (en == null || en == Etkin) return;
        if (Etkin != null && Etkin.liste != null && u + 0.3f >= Etkin.Uzaklik(p)) return;   // sınırda gidip gelmeyi önle
        if (Etkin != null && en.liste == null) return;                                     // hazır olana kadar eskisi çizilir
        Etkin = en;
        if (en.liste != null) cizici.SetVisibleSplats(en.liste, en.cizilen);
    }

    void LateUpdate() { if (cizici != null) cizici.m_Hidden = !Hazir; }

    void OnDestroy()
    {
        if (cizici != null) cizici.SetVisibleSplats(null, 0);
        foreach (var b in bolgeler) { b.liste?.Dispose(); b.liste = null; }
    }

    void FpsSay()
    {
        float dt = Time.unscaledDeltaTime; sure += dt; kare++; enKotu = Mathf.Max(enKotu, dt);
        if (sure < 1f) return;
        Debug.Log($"[VR] {(Etkin == null ? "-" : Etkin.ad)}: {kare / sure:0} FPS, en kötü kare {enKotu * 1000f:0.0} ms (72 FPS sınırı 13,9 ms)");
        sure = 0f; kare = 0; enKotu = 0f;
    }
}
