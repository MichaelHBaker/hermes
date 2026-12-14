"""Find typebar strikes in clip.h264 + clip.pts (current folder); writes strikes.jpg.
The mask polygon is specific to the 2026-12-14 camera position."""
import cv2, numpy as np
cap = cv2.VideoCapture("clip.h264")
s = []
while True:
    ok, f = cap.read()
    if not ok: break
    s.append(cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (576, 324)))
s = np.stack(s)
v = [float(l) for l in open("clip.pts") if l[:1].isdigit()]
rest = np.median(s[::12], axis=0).astype(np.int16)
mask = np.zeros(s.shape[1:], np.uint8)
cv2.fillPoly(mask, [np.array([[190, 0], [575, 0], [575, 235], [500, 215], [400, 150], [190, 100]])], 1)
diff = lambda i: (np.abs(s[i].astype(np.int16) - rest) > 40).astype(np.uint8) * mask
score = np.array([int(diff(i).sum()) for i in range(len(s))])
thr = int(np.median(score)) + 600
runs, i = [], 0
while i < len(score):
    if score[i] > thr:
        j = i
        while j + 1 < len(score) and (score[j+1:j+4] > thr).any(): j += 1
        runs.append((i, j, i + int(np.argmax(score[i:j+1])))); i = j + 1
    else: i += 1
print("frames", len(s), "base", int(np.median(score)), "runs", len(runs))
t = lambda i: (v[min(i, len(v)-1)] - v[0]) / 1000
masks = [diff(p).astype(float) for _, _, p in runs]
norm = [m / (np.linalg.norm(m) + 1e-9) for m in masks]
for k, (a, b, p) in enumerate(runs):
    sim = [float((norm[k] * norm[n]).sum()) for n in range(len(runs))]
    best = max((n for n in range(len(runs)) if n != k), key=lambda n: sim[n])
    prev = sim[k-1] if k else 0
    print(k, "t=%.2f len=%d score=%d sim_prev=%.2f best=%d(%.2f)" % (t(p), b-a+1, score[p], prev, best, sim[best]))
tiles = []
for k, (a, b, p) in enumerate(runs[:36]):
    img = cv2.cvtColor(s[p, :250], cv2.COLOR_GRAY2BGR)
    img[diff(p)[:250] > 0] = (0, 0, 255)
    cv2.putText(img, "%d %.1fs" % (k, t(p)), (200, 240), 0, 0.8, (0, 255, 255), 2)
    tiles.append(img[:, 190:])
while len(tiles) % 4: tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite("strikes.jpg", np.vstack([np.hstack(tiles[i:i+4]) for i in range(0, len(tiles), 4)]))
