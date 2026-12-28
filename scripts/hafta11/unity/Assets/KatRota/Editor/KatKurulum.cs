// Menü: KatRota > Sahneye kur / Denetle. Sahneye VRKat (yoksa) ve KatRota nesnesini ekler, eksik dosya ve ayarları söyler.
// "Model dosyalarını al" İndirilenler'deki kat.ply ve kat_bolgeler.bin'i projeye kopyalar. "Proje ayarlarını yap" yalnız bu projenin
// D3D12, renderer feature ve render ölçeği ayarını değiştirir. Hiçbir menü var olan nesneyi ya da dosyayı silmez.
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace KatRota
{
    public static class KatKurulum
    {
        static Type Bul(string ad) { foreach (var a in AppDomain.CurrentDomain.GetAssemblies()) { var t = a.GetType(ad); if (t != null) return t; } return null; }
        static UnityEngine.Object Sahnede(Type t) { if (t == null) return null; foreach (var o in Resources.FindObjectsOfTypeAll(t)) { var c = o as Component; if (c != null && c.gameObject.scene.IsValid()) return o; } return null; }

        [MenuItem("KatRota/Sahneye kur")]
        public static void Kur()
        {
            var not = new List<string>(); var vk = Bul("VRKat");
            if (vk == null) not.Add("VRKat.cs projede yok. Drive'daki vr_paketi klasöründen Assets içine kopyala, sonra bu menüyü yeniden çalıştır.");
            else if (Sahnede(vk) == null) { var g = new GameObject("Kat (VRKat)"); g.AddComponent(vk); Undo.RegisterCreatedObjectUndo(g, "KatRota"); not.Add("VRKat nesnesi eklendi."); }
            if (Sahnede(typeof(KatRotaYonetici)) == null) { var g = new GameObject("KatRota"); g.AddComponent<KatRotaYonetici>(); Undo.RegisterCreatedObjectUndo(g, "KatRota"); not.Add("KatRota nesnesi eklendi."); } else not.Add("KatRota zaten sahnede.");
            EditorSceneManager.MarkSceneDirty(EditorSceneManager.GetActiveScene());
            not.AddRange(Eksikler()); Goster("KatRota kurulumu", not);
        }

        [MenuItem("KatRota/Denetle")]
        public static void Denetle() { var l = Eksikler(); if (l.Count == 0) l.Add("Her şey yerinde. Play'e bas, 5'e bas: asansör önünden Derslik 4 rotası."); Goster("KatRota denetimi", l); }

        static List<string> Eksikler()
        {
            var l = new List<string>(); string s = Path.Combine(Application.streamingAssetsPath, "vr");
            foreach (var d in new[] { "kat.ply:856230503", "kat_bolgeler.bin:93879841", "kat_serbest.bin:301895" })
            {
                var p = d.Split(':'); var f = new FileInfo(Path.Combine(s, p[0]));
                if (!f.Exists) l.Add("EKSİK: Assets/StreamingAssets/vr/" + p[0]); else if (f.Length != long.Parse(p[1])) l.Add($"DİKKAT: {p[0]} boyutu {f.Length} bayt, beklenen {p[1]}. Yarım inmiş ya da yeni sürüm olabilir.");
            }
            if (Resources.Load<TextAsset>("kat_rota") == null) l.Add("EKSİK: KatRota/Resources/kat_rota.bytes");
            var gs = Bul("GaussianSplatting.Runtime.GaussianSplatRenderer");
            if (gs == null) l.Add("EKSİK: Gaussian Splatting eklentisi. vr_paketi/Packages içindeki klasörü projenin Packages klasörüne kopyala.");
            else if (gs.GetMethod("SetVisibleSplats") == null) l.Add("YANLIŞ EKLENTİ: yamasız sürüm yüklü. Package Manager'dan kaldır, vr_paketi/Packages içindeki yamalı sürümü koy.");
            var eski = Bul("ErisimRota.SunumModu"); var eo = eski == null ? null : Sahnede(eski) as Behaviour;
            if (eo != null && eo.enabled && eo.gameObject.activeInHierarchy) l.Add("ESKİ SUNUM AÇIK: '" + eo.gameObject.name + "' nesnesindeki SunumModu aynı tuşları kullanıyor. Hierarchy'de o nesnenin kutucuğunu kaldır (silme).");
            var api = PlayerSettings.GetGraphicsAPIs(BuildTarget.StandaloneWindows64); if (api.Length == 0 || api[0] != UnityEngine.Rendering.GraphicsDeviceType.Direct3D12) l.Add("AYAR: Project Settings > Player > Other Settings > Graphics APIs listesinde Direct3D12 en üstte olmalı.");
            bool ozellik = false; foreach (var g in AssetDatabase.FindAssets("t:ScriptableObject")) { var yol = AssetDatabase.GUIDToAssetPath(g); if (!yol.EndsWith(".asset") || !yol.StartsWith("Assets")) continue; foreach (var o in AssetDatabase.LoadAllAssetsAtPath(yol)) if (o != null && o.GetType().Name == "GaussianSplatURPFeature") ozellik = true; if (ozellik) break; }
            if (!ozellik) l.Add("AYAR: URP Renderer dosyasına (Assets/Settings içindeki ..._Renderer) Add Renderer Feature > Gaussian Splat URP Feature ekle.");
            return l;
        }

        static readonly string[] Buyukler = { "kat.ply:856230503", "kat_bolgeler.bin:93879841" };

        [MenuItem("KatRota/Model dosyalarını al (İndirilenler)")]
        public static void DosyaAl()
        {
            string hedef = Path.Combine(Application.streamingAssetsPath, "vr"), kaynak = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads"); var l = new List<string>(); Directory.CreateDirectory(hedef);
            foreach (var d in Buyukler)
            {
                var p = d.Split(':'); long boy = long.Parse(p[1]); var h = new FileInfo(Path.Combine(hedef, p[0])); if (h.Exists && h.Length == boy) { l.Add(p[0] + " zaten yerinde."); continue; }
                string ad = Path.GetFileNameWithoutExtension(p[0]), uz = Path.GetExtension(p[0]), bulunan = null;
                if (Directory.Exists(kaynak)) foreach (var f in Directory.GetFiles(kaynak, ad + "*" + uz)) if (new FileInfo(f).Length == boy) bulunan = f;
                if (bulunan == null) { l.Add("BULUNAMADI: İndirilenler'de " + p[0] + " yok ya da yarım inmiş."); continue; }
                EditorUtility.DisplayProgressBar("KatRota", p[0] + " kopyalanıyor", 0.5f); try { File.Copy(bulunan, h.FullName, true); l.Add(p[0] + " kopyalandı."); } finally { EditorUtility.ClearProgressBar(); }
            }
            AssetDatabase.Refresh(); Goster("Model dosyaları", l);
        }

        [MenuItem("KatRota/Proje ayarlarını yap (D3D12, URP)")]
        public static void Ayarla()
        {
            var l = new List<string>(); var api = PlayerSettings.GetGraphicsAPIs(BuildTarget.StandaloneWindows64);
            if (api.Length == 0 || api[0] != UnityEngine.Rendering.GraphicsDeviceType.Direct3D12) { PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false); PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64, new[] { UnityEngine.Rendering.GraphicsDeviceType.Direct3D12 }); l.Add("Grafik API Direct3D12 yapıldı. Unity'yi kapatıp yeniden aç."); } else l.Add("Direct3D12 zaten seçili.");
            var rp = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline; var tip = Bul("GaussianSplatting.Runtime.GaussianSplatURPFeature");
            if (rp == null) l.Add("URP bulunamadı: proje Universal 3D şablonuyla açılmalı.");
            else if (tip == null) l.Add("Gaussian Splatting eklentisi yüklü değil.");
            else
            {
                var so = new SerializedObject(rp); var olcek = so.FindProperty("m_RenderScale"); if (olcek != null) { olcek.floatValue = 0.85f; so.ApplyModifiedPropertiesWithoutUndo(); EditorUtility.SetDirty(rp); l.Add("Render ölçeği 0,85 (" + rp.name + ")."); }
                var liste = so.FindProperty("m_RendererDataList"); var rd = liste != null && liste.arraySize > 0 ? liste.GetArrayElementAtIndex(0).objectReferenceValue : null;
                if (rd == null) l.Add("Renderer dosyası bulunamadı.");
                else
                {
                    var rs = new SerializedObject(rd); var oz = rs.FindProperty("m_RendererFeatures"); var harita = rs.FindProperty("m_RendererFeatureMap"); bool var_ = false;
                    for (int i = 0; i < oz.arraySize; i++) { var o = oz.GetArrayElementAtIndex(i).objectReferenceValue; if (o != null && o.GetType() == tip) var_ = true; }
                    if (var_) l.Add("Gaussian Splat özelliği zaten ekli.");
                    else
                    {
                        var f = ScriptableObject.CreateInstance(tip); f.name = "GaussianSplatURPFeature"; AssetDatabase.AddObjectToAsset(f, rd); string guid; long kimlik; AssetDatabase.TryGetGUIDAndLocalFileIdentifier(f, out guid, out kimlik);
                        oz.arraySize++; oz.GetArrayElementAtIndex(oz.arraySize - 1).objectReferenceValue = f; harita.arraySize++; harita.GetArrayElementAtIndex(harita.arraySize - 1).longValue = kimlik;
                        rs.ApplyModifiedPropertiesWithoutUndo(); EditorUtility.SetDirty(rd); l.Add("Gaussian Splat özelliği eklendi (" + rd.name + ").");
                    }
                }
            }
            if (!PlayerSettings.runInBackground) { PlayerSettings.runInBackground = true; l.Add("Pencere arkadayken de çalışma açıldı."); }
            AssetDatabase.SaveAssets(); Goster("Proje ayarları", l);
        }

        [MenuItem("KatRota/Kendini sına")]
        public static void Sina()
        {
            var a = Resources.Load<TextAsset>("kat_rota"); var b = Resources.Load<TextAsset>("kat_rota_bilgi"); if (a == null || b == null) { Goster("KatRota sınaması", new List<string> { "Resources/kat_rota.bytes ya da kat_rota_bilgi.json bulunamadı." }); return; }
            var h = KatHaritasi.Oku(a.bytes); h.bilgi = JsonUtility.FromJson<KatBilgisi>(b.text); var l = new List<string>(); bool iyi = true;
            Func<string, Hedef> H = id => { foreach (var x in h.bilgi.hedefler) if (x.id == id) return x; return null; };
            foreach (var t in new[] { new { b = "ASANSOR", h = "D4", p = Profil.TekerlekliSandalye, m = 34.35f }, new { b = "ASANSOR", h = "D1", p = Profil.Yuruyen, m = 72.78f }, new { b = "D1", h = "UST_KAT", p = Profil.Yuruyen, m = 44.57f }, new { b = "D1", h = "UST_KAT", p = Profil.TekerlekliSandalye, m = 74.69f }, new { b = "ASANSOR", h = "WC", p = Profil.TekerlekliSandalye, m = 32.27f } })
            {
                var r = h.RotaBul(KatRotaYonetici.Noktalar(H(t.b).noktalar)[0], KatRotaYonetici.HedefNoktalari(H(t.h), t.p), Kural.Olustur(t.p, false)); bool ok = r.bulundu && Math.Abs(r.maliyet - t.m) < 0.005f * t.m; iyi &= ok;
                l.Add($"{(ok ? "tamam" : "FARKLI")}: {H(t.b).ad} - {H(t.h).ad}, {KatRotaYonetici.ProfilAdi(t.p)}: {r.uzunlukM:0.0} m, maliyet {r.maliyet:0.00} (beklenen {t.m:0.00}), {r.sureMs:0} ms");
            }
            l.Insert(0, iyi ? "Rota motoru doğru çalışıyor." : "Sonuçlar beklenenden farklı: harita dosyası değişmiş olabilir."); Goster("KatRota sınaması", l);
        }

        [MenuItem("KatRota/VR'ı gözlüksüz dene")]
        public static void Taklit() { if (EditorApplication.isPlaying) { Debug.Log("KatRota: önce Play'i durdur"); return; } SessionState.SetBool("KatRota.taklit", true); EditorApplication.EnterPlaymode(); }

        [MenuItem("KatRota/VR paketini kur (OpenXR)")]
        public static void VrPaketi() { UnityEditor.PackageManager.Client.AddAndRemove(new[] { "com.unity.xr.management", "com.unity.xr.openxr" }, null); Debug.Log("KatRota: OpenXR paketi isteniyor, Unity birazdan yeniden derler. Sonra Project Settings > XR Plug-in Management > OpenXR kutusunu işaretle."); }

        [MenuItem("KatRota/Deneme fotoğraflarını çek")]
        public static void Cek()
        {
            PlayerSettings.runInBackground = true; SessionState.SetBool("KatRota.cekim", true);   // pencere arkadayken de çalışsın
            if (!EditorApplication.isPlaying) { SessionState.SetBool("KatRota.cekimCik", true); EditorApplication.EnterPlaymode(); }
        }

        static void Goster(string b, List<string> l) { string m = string.Join("\n\n", l.ToArray()); try { File.WriteAllText("KatRota_rapor.txt", b + "\n" + m); } catch (Exception) { } Debug.Log("[KatRota] " + b + "\n" + m); if (!Application.isBatchMode) EditorUtility.DisplayDialog(b, m, "Tamam"); }
    }
}
