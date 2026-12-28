// Gözlüksüz "gözlük modu": iki göz Quest 2 çözünürlüğünde çizilir, pencerede yan yana gösterilir; canlı FPS, yürüme, ölçek değiştirme.
using System.Linq;using GaussianSplatting.Runtime;using UnityEngine;
public class GozlukGorunumu:MonoBehaviour{
 const int W0=1808,H0=1840;const float DIKEY=93f,GOZ=.063f;
 // K tuşuyla gezilen yerler: ad, x, z, bakış yönü
 static readonly (string ad,float x,float z,float yaw)[] YER={("Derslik 4",-8.5f,0,95),("Derslik 4 koridoru",9,9.6f,-95),("Halka doğu",-17.7f,12,0),("Halka kuzey köprüsü",-20,34.4f,-90),("Derslik 1 koridoru",-42,33.7f,-90),("Derslik 1",-58,42,95),("Halka batı",-35.3f,20,180),("Orta köprü",-33,9.5f,90),("WC koridoru",-42,4.8f,-90),("Derslik 3 koridoru",10,-19.2f,-90),("Derslik 3",-8.5f,-28.5f,90)};
 int yer;bool tam;VRKat kat;static readonly int[] SINIR={800000,600000,450000};int sin;
 GaussianSplatRenderer tamCizici;
 readonly Camera[] goz=new Camera[2];readonly RenderTexture[] rt=new RenderTexture[2];Transform kafa;
 float ol=.85f,yaw=95,pitch=6,sure,enk,fps,ms,enkG;int kare;bool hizli=true,tek=false;GUIStyle buyuk,kucuk;Vector3 fare;
 void Start(){
  QualitySettings.vSyncCount=0;Application.targetFrameRate=-1;Application.runInBackground=true;
  kafa=new GameObject("kafa").transform;kafa.position=new Vector3(-8.5f,1.6f,0);
  for(int i=0;i<2;i++){var g=new GameObject("goz"+i);g.transform.SetParent(kafa,false);g.transform.localPosition=new Vector3(i==0?-GOZ/2:GOZ/2,0,0);var c=goz[i]=g.AddComponent<Camera>();c.fieldOfView=DIKEY;c.nearClipPlane=.05f;c.farClipPlane=300;c.clearFlags=CameraClearFlags.SolidColor;c.backgroundColor=Color.black;}
  tam=System.Environment.GetCommandLineArgs().Contains("-tam");Olcekle(tam?.7f:.85f);if(tam){var t=new GameObject("tam");t.SetActive(false);tamCizici=t.AddComponent<GaussianSplatRenderer>();tamCizici.m_SourcePath="C:/spirula/is/son2/hafta11_son_model_v2.ply";t.SetActive(true);return;}var b=new GameObject("kat");b.SetActive(false);kat=b.AddComponent<VRKat>();kat.kafa=kafa;kat.fpsYaz=false;b.SetActive(true);
 }
 void Olcekle(float o){ol=o;for(int i=0;i<2;i++){goz[i].targetTexture=null;if(rt[i]!=null)rt[i].Release();rt[i]=new RenderTexture(Mathf.RoundToInt(W0*o),Mathf.RoundToInt(H0*o),24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.sRGB);rt[i].Create();goz[i].targetTexture=rt[i];goz[i].aspect=(float)W0/H0;}Sifirla();}
 void Sifirla(){sure=0;enk=0;kare=0;}
 bool Icinde(float x,float z)=>tam||kat==null||kat.Yurunebilir(new Vector3(x,0,z));
 void Update(){
  float dt=Time.unscaledDeltaTime;sure+=dt;kare++;enk=Mathf.Max(enk,dt);if(sure>=.5f){fps=kare/sure;ms=1000/fps;enkG=enk*1000;Sifirla();}
  if(Input.GetKeyDown(KeyCode.Alpha1))Olcekle(1f);if(Input.GetKeyDown(KeyCode.Alpha2))Olcekle(.85f);if(Input.GetKeyDown(KeyCode.Alpha3))Olcekle(.7f);
  if(Input.GetKeyDown(KeyCode.H)){hizli=!hizli;HizAyar.Ayarla(false,hizli?new[]{.04f,.09f,.15f,.24f,.36f}:new float[0]);Sifirla();}
  if(Input.GetKeyDown(KeyCode.K)){int n=YER.Length;yer=(yer+(Input.GetKey(KeyCode.LeftShift)?n-1:1))%n;kafa.position=new Vector3(YER[yer].x,1.6f,YER[yer].z);yaw=YER[yer].yaw;pitch=6;Sifirla();}
  if(Input.GetKeyDown(KeyCode.N)&&kat!=null){sin=(sin+1)%SINIR.Length;kat.SinirDegistir(SINIR[sin]);Sifirla();}
  if(Input.GetKeyDown(KeyCode.Tab)){tek=!tek;goz[1].enabled=!tek;Sifirla();}if(Input.GetKeyDown(KeyCode.Escape))Application.Quit();
  if(Input.GetMouseButtonDown(0))fare=Input.mousePosition;if(Input.GetMouseButton(0)){var d=Input.mousePosition-fare;fare=Input.mousePosition;yaw+=d.x*.15f;pitch-=d.y*.15f;}
  float don=(Input.GetKey(KeyCode.RightArrow)||Input.GetKey(KeyCode.E)?1:0)-(Input.GetKey(KeyCode.LeftArrow)||Input.GetKey(KeyCode.Q)?1:0);yaw+=don*70*dt;pitch=Mathf.Clamp(pitch,-70,70);
  float ileri=(Input.GetKey(KeyCode.W)||Input.GetKey(KeyCode.UpArrow)?1:0)-(Input.GetKey(KeyCode.S)||Input.GetKey(KeyCode.DownArrow)?1:0),yan=(Input.GetKey(KeyCode.D)?1:0)-(Input.GetKey(KeyCode.A)?1:0);
  var y=Quaternion.Euler(0,yaw,0)*Vector3.ClampMagnitude(new Vector3(yan,0,ileri),1)*(Input.GetKey(KeyCode.LeftShift)?3.5f:1.6f)*Mathf.Min(dt,.05f);var p=kafa.position;
  if(Icinde(p.x+y.x,p.z+y.z)){p.x+=y.x;p.z+=y.z;}else if(Icinde(p.x+y.x,p.z))p.x+=y.x;else if(Icinde(p.x,p.z+y.z))p.z+=y.z;
  p.y=Mathf.MoveTowards(p.y,Kursu(p)?2f:1.6f,2*dt);kafa.position=p;kafa.rotation=Quaternion.Euler(pitch,yaw,0);
 }
 static bool Kursu(Vector3 p)=>p.x<-10&&p.x>-11.8f&&(p.z>-7&&p.z<7||p.z>-35.7f&&p.z<-21.5f)||p.x>-43.4f&&p.x<-41.4f&&p.z>36&&p.z<50;
 void OnGUI(){
  if(Event.current.type!=EventType.Repaint)return;
  if(buyuk==null){buyuk=new GUIStyle(GUI.skin.label){fontSize=34,fontStyle=FontStyle.Bold};kucuk=new GUIStyle(GUI.skin.label){fontSize=17,wordWrap=false};}
  float W=Screen.width,H=Screen.height,a=(float)W0/H0;GUI.color=Color.black;GUI.DrawTexture(new Rect(0,0,W,H),Texture2D.whiteTexture);GUI.color=Color.white;
  if(tek)GUI.DrawTexture(new Rect(0,0,W,H),rt[0],ScaleMode.ScaleAndCrop,false);
  else{float h=Mathf.Min(H,(W-6)/2/a),w=h*a;for(int i=0;i<2;i++)GUI.DrawTexture(new Rect(i==0?W/2-3-w:W/2+3,(H-h)/2,w,h),rt[i],ScaleMode.StretchToFill,false);}
  GUI.color=new Color(0,0,0,.72f);GUI.DrawTexture(new Rect(10,10,430,122),Texture2D.whiteTexture);GUI.DrawTexture(new Rect(10,H-40,W-20,30),Texture2D.whiteTexture);
  GUI.color=fps>=80?new Color(.45f,1,.5f):fps>=72?Color.yellow:new Color(1,.45f,.4f);GUI.Label(new Rect(22,12,420,48),$"{fps:0} FPS   {ms:0.0} ms",buyuk);GUI.color=Color.white;
  GUI.Label(new Rect(22,58,420,24),$"En kötü kare {enkG:0.0} ms   (72 FPS sınırı 13,9 ms)",kucuk);
  GUI.Label(new Rect(22,80,420,24),$"{(tam?(tamCizici.HasValidRenderSetup?"Tam kat modeli":"Tam model yükleniyor..."):!kat.Hazir?"Yükleniyor...":kat.Etkin.ad)}   {(tam?tamCizici.splatCount:kat.Etkin==null?0:kat.Etkin.cizilen)/1000} bin nokta çiziliyor",kucuk);
  GUI.Label(new Rect(22,102,420,24),$"Göz başına {rt[0].width}x{rt[0].height} (ölçek {ol:0.00})   hızlandırma {(hizli?"açık":"kapalı")}",kucuk);
  GUI.Label(new Rect(22,H-38,W-40,26),$"{"K: sonraki yer"+(tam?"":"   N: nokta sayısı")}   W A S D: yürü (kapıların içinden geçebilirsin)   Fareyi basılı tut: bak   Shift: hızlı   1/2/3: çözünürlük   H: hızlandırma   Tab: tek göz   Esc: çık",kucuk);
 }
}
