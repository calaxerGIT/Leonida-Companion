import numpy as np, cv2, sys, json, pickle
sys.argv = ['x', '1600']
exec(open('/tmp/cap/geo.py').read().split('pieces = []')[0])   # P, W, H, land_mask, polys...
label = np.load('/tmp/pool/label.npy')
Hm, Wm = label.shape
f = 8
lw = cv2.resize(np.isin(label, [0, 1, 2]).astype(np.uint8), (Wm // f, Hm // f), interpolation=cv2.INTER_AREA)
lv = cv2.resize((label != 10).astype(np.uint8), (Wm // f, Hm // f), interpolation=cv2.INTER_AREA)
mos_w = (lw > 0).astype(np.float32); mos_v = (lv > 0).astype(np.float32)

AW = 1600
R, zA = land_mask(AW)            # 1 = water, in render(1600) pixel space
R2 = (2 * R - 1).astype(np.float32)
Rp = cv2.copyMakeBorder(R2, 300, 300, 300, 300, cv2.BORDER_CONSTANT, value=1.0)   # pad with water

best = None
for s in np.exp(np.linspace(np.log(0.6), np.log(2.4), 70)):   # mosaic/8 px -> app px
    for rot in (-2, -1, 0, 1, 2):
        M = cv2.getRotationMatrix2D((mos_w.shape[1] / 2, mos_w.shape[0] / 2), rot, s)
        w2, h2 = int(mos_w.shape[1] * s), int(mos_w.shape[0] * s)
        M[0, 2] += (w2 - mos_w.shape[1]) / 2; M[1, 2] += (h2 - mos_w.shape[0]) / 2
        t = cv2.warpAffine(mos_w, M, (w2, h2)); m = (cv2.warpAffine(mos_v, M, (w2, h2)) > 0.6).astype(np.float32)
        if t.shape[0] >= Rp.shape[0] or t.shape[1] >= Rp.shape[1]: continue
        T2 = (2 * (t > 0.5) - 1).astype(np.float32) * m
        res = cv2.matchTemplate(Rp, T2, cv2.TM_CCORR) / max(m.sum(), 1)
        _, v, _, loc = cv2.minMaxLoc(res)
        if best is None or v > best[0]: best = (v, s, rot, loc, M)
v, s, rot, loc, M = best
print('best agreement %.3f scale %.3f rot %d loc %s' % (v, s, rot, loc))
# full transform: mosaic px -> app render px:  app = A @ [x/f, y/f, 1] + (loc - pad)
A = M.copy(); A[:, :2] /= f; A[0, 2] += loc[0] - 300; A[1, 2] += loc[1] - 300
pickle.dump(dict(A=A, AW=AW, score=v), open('/tmp/pool/georef.pkl', 'wb'))
# overlay check image
ov = cv2.cvtColor(((1 - R) * 120).astype(np.uint8), cv2.COLOR_GRAY2BGR)
lab_small = cv2.resize(label, (Wm // f, Hm // f), interpolation=cv2.INTER_NEAREST)
landm = (~np.isin(lab_small, [0, 1, 2, 10])).astype(np.uint8) * 255
A8 = A.copy(); A8[:, :2] *= f
warped = cv2.warpAffine(landm, A8, (R.shape[1], R.shape[0]))
edges = cv2.Canny(warped, 50, 150)
ov[edges > 0] = (0, 0, 255)
cv2.imwrite('/tmp/pool/georef_check.png', ov)
