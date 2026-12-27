import cv2, numpy as np, time, json
t0 = time.time()
im = cv2.imread('/tmp/pool/remake_raw.png'); cov = cv2.imread('/tmp/pool/remake_cov.png', 0) > 0
H, W = im.shape[:2]
cent = np.load('/tmp/pool/cent.npy')
# kmeans cluster -> semantic class
CLS = ['deep', 'water', 'shallow', 'landD', 'landL', 'sand', 'urban', 'urban2', 'road', 'bld', 'fog', 'hwy']
km2c = {12: 0, 1: 0, 3: 1, 8: 1, 14: 2, 6: 3, 13: 3, 2: 4, 15: 4, 5: 5, 0: 6, 11: 7, 7: 8, 10: 9, 4: 10, 9: 10}
hw_lab = cv2.cvtColor(np.uint8([[[179, 203, 210]]]), cv2.COLOR_BGR2LAB).reshape(1, 3).astype(np.float32)
cent = np.vstack([cent, hw_lab]); km2c[16] = 11
lut = np.array([km2c[k] for k in range(17)], np.uint8)
UNK = 255

lab_img = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)
label = np.full((H, W), UNK, np.uint8)
C = cent.astype(np.float32)
for y in range(0, H, 512):
    L = lab_img[y:y+512].reshape(-1, 3).astype(np.float32)
    d = ((L[:, None, :] - C[None, :, :]) ** 2).sum(-1)
    k = d.argmin(1); dm = np.sqrt(d.min(1))
    lab_rows = lut[k]
    Lc = L[:, 0] * 100 / 255; chroma = np.hypot(L[:, 1] - 128, L[:, 2] - 128)
    bad = (dm > 12) | (Lc > 91) | (chroma > 42)
    lab_rows[bad] = UNK                                   # icons, text, overlays
    label[y:y+512] = lab_rows.reshape(-1, W)
label[~cov] = 10                                          # never captured = fog/unsurveyed
del lab_img, im, cov
import gc; gc.collect()
print('classified', round(time.time() - t0), 's')

unk = (label == UNK).astype(np.uint8)
unk = cv2.dilate(unk, np.ones((5, 5), np.uint8))
label[(unk > 0) & (label != 10)] = UNK
# big dark fog blobs are fog; small dark bits (icons) are unknown
fog = (label == 10).astype(np.uint8)
n, cc, st, _ = cv2.connectedComponentsWithStats(fog, 8)
small = np.zeros(n, bool); small[1:] = st[1:, cv2.CC_STAT_AREA] < 4000
label[small[cc]] = UNK

# white map text / tooltips: thin bright blobs that sit on non-road background are already UNK via distance; fill UNK from nearest known pixel
T = 2048; P = 256
lab2 = label.copy()
for y in range(0, H, T):
    for x in range(0, W, T):
        y0, x0 = max(0, y - P), max(0, x - P); y1, x1 = min(H, y + T + P), min(W, x + T + P)
        tile = label[y0:y1, x0:x1]
        known = (tile != UNK).astype(np.uint8)
        if known.all() or not known.any(): continue
        _, li = cv2.distanceTransformWithLabels(1 - known, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        src = np.zeros(li.max() + 1, np.uint8); src[1:int(known.sum()) + 1] = tile[known > 0]
        filled = np.where(known > 0, tile, src[li])
        lab2[y:min(y+T,H), x:min(x+T,W)] = filled[y - y0:y - y0 + min(T, H - y), x - x0:x - x0 + min(T, W - x)]
label = lab2; del lab2
print('filled unknowns', round(time.time() - t0), 's')

# smooth: mode filter on 5x5 per tile, keeping thin roads and buildings intact (they're filtered with a smaller window)
def mode_filter(lb, k, classes):
    out = lb.copy(); T = 1024; pad = k
    for y in range(0, H, T):
        for x in range(0, W, T):
            y0, x0 = max(0, y - pad), max(0, x - pad); y1, x1 = min(H, y + T + pad), min(W, x + T + pad)
            tile = lb[y0:y1, x0:x1]
            best = None; arg = None
            for c in classes:
                s = cv2.boxFilter((tile == c).astype(np.float32), -1, (k, k), normalize=False)
                if best is None: best = s; arg = np.full(tile.shape, c, np.uint8)
                else:
                    m = s > best; best[m] = s[m]; arg[m] = c
            out[y:y+T, x:x+T] = arg[y - y0:y - y0 + T, x - x0:x - x0 + T][: min(T, H - y), : min(T, W - x)]
    return out
label = mode_filter(label, 5, range(12))
print('smoothed', round(time.time() - t0), 's')
tan = np.isin(label, [5, 11]).astype(np.uint8)
wide = cv2.morphologyEx(tan, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
wide = cv2.dilate(wide, np.ones((5, 5), np.uint8)) & tan
label[(tan > 0) & (wide > 0)] = 5
label[(tan > 0) & (wide == 0)] = 11
np.save('/tmp/pool/label.npy', label)

# water colour field: keep the game's smooth depth gradient
im = cv2.imread('/tmp/pool/remake_raw.png')
wmask = np.isin(label, [0, 1, 2])
small_im = cv2.resize(im, (W // 8, H // 8), interpolation=cv2.INTER_AREA).astype(np.float32)
bb, gg, rr = [im[..., i].astype(np.int16) for i in range(3)]
wmask = wmask & ((bb - rr) > 80) & ((bb - gg) > 5) & ((bb - gg) < 60) & (gg > rr + 40)
del bb, gg, rr
small_w = cv2.resize(wmask.astype(np.float32), (W // 8, H // 8), interpolation=cv2.INTER_AREA)
small_w = (small_w > 0.95).astype(np.float32)
num = cv2.GaussianBlur(small_im * small_w[..., None], (0, 0), 6); den = cv2.GaussianBlur(small_w, (0, 0), 6)
field = num / np.maximum(den[..., None], 1e-3)
deep_bgr = np.array([166, 135, 38], np.float32)        # #2687a6
field[den < 0.02] = deep_bgr
field = cv2.resize(field, (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 255).astype(np.uint8)

PAL = {  # BGR
    3: (119, 151, 99),   # landD  #639777
    4: (144, 164, 117),  # landL  #75a490
    5: (169, 203, 211),  # sand   #d3cba9
    6: (192, 184, 177),  # urban  #b1b8c0
    7: (188, 173, 159),  # urban2 #9fadbc
    8: (220, 214, 208),  # road   #d0d6dc
    9: (180, 151, 128),  # bld    #8097b4
    10: (60, 40, 30),    # unsurveyed
}
out = field.copy()
for c, col in PAL.items():
    if c in (8, 9): continue
    out[label == c] = col
# buildings with a darker edge
b = (label == 9).astype(np.uint8)
out[b > 0] = PAL[9]
edge = b - cv2.erode(b, np.ones((3, 3), np.uint8))
out[edge > 0] = (160, 132, 110)
# roads with a soft grey casing
r = np.isin(label, [8, 11]).astype(np.uint8)
casing = cv2.dilate(r, np.ones((3, 3), np.uint8)) - r
out[(casing > 0) & ~np.isin(label, [0, 1, 2])] = (176, 168, 160)
out[label == 8] = PAL[8]
out[label == 11] = (176, 214, 228)                    # highways #e4d6b0
# antialias the class edges a touch
out = cv2.GaussianBlur(out, (3, 3), 0.6)
cv2.imwrite('/tmp/pool/remake_clean.png', out)
print('rendered', round(time.time() - t0), 's')
counts = {CLS[i]: round(float((label == i).mean() * 100), 2) for i in range(12)}
print(counts)
