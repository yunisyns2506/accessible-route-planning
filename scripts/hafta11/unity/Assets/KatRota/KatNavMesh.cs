// NavMesh karşılaştırması (N): aynı haritadan Unity NavMesh'i kurar, aynı başlangıç-hedef çiftlerinde yolu ve süreyi ölçer.
// Sonuç: Editor'da proje klasöründe Goruntuler/kat_navmesh.csv, derlenmiş oyunda persistentDataPath/kat_navmesh.csv. Seçili hedef varsa NavMesh yolu mavi çizilir.
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.AI;

namespace KatRota
{
    public class KatNavMesh : MonoBehaviour
    {
        KatRotaYonetici y; NavMeshDataInstance ornek; NavMeshData veri; bool calisiyor; double kurmaMs;
        void Awake() { y = GetComponent<KatRotaYonetici>(); }
        void OnDestroy() { if (ornek.valid) ornek.Remove(); }
        void Update() { if (y.Hazir && !calisiyor && Girdi.Basildi(KeyCode.N)) Baslat(); }
        public void Baslat() { if (y.Hazir && !calisiyor) StartCoroutine(Karsilastir()); }

        // Tekerlekli sandalyenin girebildiği hücrelerden dikdörtgenler
        Mesh ZeminMesh()
        {
            var h = y.Harita; var v = new List<Vector3>(); var u = new List<int>();
            for (int i = 0; i < h.yuk; i++)
            {
                int j = 0;
                while (j < h.gen)
                {
                    byte t = h.tur[i * h.gen + j]; if (Tur.Dolu(t) || t == Tur.Platform || t == Tur.Basamak) { j++; continue; }
                    int b = j; while (j < h.gen) { t = h.tur[i * h.gen + j]; if (Tur.Dolu(t) || t == Tur.Platform || t == Tur.Basamak) break; j++; }
                    float x0 = h.x0 + b * h.h, x1 = h.x0 + j * h.h, z0 = h.z0 + i * h.h, z1 = z0 + h.h; int k = v.Count;
                    v.Add(new Vector3(x0, 0, z0)); v.Add(new Vector3(x0, 0, z1)); v.Add(new Vector3(x1, 0, z1)); v.Add(new Vector3(x1, 0, z0)); u.Add(k); u.Add(k + 1); u.Add(k + 2); u.Add(k); u.Add(k + 2); u.Add(k + 3);
                }
            }
            var m = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 }; m.SetVertices(v); m.SetTriangles(u, 0); return m;
        }

        IEnumerator Karsilastir()
        {
            calisiyor = true; y.ekBilgi = "NavMesh kuruluyor..."; yield return null; yield return null;
            var a = NavMesh.GetSettingsByIndex(0); a.agentRadius = 0.32f; a.agentHeight = 1.5f; a.agentClimb = 0.02f; a.agentSlope = 5f; a.overrideVoxelSize = true; a.voxelSize = 0.05f;   // 80 cm kapı bandı kapanmasın
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var k = new List<NavMeshBuildSource> { new NavMeshBuildSource { shape = NavMeshBuildSourceShape.Mesh, sourceObject = ZeminMesh(), transform = y.transform.localToWorldMatrix, area = 0 } };
            veri = NavMeshBuilder.BuildNavMeshData(a, k, new Bounds(new Vector3(-26, 0, 7), new Vector3(120, 4, 120)), Vector3.zero, Quaternion.identity);
            if (ornek.valid) ornek.Remove(); ornek = NavMesh.AddNavMeshData(veri); kurmaMs = sw.Elapsed.TotalMilliseconds; yield return null;
            var f = new NavMeshQueryFilter { agentTypeID = a.agentTypeID, areaMask = NavMesh.AllAreas };
            string yol = Path.Combine(Application.persistentDataPath, "kat_navmesh.csv"); if (Application.isEditor) { string g = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Goruntuler"); Directory.CreateDirectory(g); yol = Path.Combine(g, "kat_navmesh.csv"); } var ci = System.Globalization.CultureInfo.InvariantCulture; int n = 0; float fark = 0; double tn = 0, td = 0;
            using (var w = new StreamWriter(yol, false, new UTF8Encoding(true)))
            {
                w.WriteLine("baslangic;hedef;dijkstra_m;navmesh_m;dijkstra_ms;navmesh_ms;navmesh_durum;dijkstra_ulasti");
                string[] ids = { "ASANSOR", "D1", "D2", "D3", "D4", "KURSU4" };
                foreach (var s in ids) foreach (var h in ids)
                    {
                        if (s == h || s == "KURSU4" || s == "D2") continue; var b = KatRotaYonetici.Noktalar(y.HedefBul(s).noktalar)[0]; var c = KatRotaYonetici.Noktalar(y.HedefBul(h).noktalar);
                        while (y.Hesapliyor) yield return null;
                        var r = y.Harita.RotaBul(b, c, Kural.Olustur(Profil.TekerlekliSandalye, false)); var p = new NavMeshPath(); sw.Reset(); sw.Start(); bool ok = Yol(b, c[0], f, p); sw.Stop(); float u = Uzunluk(p);
                        w.WriteLine(string.Join(";", new[] { s, h, r.uzunlukM.ToString("0.00", ci), ok ? u.ToString("0.00", ci) : "", r.sureMs.ToString("0.00", ci), sw.Elapsed.TotalMilliseconds.ToString("0.00", ci), ok ? p.status.ToString() : "yok", r.bulundu ? "1" : "0" }));
                        if (ok && p.status == NavMeshPathStatus.PathComplete && r.bulundu) { n++; fark += (r.uzunlukM - u) / u; tn += sw.Elapsed.TotalMilliseconds; td += r.sureMs; }
                        yield return null;
                    }
            }
            y.ekBilgi = n == 0 ? "NavMesh yolu bulunamadı" : $"NavMesh: {n} çift, bizim rota %{fark / n * 100:0.0} uzun (duvardan uzak), {tn / n:0.0} ms / {td / n:0.0} ms";
            Debug.Log($"KatRota NavMesh kuruldu ({kurmaMs:0} ms). {y.ekBilgi}. Tablo: {yol}");
            if (y.SeciliHedef != null)
            {
                var p = new NavMeshPath(); var c = KatRotaYonetici.HedefNoktalari(y.SeciliHedef, y.profil); if (Yol(y.Konum(), c[0], f, p) && p.corners.Length > 1) { var l = new List<Vector3>(); foreach (var q in p.corners) l.Add(y.transform.InverseTransformPoint(q)); y.NavCiz(l); }
            }
            calisiyor = false;
        }

        bool Yol(Nokta b, Nokta c, NavMeshQueryFilter f, NavMeshPath p)
        {
            NavMeshHit h1, h2; if (!NavMesh.SamplePosition(y.transform.TransformPoint(new Vector3(b.x, 0, b.z)), out h1, 1.6f, f) || !NavMesh.SamplePosition(y.transform.TransformPoint(new Vector3(c.x, 0, c.z)), out h2, 1.6f, f)) return false;
            return NavMesh.CalculatePath(h1.position, h2.position, f, p);
        }
        static float Uzunluk(NavMeshPath p) { float t = 0; var c = p.corners; for (int i = 1; i < c.Length; i++) t += Vector3.Distance(c[i - 1], c[i]); return t; }
    }
}
