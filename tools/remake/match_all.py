import glob, sys, itertools, time
import numpy as np, cv2
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import lsqr

import json; fs = json.load(open('/tmp/pool/keep.json'))
FS = 0.5  # feature scale
t0 = time.time()

def hud_mask(h, w):
    m = np.full((h, w), 255, np.uint8)
    m[:95] = 0; m[1035:] = 0
    m[:640, :100] = 0                # left rail
    m[:215, 1690:] = 0               # money
    m[790:, 1640:] = 0               # buttons
    cv2.circle(m, (960, 540), 45, 0, -1)  # crosshair
    return m

def valid_mask(img):
    h, w = img.shape[:2]
    m = hud_mask(h, w)
    b, g, r = [img[..., i].astype(int) for i in range(3)]
    fog = (r < 70) & (g < 80) & (b < 100)
    nl, lab, st, _ = cv2.connectedComponentsWithStats(fog.astype(np.uint8), 8)
    big = np.zeros(nl, bool); big[1:] = st[1:, cv2.CC_STAT_AREA] > 15000
    fog = cv2.dilate(big[lab].astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    m[fog] = 0
    return m

imgs, masks, kps, des = [], [], [], []
sift = cv2.SIFT_create(nfeatures=2500)
for f in fs:
    im = cv2.imread(f)
    mk = valid_mask(im)
    imgs.append(im); masks.append(mk)
    sm = cv2.resize(im, None, fx=FS, fy=FS, interpolation=cv2.INTER_AREA)
    smk = cv2.resize(mk, None, fx=FS, fy=FS, interpolation=cv2.INTER_NEAREST)
    k, d = sift.detectAndCompute(cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY), smk)
    kps.append(np.float32([p.pt for p in k]) / FS if k else np.zeros((0, 2), np.float32)); des.append(d)
print('features done', round(time.time() - t0), 's', [len(k) for k in kps][:10])

flann = cv2.FlannBasedMatcher({'algorithm': 1, 'trees': 4}, {'checks': 40})
edges = []
n = len(fs)
for i, j in itertools.combinations(range(n), 2):
    if des[i] is None or des[j] is None or len(des[i]) < 30 or len(des[j]) < 30: continue
    mm = flann.knnMatch(des[i], des[j], k=2)
    good = [a for a, b in (x for x in mm if len(x) == 2) if a.distance < 0.78 * b.distance]
    if len(good) < 15: continue
    p = kps[i][[g.queryIdx for g in good]]; q = kps[j][[g.trainIdx for g in good]]
    A, inl = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC, ransacReprojThreshold=4, maxIters=4000, confidence=0.995)
    if A is None: continue
    inl = inl.ravel().astype(bool)
    s = np.hypot(A[0, 0], A[1, 0]); rot = np.degrees(np.arctan2(A[1, 0], A[0, 0]))
    if inl.sum() < 18 or abs(rot) > 2 or not (0.25 < s < 4): continue
    edges.append((i, j, p[inl], q[inl], int(inl.sum()), s))
print('pairs', len(edges), round(time.time() - t0), 's')
import pickle; pickle.dump([(i,j,p,q,c,s) for i,j,p,q,c,s in edges], open('/tmp/pool/edges.pkl','wb')); pickle.dump(fs, open('/tmp/pool/fs.pkl','wb'))
raise SystemExit

# connected components
par = list(range(n))
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, j, *_ in edges: par[find(i)] = find(j)
comps = {}
for i in range(n): comps.setdefault(find(i), []).append(i)
comps = sorted(comps.values(), key=len, reverse=True)
print('components', [len(c) for c in comps])

def solve(comp):
    idx = {k: m for m, k in enumerate(comp)}
    E = [e for e in edges if e[0] in idx and e[1] in idx]
    rows = sum(min(len(e[2]), 40) * 2 for e in E) + 3
    M = lil_matrix((rows, 3 * len(comp))); y = np.zeros(rows); r = 0
    rng = np.random.default_rng(0)
    for i, j, p, q, c, s in E:
        sel = rng.choice(len(p), min(len(p), 40), replace=False)
        a, b = idx[i], idx[j]
        for (px, py), (qx, qy) in zip(p[sel], q[sel]):
            M[r, 3*a] = px; M[r, 3*a+1] = 1; M[r, 3*b] = -qx; M[r, 3*b+1] = -1; r += 1
            M[r, 3*a] = py; M[r, 3*a+2] = 1; M[r, 3*b] = -qy; M[r, 3*b+2] = -1; r += 1
    ref = idx[comp[0]]
    for k, v in ((0, 1), (1, 0), (2, 0)):
        M[r, 3*ref+k] = 1000; y[r] = 1000 * v; r += 1
    sol = lsqr(M.tocsr(), y, atol=1e-10, btol=1e-10, iter_lim=20000)[0]
    return {k: sol[3*idx[k]:3*idx[k]+3] for k in comp}

def composite(T, out, maxdim=14000):
    corners = []
    for k, (s, tx, ty) in T.items():
        h, w = imgs[k].shape[:2]
        corners += [(tx, ty), (s*w + tx, s*h + ty)]
    c = np.array(corners); mn = c.min(0); mx = c.max(0)
    W, H = mx - mn
    z = min(1.0, maxdim / max(W, H))
    Wc, Hc = int(W*z) + 2, int(H*z) + 2
    acc = np.zeros((Hc, Wc, 3), np.float32); wsum = np.zeros((Hc, Wc), np.float32)
    for k, (s, tx, ty) in T.items():
        A = np.float32([[s*z, 0, (tx - mn[0])*z], [0, s*z, (ty - mn[1])*z]])
        wt = cv2.distanceTransform(masks[k], cv2.DIST_L2, 5).astype(np.float32)
        wt = np.minimum(wt, 120) / 120.0
        wi = cv2.warpAffine(imgs[k].astype(np.float32), A, (Wc, Hc), flags=cv2.INTER_LINEAR)
        ww = cv2.warpAffine(wt, A, (Wc, Hc), flags=cv2.INTER_LINEAR)
        acc += wi * ww[..., None]; wsum += ww
    out_img = np.full((Hc, Wc, 3), (60, 40, 24), np.uint8)
    ok = wsum > 1e-3
    out_img[ok] = (acc[ok] / wsum[ok, None]).clip(0, 255).astype(np.uint8)
    cv2.imwrite(out, out_img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(out.replace('.jpg','_cov.png'), (ok*255).astype(np.uint8))
    np.save(out.replace('.jpg','_T.npy'), {'T':T,'mn':mn,'z':z}, allow_pickle=True)
    print('wrote', out, out_img.shape, 'coverage %.0f%%' % (100 * ok.mean()))

for ci, comp in enumerate(comps):
    if len(comp) < 2: continue
    T = solve(comp)
    composite(T, f'/tmp/pool/mos_{ci}.jpg')
np.save('/tmp/pool/comps.npy', np.array([c for c in comps], dtype=object), allow_pickle=True)
print('total', round(time.time() - t0), 's')
