// KatRota > Ölçüm verisi çıkar: kat.ply içindeki noktaları (konum, renk, saydamlık, boyut, yön) küçültüp proje klasöründeki
// Olcum/kat_nokta.bin dosyasına yazar. Modele dokunmaz, yalnız okur.
using System;using System.Collections.Generic;using System.IO;using System.Text;using UnityEditor;using UnityEngine;
public static class KatOlcumAktar
{
    [MenuItem("KatRota/Ölçüm verisi çıkar")]
    static void Cikar()
    {
        string g = Path.Combine(Application.streamingAssetsPath, "vr/kat.ply"), kl = Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Olcum"), c = Path.Combine(kl, "kat_nokta.bin"); Directory.CreateDirectory(kl);
        using (var f = new FileStream(g, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20)) using (var w = new BinaryWriter(new BufferedStream(File.Create(c), 1 << 20)))
        {
            var sb = new StringBuilder(); int b; while (!sb.ToString(Math.Max(0, sb.Length - 11), Math.Min(11, sb.Length)).EndsWith("end_header\n")) { b = f.ReadByte(); if (b < 0 || sb.Length > 20000) throw new Exception("başlık okunamadı"); sb.Append((char)b); }
            var ad = new Dictionary<string, int>(); int n = 0, k = 0; foreach (var s in sb.ToString().Split('\n')) { var p = s.Trim().Split(' '); if (p[0] == "element") n = int.Parse(p[2]); if (p[0] == "property") { if (p[1] != "float") throw new Exception("beklenmeyen tür " + s); ad[p[2]] = k++; } }
            int X = ad["x"], D = ad["f_dc_0"], O = ad["opacity"], S = ad["scale_0"], R = ad["rot_0"]; File.WriteAllText(Path.Combine(kl, "baslik.txt"), sb.ToString());
            w.Write(new byte[] { (byte)'K', (byte)'N', (byte)'O', (byte)'1' }); w.Write(0); int yaz = 0; const int P = 4096; var ham = new byte[P * k * 4]; var v = new float[P * k]; float[] en = { 1e9f, 1e9f, 1e9f }, bo = { -1e9f, -1e9f, -1e9f };
            for (int i = 0; i < n; i += P)
            {
                int m = Math.Min(P, n - i), o = 0; while (o < m * k * 4) { int q = f.Read(ham, o, m * k * 4 - o); if (q == 0) throw new EndOfStreamException(); o += q; } Buffer.BlockCopy(ham, 0, v, 0, m * k * 4);
                for (int j = 0; j < m; j++)
                {
                    int t = j * k; float a = 1f / (1f + Mathf.Exp(-v[t + O])); if (a < 0.08f) continue; bool ic = true;
                    for (int e = 0; e < 3; e++) { float u = v[t + X + e]; en[e] = Math.Min(en[e], u); bo[e] = Math.Max(bo[e], u); if (u < -80f || u > 80f) ic = false; } if (!ic) continue;
                    for (int e = 0; e < 3; e++) w.Write((int)Math.Round(v[t + X + e] * 10000f)); w.Write((byte)Mathf.Clamp(a * 255f, 0, 255));
                    for (int e = 0; e < 3; e++) w.Write((byte)Mathf.Clamp((0.5f + 0.2820948f * v[t + D + e]) * 255f, 0, 255)); for (int e = 0; e < 3; e++) w.Write((byte)Mathf.Clamp((v[t + S + e] + 10f) * 23f, 0, 255));
                    float qn = Mathf.Sqrt(v[t + R] * v[t + R] + v[t + R + 1] * v[t + R + 1] + v[t + R + 2] * v[t + R + 2] + v[t + R + 3] * v[t + R + 3]); for (int e = 0; e < 4; e++) w.Write((sbyte)Mathf.Clamp(Mathf.Round(v[t + R + e] / qn * 127f), -127, 127)); yaz++;
                }
                if (i % (P * 200) == 0) EditorUtility.DisplayProgressBar("KatRota", "Ölçüm verisi", (float)i / n);
            }
            w.Flush(); w.BaseStream.Position = 4; w.Write(yaz); EditorUtility.ClearProgressBar(); Debug.Log($"KatRota: ölçüm verisi yazıldı, {yaz} nokta, x {en[0]:0.0}..{bo[0]:0.0} y {en[1]:0.0}..{bo[1]:0.0} z {en[2]:0.0}..{bo[2]:0.0}");
        }
    }
}
