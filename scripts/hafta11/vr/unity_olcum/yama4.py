R='C:/spirula/unity_test/proje/';K='Packages/org.nesnausk.gaussian-splatting/'
def degis(f,ler):
    s=open(R+f,encoding='utf8',newline='').read().replace('\r\n','\n')
    for a,b in ler: assert s.count(a)==1,(s.count(a),a[:60]);s=s.replace(a,b)
    open(R+f,'w',encoding='utf8',newline='\n').write(s)
degis(K+'Runtime/GaussianSplatRenderer.cs',[
('!gs.isActiveAndEnabled || !gs.HasValidRenderSetup)','!gs.isActiveAndEnabled || gs.m_Hidden || !gs.HasValidRenderSetup)'),
('        public string m_SourcePath;','        public string m_SourcePath;\n        [Tooltip("Loaded on the GPU but not sorted or drawn")]\n        public bool m_Hidden;'),
('s_SaturatedAlpha = 0.996f','s_SaturatedAlpha = 0.98f'),('s_TightQuads = true','s_TightQuads = false')])
degis(K+'Runtime/HizAyar.cs',[('doygun = 0.996f','doygun = 0.98f')])
p='Assets/Olcum/VRBolgeler.cs'
degis(p,[
('// Geçiş: oyuncu öbür bölgeye yaklaşınca komşu model yüklenir; eski model ancak yenisi hazır olunca kapanır (siyah kare olmasın).',
 '// Geçiş: komşu bölgeye yaklaşınca model önceden belleğe alınır ama çizilmez (yamalı eklentideki m_Hidden ile);\n// bölge değişince tek karede geçilir. Eski model ancak yenisi hazır olunca kapanır (siyah kare olmasın).\n// Yamasız eklentide m_Hidden yoktur: komşu yalnız kapı boşluğunda açılır ve kısa süre iki model birden çizilir.'),
('        public bool Hazir =>','        public bool Cizilen => Hazir && (Gizli == null || !(bool)Gizli.GetValue(cizici));\n        public bool Hazir =>'),
('    public Transform kafa; ','    static readonly System.Reflection.FieldInfo Gizli = typeof(GaussianSplatRenderer).GetField("m_Hidden");\n    [Tooltip("Komşu model bu kadar yaklaşınca belleğe alınır (yalnız yamalı eklentide).")]\n    public float bellegeAlma = 8f;\n\n    public Transform kafa; '),
('        Etkin = hedef;\n','''        Etkin = hedef;
        if (Gizli != null) { GizliGuncelle(p); return; }
'''),
('    void FpsSay()','''    void GizliGuncelle(Vector3 p)
    {
        foreach (var b in bolgeler)
        {
            if (b.cizici == null) continue;
            float u = b.Uzaklik(p);
            if (b == Etkin || u < bellegeAlma)
            {
                if (b.cizici.enabled) continue;
                Gizli.SetValue(b.cizici, true);
                b.cizici.enabled = true;
            }
            else if (b.cizici.enabled && u > bellegeAlma + 2f && Etkin.Hazir) b.cizici.enabled = false;
        }
        if (!Etkin.Hazir) return;            // yüklenene kadar eski bölge çizilmeye devam eder
        foreach (var b in bolgeler)
            if (b.cizici != null) Gizli.SetValue(b.cizici, b != Etkin);
    }

    void FpsSay()''')])
degis('Assets/Olcum/FpsOlc.cs',[('v.bolgeler.Count(x=>x.Hazir);','v.bolgeler.Count(x=>x.Cizilen);')])
