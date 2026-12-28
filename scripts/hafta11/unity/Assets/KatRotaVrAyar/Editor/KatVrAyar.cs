// KatRota > VR aç / VR kapat. Yalnız Windows (PC, Quest Link) hedefinin OpenXR ayarını değiştirir.
// OpenXR paketi yüklü değilse bu dosya derlenmez; önce "KatRota > VR paketini kur (OpenXR)".
using System.IO;
using UnityEditor;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEditor.XR.OpenXR.Features;
using UnityEngine;
using UnityEngine.XR.Management;
using UnityEngine.XR.OpenXR;
using UnityEngine.XR.OpenXR.Features.Interactions;

namespace KatRota
{
    public static class KatVrAyar
    {
        const BuildTargetGroup PC = BuildTargetGroup.Standalone;

        static XRGeneralSettings Ayar()
        {
            XRGeneralSettingsPerBuildTarget s; EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out s);
            if (s == null)
            {
                Directory.CreateDirectory("Assets/XR"); s = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
                AssetDatabase.CreateAsset(s, "Assets/XR/XRGeneralSettingsPerBuildTarget.asset"); EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, s, true);
            }
            if (!s.HasSettingsForBuildTarget(PC)) s.CreateDefaultSettingsForBuildTarget(PC);
            if (!s.HasManagerSettingsForBuildTarget(PC)) s.CreateDefaultManagerSettingsForBuildTarget(PC);
            EditorUtility.SetDirty(s); return s.SettingsForBuildTarget(PC);
        }

        [MenuItem("KatRota/VR aç (gözlük takılıyken)")]
        public static void Ac()
        {
            var g = Ayar(); bool yuk = XRPackageMetadataStore.AssignLoader(g.Manager, typeof(OpenXRLoader).FullName, PC); g.InitManagerOnStart = true; EditorUtility.SetDirty(g); EditorUtility.SetDirty(g.Manager);
            FeatureHelpers.RefreshFeatures(PC); var o = OpenXRSettings.GetSettingsForBuildTargetGroup(PC); bool kumanda = false;
            if (o != null) { o.renderMode = OpenXRSettings.RenderMode.MultiPass; foreach (var f in o.GetFeatures()) if (f is OculusTouchControllerProfile) { f.enabled = true; kumanda = true; EditorUtility.SetDirty(f); } EditorUtility.SetDirty(o); }
            AssetDatabase.SaveAssets(); Yaz("VR açık. OpenXR yükleyicisi: " + (yuk ? "tamam" : "EKLENEMEDİ") + ", Multi-pass: " + (o != null && o.renderMode == OpenXRSettings.RenderMode.MultiPass ? "tamam" : "YOK") + ", Quest kumandası: " + (kumanda ? "tamam" : "YOK") + ". Quest Link bağlıyken Play'e bas.");
        }

        [MenuItem("KatRota/VR kapat (masaüstü sunum)")]
        public static void Kapat() { var g = Ayar(); g.InitManagerOnStart = false; EditorUtility.SetDirty(g); AssetDatabase.SaveAssets(); Yaz("VR kapalı. Play'e basınca masaüstü sürümü açılır."); }

        static void Yaz(string s) { Debug.Log("[KatRota] " + s); File.WriteAllText("KatRota_vr.txt", s); }
    }
}
