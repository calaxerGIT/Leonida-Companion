import cv2, numpy as np, json, math, pickle, sys, time, os
t0 = time.time()
sys.argv = ['x', '1600']
exec(open('/tmp/cap/render.py').read().split('# 1. Water')[0])   # S, x0, y1
A = pickle.load(open('/tmp/pool/georef.pkl', 'rb'))['A']
label = np.load('/tmp/pool/label.npy'); H, W = label.shape

def drop_small(mask, min_area):
    n, cc, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros(n, np.uint8); keep[1:] = (st[1:, cv2.CC_STAT_AREA] >= min_area)
    return keep[cc]
def fill_holes(mask, max_area):
    holes = (1 - mask).astype(np.uint8)
    small = 1 - drop_small(holes, max_area)          # 1 where a hole is smaller than max_area
    return (mask | small).astype(np.uint8)
ell = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

# ---- clean masks at full resolution
hw = (label == 11).astype(np.uint8)
hw = cv2.morphologyEx(hw, cv2.MORPH_CLOSE, ell(9)); hw = drop_small(hw, 250); hw = fill_holes(hw, 600)
rd = (label == 8).astype(np.uint8)
rd = drop_small(rd, 140); rd = cv2.morphologyEx(rd, cv2.MORPH_CLOSE, ell(3)); rd = fill_holes(rd, 60); rd[hw > 0] = 0; rd = drop_small(rd, 140)
bd = (label == 9).astype(np.uint8)
bd = cv2.morphologyEx(bd, cv2.MORPH_OPEN, ell(3)); bd = drop_small(bd, 40); bd = fill_holes(bd, 60)
bd = cv2.morphologyEx(bd, cv2.MORPH_CLOSE, ell(3))
print('masks', round(time.time() - t0), 's')

# ---- area classes at half resolution, roads/buildings removed and filled from neighbours
h2, w2 = H // 2, W // 2
a2 = cv2.resize(label, (w2, h2), interpolation=cv2.INTER_NEAREST)
a2[np.isin(a2, [8, 9, 11])] = 255
known = (a2 != 255).astype(np.uint8)
_, li = cv2.distanceTransformWithLabels(1 - known, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
src = np.zeros(li.max() + 1, np.uint8); src[1:int(known.sum()) + 1] = a2[known > 0]
a2 = np.where(known > 0, a2, src[li]).astype(np.uint8); del li, src, known
def mode(lb, k, classes):
    best = None; arg = None
    for c in classes:
        s = cv2.boxFilter((lb == c).astype(np.float32), -1, (k, k), normalize=False)
        if best is None: best, arg = s, np.full(lb.shape, c, np.uint8)
        else: m = s > best; best[m] = s[m]; arg[m] = c
    return arg
a2 = mode(a2, 7, range(11))
def absorb(lb, thr, classes):
    lb = lb.copy()
    for c in classes:
        m = (lb == c).astype(np.uint8)
        small = m & (1 - drop_small(m, thr))
        lb[small > 0] = 255
    known = (lb != 255).astype(np.uint8)
    _, li = cv2.distanceTransformWithLabels(1 - known, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
    src = np.zeros(li.max() + 1, np.uint8); src[1:int(known.sum()) + 1] = lb[known > 0]
    return np.where(known > 0, lb, src[li]).astype(np.uint8)
a2 = absorb(a2, 160, [3, 4, 5, 6, 7, 1, 2])
a2 = absorb(a2, 160, [3, 4, 5, 6, 7, 1, 2])
print('areas', round(time.time() - t0), 's')

def lonlat(u, v):
    px = A[0, 0] * u + A[0, 1] * v + A[0, 2]; py = A[1, 0] * u + A[1, 1] * v + A[1, 2]
    mx = px / S + x0; my = y1 - py / S
    return [round(mx, 5), round(math.degrees(2 * math.atan(math.exp(math.radians(my))) - math.pi / 2), 5)]

def chaikin(pts, it=1):
    for _ in range(it):
        q = 0.75 * pts + 0.25 * np.roll(pts, -1, 0); r = 0.25 * pts + 0.75 * np.roll(pts, -1, 0)
        pts = np.empty((len(pts) * 2, 2)); pts[0::2] = q; pts[1::2] = r
    return pts

def polygons(mask, scale, eps, min_area, smooth):
    cs, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    feats = []
    if hier is None: return feats
    hier = hier[0]
    def ring(c):
        if cv2.contourArea(c) < min_area: return None
        p = cv2.approxPolyDP(c, eps, True).reshape(-1, 2).astype(np.float64)
        if len(p) < 3: return None
        if smooth: p = chaikin(p, 1)
        p = (p + 0.5) * scale
        r = [lonlat(u, v) for u, v in p]; r.append(r[0])
        return r if len(r) >= 4 else None
    for i, c in enumerate(cs):
        if hier[i][3] != -1: continue                     # outer rings only; holes are children
        outer = ring(c)
        if not outer: continue
        rings = [outer]; ch = hier[i][2]
        while ch != -1:
            hr = ring(cs[ch])
            if hr: rings.append(hr)
            ch = hier[ch][0]
        feats.append({'type': 'Feature', 'properties': {}, 'geometry': {'type': 'Polygon', 'coordinates': rings}})
    return feats

out = {}
# water bands (drawn deep -> mid -> shallow)
q4 = cv2.resize(a2, (w2 // 2, h2 // 2), interpolation=cv2.INTER_NEAREST)
wq = mode(q4, 9, range(11))
wq = absorb(wq, 60, [0, 1, 2, 3, 4, 5, 6, 7])
out['water_deep'] = polygons(np.isin(wq, [0, 1, 2]).astype(np.uint8), 4, 1.2, 30, True)
out['water_mid'] = polygons(np.isin(wq, [1, 2]).astype(np.uint8), 4, 1.2, 30, True)
out['water_shallow'] = polygons((wq == 2).astype(np.uint8), 4, 1.2, 30, True)
for name, cls in (('landD', 3), ('landL', 4), ('sand', 5), ('urban', 6), ('urban2', 7)):
    out[name] = polygons((a2 == cls).astype(np.uint8), 2, 1.4, 60, True)
print('area polygons', round(time.time() - t0), 's')
out['hwy'] = polygons(hw, 1, 1.0, 60, True)
out['road'] = polygons(rd, 1, 0.9, 40, True)
out['bld'] = polygons(bd, 1, 1.1, 40, False)
print('line/building polygons', round(time.time() - t0), 's')

D = '/home/claude/leonida-companion/app/data/detail'
total = 0
for k, fsx in out.items():
    s = json.dumps({'type': 'FeatureCollection', 'features': fsx}, separators=(',', ':'))
    open(os.path.join(D, f'v_{k}.json'), 'w').write(s); total += len(s)
    nv = sum(len(r) for f in fsx for r in f['geometry']['coordinates'])
    print(f'{k:14s} {len(fsx):6d} shapes {nv:8d} points {len(s)/1e6:6.2f} MB')
print('total MB', round(total / 1e6, 2), round(time.time() - t0), 's')
