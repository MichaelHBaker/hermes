"""Name strikes by dark stripes in two recordings (r153004, r153032 .h264/.pts in this folder).
Stripe area polygon fits the 2026-12-14 camera position."""
import cv2, numpy as np
def load(n):
    cap, s = cv2.VideoCapture(n + ".h264"), []
    while (r := cap.read())[0]:
        s.append(cv2.cvtColor(r[1], cv2.COLOR_BGR2GRAY))
    v = [float(l) for l in open(n + ".pts") if l[:1].isdigit()]
    s = np.stack(s)
    return s, (np.array(v[:len(s)]) - v[0]) / 1000
clips = {n: load(n) for n in ("r153004", "r153032")}
rest = np.median(np.concatenate([s[::8] for s, _ in clips.values()]), axis=0).astype(np.uint8)
bright = cv2.adaptiveThreshold(rest, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 21, -10)
area = np.zeros_like(rest)
cv2.fillPoly(area, [np.array([(0,0),(767,0),(767,240),(690,285),(640,285),(560,240),(470,180),(400,135),(300,98),(150,60),(0,38)])], 255)
core = cv2.erode(bright & area, np.ones((2,2), np.uint8))
n, lab, stats, cent = cv2.connectedComponentsWithStats(core)
keep = [k for k in range(1, n) if stats[k, cv2.CC_STAT_AREA] > 120]
keep.sort(key=lambda k: cent[k][0] + 0.8 * cent[k][1])
L = np.zeros(rest.shape, np.int32)
for i, k in enumerate(keep): L[lab == k] = i + 1
m = len(keep); flat = L.ravel(); size = np.maximum(np.bincount(flat, minlength=m+1), 1)
vis = cv2.cvtColor(rest, cv2.COLOR_GRAY2BGR); rng = np.random.default_rng(1)
for i in range(m):
    vis[L == i+1] = rng.integers(60, 255, 3)
    ys, xs = np.nonzero(L == i+1); j = np.argmin(xs)
    cv2.putText(vis, str(i), (int(xs[j])-4, int(ys[j])+8), 0, 0.3, (0,255,255), 1)
cv2.imwrite("stripes_r.jpg", cv2.resize(vis[0:320], None, fx=2, fy=2))
r = cv2.GaussianBlur(rest.astype(np.float32), (0,0), 0.7)
roi = (slice(0,216), slice(192,576)); win = cv2.createHanningWindow((384,216), cv2.CV_32F)
print("stripes", m)
for name, (s, t) in clips.items():
    F = np.zeros((len(s), m)); shift = np.zeros(len(s))
    for i, f in enumerate(s.astype(np.float32)):
        (dx,dy),_ = cv2.phaseCorrelate(rest.astype(np.float32)[roi], f[roi], win)
        if abs(dx) > 6 or abs(dy) > 6: dx = dy = 0.0
        f = cv2.warpAffine(f, np.float32([[1,0,-dx],[0,1,-dy]]), (f.shape[1], f.shape[0]))
        dark = (r - cv2.GaussianBlur(f, (0,0), 0.7)) > 40
        F[i] = (np.bincount(flat, weights=dark.ravel(), minlength=m+1) / size)[1:]
    np.save(name + "_F.npy", F)
    top, who = F.max(axis=1), F.argmax(axis=1)
    runs = []
    for i in np.nonzero(top > 0.5)[0]:
        if runs and runs[-1][0] == who[i] and i - runs[-1][2] <= 4: runs[-1][2] = i; runs[-1][3] += 1
        else: runs.append([who[i], i, i, 1])
    print(name, "secs %.1f" % t[-1])
    for d, a, b, c in runs:
        other = np.sort(F[a:b+1].mean(axis=0))[::-1]
        print("  t=%5.2f-%5.2f s%-2d frames=%-3d mean %.2f next %.2f" % (t[a], t[b], d, c, other[0], other[1]))
