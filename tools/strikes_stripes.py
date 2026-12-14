"""Detect strikes from the dark stripe a typebar shaft leaves behind.
Usage (in the clip folder): strikes_stripes.py NAME FRAMES.npy  (grayscale frames + NAME.pts;
for a shift clip also pos.npy, the basket offset per frame). Area polygon fits the 2026-12-14 view."""
import cv2, numpy as np, sys
name = sys.argv[1]
s = np.load(sys.argv[2]); v = [float(l) for l in open(name + ".pts") if l[:1].isdigit()]
t = (np.array(v[:len(s)]) - v[0]) / 1000
if name == "shift":
    pos = np.load("pos.npy")
    states = {"plain": (np.hypot(pos[:,0], pos[:,1]) < 5), "SHIFT": (np.hypot(pos[:,0]+21, pos[:,1]+36) < 5)}
else:
    states = {"plain": np.ones(len(s), bool)}
res = {}; labels_of = {}
for st, sel in states.items():
    rest = np.median(s[sel][::12], axis=0).astype(np.uint8)
    bright = cv2.adaptiveThreshold(rest, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, -12)
    area = np.zeros_like(rest)
    # shafts only: above and right of the row of bends
    cv2.fillPoly(area, [np.array([(690, 0), (1151, 0), (1151, 300), (1060, 300), (900, 200), (780, 100)])], 255)
    core = cv2.erode(bright & area, np.ones((3, 3), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(core)
    keep = [k for k in range(1, n) if stats[k, cv2.CC_STAT_AREA] > 150]
    keep.sort(key=lambda k: cent[k][1] - 0.2 * cent[k][0])
    L = np.zeros(rest.shape, np.int32)
    for i, k in enumerate(keep): L[lab == k] = i + 1
    labels_of[st] = (rest, L, len(keep))
    vis = cv2.cvtColor(rest, cv2.COLOR_GRAY2BGR)
    rng = np.random.default_rng(1)
    for i in range(len(keep)):
        vis[L == i+1] = rng.integers(60, 255, 3)
        ys, xs = np.nonzero(L == i+1); j = np.argmin(xs)
        cv2.putText(vis, str(i), (int(xs[j]), int(ys[j])), 0, 0.35, (0, 255, 255), 1)
    cv2.imwrite(f"stripes_{name}_{st}.jpg", vis[0:420, 500:1152])
frac = {}
state_of = np.array([""] * len(s), dtype=object)
for st, sel in states.items():
    rest, L, n = labels_of[st]; flat = L.ravel(); size = np.maximum(np.bincount(flat, minlength=n+1), 1)
    r = cv2.GaussianBlur(rest.astype(np.float32), (0,0), 1)
    roi = (slice(0, 320), slice(690, 1150)); win = cv2.createHanningWindow((460, 320), cv2.CV_32F)
    F = np.zeros((len(s), n))
    for i in np.nonzero(sel)[0]:
        f = s[i].astype(np.float32)
        (dx, dy), _ = cv2.phaseCorrelate(rest.astype(np.float32)[roi], f[roi], win)
        if abs(dx) > 8 or abs(dy) > 8: dx = dy = 0.0
        f = cv2.warpAffine(f, np.float32([[1,0,-dx],[0,1,-dy]]), (f.shape[1], f.shape[0]))
        dark = (r - cv2.GaussianBlur(f, (0,0), 1)) > 45
        F[i] = (np.bincount(flat, weights=dark.ravel(), minlength=n+1) / size)[1:]
        state_of[i] = st
    frac[st] = F
top = np.zeros(len(s))
for st, sel in states.items(): top[sel] = frac[st][sel].max(axis=1)
on = top > 0.3
runs, i = [], 0
while i < len(on):
    if on[i]:
        j = i
        while j+1 < len(on) and on[j+1:j+6].any(): j += 1
        runs.append((i, j)); i = j+1
    else: i += 1
print(name, "stripes", {st: labels_of[st][2] for st in states}, "events", len(runs), "quiet level", round(float(np.percentile(top, 75)), 3))
for k, (a, b) in enumerate(runs):
    st = state_of[a + int(np.argmax(top[a:b+1]))]
    tot = np.clip(frac[st][a:b+1] - 0.5, 0, None).sum(axis=0) + 0.01 * frac[st][a:b+1].max(axis=0)
    o = np.argsort(tot)[::-1][:3]
    print(k, "t=%.2f frames=%d %s" % (t[a], int(on[a:b+1].sum()), st), " ".join("s%d:%.2f" % (d, tot[d]) for d in o))

