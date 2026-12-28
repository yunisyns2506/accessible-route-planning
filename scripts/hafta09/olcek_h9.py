"""Sahne ölçeği: kamera yolu ve SfM nokta derinlikleri (NEAR_PLANE seçimi için)."""
import sys
import numpy as np
import pycolmap

for tel in sys.argv[1:] or ["iphone11", "iphone18"]:
    r = pycolmap.Reconstruction(f"/content/alt/{tel}/train/sparse/0")
    P = np.array([p.xyz for p in r.points3D.values()])
    ims = list(r.images.values())
    C = np.array([im.projection_center() for im in ims])
    Z = []
    for im in ims[::20]:
        T = im.cam_from_world()
        Z.append((T.rotation.matrix() @ P[::20].T).T[:, 2] + T.translation[2])
    Z = np.concatenate(Z)
    Z = Z[Z > 0]
    yol = np.linalg.norm(np.diff(C, axis=0), axis=1)
    print(tel, "| kamera yolu", yol.sum().round(2), "| ardışık adım medyan", np.median(yol).round(4),
          "| kutu", np.ptp(C, 0).round(2), "| derinlik p0.1/p1/p5/p50",
          np.percentile(Z, [0.1, 1, 5, 50]).round(3))
