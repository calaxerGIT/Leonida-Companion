import pickle, numpy as np, cv2, sys
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import lsqr
edges = pickle.load(open('/tmp/pool/edges.pkl', 'rb'))
fs = pickle.load(open('/tmp/pool/fs.pkl', 'rb'))
n = len(fs)

# per-edge similarity (scale + translation, no rotation) refit from inliers
E = []
for i, j, p, q, c, s0 in edges:
    A, inl = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC, ransacReprojThreshold=4)
    if A is None: continue
    s = float(np.hypot(A[0, 0], A[1, 0]))
    inl = inl.ravel().astype(bool)
    # q = s*p + t   (rotation ~0)
    t = (q[inl] - s * p[inl]).mean(0)
    E.append([i, j, s, t, int(inl.sum())])
print('edges', len(E))

# connected component (largest)
par = list(range(n))
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for e in E: par[find(e[0])] = find(e[1])
from collections import Counter
root = Counter(find(i) for i in range(n)).most_common(1)[0][0]
comp = [i for i in range(n) if find(i) == root]
idx = {k: m for m, k in enumerate(comp)}
E = [e for e in E if e[0] in idx]
m = len(comp)
ref = idx[comp[0]]
print('component', m)

def irls_scale(E, w_alive):
    # log S_i - log S_j = log s_ij
    for it in range(15):
        M = lil_matrix((len(E) + 1, m)); y = np.zeros(len(E) + 1); W = []
        for r, (i, j, s, t, c) in enumerate(E):
            w = w_alive[r] * np.sqrt(c)
            M[r, idx[i]] = w; M[r, idx[j]] = -w; y[r] = w * np.log(s)
        M[len(E), ref] = 1000
        L = lsqr(M.tocsr(), y)[0]
        res = np.array([L[idx[i]] - L[idx[j]] - np.log(s) for i, j, s, t, c in E])
        w_alive = 1 / np.maximum(1, np.abs(res) / 0.03)   # Huber-ish, 3% scale tolerance
    return np.exp(L), res

def irls_trans(E, S, w_alive):
    # S_i p + T_i = S_j q + T_j, with q = s p + t  ->  T_i - T_j = S_j t + (S_j s - S_i) p ; use p = image centre
    pc = np.array([960.0, 540.0])
    for it in range(15):
        M = lil_matrix((2 * len(E) + 2, 2 * m)); y = np.zeros(2 * len(E) + 2)
        for r, (i, j, s, t, c) in enumerate(E):
            a, b = idx[i], idx[j]; w = w_alive[r] * np.sqrt(c)
            rhs = S[b] * t + (S[b] * s - S[a]) * pc
            for d in range(2):
                M[2*r+d, 2*a+d] = w; M[2*r+d, 2*b+d] = -w; y[2*r+d] = w * rhs[d]
        M[2*len(E), 2*ref] = 1000; M[2*len(E)+1, 2*ref+1] = 1000
        T = lsqr(M.tocsr(), y)[0].reshape(-1, 2)
        res = []
        for r, (i, j, s, t, c) in enumerate(E):
            a, b = idx[i], idx[j]
            rhs = S[b] * t + (S[b] * s - S[a]) * pc
            res.append(np.linalg.norm(T[a] - T[b] - rhs) / S[a])
        res = np.array(res)
        w_alive = 1 / np.maximum(1, res / 15.0)          # 15 px tolerance
    return T, res

S, rs = irls_scale(E, np.ones(len(E)))
T, rt = irls_trans(E, S, np.ones(len(E)))
bad = (np.abs(rs) > 0.08) | (rt > 60)
print('outlier edges', int(bad.sum()), 'of', len(E))
# drop outliers and solve once more
E2 = [e for e, b in zip(E, bad) if not b]
S, rs = irls_scale(E2, np.ones(len(E2)))
T, rt = irls_trans(E2, S, np.ones(len(E2)))
print('scale range', S.min().round(3), S.max().round(3), 'median trans residual px', np.median(rt).round(1), 'p90', np.percentile(rt, 90).round(1))
# check every image still connected after dropping
par2 = list(range(m))
def f2(a):
    while par2[a] != a: par2[a] = par2[par2[a]]; a = par2[a]
    return a
for i, j, *_ in E2: par2[f2(idx[i])] = f2(idx[j])
cc = Counter(f2(k) for k in range(m)); print('pieces after outlier removal', sorted(cc.values(), reverse=True)[:6])
main = cc.most_common(1)[0][0]
Tr = {comp[k]: (S[k], T[k][0], T[k][1]) for k in range(m) if f2(k) == main}
pickle.dump(Tr, open('/tmp/pool/T.pkl', 'wb'))
print('placed', len(Tr))
