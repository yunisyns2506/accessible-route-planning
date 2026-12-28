// Sesli yol tarifi. Sesler pakette hazır gelir (Resources/kat_ses.bytes), Windows'a Türkçe ses yüklemek gerekmez, internetsiz çalışır.
// Baştan açıktır. V tuşu ya da VR menüsü > Ayarlar > "Sesli tarif" açıp kapatır.
// Bir söz, hazır parçaların art arda eklenmesiyle kurulur: "Derslik 4" + "34 metre" + "Yol önünde" + "13 metre ilerle"
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace KatRota
{
    public class KatSes
    {
        struct Parca { public int bas, bayt, ornek; }
        readonly Dictionary<string, Parca> dizin = new Dictionary<string, Parca>(); readonly HashSet<string> eksik = new HashSet<string>();
        byte[] veri; int hz; AudioSource kaynak; AudioClip klip;
        public Action<string> dinleyen;   // denemeler için: söylenen her söz
        public bool Var => kaynak != null && dizin.Count > 0;
        public bool Konusuyor => kaynak != null && kaynak.isPlaying;
        public bool VarMi(string s) => dizin.ContainsKey(s);
        public int EksikSayisi => eksik.Count;

        public void Kur(GameObject g)
        {
            var ta = Resources.Load<TextAsset>("kat_ses"); if (ta == null) { Debug.LogWarning("KatRota: kat_ses.bytes yok, sesli tarif çalışmaz"); return; }
            veri = ta.bytes; if (veri.Length < 16 || Encoding.ASCII.GetString(veri, 0, 4) != "KSES") { Debug.LogWarning("KatRota: kat_ses.bytes bozuk"); return; }
            hz = BitConverter.ToInt32(veri, 4); int n = BitConverter.ToInt32(veri, 8), p = 12;
            for (int i = 0; i < n; i++) { int u = BitConverter.ToUInt16(veri, p); string ad = Encoding.UTF8.GetString(veri, p + 2, u); p += 2 + u; dizin[ad] = new Parca { bas = BitConverter.ToInt32(veri, p), bayt = BitConverter.ToInt32(veri, p + 4), ornek = BitConverter.ToInt32(veri, p + 8) }; p += 12; }
            kaynak = g.AddComponent<AudioSource>(); kaynak.playOnAwake = false; kaynak.spatialBlend = 0f; kaynak.volume = 1f; kaynak.priority = 0;
            if (Camera.main != null && UnityEngine.Object.FindAnyObjectByType<AudioListener>() == null) Camera.main.gameObject.AddComponent<AudioListener>();
        }

        /// <summary>Sözü hemen söyler, süren sözü keser. Sayılar için kayıt aralığı dışındaysa en yakın kayıt kullanılır.</summary>
        public void Soyle(List<string> parcalar)
        {
            if (!Var) return; int top = 0; var l = new List<Parca>(); int ara = hz / 9;
            foreach (var s in parcalar) { Parca q; if (string.IsNullOrEmpty(s)) continue; if (dizin.TryGetValue(s, out q)) { l.Add(q); top += q.ornek + ara; } else if (eksik.Add(s)) Debug.LogWarning("KatRota: ses kaydı yok: " + s); }
            if (dinleyen != null) dinleyen(string.Join(". ", parcalar.ToArray())); if (l.Count == 0) return;
            var x = new float[top]; int o = 0; foreach (var q in l) { Coz(q, x, o); o += q.ornek + ara; }
            Sus(); klip = AudioClip.Create("KatRota söz", top, 1, hz, false); klip.SetData(x, 0); kaynak.clip = klip; kaynak.Play(); if (basla < 0) basla = Time.time;
        }

        // İlk söz sırasında ses çıkışını ölçer: Game görünümünün hoparlörü kapalıysa ya da dinleyici yoksa Console'da söyler
        float basla = -1f, enYuksek, olcum; bool olculdu;
        public void Denetle()
        {
            if (olculdu || basla < 0 || !Konusuyor) return; olcum += Mathf.Min(Time.deltaTime, 0.05f); var b = new float[1024]; AudioListener.GetOutputData(b, 0); foreach (var v in b) enYuksek = Mathf.Max(enYuksek, Mathf.Abs(v)); if (enYuksek <= 0.01f && olcum < 4f) return; olculdu = true;
            if (enYuksek > 0.01f) Debug.Log("KatRota: sesli tarif çalışıyor (" + dizin.Count + " kayıt, tepe seviye " + enYuksek.ToString("0.00") + ")"); else Debug.LogWarning("KatRota: ses çıkmıyor. Game görünümünün üstündeki hoparlör simgesi kapalı olabilir");
        }
        public void Soyle(params string[] p) { Soyle(new List<string>(p)); }
        public void Sus() { if (kaynak != null) kaynak.Stop(); if (klip != null) { UnityEngine.Object.Destroy(klip); klip = null; } }
        public void Kapat() { Sus(); }

        // IMA ADPCM, 4 bit
        static readonly int[] Adimlar = { 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767 };
        static readonly int[] Kay = { -1, -1, -1, -1, 2, 4, 6, 8 };
        void Coz(Parca q, float[] x, int o)
        {
            int d = 0, ix = 0; for (int i = 0; i < q.ornek; i++)
            {
                int b = veri[q.bas + (i >> 1)], c = (i & 1) == 0 ? b & 15 : b >> 4, a = Adimlar[ix], f = a >> 3; if ((c & 1) != 0) f += a >> 2; if ((c & 2) != 0) f += a >> 1; if ((c & 4) != 0) f += a;
                d = Mathf.Clamp((c & 8) != 0 ? d - f : d + f, -32768, 32767); ix = Mathf.Clamp(ix + Kay[c & 7], 0, 88); x[o + i] = d / 32768f;
            }
        }
    }
}
