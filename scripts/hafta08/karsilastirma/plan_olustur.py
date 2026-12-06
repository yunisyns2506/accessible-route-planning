"""Render planı (plan_colab.json, plan_yerel.json): hangi model, hangi .ply, referans kameradan modele hangi dönüşüm.

Kareler kare_secimi.json'dan okunur ({grup: [kare, ...]}). Yerelde çalıştırılır; Colab yolları sabittir.
"""
import json
from pathlib import Path

BURA = Path(__file__).parent
KS = json.loads((BURA / 'kare_secimi.json').read_text())
MD = '/content/drive/MyDrive'
H5, H6, H7, H8 = f'{MD}/hafta5_derslik4', f'{MD}/Hafta 6 Çalışmaları', f'{MD}/Hafta 7 Çalışmaları', f'{MD}/Hafta 8 Çalışmaları'
C2, KOR = f'{H6}/derslik4_cekim2', f'{H6}/derslik4_koridor'
SB, SS, SK, TR = f'{H7}/spirula_birlesik', f'{H7}/spirula_sinif/outputs', f'{H7}/spirula_koridor/outputs', f'{H8}/tarama/outputs_yedek'
U_SON = f'{H6}/birlesik/birlesik_sinif1440_koridor_unity.ply'  # son metrik Unity çerçevesi (212,51 cm/birim)


def ns(kok, kosu, zaman):
    return dict(ply=f'{kok}/runs/{kosu}/export/splat.ply', dp=f'{kok}/runs/{kosu}/{kosu}/splatfacto/{zaman}/dataparser_transforms.json',
                tf=f'{kok}/ns/{kosu}/transforms.json')


def sp(kok, ad, adim=80000):
    return dict(ply=f'{kok}/{ad}/step-{adim:09d}.ckpt/splat.ply', wft=f'{kok}/{ad}/scene_transform.json')


# ---- Derslik 4, çekim 2 (06.11): referans = eski COLMAP (LoMa inc, 1500/1500), kareler frames_1080
B3 = sp(SS, 'sinif_b3')
COLMAP_C2_U = [{'wft_ters': B3['wft']}, {'birlestir': f'{SB}/birlestir_b3k.json', 'anahtar': 'sinif'}]  # eski COLMAP -> Unity (son)
E0, E0H2 = ns(C2, 'loma_sequential_loop_incremental', '2026-11-06_181548'), ns(C2, 'loma_sequential_loop_incremental_H2', '2026-11-06_193116')
E0B = ns(C2, 'loma_sequential_loop_incremental_1440_big_H2', '2026-11-07_172359')
E1 = ns(f'{H7}/derslik4_e1', 'loma_sequential_loop_incremental_H2', '2026-11-12_125907')
K1 = ns(f'{H6}/derslik4', 'loma_sequential_loop_incremental_F', '2026-11-05_182141')  # 2. (geçerli) koşu


def spirula_u(ad, js, anahtar='sinif', kok=SS, adim=80000):
    return dict(ply=sp(kok, ad, adim)['ply'], donusum=COLMAP_C2_U + [{'birlestir_ters': f'{SB}/{js}', 'anahtar': anahtar}])


c2 = {'kaynak': {'tur': 'colmap', 'sparse': f'{C2}/sfm/loma/sequential_loop/incremental/sparse/1', 'kareler_klasoru': f'{C2}/frames_1080'},
      'kareler': KS['c2'], 'modeller': [
          dict(kod='E0', ad='Hafta 6 taban (splatfacto 30k, 1080p)', ply=E0['ply'], donusum=[{'ns_dp': E0['dp']}]),
          dict(kod='E0H2', ad='Hafta 6 H2 pozlama düzeltmesi', ply=E0H2['ply'], donusum=[{'ns_dp': E0H2['dp']}]),
          dict(kod='E0B', ad='Hafta 6 1440p big + H2', ply=E0B['ply'], donusum=[{'ns_dp': E0B['dp']}]),
          dict(kod='E1', ad='Hafta 7 E1 kapsam tabanlı kare seçimi', ply=E1['ply'], kamera={'tur': 'ns', 'transforms': E1['tf'], 'dataparser': E1['dp']},
               ad_esle={'0300': '0071360', '0550': '0130990', '0610': '0145540', '1150': '0274290'}),  # md5 ile eşleştirildi
          dict(kod='SP0', ad='Hafta 7 Spirula ultra (3 M)', **spirula_u('sinif_ultra', 'birlestir.json')),
          dict(kod='SPY1', ad='Hafta 7 Y1 budama + ince ayar', **spirula_u('sinif_y1', 'birlestir_y1.json', adim=10000)),
          dict(kod='SPB1', ad='Hafta 7 B1 baştan 800k', **spirula_u('sinif_b1', 'birlestir_b1k.json')),
          dict(kod='SPB2', ad='Hafta 7 B2 derinlik/normal + floater', **spirula_u('sinif_b2', 'birlestir_b2k.json')),
          dict(kod='SPB3', ad='Hafta 7 B3 eski kareler + eski SfM', ply=B3['ply'], donusum=[{'wft_ters': B3['wft']}]),
          dict(kod='T3', ad='Hafta 8 c3m_80k (3 M)', ply=sp(TR, 'c3m_80k')['ply'], donusum=[{'wft_ters': sp(TR, 'c3m_80k')['wft']}]),
          dict(kod='T6', ad='Hafta 8 c6m_100k (6 M)', ply=sp(TR, 'c6m_100k', 100000)['ply'], donusum=[{'wft_ters': sp(TR, 'c6m_100k')['wft']}]),
          # birleşik Unity modelleri (son çerçeve) aynı karelerden
          dict(kod='U1', ad='Hafta 6 birleşik 1080 + koridor', ply=f'{H6}/birlesik/birlesik_sinif1080_koridor_unity.ply', donusum=COLMAP_C2_U),
          dict(kod='U2', ad='Hafta 6 birleşik 1440 + gerçek zemin', ply=f'{H6}/birlesik/birlesik_sinif1440_koridor_gercek_zemin_unity.ply', donusum=COLMAP_C2_U),
          dict(kod='U8', ad='Hafta 7 B3K (son Unity modeli)', ply=f'{SB}/birlesik_spirula_b3k_unity.ply', donusum=COLMAP_C2_U),
      ]}

# ---- Derslik 4, hafta 6 ilk tekrar çekimi (05.11, 1×): kendi kareleri
k1 = {'kaynak': {'tur': 'ns', 'transforms': K1['tf'], 'dataparser': K1['dp'], 'kareler_klasoru': f'{H6}/derslik4/frames_1080'},
      'kareler': KS.get('k1', []), 'modeller': [dict(kod='K1', ad='Hafta 6 1× lens çekimi (05.11)', ply=K1['ply'])]}

# ---- Derslik 4, hafta 5: referans = LoMa incremental COLMAP, kareler videodan çıkarıldı
D = {k: ns(H5, r, z) for k, r, z in [('D1', 'loma_sequential_loop_incremental', '2026-10-23_164643'),
                                     ('D2', 'loma_sequential_loop_hierarchical_leaf250', '2026-10-23_171728'),
                                     ('D3', 'sift_exhaustive_incremental', '2026-10-26_034423'),
                                     ('D4', 'loma_sequential_loop_incremental_1440_big', '2026-10-24_162653'),
                                     ('D5', 'loma_sequential_loop_incremental_4k_big', '2026-10-24_183036'),
                                     ('D6', 'loma_sequential_loop_incremental_H', '2026-10-25_162939'),
                                     ('D7', 'loma_sequential_loop_incremental_H2', '2026-10-25_181726'),
                                     ('D9', 'loma_sequential_loop_incremental_1440_big_H2', '2026-10-26_101523')]}
D['D8'] = dict(ply=f'{H5}/runs/loma_DN/export/splat.ply', dp=f'{H5}/runs/loma_DN/loma_DN/dn-splatter/2026-10-25_205616/dataparser_transforms.json')
AD5 = {'D1': 'LoMa inc 1080p (taban)', 'D2': 'LoMa hierarchical', 'D3': 'SIFT exhaustive', 'D4': '1440p big', 'D5': '4K big',
       'D6': 'H: pozlama + kamera opt', 'D7': 'H2: pozlama düzeltmesi', 'D8': 'DN-Splatter', 'D9': '1440p big + H2'}
h5m = []
for k in ['D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9']:
    m = dict(kod=k, ad=f'Hafta 5 {AD5[k]}', ply=D[k]['ply'])
    if k in ('D2', 'D3'): m['kamera'] = {'tur': 'ns', 'transforms': D[k]['tf'], 'dataparser': D[k]['dp']}  # kendi SfM'i
    else: m['donusum'] = [{'ns_dp': D[k]['dp']}]
    h5m.append(m)
h5 = {'kaynak': {'tur': 'colmap', 'sparse': f'{H5}/sfm/loma/sequential_loop/incremental/sparse/0', 'kareler_klasoru': f'{H8}/model_karsilastirma/kareler_h5'},
      'kareler': KS['h5'], 'modeller': h5m}

# ---- Koridor: referans = hafta 6 koridor COLMAP; Spirula koridorları son Unity çerçevesi üzerinden
R1, R2 = ns(KOR, 'loma_sequential_loop_incremental_1440_big', '2026-11-07_135415'), ns(KOR, 'loma_sequential_loop_incremental_1440_big_H2', '2026-11-07_151456')
KOR_U = [{'ns_dp': R2['dp']}, {'eslestir': [R2['ply'], U_SON]}]  # koridor COLMAP -> R2 -> son Unity çerçevesi


def spk(ad, js, adim=80000):
    return dict(ply=sp(SK, ad, adim)['ply'], donusum=KOR_U + [{'birlestir_ters': f'{SB}/{js}', 'anahtar': 'koridor'}])


kor = {'kaynak': {'tur': 'colmap', 'sparse': f'{KOR}/sfm/loma/sequential_loop/incremental/sparse/0', 'kareler_klasoru': f'{KOR}/frames_1080'},
       'kareler': KS['koridor'], 'modeller': [
           dict(kod='R1', ad='Hafta 6 koridor 1440p big', ply=R1['ply'], donusum=[{'ns_dp': R1['dp']}]),
           dict(kod='R2', ad='Hafta 6 koridor 1440p big + H2', ply=R2['ply'], donusum=[{'ns_dp': R2['dp']}]),
           dict(kod='R3', ad='Hafta 7 Spirula koridor ultra', **spk('koridor_ultra', 'birlestir.json')),
           dict(kod='R4', ad='Hafta 7 koridor Y1', **spk('koridor_y1', 'birlestir_y1.json', 10000)),
           dict(kod='R5', ad='Hafta 7 koridor B1', **spk('koridor_b1', 'birlestir_b1k.json')),
           dict(kod='R6', ad='Hafta 7 koridor B2 (B3K içinde)', **spk('koridor_b2', 'birlestir_b2k.json')),
       ]}

# ---- Birleşik Unity modelleri: Unity'deki FPS ölçüm pozları (gerçek kare yok)
POZ = {'poz1': [[-1, 1.6, 0.5], [5, -82, 0]], 'poz2': [[9, 1.6, -6.5], [10, -57, 0]], 'poz3': [[-9, 1.6, 2], [10, 90, 0]],
       'kursu_karsi': [[-9.0, 1.6, 3.3], [18.43, -90, 0]], 'poz5': [[-17.75, 1.6, 0], [0, 0, 0]]}
UNI = [('U1', 'Hafta 6 birleşik 1080 + koridor', f'{H6}/birlesik/birlesik_sinif1080_koridor_unity.ply'),
       ('U2', 'Hafta 6 birleşik 1440 + gerçek zemin', f'{H6}/birlesik/birlesik_sinif1440_koridor_gercek_zemin_unity.ply'),
       ('U3', 'Hafta 7 Spirula TAM (4,46 M)', f'{SB}/birlesik_spirula_unity.ply'),
       ('U4', 'Hafta 7 budanmış SH3 (2,69 M)', f'{SB}/birlesik_spirula_budanmis_sh3_unity.ply'),
       ('U5', 'Hafta 7 Y1', f'{SB}/birlesik_spirula_y1_unity.ply'), ('U6', 'Hafta 7 B1K', f'{SB}/birlesik_spirula_b1k_unity.ply'),
       ('U7', 'Hafta 7 B2K', f'{SB}/birlesik_spirula_b2k_unity.ply'), ('U8', 'Hafta 7 B3K (son)', f'{SB}/birlesik_spirula_b3k_unity.ply')]
uni = {'kaynak': {'tur': 'unity', 'pozlar': {k: POZ[k] for k in KS.get('unity', list(POZ))}, 'W': 1920, 'H': 1080, 'dikey_fov': 60},
       'modeller': [dict(kod=k, ad=a, ply=p) for k, a, p in UNI]}

# ---- Gelişim: hafta 5 ve 05.11 modelleri 2. çekimin karelerine taşınır.
# Zincir: 2. çekim COLMAP -> son Unity çerçevesi -> (ICP, yalnız 90° dönüşler) o çekimin Unity .ply'si -> (birebir eşleştirme) o modelin
# kendi .ply'si -> nerfstudio dataparser zinciri. Aynı karelerle farklı SfM'li modellere ortak kamera merkezleriyle geçilir.
U_SINIF = f'{SB}/sinif_spirula_b3k_unity.ply'
H5U = f'{H5}/unity/derslik4_1440big_unity.ply'          # D4'ten üretildi
H6U = f'{H6}/derslik4/runs/unity/derslik4_h6_unity.ply'  # 05.11 çekiminin Unity .ply'si
K1b = ns(f'{H6}/derslik4', 'loma_sequential_loop_incremental', '2026-11-05_174549')  # aynı SfM, 1. koşu
cam = lambda x: {'transforms': x['tf'], 'dataparser': x['dp']}  # noqa: E731
H5_D4 = COLMAP_C2_U + [{'icp_unity_ters': [H5U, U_SINIF]}, {'eslestir_ters': [D['D4']['ply'], H5U]}]
for k in ['D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9']:
    if k in ('D2', 'D3'):
        d = H5_D4 + [{'kamera_esle': [cam(D['D4']), cam(D[k])]}]
    else:
        d = H5_D4 + [{'ns_dp_ters': D['D4']['dp']}, {'ns_dp': D[k]['dp']}]
    c2['modeller'].append(dict(kod=f'H5{k}', ad=f'Hafta 5 {AD5[k]}', ply=D[k]['ply'], donusum=d))
c2['modeller'].append(dict(kod='K1', ad='Hafta 6 1× lens çekimi (05.11)', ply=K1['ply'],
                           donusum=COLMAP_C2_U + [{'icp_unity_ters': [H6U, U_SINIF]}, {'eslestir_ters': [K1['ply'], H6U]}]))  # H6U, 2. koşudan

# Spirula (B3, c3m, c6m) test bölmesi --eval-mode interval 10: 0 tabanlı her 10. kare = 0001, 0011, ... (E0'ın test kareleri 0010, 0020, ...).
# Bu yüzden aynı modeller bir de hemen yandaki Spirula test karelerinden çizilir; her model kendi test karesinde değerlendirilir.
c2b = dict(c2, kareler=KS['c2b'], modeller=[m for m in c2['modeller'] if m['kod'] != 'E1'])
plan = {'cikti': f'{H8}/model_karsilastirma/render', 'gruplar': {'c2': c2, 'c2b': c2b, 'h5': h5, 'koridor': kor, 'birlesik': uni}}
if KS.get('k1'): plan['gruplar']['k1'] = k1
(BURA / 'plan_colab.json').write_text(json.dumps(plan, indent=1, ensure_ascii=False))

# ---- Yerel: sınıf-01 (hafta 3 ve 4), RTX 2060
Y = Path(__file__).resolve().parents[3]; S1 = Y / 'data/sinif-01'


def yerel_dp(kosu, alt=''):
    return str(next((Y / 'runs/sinif-01' / alt / kosu).rglob('dataparser_transforms.json')))


G = [('S1', 'G1_varsayilan', 'Hafta 3 G1 varsayılan (15k)', 'classic'), ('S2', 'G2_antialiased', 'Hafta 3 G2 antialiased (15k)', 'antialiased'),
     ('S3', 'G2_antialiased_30k', 'Hafta 3 G2 antialiased 30k', 'antialiased'), ('S4', 'G3_scalereg', 'Hafta 3 G3 ölçek düzenleme', 'classic'),
     ('S5', 'G4_camopt', 'Hafta 3 G4 kamera opt', 'classic'), ('S6', 'G5_big', 'Hafta 3 G5 big', 'classic'),
     ('S7', 'G6_tamcozunurluk', 'Hafta 3 G6 tam çözünürlük', 'classic')]
H4 = [('S8', 'sift_exhaustive_incremental', 'Hafta 4 SIFT exhaustive inc'), ('S9', 'loma_sequential_incremental', 'Hafta 4 LoMa sequential inc'),
      ('S10', 'aliked_sequential_loop_incremental', 'Hafta 4 ALIKED seq+döngü inc')]
s1m = [dict(kod=k, ad=a, ply=str(Y / f'models/sinif-01_{r}/splat.ply'), mod=md, donusum=[{'ns_dp_ters': yerel_dp('G1_varsayilan')}, {'ns_dp': yerel_dp(r)}]) for k, r, a, md in G]  # referans G1 çerçevesinde
s1m += [dict(kod=k, ad=a, ply=str(Y / f'models/sinif-01_h04_{r}/splat.ply'),
             kamera={'tur': 'ns', 'transforms': str(S1 / f'hafta-04/ns/{r}/transforms.json'), 'dataparser': yerel_dp(r, 'hafta-04')}) for k, r, a in H4]
yerel = {'cikti': str(Y / 'experiments/hafta-08_model_karsilastirma/render'),
         'gruplar': {'sinif01': {'kaynak': {'tur': 'ns', 'transforms': str(S1 / 'sfm_exhaustive/transforms.json'), 'dataparser': yerel_dp('G1_varsayilan'),
                                            'kareler_klasoru': str(S1 / 'sfm_exhaustive/images')},
                                 'kareler': KS.get('sinif01', []), 'modeller': s1m}}}
(BURA / 'plan_yerel.json').write_text(json.dumps(yerel, indent=1, ensure_ascii=False))
print('plan_colab.json + plan_yerel.json yazıldı')
