// Klavye, fare ve VR kumandası için tek giriş noktası (yeni ve eski Input System ile çalışır).
using UnityEngine;
using UnityEngine.XR;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace KatRota
{
    public static class Girdi
    {
#if ENABLE_INPUT_SYSTEM
        static Key Cevir(KeyCode k)
        {
            if (k >= KeyCode.A && k <= KeyCode.Z) return Key.A + (k - KeyCode.A);
            if (k >= KeyCode.Alpha1 && k <= KeyCode.Alpha9) return Key.Digit1 + (k - KeyCode.Alpha1);
            switch (k)
            {
                case KeyCode.Alpha0: return Key.Digit0;
                case KeyCode.LeftShift: return Key.LeftShift;
                case KeyCode.Escape: return Key.Escape;
                case KeyCode.UpArrow: return Key.UpArrow;
                case KeyCode.DownArrow: return Key.DownArrow;
                case KeyCode.LeftArrow: return Key.LeftArrow;
                case KeyCode.RightArrow: return Key.RightArrow;
                case KeyCode.Space: return Key.Space;
                case KeyCode.Tab: return Key.Tab;
                default: return Key.None;
            }
        }
        public static bool Basildi(KeyCode k) { var t = Keyboard.current; var c = Cevir(k); return t != null && c != Key.None && t[c].wasPressedThisFrame; }
        public static bool Tutuluyor(KeyCode k) { var t = Keyboard.current; var c = Cevir(k); return t != null && c != Key.None && t[c].isPressed; }
        public static Vector2 Fare() { var m = Mouse.current; return m == null ? Vector2.zero : m.delta.ReadValue(); }
        public static bool SolTik() { var m = Mouse.current; return m != null && m.leftButton.wasPressedThisFrame; }
        static bool SolBasili() { var m = Mouse.current; return m != null && m.leftButton.isPressed; }
        static bool SagBasili() { var m = Mouse.current; return m != null && m.rightButton.isPressed; }
        static Vector2 FareYeri() { var m = Mouse.current; return m == null ? new Vector2(Screen.width / 2f, Screen.height / 2f) : m.position.ReadValue(); }
#else
        public static bool Basildi(KeyCode k) => Input.GetKeyDown(k);
        public static bool Tutuluyor(KeyCode k) => Input.GetKey(k);
        public static Vector2 Fare() => new Vector2(Input.GetAxis("Mouse X"), Input.GetAxis("Mouse Y")) * 10f;
        public static bool SolTik() => Input.GetMouseButtonDown(0);
        static bool SolBasili() => Input.GetMouseButton(0);
        static bool SagBasili() => Input.GetMouseButton(1);
        static Vector2 FareYeri() => new Vector2(Input.mousePosition.x, Input.mousePosition.y);
#endif
        // ---------------- VR ----------------
        // taklit: gözlük olmadan VR denemesi (menü: KatRota > VR'ı gözlüksüz dene). Fare = sağ el, sol tık = tetik, sağ tık basılı = başı çevir,
        // WASD = sol çubuk, Q/E = sağ çubuk, 1/2/3/4 = A/B/X/Y
        public static bool taklit;
        static float tYaw, tPitch = 4f;
        public static bool VrAcik => taklit || XRSettings.isDeviceActive;
        public static Vector2 Cubuk(XRNode n)
        {
            Vector2 v = Vector2.zero;
            if (taklit)
            {
                if (n == XRNode.LeftHand) { if (Tutuluyor(KeyCode.W)) v.y += 1; if (Tutuluyor(KeyCode.S)) v.y -= 1; if (Tutuluyor(KeyCode.D)) v.x += 1; if (Tutuluyor(KeyCode.A)) v.x -= 1; }
                else { if (Tutuluyor(KeyCode.E)) v.x += 1; if (Tutuluyor(KeyCode.Q)) v.x -= 1; }
                return v;
            }
            var d = InputDevices.GetDeviceAtXRNode(n); if (d.isValid) d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.primary2DAxis, out v); return v; }
        static bool Dugme(XRNode n, InputFeatureUsage<bool> u) { bool b = false; var d = InputDevices.GetDeviceAtXRNode(n); return d.isValid && d.TryGetFeatureValue(u, out b) && b; }
        // sıra: A, B, X, Y, sağ tetik, sol tetik, sağ kavrama, sol kavrama
        static readonly bool[] onceki = new bool[8], simdi = new bool[8];
        static int kare = -1;
        static void Oku()
        {
            if (kare == Time.frameCount) return; kare = Time.frameCount;
            for (int i = 0; i < 8; i++) onceki[i] = simdi[i];
            if (taklit)
            {
                simdi[0] = Tutuluyor(KeyCode.Alpha1) || Basildi(KeyCode.Alpha1); simdi[1] = Tutuluyor(KeyCode.Alpha2) || Basildi(KeyCode.Alpha2); simdi[2] = Tutuluyor(KeyCode.Alpha3) || Basildi(KeyCode.Alpha3); simdi[3] = Tutuluyor(KeyCode.Alpha4) || Basildi(KeyCode.Alpha4); simdi[4] = SolBasili() || SolTik();
                if (SagBasili()) { var f = Fare(); tYaw += f.x * 0.12f; tPitch = Mathf.Clamp(tPitch - f.y * 0.12f, -70f, 70f); } return;
            }
            simdi[0] = Dugme(XRNode.RightHand, UnityEngine.XR.CommonUsages.primaryButton); simdi[1] = Dugme(XRNode.RightHand, UnityEngine.XR.CommonUsages.secondaryButton);
            simdi[2] = Dugme(XRNode.LeftHand, UnityEngine.XR.CommonUsages.primaryButton); simdi[3] = Dugme(XRNode.LeftHand, UnityEngine.XR.CommonUsages.secondaryButton);
            simdi[4] = Dugme(XRNode.RightHand, UnityEngine.XR.CommonUsages.triggerButton); simdi[5] = Dugme(XRNode.LeftHand, UnityEngine.XR.CommonUsages.triggerButton);
            simdi[6] = Dugme(XRNode.RightHand, UnityEngine.XR.CommonUsages.gripButton); simdi[7] = Dugme(XRNode.LeftHand, UnityEngine.XR.CommonUsages.gripButton);
        }
        public static bool VrBasildi(int i) { Oku(); return simdi[i] && !onceki[i]; }
        public static bool ElKonumu(XRNode n, out Vector3 p)
        {
            Quaternion q; if (taklit) return ElPozu(n, out p, out q); p = Vector3.zero; var d = InputDevices.GetDeviceAtXRNode(n); return d.isValid && d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.devicePosition, out p); }
        // Elin lazer yönü (OpenXR "aim" pozu). Yoksa tutuş pozundan yaklaşık hesaplanır. Değerler oyun alanı (rig) uzayındadır.
        static InputFeatureUsage<Vector3> uYer; static InputFeatureUsage<Quaternion> uYon; static bool uVar; static readonly System.Collections.Generic.List<InputFeatureUsage> uListe = new System.Collections.Generic.List<InputFeatureUsage>();
        public static bool ElPozu(XRNode n, out Vector3 p, out Quaternion q)
        {
            p = Vector3.zero; q = Quaternion.identity;
            if (taklit)
            {
                Vector3 k; Quaternion kq; KafaPozu(out k, out kq); var yatay = Quaternion.Euler(0, tYaw, 0);
                if (n == XRNode.LeftHand) { p = k + yatay * new Vector3(-0.36f, -0.56f, 0.50f); q = yatay; return true; }
                p = k + yatay * new Vector3(0.2f, -0.34f, 0.3f); var c = Camera.main; float t = Mathf.Tan((c == null ? 60f : c.fieldOfView) * 0.5f * Mathf.Deg2Rad); var f = FareYeri();
                var yon = kq * new Vector3((f.x / Screen.width - 0.5f) * 2f * t * Screen.width / Screen.height, (f.y / Screen.height - 0.5f) * 2f * t, 1f).normalized; q = Quaternion.LookRotation(k + yon * 1.35f - p); return true;
            }
            var d = InputDevices.GetDeviceAtXRNode(n); if (!d.isValid) return false;
            if (!uVar && d.TryGetFeatureUsages(uListe)) foreach (var u in uListe)
                {
                    if (string.Equals(u.name, "PointerPosition", System.StringComparison.OrdinalIgnoreCase)) uYer = new InputFeatureUsage<Vector3>(u.name);
                    else if (string.Equals(u.name, "PointerRotation", System.StringComparison.OrdinalIgnoreCase)) { uYon = new InputFeatureUsage<Quaternion>(u.name); uVar = true; }
                }
            if (uVar && d.TryGetFeatureValue(uYer, out p) && d.TryGetFeatureValue(uYon, out q) && p.sqrMagnitude > 1e-5f) return true;
            if (!d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.devicePosition, out p) || !d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.deviceRotation, out q) || p.sqrMagnitude < 1e-5f) return false;
            q = q * Quaternion.Euler(45f, 0, 0); return true;
        }
        public static void Titret(XRNode n, float guc, float sn) { if (taklit) return; var d = InputDevices.GetDeviceAtXRNode(n); if (d.isValid) d.SendHapticImpulse(0u, guc, sn); }
        public static bool KafaPozu(out Vector3 p, out Quaternion q)
        {
            if (taklit) { p = new Vector3(0, 1.6f, 0); q = Quaternion.Euler(tPitch, tYaw, 0); return true; }
            p = Vector3.zero; q = Quaternion.identity; var d = InputDevices.GetDeviceAtXRNode(XRNode.CenterEye);
            return d.isValid && d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.devicePosition, out p) && d.TryGetFeatureValue(UnityEngine.XR.CommonUsages.deviceRotation, out q);
        }
    }
}
