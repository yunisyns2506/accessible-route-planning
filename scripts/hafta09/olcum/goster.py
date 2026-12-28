"""Görsel kontrol: bozulmasız kare + 100 px ızgara (orijinal piksel koordinatları), isteğe bağlı çokgen/nokta çizimi."""
import cv2, numpy as np


def izgara(img, olcek=0.6667, adim=100, kirp=None):
    im = img.copy()
    if kirp is not None:
        x0, y0, x1, y1 = kirp; im = im[y0:y1, x0:x1]
    else: x0 = y0 = 0
    H, W = im.shape[:2]; im = cv2.resize(im, (int(W * olcek), int(H * olcek)), interpolation=cv2.INTER_AREA)
    for x in range((x0 // adim + 1) * adim, x0 + W, adim):
        u = int((x - x0) * olcek); cv2.line(im, (u, 0), (u, im.shape[0]), (0, 255, 255), 1)
        cv2.putText(im, str(x), (u + 2, 14), 0, 0.42, (0, 255, 255), 1)
    for y in range((y0 // adim + 1) * adim, y0 + H, adim):
        v = int((y - y0) * olcek); cv2.line(im, (0, v), (im.shape[1], v), (0, 255, 255), 1)
        cv2.putText(im, str(y), (2, v - 2), 0, 0.42, (0, 255, 255), 1)
    return im


def ciz(img, cokgenler=(), noktalar=(), renk=(0, 0, 255), kalin=2, yazi=None):
    im = img.copy()
    for q in cokgenler:
        q = np.asarray(q)
        if np.isnan(q).any(): continue
        cv2.polylines(im, [np.round(q).astype(np.int32)], True, renk, kalin, cv2.LINE_AA)
    for p in noktalar:
        if np.isnan(p).any(): continue
        cv2.circle(im, (int(round(p[0])), int(round(p[1]))), 5, renk, 2)
    if yazi: cv2.putText(im, yazi, (20, 50), 0, 1.4, renk, 3)
    return im
