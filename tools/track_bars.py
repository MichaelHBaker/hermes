"""Name the struck typebar by which resting dot disappears.
Reads map_full.npy (grayscale frames) and map.pts from the current folder. The dot line and
thresholds are specific to the 2026-12-14 camera position."""
import cv2, numpy as np
cap, s = cv2.VideoCapture("map.h264"), []
while (r := cap.read())[0]:
    s.append(cv2.cvtColor(r[1], cv2.COLOR_BGR2GRAY))
s = np.stack(s)
v = [float(l) for l in open("map.pts") if l[:1].isdigit()]
rest = np.median(s[::12], axis=0).astype(np.float32)
line = np.array([(85,120),(230,155),(370,205),(500,280),(640,375),(730,450),(825,528),(925,602),(1010,640),(1115,682)], float)/2 + (500,60)
pts = []
for a, b in zip(line[:-1], line[1:]):
    n = int(np.linalg.norm(b-a))
    pts += [a + (b-a)*i/n for i in range(n)]
pts = np.array(pts)
blur = cv2.GaussianBlur(rest, (0,0), 2)
# search a few pixels either side of the line for the brightest point
best = []
for i, p in enumerate(pts):
    d = pts[min(i+3, len(pts)-1)] - pts[max(i-3, 0)]; d /= np.linalg.norm(d)
    nrm = np.array([-d[1], d[0]])
    c = [p + nrm*o for o in range(-6, 7)]
    val = [blur[int(q[1]), int(q[0])] for q in c]
    best.append((max(val), c[int(np.argmax(val))]))
vals = np.array([b[0] for b in best])
dots = []
for i in range(2, len(vals)-2):
    if vals[i] == vals[max(i-5,0):i+6].max() and vals[i] - vals[max(i-9,0):i+10].min() > 18:
        if not dots or np.linalg.norm(best[i][1]-dots[-1]) > 8: dots.append(best[i][1])
vis = cv2.cvtColor(rest.astype(np.uint8), cv2.COLOR_GRAY2BGR)
for k, q in enumerate(dots):
    cv2.circle(vis, (int(q[0]), int(q[1])), 5, (0,0,255), 1)
    cv2.putText(vis, str(k), (int(q[0])-2, int(q[1])-8), 0, 0.3, (0,255,255), 1)
cv2.imwrite("dots.jpg", cv2.resize(vis[60:480, 500:1152], None, fx=2, fy=2))
# per-frame: undo basket shake, then measure how much each dot has faded
roi = (slice(60,400), slice(540,1100))
win = cv2.createHanningWindow((560, 340), cv2.CV_32F)
drops, shifts = [], []
for f in s.astype(np.float32):
    (dx, dy), _ = cv2.phaseCorrelate(rest[roi], f[roi], win)
    if abs(dx) > 8 or abs(dy) > 8: dx = dy = 0.0
    al = cv2.warpAffine(f, np.float32([[1,0,-dx],[0,1,-dy]]), (f.shape[1], f.shape[0]), flags=cv2.INTER_LINEAR)
    al = cv2.GaussianBlur(al, (0,0), 1.2)
    base = cv2.GaussianBlur(rest, (0,0), 1.2)
    drops.append([float(base[int(q[1]),int(q[0])] - al[int(q[1]),int(q[0])]) / max(float(base[int(q[1]),int(q[0])]), 1) for q in dots])
    shifts.append(np.hypot(dx,dy))
drops = np.array(drops)
np.save("drops.npy", drops)
m = drops.max(axis=1)
print("dots", len(dots), "frames", len(s), "median maxdrop", round(float(np.median(m)),2), "p99", round(float(np.percentile(m,99)),2))
on = m > 0.35
runs, i = [], 0
while i < len(on):
    if on[i]:
        j = i
        while j+1 < len(on) and on[j+1:j+4].any(): j += 1
        runs.append((i, j)); i = j+1
    else: i += 1
print("runs", len(runs))
for k,(a,b) in enumerate(runs):
    tot = np.clip(drops[a:b+1] - 0.35, 0, None).sum(axis=0)
    o = np.argsort(tot)[::-1][:3]
    print(k, "t=%.2f len=%d" % ((v[a]-v[0])/1000, b-a+1), " ".join("d%d:%.1f" % (d, tot[d]) for d in o if tot[d] > 0))
