# Used for the pepperoni scan (see README: Scanning a dish). Run from the project root.
"""DISK + LightGlue features/matches written into a fresh COLMAP database (masked)."""
import sys, os, sqlite3, itertools, numpy as np, torch, cv2, kornia as K
from kornia.feature import DISK, LightGlueMatcher, laf_from_center_scale_ori
W = sys.argv[1]; LONG = int(sys.argv[2]) if len(sys.argv) > 2 else 1600
torch.set_num_threads(os.cpu_count())
disk = DISK.from_pretrained("depth").eval()
lg = LightGlueMatcher("disk").eval()
names = sorted(os.listdir(f"{W}/images"))
feats = {}
for n in names:
    img = cv2.imread(f"{W}/images/{n}")[:, :, ::-1]
    h, w = img.shape[:2]; s = LONG / max(h, w)
    im = cv2.resize(img, (round(w * s) // 16 * 16, round(h * s) // 16 * 16), interpolation=cv2.INTER_AREA)
    sx, sy = w / im.shape[1], h / im.shape[0]
    t = K.image_to_tensor(im.copy(), False).float() / 255
    with torch.no_grad():
        f = disk(t, n=8192, window_size=5, score_threshold=0.0, pad_if_not_divisible=True)[0]
    kp = f.keypoints.numpy(); m = cv2.imread(f"{W}/masks/{n}.png", 0)
    full = np.c_[(kp[:, 0] + 0.5) * sx - 0.5, (kp[:, 1] + 0.5) * sy - 0.5]
    keep = m[np.clip(full[:, 1].astype(int), 0, h - 1), np.clip(full[:, 0].astype(int), 0, w - 1)] > 0
    feats[n] = (torch.from_numpy(kp[keep]), f.descriptors[keep], full[keep], (h, w))
    print(n, keep.sum(), flush=True)
def pid(a, b):
    a, b = min(a, b), max(a, b); return a * 2147483647 + b
db = sqlite3.connect(f"{W}/db_lg.db")
# reuse cameras/images tables from the SIFT database (same intrinsics model)
src = sqlite3.connect(f"{W}/db.db")
schema = [r[0] for r in src.execute("select sql from sqlite_master where type='table' and sql not null and name not like 'sqlite_%'")]
for sq in schema: db.execute(sq)
for t in ("cameras", "images", "rigs", "rig_sensors", "frames", "frame_data"):
    try:
        rows = src.execute(f"select * from {t}").fetchall()
        if rows: db.executemany(f"insert into {t} values ({','.join('?'*len(rows[0]))})", rows)
    except sqlite3.OperationalError: pass
ids = {r[1]: r[0] for r in db.execute("select image_id,name from images")}
for n in names:
    kp = feats[n][2].astype(np.float32)
    db.execute("insert into keypoints values (?,?,?,?)", (ids[n], len(kp), 2, kp.tobytes()))
for a, b in itertools.combinations(names, 2):
    ka, da, _, (h, w) = feats[a]; kb, db_, _, _ = feats[b]
    lafa = laf_from_center_scale_ori(ka[None], torch.ones(1, len(ka), 1, 1))
    lafb = laf_from_center_scale_ori(kb[None], torch.ones(1, len(kb), 1, 1))
    with torch.no_grad():
        dist, idx = lg(da, db_, lafa, lafb, hw1=torch.tensor((h, w)), hw2=torch.tensor((h, w)))
    idx = idx.numpy().astype(np.uint32)
    if len(idx) < 15: continue
    i, j = ids[a], ids[b]
    if i > j: idx = idx[:, ::-1].copy(); i, j = j, i
    db.execute("insert into matches values (?,?,?,?)", (pid(i, j), len(idx), 2, idx.tobytes()))
    print(a, b, len(idx), flush=True)
db.commit()
