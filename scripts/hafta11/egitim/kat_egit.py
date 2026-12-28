"""Yeni bir çekimi eğitir: python3 kat_egit.py <ad> <video yolu> <kare sayısı> <en çok Gaussian> <adım> [SH 0-3, yazılmazsa 3] [eğitim yüksekliği 1440|2160] [SfM kaynağı: aynı videodan bitmiş parça adı]
İnsan görülen kareler (±0,6 sn) seçilmez; kareler gerçek 4K'da ölçülüp secim.py ile seçilir, hızlı dönüşteki bulanık kareler atılır.
Hafta 8'in denenmiş hattını (hat_h8.py) 'koridor' yolundan, yalnız ad/video/sayı değiştirerek çalıştırır. Çıktı: Hafta 11 Çalışmaları/cekim/<ad>/"""
import shutil,subprocess,sys
from pathlib import Path
def uyarla(s,ad,video,kare,cap,adim,sh=3,boy=1440):
    D=[('IS = sys.argv[1]\nassert IS in ("duman", "sinif", "koridor"), IS',f'IS = {ad!r}'),
       ('VIDEO = CEK / ("A001_12011234_C002.mov" if IS == "koridor" else "A001_12011214_C001.mov")',f'VIDEO = Path({video!r})'),
       ('DRIVE = H8 / "derslik3" / IS','DRIVE = Path("/content/drive/MyDrive/Hafta 11 Çalışmaları/cekim") / IS'),
       ('ROOT = Path("/content/h8w")','ROOT = Path("/content/cekim")'),
       ('N_KARE = {"duman": 80, "sinif": 1500, "koridor": 450}[IS]',f'N_KARE = {kare}'),
       ('"koridor": {"koridor": {"cap": 3000000, "adim": 60000}}}[IS]',f'}}.get(IS, {{IS: {{"cap": {cap}, "adim": {adim}, "ek": ["--sh-degree", "{sh}"]}}}})'),
       ('if IS == "koridor":   # sınıfın','if False:   # sınıfın'),
       ('if IS == "koridor":\n    VERI["koridor"] = veri_kur("koridor", M_VID, False)','if True:\n    VERI[IS] = veri_kur(IS, M_VID, False)'),
       ('(2560, 1440)   # video kareleri',f'({boy*16//9}, {boy})   # video kareleri'),
       ('s = np.asarray(sharp, float)','s = np.load(LOGS / "ayrinti.npy")'),
       ('n = len(m)\n','n = len(m)\n        ins = np.zeros(n, bool); PAY = round(.6 * FPS)\n        for i in json.loads((LOGS / "insan.json").read_text())["insan"]:\n            ins[max(0, i - PAY):i + PAY + 1] = True\n        if len(s) != n:\n            say(f"HATA 4K ölçüm {len(s)} kare, analiz {n}"); bitir("HATA")\n        if ins.all():\n            say("HATA her karede insan var"); bitir("HATA")\n'),
       ('"N_istenen": N_KARE,','"N_istenen": N_KARE, "insan_atilan_yuzde": round(float(ins.mean() * 100), 1), "en_uzun_bosluk_sn": round(float(np.max(np.diff(secim))) / FPS, 2),'),
       ('ESIK = round(15 * 30 / FPS, 2)','ESIK = round(12 * 30 / FPS, 2)'),
       ('fl = sorted(BT.glob("ayar_h8*.json"))','fl = []'),
       ('    ad_l = [f"{i + 1:04d}_','    import gercek_kare as GK; secim = GK.gercek(V, secim)   # analiz boşluğu tekrar kareyle dolduruyor, çıkarma doldurmuyor\n    ad_l = [f"{i + 1:04d}_'),
       ('SP = S / "sparse_video"; SP.mkdir(exist_ok=True)','SP = S / "sparse_video"; SP.mkdir(exist_ok=True)\nif not (LOGS / "sfm_mapper.bitti").exists():\n    say(subprocess.check_output([sys.executable, "/content/ag_suz.py", IS], text=True).strip())'),
       ('M_SON = M_VID\nif FOTOLU','if (ms[0][0]["kamera_kayitli"] or 0) < 0.8 * len(VID_AD):\n    say("HATA kareler tek modelde birleşmedi, eğitim başlatılmadı"); bitir("HATA")\nM_SON = M_VID\nif FOTOLU')]
    a=s.index('        w = np.clip(m, 0, 3 * med)');b=s.index('        ms, ss = m[secim]')
    s=s[:a]+'        sys.path.insert(0, "/content"); import secim as SECIM; secim = SECIM.sec_n(m, s, N_KARE, FPS, ins)\n'+s[b:]
    for a,b in D:
        if s.count(a)!=1: raise SystemExit(f'HATA hat_h8.py beklenen satır yok ({s.count(a)}): {a[:60]}')
        s=s.replace(a,b)
    return s
if __name__=='__main__':
    ad,video,kare,cap,adim=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:6]);sh=int(sys.argv[6]) if len(sys.argv)>6 else 3;kare=min(kare,940)   # COLMAP 1000 karenin üstünde her genel düzeltmeyi 3 dk yerine 40-100 dk yapıyor
    boy=int(sys.argv[7]) if len(sys.argv)>7 else 1440;kay=sys.argv[8] if len(sys.argv)>8 else ''
    if boy not in(1440,2160): raise SystemExit('yükseklik 1440 ya da 2160 olmalı')
    if sh not in range(4): raise SystemExit('SH derecesi 0-3 olmalı')
    if ad in('duman','sinif','koridor') or not ad.replace('_','').isalnum(): raise SystemExit('ad yalnız harf/rakam/_ olmalı; duman, sinif, koridor kullanılmaz')
    if not Path(video).exists(): raise SystemExit(f'video yok: {video}')
    BT=Path('/content/drive/MyDrive/Hafta 11 Çalışmaları/betikler');h=BT/'hat_h8.py';p=Path(f'/content/egit_{ad}.py');p.write_text(uyarla(h.read_text(),ad,video,kare,cap,adim,sh,boy))
    if not Path('/content/h8/bin/spirula').exists():
        K=BT/'kurulum_h9.sh';subprocess.check_call(['bash',str(K),'/content/kurulum_log']);Path('/content/h8/bin').mkdir(parents=True,exist_ok=True)
        subprocess.check_call('cp -r /content/h9/bin/. /content/h8/bin/',shell=True)
    w=Path('/content/cekim')/ad;sz=BT.parent.parent/'Hafta 8 Çalışmaları/derslik3/koridor/sfm/vocab_tree_loma.bin'   # aynı binanın hazır sözlüğü: video başına ~30 dk kazanç
    if sz.exists() and not (w/'logs/sfm_sozluk.bitti').exists():
        for d in('sfm','logs'): (w/d).mkdir(parents=True,exist_ok=True)
        shutil.copy(sz,w/'sfm');(w/'logs/sfm_sozluk.bitti').write_text('{"dk":0,"hazir":true}')
    d=BT.parent/'cekim'/ad;(w/'logs').mkdir(parents=True,exist_ok=True)
    if kay and not (w/'logs/sfm_mapper.bitti').exists():   # aynı video ve kare sayısı -> aynı kareler, SfM tekrar edilmez
        k=w.parent/kay
        if not (k/'logs/sfm_mapper.bitti').exists(): raise SystemExit(f'SfM kaynağı hazır değil: {k}')
        shutil.copytree(k/'sfm',w/'sfm',dirs_exist_ok=True);shutil.copytree(k/'logs/video_analiz',w/'logs/video_analiz',dirs_exist_ok=True)
        for q in [*(k/'logs').glob('sfm_*.bitti'),k/'logs/analiz.bitti',k/'logs/insan.json',k/'logs/ayrinti.npy']: shutil.copy(q,w/'logs')
    if not (w/'logs/insan.json').exists():
        d.mkdir(parents=True,exist_ok=True);subprocess.check_call([sys.executable,'-u','/content/insan_tara.py',video,str(w/'logs/insan.json'),str(d/'insan.jpg')])
    if not (w/'logs/ayrinti.npy').exists(): subprocess.check_call([sys.executable,'-u','/content/keskin_4k.py',video,str(w/'logs/ayrinti.npy')])
    for k in('logs','sfm','outputs','outputs_yedek',f'veri/{ad}'): (d/k).mkdir(parents=True,exist_ok=True)   # rsync ara klasör açmıyor, yoksa sessizce kopyalamaz
    rc=subprocess.call([sys.executable,'-u',str(p)])
    if kay and not rc and (w/'logs/secilen_kareler.csv').read_text()!=(w.parent/kay/'logs/secilen_kareler.csv').read_text(): sys.exit('HATA: kareler SfM kaynağından farklı')
    y=w/'outputs'/ad
    if rc: sys.exit(rc)
    subprocess.check_call(['rsync','-a','--exclude','images_*',f'{y}/',f"{d/'outputs'/ad}/"])
    f=sorted(y.glob('step-*.ckpt/splat.ply'));u=[d/'outputs'/ad/q.relative_to(y) for q in f]
    if not f or any(not b.exists() or b.stat().st_size!=q.stat().st_size for q,b in zip(f,u)): sys.exit("HATA: model Drive'a kopyalanamadı, OTURUMU KAPATMA")
    print('MODEL DRIVE\'DA:',u[-1],flush=True)
