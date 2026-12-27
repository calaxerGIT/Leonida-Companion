import numpy as np, cv2, sys, json, pickle, math, os
sys.argv = ['x', '1600']
exec(open('/tmp/cap/render.py').read().split('# 1. Water')[0])   # S, x0, y1 for the 1600 frame
g = pickle.load(open('/tmp/pool/georef.pkl', 'rb')); A = g['A']
OUT = '/home/claude/leonida-companion/app/data/detail'
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT): os.remove(os.path.join(OUT, f))

img = cv2.imread('/tmp/pool/remake_clean.png')
label = np.load('/tmp/pool/label.npy')
alpha = (label != 10).astype(np.uint8) * 255
alpha = cv2.GaussianBlur(cv2.erode(alpha, np.ones((5, 5), np.uint8)), (0, 0), 2)   # soft edge into the app's own map
H, Wm = label.shape

def lonlat(u, v):
    px = A[0, 0] * u + A[0, 1] * v + A[0, 2]; py = A[1, 0] * u + A[1, 1] * v + A[1, 2]
    mx = px / S + x0; my = y1 - py / S
    lat = math.degrees(2 * math.atan(math.exp(math.radians(my))) - math.pi / 2)
    return [round(mx, 6), round(lat, 6)]

def corners(u0, v0, u1, v1):   # top-left, top-right, bottom-right, bottom-left
    return [lonlat(u0, v0), lonlat(u1, v0), lonlat(u1, v1), lonlat(u0, v1)]

def save(name, bgr, a):
    bgra = np.dstack([bgr, a])
    cv2.imwrite(os.path.join(OUT, name), bgra, [cv2.IMWRITE_WEBP_QUALITY, 82])

index = {'version': 1, 'source': 'stitched from in-game map screenshots', 'tiles': []}
# overview for low zoom
k = 2048 / Wm
ov = cv2.resize(img, (2048, int(H * k)), interpolation=cv2.INTER_AREA)
oa = cv2.resize(alpha, (2048, int(H * k)), interpolation=cv2.INTER_AREA)
save('overview.webp', ov, oa)
index['overview'] = {'file': 'overview.webp', 'coordinates': corners(0, 0, Wm, H)}
T = 1024
for ty in range(0, H, T):
    for tx in range(0, Wm, T):
        a = alpha[ty:ty+T, tx:tx+T]
        if a.max() == 0: continue
        name = f'd_{ty // T:02d}_{tx // T:02d}.webp'
        save(name, img[ty:ty+T, tx:tx+T], a)
        h, w = a.shape
        index['tiles'].append({'file': name, 'coordinates': corners(tx, ty, tx + w, ty + h)})
# zoom at which one remake pixel is one screen pixel (512 px world at z0 in maplibre)
deg_per_px = (A[0, 0] / S) ** -1
deg_per_px = math.hypot(A[0, 0], A[1, 0]) / S
index['native_zoom'] = round(math.log2(360 / (512 * deg_per_px)), 2)
json.dump(index, open(os.path.join(OUT, 'index.json'), 'w'))
tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
print('tiles', len(index['tiles']), 'size MB', round(tot / 1e6, 1), 'native zoom', index['native_zoom'])
print('overview corners', index['overview']['coordinates'])
