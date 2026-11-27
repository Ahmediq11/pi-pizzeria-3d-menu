# Used for the pepperoni scan (see README: Scanning a dish). Run from the project root.
"""Extra matches for pairs the plain matcher missed: rotate image B in-plane around the pizza
centre (the tray was turned between shots), match, map keypoints back, add to db_lg.db."""
import sys, os, sqlite3, numpy as np, torch, cv2, kornia as K
from kornia.feature import DISK, LightGlueMatcher, laf_from_center_scale_ori
W = sys.argv[1]; pairs = [p.split("-") for p in sys.argv[2:]]
disk = DISK.from_pretrained("depth").eval(); lg = LightGlueMatcher("disk").eval()
LONG = 1600
def load(n, ang=0.0):
    img = cv2.imread(f"{W}/images/{n}.jpg")[:, :, ::-1]; m = cv2.imread(f"{W}/masks/{n}.jpg.png", 0)
    h, w = img.shape[:2]; ys, xs = np.nonzero(m[::8, ::8]); c = (xs.mean() * 8, ys.mean() * 8)
    R = cv2.getRotationMatrix2D(c, ang, 1.0)
    img = cv2.warpAffine(img, R, (w, h)); m = cv2.warpAffine(m, R, (w, h))
    s = LONG / max(h, w); sz = (round(w * s) // 16 * 16, round(h * s) // 16 * 16)
    im = cv2.resize(np.ascontiguousarray(img), sz, interpolation=cv2.INTER_AREA)
    t = K.image_to_tensor(im, False).float() / 255
    with torch.no_grad(): f = disk(t, n=8192, window_size=5, score_threshold=0.0, pad_if_not_divisible=True)[0]
    kp = f.keypoints.numpy(); full = np.c_[(kp[:, 0] + .5) * w / sz[0] - .5, (kp[:, 1] + .5) * h / sz[1] - .5]
    keep = m[np.clip(full[:, 1].astype(int), 0, h - 1), np.clip(full[:, 0].astype(int), 0, w - 1)] > 0
    Ri = cv2.invertAffineTransform(R); orig = full[keep] @ Ri[:, :2].T + Ri[:, 2]
    return torch.from_numpy(kp[keep]), f.descriptors[keep], orig, (h, w)
def match(A, B):
    ka, da, _, hw = A; kb, dbb, _, _ = B
    la = laf_from_center_scale_ori(ka[None], torch.ones(1, len(ka), 1, 1)); lb = laf_from_center_scale_ori(kb[None], torch.ones(1, len(kb), 1, 1))
    with torch.no_grad(): _, idx = lg(da, dbb, la, lb, hw1=torch.tensor(hw), hw2=torch.tensor(hw))
    idx = idx.numpy()
    if len(idx) < 8: return idx, 0
    F, inl = cv2.findFundamentalMat(A[2][idx[:, 0]], B[2][idx[:, 1]], cv2.USAC_MAGSAC, 2.0, 0.999)
    return idx, int(inl.sum()) if inl is not None else 0
db = sqlite3.connect(f"{W}/db_lg.db"); ids = {r[1][:2]: r[0] for r in db.execute("select image_id,name from images")}
for a, b in pairs:
    A = load(a); best = (0, None, None)
    for ang in range(-90, 91, 15):
        B = load(b, ang); idx, n = match(A, B)
        if n > best[0]: best = (n, ang, (idx, B))
    n, ang = best[0], best[1]
    print(a, b, "angle", ang, "inliers", n, flush=True)
    if n < 40: continue
    idx, B = best[2]
    # append B's rotated-run keypoints as extra keypoints of image b, and A uses its own list
    kp_a = db.execute("select data from keypoints where image_id=?", (ids[a],)).fetchone()[0]
    kp_b = db.execute("select rows,data from keypoints where image_id=?", (ids[b],)).fetchone()
    old_b = np.frombuffer(kp_b[1], np.float32).reshape(-1, 2)
    old_a = np.frombuffer(kp_a, np.float32).reshape(-1, 2)
    na = len(old_a); new_a = np.vstack([old_a, A[2].astype(np.float32)])
    nb = len(old_b); new_b = np.vstack([old_b, B[2].astype(np.float32)])
    db.execute("update keypoints set rows=?, data=? where image_id=?", (len(new_a), new_a.tobytes(), ids[a]))
    db.execute("update keypoints set rows=?, data=? where image_id=?", (len(new_b), new_b.tobytes(), ids[b]))
    m = np.c_[idx[:, 0] + na, idx[:, 1] + nb].astype(np.uint32)
    i, j = ids[a], ids[b]
    if i > j: m = m[:, ::-1].copy(); i, j = j, i
    pid = i * 2147483647 + j
    db.execute("delete from matches where pair_id=?", (pid,))
    db.execute("insert into matches values (?,?,?,?)", (pid, len(m), 2, m.tobytes()))
    db.commit()
db.commit()
