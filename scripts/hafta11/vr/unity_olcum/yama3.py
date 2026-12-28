R='C:/spirula/unity_test/proje/'
def degis(f,ler):
    s=open(R+f,encoding='utf8',newline='').read().replace('\r\n','\n')
    for a,b in ler: assert s.count(a)==1,(s.count(a),a[:60]);s=s.replace(a,b)
    open(R+f,'w',encoding='utf8',newline='\n').write(s)
K='Packages/org.nesnausk.gaussian-splatting/'
degis(K+'Shaders/Resources/GaussianSaturated.shader',[('Texture2D _GaussianSplatRT;','Texture2D _GaussianSplatRT;\nfloat _SplatSaturatedAlpha;'),('< 0.996)','< _SplatSaturatedAlpha)')])
degis(K+'Runtime/GaussianSplatRenderer.cs',[('internal static bool s_TightQuads = true;','internal static bool s_TightQuads = true;\n        internal static float s_SaturatedAlpha = 0.996f;'),('            int start = 0;\n','            cmb.SetGlobalFloat("_SplatSaturatedAlpha", s_SaturatedAlpha);\n            int start = 0;\n')])
degis(K+'Runtime/HizAyar.cs',[('float[] parcalar) {','float[] parcalar, float doygun = 0.996f) { GaussianSplatRenderSystem.s_SaturatedAlpha = doygun;')])
degis('Assets/Olcum/FpsOlc.cs',[
('  if(mod=="yuru"){','  if(mod=="tara"){yield return Tara(model);Application.Quit();yield break;}\n  if(mod=="yuru"){'),
(' // VRBolgeler ile',''' // -liste "ad:dar(0/1):esik:p1,p2,..;..." ; her ayarda 10 poz x 90 kare; -resim 1 ise her pozda tam görüntü kaydeder
 IEnumerator Tara(string model){
  var ay=Arg("liste","").Split(';');bool resim=Arg("resim","0")=="1";var top=new float[ay.Length,2];
  int bi=0;foreach(var bolge in new[]{"d4_sinif","d4_koridor"}){
   var go=new GameObject(bolge);go.SetActive(false);var r=go.AddComponent<GaussianSplatRenderer>();r.m_SourcePath="vr/"+bolge+(model=="hafif"?"_hafif":"")+".ply";go.SetActive(true);while(!r.HasValidRenderSetup)yield return null;
   for(int k=0;k<POZ.Length;k++){if(POZ[k].b!=bolge)continue;kafa.position=POZ[k].g;kafa.rotation=Quaternion.LookRotation(POZ[k].h-POZ[k].g);
    for(int j=0;j<ay.Length;j++){var p=ay[j].Split(':');HizAyar.Ayarla(p[1]=="1",p[3]==""?new float[0]:p[3].Split(',').Select(x=>float.Parse(x,CultureInfo.InvariantCulture)).ToArray(),float.Parse(p[2],CultureInfo.InvariantCulture));
     for(int i=0;i<12;i++)yield return null;if(resim){Kaydet(rt[0],Path.ChangeExtension(cikti,null)+$"_{p[0]}_{k}.png");continue;}
     float t=Time.realtimeSinceStartup;for(int i=0;i<70;i++)yield return null;top[j,bi]+=(Time.realtimeSinceStartup-t)/70*1000/5;}}
   Destroy(go);yield return null;yield return null;bi++;}
  if(!resim)for(int j=0;j<ay.Length;j++)Yaz($"{ay[j]} sinif {top[j,0]:0.00} koridor {top[j,1]:0.00} ms");
  Yaz("BITTI");}
 // VRBolgeler ile''')])
