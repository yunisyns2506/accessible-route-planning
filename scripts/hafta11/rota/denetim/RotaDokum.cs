// Unity'deki rota kodunu (RotaCekirdek.cs) Unity olmadan çalıştırır, bütün başlangıç-hedef-kullanıcı rotalarını JSON olarak yazar.
// Kullanım: dotnet rota_dokum.dll <kat_rota.bytes klasörü> <cikti.json>
using System;using System.Collections.Generic;using System.IO;using System.Linq;using System.Text.Json;using KatRota;
class RotaDokum{
 static float[] F(JsonElement e)=>e.EnumerateArray().Select(x=>x.GetSingle()).ToArray();
 public static KatHaritasi Yukle(string d){
  var k=KatHaritasi.Oku(File.ReadAllBytes(d+"/kat_rota.bytes"));var j=JsonDocument.Parse(File.ReadAllText(d+"/kat_rota_bilgi.json")).RootElement;
  k.bilgi.hedefler=j.GetProperty("hedefler").EnumerateArray().Select(h=>new Hedef{id=h.GetProperty("id").GetString(),ad=h.GetProperty("ad").GetString(),tur=h.GetProperty("tur").GetString(),not=h.GetProperty("not").GetString(),noktalar=F(h.GetProperty("noktalar")),yedek=h.TryGetProperty("yedek",out var y)?F(y):null}).ToArray();
  k.bilgi.kapilar=j.GetProperty("kapilar").EnumerateArray().Select(h=>new Kapi{id=h.GetProperty("id").GetString(),ad=h.GetProperty("ad").GetString(),x=h.GetProperty("x").GetSingle(),z=h.GetProperty("z").GetSingle(),ix=h.GetProperty("ix").GetSingle(),iz=h.GetProperty("iz").GetSingle(),genislik_cm=h.GetProperty("genislik_cm").GetSingle(),cift_cm=h.GetProperty("cift_cm").GetSingle()}).ToArray();
  k.bilgi.bolgeler=j.GetProperty("bolgeler").EnumerateArray().Select(h=>new Bolge{ad=h.GetProperty("ad").GetString(),x0=h.GetProperty("x0").GetSingle(),x1=h.GetProperty("x1").GetSingle(),z0=h.GetProperty("z0").GetSingle(),z1=h.GetProperty("z1").GetSingle()}).ToArray();return k;}
 public static List<Nokta> N(float[] f){var l=new List<Nokta>();for(int i=0;i+1<f.Length;i+=2)l.Add(new Nokta(f[i],f[i+1]));return l;}
 static void Main(string[] a){
  var k=Yukle(a[0]);var H=k.bilgi.hedefler.ToDictionary(h=>h.id);var cik=new List<object>();
  k.RotaBul(N(H["D4"].noktalar)[0],N(H["D1"].noktalar),Kural.Olustur(Profil.Yuruyen,false));// ısınma
  string[] bas={"ASANSOR","D1","D3","D4"},hed={"D1","D2","D3","D4","ASANSOR","WC","UST_KAT","KURSU3","KURSU4"};
  foreach(var b in bas)foreach(var h in hed){ if(b==h)continue; var bp=N(H[b].noktalar)[0];
   foreach(var (ad,kr) in new[]{("Yontem1",Kural.EnKisa()),("Yuruyen",Kural.Olustur(Profil.Yuruyen,false)),("Sandalye",Kural.Olustur(Profil.TekerlekliSandalye,false)),("SandalyeKati",Kural.Olustur(Profil.TekerlekliSandalye,true))}){
    var hp=N(H[h].noktalar); if(h=="WC"&&ad.StartsWith("Sandalye"))hp=new List<Nokta>{new Nokta(-39.6f,5.85f),new Nokta(-39.77f,22.45f)}; /* tekerlekli sandalye işaretli iki kapı */ if(h=="UST_KAT"&&ad!="Yuruyen"&&ad!="Yontem1")hp.RemoveAt(0);
    var r=k.RotaBul(bp,hp,kr);var r2=k.RotaBul(bp,hp,kr,true);var ih=ad=="Yontem1"?k.Ihlaller(r,Kural.Olustur(Profil.TekerlekliSandalye,true)):new List<string>();
    if(r.bulundu!=r2.bulundu||Math.Abs(r.maliyet-r2.maliyet)>0.02*Math.Max(1,r.maliyet))Console.WriteLine($"!! A* farkli {b}->{h} {ad} {r.maliyet} {r2.maliyet}");
    cik.Add(new{bas=b,hedef=h,yontem=ad,r.bulundu,r.kismi,r.neden,uz=r.uzunlukM,mal=r.maliyet,sari=r.sariOran,dar=r.enDarCm,kapi=r.kapilar.Select(x=>x.id).ToArray(),ms=r.sureMs,msA=r2.sureMs,acilan=r.acilanHucre,acilanA=r2.acilanHucre,cizgi=r.cizgi.SelectMany(p=>new[]{p.x,p.z}).ToArray(),adim=r.adimlar.Select(x=>x.metin).ToArray(),ihlal=ih.ToArray(),hs=r.hedefSirasi});
   }}
  File.WriteAllText(a[1],JsonSerializer.Serialize(cik));Console.WriteLine(cik.Count+" rota yazildi");
 }}
