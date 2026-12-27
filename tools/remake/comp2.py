import pickle, numpy as np, cv2, sys
Tr = pickle.load(open('T.pkl','rb')); fs = pickle.load(open('fs.pkl','rb'))
MAXD = int(sys.argv[1]) if len(sys.argv) > 1 else 12000
exec(open('stitch_all.py').read().split('imgs, masks')[0].split('fs = ')[0].replace('import json;',''))  # imports
src = open('stitch_all.py').read()
exec(src[src.index('def hud_mask'):src.index('imgs, masks')])
c = []
for k,(s,tx,ty) in Tr.items(): c += [(tx,ty),(s*1920+tx, s*1080+ty)]
c = np.array(c); mn = c.min(0); mx = c.max(0); W,H = mx-mn
smin = min(v[0] for v in Tr.values())
z = min(1/smin, MAXD/max(W,H)); Wc, Hc = int(W*z)+2, int(H*z)+2
print('canvas', Wc, Hc, 'z', round(z,3), 'native would be', int(W/smin), int(H/smin))
canvas = np.full((Hc,Wc,3), (60,40,24), np.uint8); best = np.zeros((Hc,Wc), np.float32)
order = sorted(Tr.items(), key=lambda kv: -kv[1][0])  # coarse first
for k,(s,tx,ty) in order:
    im = cv2.imread(fs[k]); mk = valid_mask(im)
    wt = np.minimum(cv2.distanceTransform(mk, cv2.DIST_L2, 3), 60).astype(np.float32)/60 * (1.0/s)
    x0 = int((tx-mn[0])*z); y0 = int((ty-mn[1])*z); w = int(s*1920*z)+2; h = int(s*1080*z)+2
    x1, y1 = min(Wc, x0+w), min(Hc, y0+h)
    A = np.float32([[s*z,0,(tx-mn[0])*z-x0],[0,s*z,(ty-mn[1])*z-y0]])
    wi = cv2.warpAffine(im, A, (x1-x0, y1-y0), flags=cv2.INTER_AREA if s*z<1 else cv2.INTER_LINEAR)
    ww = cv2.warpAffine(wt, A, (x1-x0, y1-y0), flags=cv2.INTER_LINEAR)
    sub = best[y0:y1, x0:x1]; take = ww > sub + 1e-6
    canvas[y0:y1, x0:x1][take] = wi[take]; sub[take] = ww[take]
cv2.imwrite('remake_raw.png', canvas)
cv2.imwrite('remake_cov.png', ((best>0)*255).astype(np.uint8))
pickle.dump(dict(mn=mn, z=z, Wc=Wc, Hc=Hc), open('canvas.pkl','wb'))
print('coverage %.0f%%' % (100*(best>0).mean()))
