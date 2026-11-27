"""Rectify one photo of a scanned pizza into a straight-down (orthographic) view.

Input is a COLMAP reconstruction of the phone photos:
  photos -> SAM masks -> DISK+LightGlue matches -> COLMAP mapper -> image_undistorter
  -> patch_match_stereo -> stereo_fusion (dense/fused.ply)
The tray plane is the plane of the camera ring and the pizza centre is the ring's axis.
The chosen photo (the sharpest, most top-down one) is reprojected onto a plane at the
pizza's top height, giving scans/<slug>/ortho.jpg + mask.png. From there the pizza goes
through the normal pipeline (estimate_depth.py, prepare_textures.py) at a higher
resolution than the menu photos.

Usage: python scripts/scan_ortho.py <slug> <colmap_work_dir> <photo_name> [plane_z]
  colmap_work_dir holds images/, masks/<photo>.png, dense/fused.ply and dense/sparse_txt/
  plane_z: height of the reprojection plane above the tray, in COLMAP units (default 0.13)
"""
import os
import sys

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_model(path):
    cams, imgs = {}, []
    for l in open(os.path.join(path, "cameras.txt")):
        if l.startswith("#") or not l.strip():
            continue
        p = l.split(); prm = list(map(float, p[4:]))
        f, cx, cy = (prm[0], prm[2], prm[3]) if p[1] == "PINHOLE" else (prm[0], prm[1], prm[2])
        cams[int(p[0])] = (int(p[2]), np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]))
    lines = [l for l in open(os.path.join(path, "images.txt")) if not l.startswith("#")]
    for l in lines[::2]:
        p = l.split()
        if len(p) < 10:
            continue
        q = list(map(float, p[1:5]))
        imgs.append({"name": p[9], "cam": int(p[8]), "t": np.array(list(map(float, p[5:8]))),
                     "R": Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()})
    return cams, imgs


def read_ply_xyz(path):
    with open(path, "rb") as f:
        props, n = [], 0
        while (l := f.readline().decode().strip()) != "end_header":
            if l.startswith("element vertex"):
                n = int(l.split()[-1])
            elif l.startswith("property"):
                props.append((l.split()[2], {"float": "f4", "double": "f8", "uchar": "u1"}[l.split()[1]]))
        a = np.frombuffer(f.read(), np.dtype(props), n)
    return np.c_[a["x"], a["y"], a["z"]].astype(np.float64)


def main(slug, work, photo, z=0.13, N=3000):
    cams, imgs = read_model(os.path.join(work, "dense", "sparse_txt"))
    X = read_ply_xyz(os.path.join(work, "dense", "fused.ply"))
    C = np.array([-im["R"].T @ im["t"] for im in imgs])
    # frame: z = normal of the camera ring, pointing towards the cameras
    c0 = C.mean(0)
    _, _, Vt = np.linalg.svd(C - c0)
    med = np.median(X, 0)
    up = Vt[2] if np.dot(Vt[2], c0 - med) > 0 else -Vt[2]
    ex = np.cross(up, [1, 0, 0]); ex /= np.linalg.norm(ex); ey = np.cross(up, ex)
    Rw = np.stack([ex, ey, up])
    # pizza centre = axis of the circle the cameras lie on
    d = (C - c0) @ Rw[:2].T
    D, E, F = np.linalg.lstsq(np.c_[d, np.ones(len(d))], -(d ** 2).sum(1), rcond=None)[0]
    axis = np.array([-D / 2, -E / 2]) - (med - c0) @ Rw[:2].T
    L = (X - med) @ Rw.T
    L[:, :2] -= axis
    z0 = np.percentile(L[:, 2], 2)                      # tray level
    L[:, 2] -= z0
    ext = np.percentile(np.hypot(L[:, 0], L[:, 1]), 97) * 1.3 * 0.95
    g = (np.arange(N) + .5) / N * 2 * ext - ext
    GX, GY = np.meshgrid(g, -g)
    P = np.stack([GX, GY, np.full_like(GX, z)], -1).reshape(-1, 3)
    P[:, :2] += axis; P[:, 2] += z0
    Wp = P @ Rw + med
    im = next(i for i in imgs if i["name"] == photo)
    w_, K = cams[im["cam"]]
    img = cv2.imread(os.path.join(work, "images", photo))
    K = K.copy(); K[:2] *= img.shape[1] / w_
    Xc = Wp @ im["R"].T + im["t"]
    uv = (Xc @ K.T)[:, :2] / Xc[:, 2:3]
    u = uv[:, 0].reshape(N, N).astype(np.float32); v = uv[:, 1].reshape(N, N).astype(np.float32)
    out = os.path.join(ROOT, "scans", slug)
    os.makedirs(out, exist_ok=True)
    cv2.imwrite(os.path.join(out, "ortho.jpg"), cv2.remap(img, u, v, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE),
                [cv2.IMWRITE_JPEG_QUALITY, 95])
    m = cv2.imread(os.path.join(work, "masks", photo + ".png"), 0)
    m = cv2.remap(m, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 127
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    m = lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    cv2.imwrite(os.path.join(out, "mask.png"), m.astype(np.uint8) * 255)
    print("written", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 0.13)
