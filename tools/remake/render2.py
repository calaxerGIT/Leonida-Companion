import cv2, numpy as np, time
t0 = time.time()
label = np.load('/tmp/pool/label.npy')
H, W = label.shape

def drop_small(mask, min_area):
    n, cc, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros(n, np.uint8); keep[1:] = (st[1:, cv2.CC_STAT_AREA] >= min_area)
    return keep[cc]

ell = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
hw = (label == 11).astype(np.uint8)
hw = cv2.morphologyEx(hw, cv2.MORPH_CLOSE, ell(9)); hw = drop_small(hw, 250)
hw = hw | drop_small((1 - hw).astype(np.uint8), 0) * 0
holes = (1 - hw).astype(np.uint8); hw = (hw | (1 - drop_small(holes, 600)) * 1).astype(np.uint8) & 1
rd = (label == 8).astype(np.uint8)
rd = drop_small(rd, 140); rd = (rd | (1 - drop_small((1 - rd).astype(np.uint8), 40))).astype(np.uint8) & 1; rd = cv2.morphologyEx(rd, cv2.MORPH_CLOSE, ell(3)); rd[hw > 0] = 0
bd = (label == 9).astype(np.uint8)
bd = cv2.morphologyEx(bd, cv2.MORPH_OPEN, ell(3)); bd = drop_small(bd, 30)
area = label.copy()
# under roads/buildings, use the surrounding area class so edges read cleanly
for m in (rd, hw, bd):
    area[m > 0] = 255
area[np.isin(area, [8, 9, 11])] = 255
print('masks', round(time.time() - t0), 's')

# water colour field, as before (game depth gradient), at 1/8 then upsampled per tile
im = cv2.imread('/tmp/pool/remake_raw.png')
bb, gg, rr = [im[..., i].astype(np.int16) for i in range(3)]
wm = np.isin(label, [0, 1, 2]) & ((bb - rr) > 80) & ((bb - gg) > 5) & ((bb - gg) < 60) & (gg > rr + 40)
del bb, gg, rr
sw = cv2.resize(wm.astype(np.float32), (W // 8, H // 8), interpolation=cv2.INTER_AREA); sw = (sw > 0.95).astype(np.float32)
si = cv2.resize(im, (W // 8, H // 8), interpolation=cv2.INTER_AREA).astype(np.float32)
del im, wm
num = cv2.GaussianBlur(si * sw[..., None], (0, 0), 6); den = cv2.GaussianBlur(sw, (0, 0), 6)
field_s = num / np.maximum(den[..., None], 1e-3); field_s[den < 0.02] = (166, 135, 38)
field_s = field_s.clip(0, 255)

hexbgr = lambda h: np.array([int(h[5:7], 16), int(h[3:5], 16), int(h[1:3], 16)], np.float32)
AREA = {3: '#639777', 4: '#75a490', 5: '#d8cca3', 6: '#c3c8ce', 7: '#b4bbc4', 10: '#1e1e3c'}
AREA = {k: hexbgr(v) for k, v in AREA.items()}
C = dict(bld=hexbgr('#5f7ea6'), bld_edge=hexbgr('#3f5b82'), shadow=hexbgr('#97a0ab'),
         road=hexbgr('#f4f5f8'), road_case=hexbgr('#9aa3ad'), hwy=hexbgr('#f2deaa'), hwy_case=hexbgr('#c2a46a'))
area_lut = np.zeros((256, 3), np.float32)
for k, v in AREA.items(): area_lut[k] = v

def fill_unknown_area(a):
    known = (a != 255).astype(np.uint8)
    if known.all(): return a
    if not known.any(): return np.full_like(a, 6)
    _, li = cv2.distanceTransformWithLabels(1 - known, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
    src = np.zeros(li.max() + 1, np.uint8); src[1:int(known.sum()) + 1] = a[known > 0]
    return np.where(known > 0, a, src[li]).astype(np.uint8)

def soft(mask2, sigma, lo=0.35, hi=0.65):
    b = cv2.GaussianBlur(mask2.astype(np.float32), (0, 0), sigma)
    return np.clip((b - lo) / (hi - lo), 0, 1)[..., None]

out = np.zeros((H, W, 3), np.uint8)
T, P, SS = 1024, 24, 2
for y in range(0, H, T):
    for x in range(0, W, T):
        y0, x0, y1, x1 = max(0, y - P), max(0, x - P), min(H, y + T + P), min(W, x + T + P)
        a = fill_unknown_area(area[y0:y1, x0:x1].copy())
        h, w = a.shape
        # area colours at 2x, with smoothed class edges
        a2 = cv2.resize(a, (w * SS, h * SS), interpolation=cv2.INTER_NEAREST)
        img = area_lut[a2]
        water = np.isin(a2, [0, 1, 2])
        fy0, fx0 = y0 / 8, x0 / 8
        M = np.float32([[1 / (8 * SS), 0, fx0], [0, 1 / (8 * SS), fy0]])
        fld = cv2.warpAffine(field_s, M, (w * SS, h * SS), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        img[water] = fld[water]
        img = cv2.GaussianBlur(img, (0, 0), 1.0)          # soften area edges only
        # buildings: simplified polygons, shadow + fill + outline
        b = bd[y0:y1, x0:x1]
        cs, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polys = [cv2.approxPolyDP(c, 0.9, True) * SS for c in cs if len(c) >= 3]
        sh = np.zeros((h * SS, w * SS), np.uint8); fl = np.zeros_like(sh)
        for p in polys:
            cv2.fillPoly(sh, [p + 2], 255, cv2.LINE_AA)
            cv2.fillPoly(fl, [p], 255, cv2.LINE_AA)
        sha = (sh.astype(np.float32) / 255 * 0.55)[..., None]
        img = img * (1 - sha) + C['shadow'] * sha
        ed = np.zeros_like(sh)
        cv2.polylines(ed, polys, True, 255, 2, cv2.LINE_AA)
        fa = (fl.astype(np.float32) / 255)[..., None]
        img = img * (1 - fa) + C['bld'] * fa
        ea = (ed.astype(np.float32) / 255)[..., None] * 0.85
        img = img * (1 - ea) + C['bld_edge'] * ea
        # roads and highways: smooth strokes with casing
        for m, col, case in ((rd, 'road', 'road_case'), (hw, 'hwy', 'hwy_case')):
            mm = cv2.resize(m[y0:y1, x0:x1] * 255, (w * SS, h * SS), interpolation=cv2.INTER_LINEAR) > 127
            if not mm.any(): continue
            ca = soft(cv2.dilate(mm.astype(np.uint8), ell(5)), 1.1)
            img = img * (1 - ca * 0.9) + C[case] * (ca * 0.9)
            ra = soft(mm, 1.1)
            img = img * (1 - ra) + C[col] * ra
        img = cv2.resize(img.clip(0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_AREA)
        out[y:min(y + T, H), x:min(x + T, W)] = img[y - y0:y - y0 + min(T, H - y), x - x0:x - x0 + min(T, W - x)]
print('rendered', round(time.time() - t0), 's')
cv2.imwrite('/tmp/pool/remake_clean.png', out)
print('saved', round(time.time() - t0), 's')
