// İki göz (Quest 2 çözünürlüğü) için FPS ölçümü. Komut satırı: -mod sabit|yuru|gorsel -olcek 1.0 -model normal|hafif -saydam sirali|stokastik -cikti dosya
using System;using System.Collections;using System.Collections.Generic;using System.Globalization;using System.IO;using System.Linq;using System.Text;
using GaussianSplatting.Runtime;using UnityEngine;using UnityEngine.Rendering;
public class FpsOlc:MonoBehaviour{
 // Quest 2 Link, 72 Hz, ölçek 1,0: göz başına ~1808x1840; görüş yaklaşık 94x94 derece
 const int W0=1808,H0=1840;const float DIKEY=93f,GOZ=.063f;
 static readonly (string b,Vector3 g,Vector3 h)[] POZ={
  ("d4_sinif",new(-8.5f,1.6f,0),new(5,1,1)),("d4_sinif",new(7.5f,1.6f,-5.5f),new(-9,1.2f,3)),("d4_sinif",new(0,1.6f,0),new(-11,1.5f,0)),("d4_sinif",new(8,1.6f,6),new(-8,1,-5)),("d4_sinif",new(-11,2,3),new(6,1,-2)),
  ("d4_koridor",new(9,1.6f,9.6f),new(-6,1.3f,8.2f)),("d4_koridor",new(-9,1.6f,9.6f),new(6,1.4f,8.6f)),("d4_koridor",new(0,1.6f,9.6f),new(0,1.5f,12)),("d4_koridor",new(-11.5f,1.6f,9.5f),new(-20,1.5f,12)),("d4_koridor",new(0,1.6f,10),new(3,1,7.7f))};
 Camera[] goz=new Camera[2];RenderTexture[] rt=new RenderTexture[2];Transform kafa;readonly StringBuilder ck=new();string cikti;
 static string Arg(string a,string v){var l=Environment.GetCommandLineArgs();int i=Array.IndexOf(l,"-"+a);return i>=0&&i+1<l.Length?l[i+1]:v;}
 void Yaz(string s){Debug.Log("[OLCUM] "+s);ck.AppendLine(s);File.WriteAllText(cikti,ck.ToString());}
 void Start(){if(Arg("mod","goster")=="goster"){gameObject.AddComponent<GozlukGorunumu>();return;}StartCoroutine(Calis());}
 IEnumerator Calis(){
  CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;QualitySettings.vSyncCount=0;Application.targetFrameRate=-1;Application.runInBackground=true;
  string mod=Arg("mod","sabit"),model=Arg("model","normal"),say=Arg("saydam","sirali");float ol=float.Parse(Arg("olcek","1.0"),CultureInfo.InvariantCulture);cikti=Arg("cikti","olcum.txt");
  string hz=Arg("hiz","hepsi");HizAyar.Ayarla(hz=="hepsi"||hz=="dar",hz=="hepsi"||hz=="parca"?Arg("parca","0.04,0.09,0.15,0.24,0.36").Split(',').Select(x=>float.Parse(x,CultureInfo.InvariantCulture)).ToArray():new float[0]);
  var se=GaussianSplatRenderingOptions.instance;se.m_Transparency=say=="sirali"?TransparencyMode.SortedBlended:TransparencyMode.Stochastic;se.m_TemporalFilter=StochasticTemporalFilter.Reprojected;
  int W=Mathf.RoundToInt(W0*ol),H=Mathf.RoundToInt(H0*ol);kafa=new GameObject("kafa").transform;
  for(int i=0;i<2;i++){rt[i]=new RenderTexture(W,H,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);rt[i].Create();var g=new GameObject("goz"+i);g.transform.SetParent(kafa,false);g.transform.localPosition=new Vector3(i==0?-GOZ/2:GOZ/2,0,0);var c=goz[i]=g.AddComponent<Camera>();c.fieldOfView=DIKEY;c.nearClipPlane=.05f;c.farClipPlane=300;c.clearFlags=CameraClearFlags.SolidColor;c.backgroundColor=Color.black;c.targetTexture=rt[i];}
  Yaz($"# {mod} {model} {say} hiz {hz} olcek {ol} {W}x{H}x2 | {SystemInfo.graphicsDeviceName} {SystemInfo.graphicsDeviceType} | Unity {Application.unityVersion}");
  if(mod=="tara"){yield return Tara(model);Application.Quit();yield break;}
  if(mod=="kat"){yield return Kat();Application.Quit();yield break;}
  if(mod=="yuru"){yield return Yuru(model);Application.Quit();yield break;}
  foreach(var bolge in new[]{"d4_sinif","d4_koridor"}){
   var go=new GameObject(bolge);go.SetActive(false);var r=go.AddComponent<GaussianSplatRenderer>();r.m_SourcePath="vr/"+bolge+(model=="hafif"?"_hafif":"")+".ply";go.SetActive(true);
   float t0=Time.realtimeSinceStartup;while(!r.HasValidRenderSetup&&Time.realtimeSinceStartup-t0<30)yield return null;
   if(!r.HasValidRenderSetup){Yaz("HATA yuklenmedi: "+r.loadError);Application.Quit(2);yield break;}
   Yaz($"yukleme {bolge} {r.splatCount} nokta {(Time.realtimeSinceStartup-t0)*1000:0} ms");
   for(int k=0;k<POZ.Length;k++){if(POZ[k].b!=bolge)continue;kafa.position=POZ[k].g;kafa.rotation=Quaternion.LookRotation(POZ[k].h-POZ[k].g);var q=kafa.rotation;
    if(mod=="gorsel"){for(int i=0;i<40;i++)yield return null;Kaydet(rt[0],Path.ChangeExtension(cikti,null)+$"_{k}.png");continue;}
    var ms=new List<float>();var gpu=new List<double>();var ft=new FrameTiming[1];
    for(int i=0;i<60+300;i++){kafa.rotation=Quaternion.Euler(0,4f*Mathf.Sin(i*.05f),0)*q;FrameTimingManager.CaptureFrameTimings();yield return null;if(i<60)continue;ms.Add(Time.unscaledDeltaTime*1000);if(FrameTimingManager.GetLatestTimings(1,ft)>0&&ft[0].gpuFrameTime>0)gpu.Add(ft[0].gpuFrameTime);}
    Yaz($"poz {k} {bolge} ort_ms {ms.Average():0.00} p95 {Yuzde(ms,.95f):0.00} gpu_ms {(gpu.Count>0?gpu.Average():0):0.00} fps {1000/ms.Average():0.0}");}
   Destroy(go);yield return null;yield return null;}
  Yaz("BITTI");Application.Quit();}
 // -liste "ad:dar(0/1):esik:p1,p2,..;..." ; her ayarda 10 poz x 90 kare; -resim 1 ise her pozda tam görüntü kaydeder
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
 // VRBolgeler ile sınıf -> koridor -> sınıf yürüyüşü (1,6 m/sn); takılma ve boş kare ölçer
 IEnumerator Yuru(string model){
  var go=new GameObject("bolgeler");go.SetActive(false);var v=go.AddComponent<VRBolgeler>();v.kafa=kafa;v.hafifModel=model=="hafif";v.fpsYaz=false;Vector3 a=new(-6.2f,1.6f,2),b=new(-6.2f,1.6f,9.5f);kafa.position=a;kafa.rotation=Quaternion.LookRotation(b-a);go.SetActive(true);
  float t=0;while((v.Etkin==null||!v.Etkin.Hazir)&&t<30){t+=Time.unscaledDeltaTime;yield return null;}for(int i=0;i<60;i++)yield return null;
  for(int tur=0;tur<4;tur++){var s=tur%2==0?a:b;var e=tur%2==0?b:a;kafa.rotation=Quaternion.LookRotation(e-s);float L=(e-s).magnitude,y=0;var ms=new List<float>();int bos=0,cift=0;float enk=0,enkY=0;yield return null;
   while(y<L){yield return null;float d=Time.unscaledDeltaTime;y+=1.6f*d;kafa.position=Vector3.Lerp(s,e,y/L);ms.Add(d*1000);int c=v.bolgeler.Count(x=>x.Cizilen);if(c==0)bos++;if(c==2)cift++;if(d*1000>enk){enk=d*1000;enkY=kafa.position.z;}}
   Yaz($"yuru {(tur%2==0?"sinif>koridor":"koridor>sinif")} kare {ms.Count} ort_ms {ms.Average():0.00} p95 {Yuzde(ms,.95f):0.00} p99 {Yuzde(ms,.99f):0.00} enkotu {enk:0.0} (z={enkY:0.0}) 13.9ms_ustu {ms.Count(m=>m>13.9f)} bos {bos} cift {cift}");for(int i=0;i<60;i++)yield return null;}
  Yaz("BITTI");}
 // Bütün kat: her bölgede 4 yöne bakış (yerleşik kamera yok: bölgenin orta ve uç noktaları); sonra kat turu yürüyüşü
 IEnumerator Kat(){
  int sinir=int.Parse(Arg("sinir","800000"));bool resim=Arg("resim","0")=="1";var go=new GameObject("kat");go.SetActive(false);var v=go.AddComponent<VRKat>();v.kafa=kafa;v.fpsYaz=false;v.noktaSiniri=sinir;kafa.position=new Vector3(0,1.6f,0);float t0=Time.realtimeSinceStartup;go.SetActive(true);
  while(!v.Hazir||v.bolgeler.Any(b=>b.liste==null)){if(Time.realtimeSinceStartup-t0>60){Yaz("HATA yuklenmedi "+v.cizici.loadError);Application.Quit(2);yield break;}yield return null;}
  Yaz($"yukleme {(Time.realtimeSinceStartup-t0)*1000:0} ms toplam {v.cizici.splatCount} sinir {sinir}");float genel=0;
  // bakışlar: kat_poz.csv (bölge,x,y,z,yaw,pitch), hepsi yürünebilir noktalarda
  var poz=File.ReadAllLines(Path.Combine(Application.streamingAssetsPath,"vr/kat_poz.csv")).Where(s=>s.Length>0).Select(s=>s.Split(',').Select(x=>float.Parse(x,CultureInfo.InvariantCulture)).ToArray()).ToArray();
  for(int n=0;n<v.bolgeler.Count;n++){var b=v.bolgeler[n];var sat="";float enk=0,top=0;int no=0;
   foreach(var p in poz.Where(p=>(int)p[0]==n)){kafa.position=new Vector3(p[1],p[2],p[3]);var q=Quaternion.Euler(p[5],p[4],0);kafa.rotation=q;for(int i=0;i<12;i++)yield return null;if(v.Etkin!=b)Yaz($"UYARI bolge {v.Etkin.ad} beklenen {b.ad}");
     if(resim){Kaydet(rt[0],Path.ChangeExtension(cikti,null)+$"_{n:00}_{no++}.png");continue;}
     float t=Time.realtimeSinceStartup;for(int i=0;i<70;i++){kafa.rotation=Quaternion.Euler(0,4f*Mathf.Sin(i*.05f),0)*q;yield return null;}float ms=(Time.realtimeSinceStartup-t)/70*1000;no++;enk=Mathf.Max(enk,ms);top+=ms;sat+=$" {ms:0.0}";}
   if(!resim){genel=Mathf.Max(genel,enk);Yaz($"{b.ad,-32} cizilen {b.cizilen/1000,4} bin  ort {top/no:0.0} ms {1000*no/top:0} FPS  en agir {enk:0.0} ms {1000/enk:0} FPS |{sat}");}}
  if(!resim){Yaz($"EN AGIR {genel:0.0} ms {1000/genel:0} FPS");
   // kat turu: 1,6 m/sn yerine 5 m/sn; bölge geçişlerinde takılma arar
   Vector3[] y={new(0,1.6f,0),new(-6.2f,1.6f,5),new(-6.2f,1.6f,9.4f),new(-17.7f,1.6f,9.4f),new(-17.8f,1.6f,34.4f),new(-35.5f,1.6f,34.2f),new(-62,1.6f,33.7f),new(-35.6f,1.6f,33.7f),new(-35.6f,1.6f,9.5f),new(-35.6f,1.6f,4.7f),new(-62,1.6f,4.8f),new(-35.6f,1.6f,4.7f),new(-18,1.6f,4.7f),new(-17.9f,1.6f,-19.3f),new(10,1.6f,-19.2f)};
   var l=new List<float>();int bos=0,gec=0;var on=v.Etkin;float enk=0;string enkY="";kafa.position=y[0];for(int i=0;i<30;i++)yield return null;on=v.Etkin;
   for(int i=1;i<y.Length;i++){float L=(y[i]-y[i-1]).magnitude,u=0;kafa.rotation=Quaternion.LookRotation(y[i]-y[i-1]);while(u<L){yield return null;float dt=Time.unscaledDeltaTime;u+=5*dt;kafa.position=Vector3.Lerp(y[i-1],y[i],u/L);l.Add(dt*1000);if(!v.Hazir||v.cizici.m_Hidden)bos++;if(v.Etkin!=on){gec++;on=v.Etkin;}if(dt*1000>enk){enk=dt*1000;enkY=v.Etkin.ad;}}}
   Yaz($"tur kare {l.Count} ort {l.Average():0.0} ms p99 {Yuzde(l,.99f):0.0} enkotu {enk:0.0} ({enkY}) 13.9ms_ustu {l.Count(m=>m>13.9f)} bolge_gecisi {gec} bos {bos}");}
  Yaz("BITTI");}
 static float Yuzde(List<float> l,float p){var s=l.OrderBy(x=>x).ToList();return s[Mathf.Min(s.Count-1,(int)(p*s.Count))];}
 static void Kaydet(RenderTexture r,string yol){var e=RenderTexture.active;RenderTexture.active=r;var t=new Texture2D(r.width,r.height,TextureFormat.RGB24,false);t.ReadPixels(new Rect(0,0,r.width,r.height),0,0);t.Apply();RenderTexture.active=e;File.WriteAllBytes(yol,t.EncodeToPNG());}
}
