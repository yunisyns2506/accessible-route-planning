"""COLMAP metin (TXT) modelini okur. Binary model için: colmap model_converter --output_type TXT"""
import numpy as np


def _rot(q):
    w, x, y, z = q
    return np.array([[1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * w * z, 2 * x * z + 2 * w * y],
                     [2 * x * y + 2 * w * z, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * w * x],
                     [2 * x * z - 2 * w * y, 2 * y * z + 2 * w * x, 1 - 2 * x * x - 2 * y * y]])


def oku(klasor):
    cams = {}
    for l in open(f"{klasor}/cameras.txt"):
        if l.startswith('#') or not l.strip(): continue
        p = l.split()
        cams[int(p[0])] = dict(model=p[1], w=int(p[2]), h=int(p[3]), params=np.array(list(map(float, p[4:]))))
    imgs = {}
    L = [l for l in open(f"{klasor}/images.txt") if not l.startswith('#')]
    for i in range(0, len(L) - 1, 2):
        p = L[i].split()
        if len(p) < 10: continue
        R = _rot(np.array(list(map(float, p[1:5])))); t = np.array(list(map(float, p[5:8])))
        pts = np.array(list(map(float, L[i + 1].split()))).reshape(-1, 3) if L[i + 1].strip() else np.zeros((0, 3))
        imgs[p[9]] = dict(R=R, t=t, cam=int(p[8]), C=-R.T @ t, xy=pts[:, :2], pid=pts[:, 2].astype(int))
    ids, P, err = [], [], []
    for l in open(f"{klasor}/points3D.txt"):
        if l.startswith('#') or not l.strip(): continue
        p = l.split(); ids.append(int(p[0])); P.append(list(map(float, p[1:4]))); err.append(float(p[7]))
    o = np.argsort(ids)
    return cams, imgs, np.array(ids)[o], np.array(P)[o], np.array(err)[o]
